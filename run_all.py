"""Entry point.

  python run_all.py --benchmark                  # time one full-data fit of each model
  python run_all.py --reps 0 1 2                 # run all sweeps (resumable)
  python run_all.py --models ssm gru --reps 0    # subset
  python plot_results.py                         # figures from results/results.csv
"""
import argparse
import time
from pathlib import Path

import config as cfg
import preprocess as pp
import models as M
import experiments as E


def benchmark(models, data_path):
    X, y, _ = pp.load_single_letters(data_path)
    Xw = pp.window_and_bin(X)
    split = pp.make_split(y, 0)
    tr, te = pp.train_subset(split, cfg.N_TRAIN_FULL), split["test"]
    st = pp.Standardizer().fit(Xw[tr])
    Xtr, Xte = st.transform(Xw[tr]), st.transform(Xw[te])
    print(f"train {Xtr.shape}, test {Xte.shape}")
    for name in models:
        m = M.build(name, 0)
        _, t_fit = M.timed(m.fit, Xtr, y[tr])
        P, t_inf = M.timed(m.predict_proba, Xte)
        print(f"{name:11s} fit {t_fit:7.1f}s  infer {t_inf:6.3f}s  params {m.n_params():8d}  "
              f"test acc {(P.argmax(1) == y[te]).mean():.3f}", flush=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default=str(cfg.DATA_PATH))
    ap.add_argument("--models", nargs="+", default=cfg.MODELS)
    ap.add_argument("--reps", nargs="+", type=int, default=list(range(cfg.N_REPS)))
    ap.add_argument("--out", default="results.csv")
    ap.add_argument("--benchmark", action="store_true")
    a = ap.parse_args()
    if a.benchmark:
        benchmark(a.models, Path(a.data))
    else:
        t0 = time.time()
        E.run(a.models, a.reps, Path(a.data), a.out)
        print(f"done in {(time.time() - t0) / 60:.1f} min")
