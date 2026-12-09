"""Overfitting diagnostic: training vs. held-out curves for GRU, DFINE and (reference) the linear SSM.

For each split and n_train in {2, 20} trials/char (192 electrodes):
  GRU   - train/test cross-entropy and accuracy every 100 Adam steps, 0..3000 (budget used in the main run)
  DFINE - train/test k-step prediction loss (its own unsupervised objective) and downstream test
          accuracy (LR readout refit on train latents) every 100 steps, 0..1200 (2x the budget used)
  SSM   - train/test log-likelihood per trial-bin after every EM iteration (20 used)
The test trials are used ONLY to draw these curves after all settings were fixed; nothing is selected
from them.  Output: results/learning_curves.csv, figures/figS2_learning_curves.png

  python analysis_learning_curves.py [--reps 0 1 2]
"""
import argparse
import time
import numpy as np
import pandas as pd
import torch

import config as cfg
import preprocess as pp
import models as M
from dfine_model import DFINEDecoder
from models import LRReadout, masked_chunk_means

torch.set_num_threads(cfg.N_THREADS)


def gru_curve(Xtr, ytr, Xte, yte, seed, every=100):
    torch.manual_seed(seed); rng = np.random.default_rng(seed)
    net = M._GRUNet(Xtr.shape[2], cfg.GRU_HIDDEN, 31, cfg.GRU_DROPOUT, cfg.GRU_POOL)
    opt = torch.optim.AdamW(net.parameters(), lr=cfg.GRU_LR, weight_decay=cfg.GRU_WD)
    Xt, yt = torch.tensor(Xtr), torch.tensor(ytr, dtype=torch.long)
    Xv, yv = torch.tensor(Xte), torch.tensor(yte, dtype=torch.long)
    rows = []

    def evaluate(step):
        net.eval()
        with torch.no_grad():
            for split, X_, y_ in (("train", Xt, yt), ("test", Xv, yv)):
                logits = net(X_)
                rows.append(dict(model="gru", step=step, split=split,
                                 loss=float(torch.nn.functional.cross_entropy(logits, y_)),
                                 accuracy=float((logits.argmax(1) == y_).float().mean())))
        net.train()

    evaluate(0)
    for step in range(1, cfg.GRU_STEPS + 1):
        idx = rng.choice(len(ytr), size=min(cfg.GRU_BATCH, len(ytr)), replace=False)
        xb = Xt[idx] + cfg.GRU_INPUT_NOISE * torch.randn_like(Xt[idx])
        loss = torch.nn.functional.cross_entropy(net(xb), yt[idx])
        opt.zero_grad(); loss.backward()
        torch.nn.utils.clip_grad_norm_(net.parameters(), 1.0); opt.step()
        if step % every == 0:
            evaluate(step)
    return rows


def dfine_curve(Xtr, ytr, Xte, yte, seed, total=1200, every=100):
    d = DFINEDecoder(seed)
    torch.manual_seed(seed); rng = np.random.default_rng(seed)
    from dfine_model import DFINE, make_config
    d.model = DFINE(make_config(Xtr.shape[2], seed))
    opt = torch.optim.Adam(d.model.parameters(), lr=cfg.DFINE_LR, eps=1e-8)
    # identical schedule to the main run (step size = 600 // 8), continued past 600 steps
    sched = torch.optim.lr_scheduler.StepLR(opt, step_size=max(1, cfg.DFINE_STEPS // 8), gamma=0.7)
    Xt = torch.tensor(Xtr, dtype=torch.float32); Xv = torch.tensor(Xte, dtype=torch.float32)
    rows = []

    def evaluate(step):
        d.model.eval()
        with torch.no_grad():
            for split, X_ in (("train", Xt), ("test", Xv)):
                mv = d._train_forward(X_.contiguous())
                _, ld = d.model.compute_loss(X_, mv)
                rows.append(dict(model="dfine", step=step, split=split, loss=float(ld["model_loss"]), accuracy=np.nan))
        ro = LRReadout().fit(masked_chunk_means(d.latents(Xtr), None, d.n_chunks), ytr)
        acc_te = (ro.predict_proba(masked_chunk_means(d.latents(Xte), None, d.n_chunks)).argmax(1) == yte).mean()
        acc_tr = (ro.predict_proba(masked_chunk_means(d.latents(Xtr), None, d.n_chunks)).argmax(1) == ytr).mean()
        ev = float(np.abs(np.linalg.eigvals(d.model.ldm.A.detach().numpy())).max())
        rows[-2]["accuracy"], rows[-1]["accuracy"] = float(acc_tr), float(acc_te)
        rows[-1]["eig_max"] = rows[-2]["eig_max"] = ev
        d.model.train()

    evaluate(0)
    for step in range(1, total + 1):
        idx = rng.choice(len(Xtr), size=min(cfg.DFINE_BATCH, len(Xtr)), replace=False)
        yb = Xt[idx]
        loss, _ = d.model.compute_loss(yb, d._train_forward(yb))
        opt.zero_grad(); loss.backward()
        torch.nn.utils.clip_grad_norm_(d.model.parameters(), 1.0)
        opt.step(); sched.step()
        if step % every == 0:
            evaluate(step)
    return rows


def ssm_curve(Xtr, Xte):
    rows = []
    Ytr, Yte = Xtr.astype(np.float64), Xte.astype(np.float64)

    def cb(it, _, params):
        A, C, Q, r, mu0, V0 = params
        for split, Y in (("train", Ytr), ("test", Yte)):
            _, _, _, ll = M.kalman_smooth(Y, None, A, C, Q, r, mu0, V0, need_ll=True)
            rows.append(dict(model="ssm", step=it + 1, split=split,
                             loss=-ll / (Y.shape[0] * Y.shape[1]), accuracy=np.nan))
    M.LinearSSM().fit_dynamics(Xtr, callback=cb)
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--reps", nargs="+", type=int, default=[0, 1, 2])
    a = ap.parse_args()
    X, y, _ = pp.load_single_letters(cfg.DATA_PATH)
    Xw = pp.window_and_bin(X)
    out = cfg.RESULTS_DIR / "learning_curves.csv"
    allrows = [] if not out.exists() else pd.read_csv(out).to_dict("records")
    done = {(r["split_id"], r["n_train"], r["model"]) for r in allrows}
    for rep in a.reps:
        split = pp.make_split(y, rep)
        te = split["test"]
        for n in (2, 20):
            tr = pp.train_subset(split, n)
            st = pp.Standardizer().fit(Xw[tr]); Xtr, Xte = st.transform(Xw[tr]), st.transform(Xw[te])
            for name, fn in (("ssm", lambda: ssm_curve(Xtr, Xte)),
                             ("gru", lambda: gru_curve(Xtr, y[tr], Xte, y[te], cfg.BASE_SEED + rep)),
                             ("dfine", lambda: dfine_curve(Xtr, y[tr], Xte, y[te], cfg.BASE_SEED + rep))):
                if (rep, n, name) in done:
                    continue
                t0 = time.time()
                rows = fn()
                for r in rows:
                    r.update(split_id=rep, n_train=n)
                allrows += rows
                pd.DataFrame(allrows).to_csv(out, index=False)
                last = [r for r in rows if r["split"] == "test"][-1]
                print(f"[rep {rep}] n={n:2d} {name:5s} done ({time.time() - t0:.0f}s)  final test loss "
                      f"{last['loss']:.3f} acc {last['accuracy']}", flush=True)


if __name__ == "__main__":
    main()
