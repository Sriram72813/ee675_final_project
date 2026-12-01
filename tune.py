"""One-time, light hyper-parameter check for the neural models using ONLY the training pool of
split 0 (15 trials/char fit, 5 trials/char validation). The test trials are never touched.
The chosen values are then fixed in config.py for every experiment.

  python tune.py --model gru
  python tune.py --model dfine
"""
import argparse
import itertools
from pathlib import Path
import numpy as np

import config as cfg
import preprocess as pp
import models as M


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="gru")
    ap.add_argument("--data", default=str(cfg.DATA_PATH))
    a = ap.parse_args()
    X, y, _ = pp.load_single_letters(Path(a.data))
    Xw = pp.window_and_bin(X)
    split = pp.make_split(y, 0)
    fit_idx = np.concatenate([p[:15] for p in split["pool"]])
    val_idx = np.concatenate([p[15:20] for p in split["pool"]])
    st = pp.Standardizer().fit(Xw[fit_idx])
    Xf, Xv = st.transform(Xw[fit_idx]), st.transform(Xw[val_idx])
    if a.model == "gru":
        grid = {"GRU_STEPS": [1500], "GRU_WD": [1e-4, 1e-2], "GRU_INPUT_NOISE": [0.0, 1.0],
                "GRU_POOL": ["last", "mean"]}
    elif a.model == "gru2":   # follow-up around the best first-round setting
        a.model = "gru"
        grid = {"GRU_STEPS": [1500, 3000], "GRU_WD": [1e-2], "GRU_INPUT_NOISE": [1.0, 2.0],
                "GRU_POOL": ["mean"]}
    elif a.model == "ssm":
        grid = {"SSM_DIM": [8, 16, 32]}
    else:
        grid = {"DFINE_STEPS": [300, 600, 1200], "DFINE_LR": [0.01, 0.02]}
    keys = list(grid)
    for vals in itertools.product(*grid.values()):
        for k, v in zip(keys, vals):
            setattr(cfg, k, v)
        m = M.build(a.model, 0)
        _, t = M.timed(m.fit, Xf, y[fit_idx])
        tr_acc = (m.predict_proba(Xf).argmax(1) == y[fit_idx]).mean()
        va_acc = (m.predict_proba(Xv).argmax(1) == y[val_idx]).mean()
        print(dict(zip(keys, vals)), f"train {tr_acc:.3f}  val {va_acc:.3f}  ({t:.0f}s)", flush=True)


if __name__ == "__main__":
    main()
