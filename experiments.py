"""All three sweeps from one loop.

Per repetition (split) r:
  * fixed stratified test set (7 trials/class) and an ordered 20-trial/class training pool
  * Exp 1  n_train in {2,5,10,20}, all channels
  * Exp 2  n_channels in {16,64,128} (nested random subsets), n_train = 20
  * Exp 3  the full model (n_train=20, all channels) evaluated on test trials with
           nested random time-bin masks {0,.25,.5,.75,.9}  (trained on complete trials)
The full fit is shared by all three experiments and the complexity analysis.
Every fit appends rows to results/results.csv immediately; reruns skip finished fits.
"""
import csv
import json
import time
import numpy as np

import config as cfg
import preprocess as pp
import models as M

FIELDS = ["experiment", "model", "split_id", "random_seed", "n_train_per_character", "n_channels",
          "mask_fraction", "accuracy", "cross_entropy", "parameter_count", "training_time_sec",
          "inference_time_sec", "best_C", "data_file"]


def _done_keys(path):
    if not path.exists():
        return set()
    with open(path) as f:
        return {(r["model"], int(r["split_id"]), int(r["n_train_per_character"]), int(r["n_channels"]))
                for r in csv.DictReader(f)}


def _append(path, rows):
    new = not path.exists()
    with open(path, "a", newline="") as f:
        w = csv.DictWriter(f, FIELDS)
        if new:
            w.writeheader()
        w.writerows(rows)


def fit_and_eval(model_name, Xw, y, split, rep, n_train, ch_idx, mask_fracs, data_tag):
    tr = pp.train_subset(split, n_train)
    te = split["test"]
    st = pp.Standardizer().fit(Xw[tr][:, :, ch_idx])
    Xtr = st.transform(Xw[tr][:, :, ch_idx])
    Xte = st.transform(Xw[te][:, :, ch_idx])
    seed = cfg.BASE_SEED + rep
    model = M.build(model_name, seed)
    _, t_fit = M.timed(model.fit, Xtr, y[tr])
    masks = pp.make_masks(len(te), Xte.shape[1], mask_fracs, rep)
    full = n_train == cfg.N_TRAIN_FULL and len(ch_idx) == Xw.shape[2]
    rows, preds = [], {}
    for f in mask_fracs:
        m = None if f == 0 else masks[f]
        Xin = Xte if m is None else Xte * m[:, :, None]    # masked bins are zeroed for every model
        P, t_inf = M.timed(model.predict_proba, Xin, m)
        yhat = P.argmax(1)
        acc = float((yhat == y[te]).mean())
        ce = float(-np.log(np.clip(P[np.arange(len(te)), y[te]], 1e-12, None)).mean())
        exp = ("full" if f == 0 else "masking") if full else \
            ("train_size" if len(ch_idx) == Xw.shape[2] else "channels")
        rows.append(dict(experiment=exp, model=model_name, split_id=rep, random_seed=seed,
                         n_train_per_character=n_train, n_channels=len(ch_idx), mask_fraction=f,
                         accuracy=acc, cross_entropy=ce, parameter_count=model.n_params(),
                         training_time_sec=round(t_fit, 3), inference_time_sec=round(t_inf, 4),
                         best_C=getattr(getattr(model, "ro", None), "best_C", ""), data_file=data_tag))
        preds[f"mask{f}"] = yhat
    np.savez_compressed(cfg.RESULTS_DIR / "preds" /
                        f"{model_name}_s{rep}_n{n_train}_c{len(ch_idx)}.npz",
                        y_true=y[te], test_idx=te, train_idx=tr, channels=ch_idx, **preds)
    return rows, model


def run(models, reps, data_path=cfg.DATA_PATH, out_name="results.csv", verbose=True):
    (cfg.RESULTS_DIR / "preds").mkdir(parents=True, exist_ok=True)
    out = cfg.RESULTS_DIR / out_name
    X, y, info = pp.load_single_letters(data_path)
    Xw = pp.window_and_bin(X)
    C = Xw.shape[2]
    done = _done_keys(out)
    for rep in reps:
        split = pp.make_split(y, rep)
        pool_min = min(len(p) for p in split["pool"])
        if pool_min < cfg.N_TRAIN_FULL:
            print(f"WARNING: smallest class has only {pool_min} training trials (< {cfg.N_TRAIN_FULL}); "
                  f"lower N_TEST_PER_CLASS or N_TRAIN_FULL in config.py", flush=True)
        order = pp.channel_order(rep, C)
        json.dump({"test": split["test"].tolist(), "pool": [p.tolist() for p in split["pool"]],
                   "channel_order": order.tolist()},
                  open(cfg.RESULTS_DIR / f"split_{rep}.json", "w"))
        configs = [(n, C) for n in cfg.N_TRAIN_LIST] + \
                  [(cfg.N_TRAIN_FULL, m) for m in cfg.N_CHANNELS_LIST if m < C]
        for model_name in models:
            for n_train, n_ch in configs:
                if (model_name, rep, n_train, n_ch) in done:
                    continue
                full = n_train == cfg.N_TRAIN_FULL and n_ch == C
                fracs = cfg.MASK_FRACTIONS if full else [0.0]
                t0 = time.time()
                rows, _ = fit_and_eval(model_name, Xw, y, split, rep, n_train, order[:n_ch], fracs,
                                       str(data_path.name if hasattr(data_path, "name") else data_path))
                _append(out, rows)
                if verbose:
                    accs = " ".join(f"{r['mask_fraction']}:{r['accuracy']:.3f}" for r in rows)
                    print(f"[rep {rep}] {model_name:11s} n={n_train:2d} ch={n_ch:3d}  acc {accs}  "
                          f"({time.time() - t0:.1f}s)", flush=True)
    return out
