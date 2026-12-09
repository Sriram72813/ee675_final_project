"""Figures for the two follow-up analyses.
  figures/figS2_learning_curves.png   (analysis_learning_curves.py)
  figures/figS3_dfine_arch.png        (analysis_dfine_arch.py)
"""
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

import config as cfg

plt.rcParams.update({"font.size": 10, "axes.spines.top": False, "axes.spines.right": False,
                     "axes.edgecolor": "#666666", "xtick.color": "#666666", "ytick.color": "#666666",
                     "savefig.dpi": 200, "savefig.bbox": "tight", "legend.frameon": False})
SPLIT_STYLE = {"train": dict(ls="--", alpha=0.9), "test": dict(ls="-")}
CHANCE = 1 / 31


def band(ax, d, x, y, color, ls, label):
    g = d.groupby(x)[y]
    mu, lo, hi = g.mean(), g.min(), g.max()
    ax.fill_between(mu.index, lo, hi, color=color, alpha=0.15, lw=0)
    ax.plot(mu.index, mu.values, color=color, ls=ls, lw=2, label=label)


def learning_curves():
    df = pd.read_csv(cfg.RESULTS_DIR / "learning_curves.csv")
    panels = [("gru", "loss", "GRU: cross-entropy (nats)", "Adam step", cfg.GRU_STEPS),
              ("gru", "accuracy", "GRU: accuracy", "Adam step", cfg.GRU_STEPS),
              ("dfine", "loss", "DFINE: k-step prediction loss", "Adam step", cfg.DFINE_STEPS),
              ("dfine", "accuracy", "DFINE: accuracy (LR readout)", "Adam step", cfg.DFINE_STEPS),
              ("ssm", "loss", "SSM: −log-likelihood per bin", "EM iteration", cfg.SSM_EM_ITERS)]
    ns = sorted(df.n_train.unique())
    fig, axes = plt.subplots(len(ns), len(panels), figsize=(16, 3.3 * len(ns)), squeeze=False)
    for i, n in enumerate(ns):
        for j, (m, col, title, xl, used) in enumerate(panels):
            ax = axes[i, j]
            d = df[(df.model == m) & (df.n_train == n)]
            if d.empty or d[col].isna().all():
                ax.set_visible(False); continue
            for split in ("train", "test"):
                band(ax, d[d.split == split], "step", col, cfg.COLORS[m], SPLIT_STYLE[split]["ls"],
                     f"{split}{' (held-out)' if split == 'test' else ''}")
            ax.axvline(used, color="#9c9c9c", ls=":", lw=1)
            ax.text(used, ax.get_ylim()[1], " used", fontsize=8, color="#666666", va="top")
            if col == "accuracy":
                ax.axhline(CHANCE, color="#bbbbbb", ls=":", lw=1); ax.set_ylim(0, 1.03)
            ax.set_title(f"{title}\n{n} trials/char", loc="left", fontsize=10)
            ax.set_xlabel(xl); ax.grid(axis="y", color="#eeeeee")
            if i == 0 and j == 0:
                ax.legend(fontsize=9)
    fig.tight_layout()
    fig.savefig(cfg.FIG_DIR / "figS2_learning_curves.png"); plt.close(fig)

    # summary table: peak vs final held-out accuracy, and generalization gap at the budget used
    out = []
    for (m, n), d in df[df.model.isin(["gru", "dfine"])].groupby(["model", "n_train"]):
        used = cfg.GRU_STEPS if m == "gru" else cfg.DFINE_STEPS
        te = d[d.split == "test"].groupby("step").accuracy.mean()
        tr = d[d.split == "train"].groupby("step").accuracy.mean()
        lte = d[d.split == "test"].groupby("step").loss.mean()
        ltr = d[d.split == "train"].groupby("step").loss.mean()
        out.append(dict(model=m, n_train=n, step_used=used, test_acc_at_used=te.get(used), train_acc_at_used=tr.get(used),
                        peak_test_acc=te.max(), step_of_peak=int(te.idxmax()),
                        test_loss_min=lte.min(), step_test_loss_min=int(lte.idxmin()),
                        test_loss_at_used=lte.get(used), train_loss_at_used=ltr.get(used),
                        test_loss_final=lte.iloc[-1], final_step=int(lte.index[-1])))
    s = df[df.model == "ssm"]
    for n, d in s.groupby("n_train"):
        te = d[d.split == "test"].groupby("step").loss.mean(); tr = d[d.split == "train"].groupby("step").loss.mean()
        out.append(dict(model="ssm", n_train=n, step_used=cfg.SSM_EM_ITERS, test_loss_min=te.min(),
                        step_test_loss_min=int(te.idxmin()), test_loss_at_used=te.iloc[-1], train_loss_at_used=tr.iloc[-1]))
    summ = pd.DataFrame(out)
    summ.to_csv(cfg.RESULTS_DIR / "learning_curves_summary.csv", index=False)
    print(summ.round(3).to_string(index=False))


