"""Diagnostic for Exp 3: why do two Kalman-based models (SSM, DFINE) differ under masking?

On split 0 (20 trials/char, all electrodes) fit each model once, then for the TEST trials:
  1. latent recovery: R^2 between smoothed latents from masked input and from complete input
  2. k-step-ahead prediction of the model's own observation space from filtered latents
     (how far the learned linear dynamics A can extrapolate), relative to the 1-step error

  python latent_recovery.py   ->  results/latent_recovery.csv, figures/figS_latent_recovery.png
"""
import numpy as np
import pandas as pd
import torch
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

import config as cfg
import preprocess as pp
import models as M
from dfine_model import DFINEDecoder


def r2(a, b):
    """R^2 of b predicting a, pooled over trials/time/latent dims (a = reference)."""
    return 1 - ((a - b) ** 2).sum() / ((a - a.mean((0, 1))) ** 2).sum()


def ssm_kstep(m, X, ks):
    """Filtered latent at t, propagate k steps with A, predict y_{t+k} = C A^k z_t."""
    out = {}
    N, T, p = X.shape
    # forward filter (copy of the information-form recursion without smoothing)
    Rinv = 1 / m.r; J = (m.C.T * Rinv) @ m.C; H = (X * Rinv) @ m.C
    x = np.broadcast_to(m.mu0, (N, m.d)).copy(); P = m.V0.copy(); xf = np.zeros((N, T, m.d))
    for t in range(T):
        Pinv = np.linalg.inv(P); Pp = np.linalg.inv(Pinv + J)
        x = (x @ Pinv.T + H[:, t]) @ Pp.T; xf[:, t] = x
        x = x @ m.A.T; P = m.A @ Pp @ m.A.T + m.Q
    for k in ks:
        Ak = np.linalg.matrix_power(m.A, k)
        pred = xf[:, :-k] @ Ak.T @ m.C.T
        out[k] = float(((X[:, k:] - pred) ** 2).mean())
    return out


@torch.no_grad()
def dfine_kstep(d, X, ks):
    mv = d.model(torch.tensor(np.ascontiguousarray(X), dtype=torch.float32).contiguous())
    out = {}
    for k in ks:
        y_k, _, _ = d.model.get_k_step_ahead_prediction(mv, k)
        out[k] = float(((X[:, k:] - y_k.numpy()) ** 2).mean())
    return out


def main():
    X, y, _ = pp.load_single_letters(cfg.DATA_PATH)
    Xw = pp.window_and_bin(X)
    import sys
    rep = int(sys.argv[1]) if len(sys.argv) > 1 else 0
    split = pp.make_split(y, rep)
    tr, te = pp.train_subset(split, cfg.N_TRAIN_FULL), split["test"]
    st = pp.Standardizer().fit(Xw[tr]); Xtr, Xte = st.transform(Xw[tr]), st.transform(Xw[te])
    ssm = M.LinearSSM().fit(Xtr, y[tr])
    dfn = DFINEDecoder(cfg.BASE_SEED + rep).fit(Xtr, y[tr])     # same seed as the main experiment
    masks = pp.make_masks(len(te), Xte.shape[1], cfg.MASK_FRACTIONS, rep)
    rows = []
    ref = {"ssm": ssm.latents(Xte), "dfine": dfn.latents(Xte)}
    for f in cfg.MASK_FRACTIONS[1:]:
        m = masks[f]
        for name, mod in [("ssm", ssm), ("dfine", dfn)]:
            rows.append(dict(analysis="latent_recovery", model=name, x=f,
                             value=float(r2(ref[name], mod.latents(Xte * m[:, :, None], m)))))
    ks = [1, 2, 4, 8, 12, 20]
    for name, res in [("ssm", ssm_kstep(ssm, Xte, ks)), ("dfine", dfine_kstep(dfn, Xte, ks))]:
        for k in ks:
            rows.append(dict(analysis="kstep_mse_rel", model=name, x=k, value=res[k] / res[1]))
            rows.append(dict(analysis="kstep_mse", model=name, x=k, value=res[k]))
    for name, A in [("ssm", ssm.A), ("dfine", dfn.model.ldm.A.detach().numpy())]:
        ev = np.abs(np.linalg.eigvals(A))
        rows.append(dict(analysis="eig_max", model=name, x=0, value=float(ev.max())))
        rows.append(dict(analysis="eig_median", model=name, x=0, value=float(np.median(ev))))
    df = pd.DataFrame(rows)
    df["split_id"] = rep
    df.to_csv(cfg.RESULTS_DIR / f"latent_recovery_s{rep}.csv", index=False)
    if rep != 0:
        return
    print(df.pivot_table(index=["analysis", "x"], columns="model", values="value").round(3))
    # eigenvalues of the learned dynamics (time constants at 20 ms bins)
    for name, A in [("ssm", ssm.A), ("dfine", dfn.model.ldm.A.detach().numpy())]:
        ev = np.abs(np.linalg.eigvals(A))
        print(name, "|eig(A)| max/median:", ev.max().round(3), np.median(ev).round(3))

    fig, axes = plt.subplots(1, 2, figsize=(10, 4))
    for name in ["ssm", "dfine"]:
        d = df[(df.analysis == "latent_recovery") & (df.model == name)]
        v = d.value.clip(lower=-0.25)
        axes[0].plot(100 * d.x, v, marker=cfg.MARKERS[name], color=cfg.COLORS[name], label=cfg.LABELS[name])
        for xx, vv in zip(d.x, d.value):
            if vv < -0.25:
                axes[0].annotate(f"off scale\n(R² = {vv:.0e})", (100 * xx, -0.25), xytext=(-8, 14),
                                 textcoords="offset points", fontsize=8, color="#191919", ha="right")
        d = df[(df.analysis == "kstep_mse_rel") & (df.model == name)]
        axes[1].plot(d.x * cfg.BIN_MS, d.value, marker=cfg.MARKERS[name], color=cfg.COLORS[name], label=cfg.LABELS[name])
    axes[0].set_xlabel("Missing time bins at test (%)"); axes[0].set_ylabel("Latent R² vs. complete-data latents")
    axes[0].set_title("Latent trajectory recovery", loc="left", fontsize=11); axes[0].set_ylim(-0.3, 1.02)
    axes[1].set_xlabel("Prediction horizon (ms)"); axes[1].set_ylabel("k-step MSE / 1-step MSE")
    axes[1].set_title("How far the learned dynamics extrapolate", loc="left", fontsize=11)
    for a in axes:
        a.grid(axis="y", color="#e6e6e6", lw=0.8); a.spines[["top", "right"]].set_visible(False)
    axes[0].legend(frameon=False)
    fig.tight_layout(); fig.savefig(cfg.FIG_DIR / "figS_latent_recovery.png", dpi=200, bbox_inches="tight")


if __name__ == "__main__":
    main()