def dfine_arch():
    df = pd.read_csv(cfg.RESULTS_DIR / "dfine_arch.csv")
    main = pd.read_csv(cfg.RESULTS_DIR / "results.csv")
    order = ["linear []", "[16]", "[32,32,32] (default)", "[64,64]", "[128,128,128]"]
    order = [o for o in order if o in set(df.arch)]
    x = np.arange(len(order))
    fig, axes = plt.subplots(1, 3, figsize=(15, 4))
    for n_ch, mk in ((192, "o"), (16, "s")):
        d = df[df.n_channels == n_ch].groupby("arch")
        mu, lo, hi = (d.accuracy.mean().reindex(order), d.accuracy.min().reindex(order), d.accuracy.max().reindex(order))
        axes[0].errorbar(x, mu, yerr=[mu - lo, hi - mu], marker=mk, color=cfg.COLORS["dfine"], capsize=3,
                         ls="-" if n_ch == 192 else "--", label=f"DFINE, {n_ch} electrodes")
        ref = main[(main.model == "ssm") & (main.n_train_per_character == 20) & (main.n_channels == n_ch)
                   & (main.mask_fraction == 0)].accuracy.mean()
        axes[0].axhline(ref, color=cfg.COLORS["ssm"], ls="-" if n_ch == 192 else "--", lw=1.2,
                        label=f"Linear SSM, {n_ch} electrodes")
    axes[0].set_ylabel("Held-out accuracy (20 trials/char)"); axes[0].set_title("Accuracy vs. encoder size", loc="left")
    axes[0].legend(fontsize=8, loc="center right")
    d = df[df.n_channels == 192].copy()
    d["ret75"] = d.acc_mask75 / d.accuracy
    g = d.groupby("arch")
    for col, lab, ls in (("acc_mask50", "50% bins missing", "-"), ("acc_mask75", "75% bins missing", "--")):
        mu = (g[col].mean() / g.accuracy.mean()).reindex(order)
        axes[1].plot(x, mu, marker="o", color=cfg.COLORS["dfine"], ls=ls, label=f"DFINE, {lab}")
    full = main[(main.model == "ssm") & main.experiment.isin(["full", "masking"])].groupby("mask_fraction").accuracy.mean()
    for f, ls in ((0.5, "-"), (0.75, "--")):
        axes[1].axhline(full[f] / full[0.0], color=cfg.COLORS["ssm"], ls=ls, lw=1.2, label=f"Linear SSM, {int(100*f)}% missing")
    axes[1].set_ylim(0, 1.05); axes[1].set_ylabel("Accuracy / unmasked accuracy (192 el.)")
    axes[1].set_title("Robustness to missing bins", loc="left"); axes[1].legend(fontsize=8)
    for n_ch, mk in ((192, "o"), (16, "s")):
        gg = df[df.n_channels == n_ch].groupby("arch").eig_max
        mu, lo, hi = gg.mean().reindex(order), gg.min().reindex(order), gg.max().reindex(order)
        axes[2].errorbar(x, mu, yerr=[mu - lo, hi - mu], marker=mk, color=cfg.COLORS["dfine"], capsize=3,
                         ls="-" if n_ch == 192 else "--", label=f"{n_ch} electrodes")
    axes[2].axhline(1.0, color="#9c9c9c", ls=":", lw=1); axes[2].text(x[-1], 0.985, "stability boundary ", fontsize=8,
                                                                       color="#666666", va="top", ha="right")
    axes[2].set_ylabel("Largest |eigenvalue| of A"); axes[2].set_title("Stability of learned dynamics", loc="left")
    axes[2].legend(fontsize=8)
    params = df[df.n_channels == 192].groupby("arch").params.median().reindex(order)
    for ax in axes:
        ax.set_xticks(x)
        ax.set_xticklabels([f"{o.replace(' (default)', '*')}\n{params[o] / 1000:.0f}k" for o in order], fontsize=8)
        ax.set_xlabel("Encoder/decoder hidden layers (params at 192 el.; *default)")
        ax.grid(axis="y", color="#eeeeee")
    fig.tight_layout()
    fig.savefig(cfg.FIG_DIR / "figS3_dfine_arch.png"); plt.close(fig)
    summ = df.groupby(["n_channels", "arch"]).agg(acc=("accuracy", "mean"), acc_lo=("accuracy", "min"),
                                                  acc_hi=("accuracy", "max"), ce=("cross_entropy", "mean"),
                                                  eig=("eig_max", "mean"), m50=("acc_mask50", "mean"),
                                                  m75=("acc_mask75", "mean"), params=("params", "median"),
                                                  n=("accuracy", "size"))
    print(summ.round(3).to_string())


if __name__ == "__main__":
    import sys
    which = sys.argv[1:] or ["curves", "arch"]
    if "curves" in which:
        learning_curves()
    if "arch" in which:
        dfine_arch()
