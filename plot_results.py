"""Figures + summary tables from results/results.csv (no retraining).

  python plot_results.py [--results results/results.csv] [--data data/singleLetters.mat]
"""
import argparse
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

import config as cfg

plt.rcParams.update({"font.size": 11, "axes.spines.top": False, "axes.spines.right": False,
                     "axes.edgecolor": "#666666", "axes.labelcolor": "#191919",
                     "xtick.color": "#666666", "ytick.color": "#666666", "lines.linewidth": 2,
                     "savefig.dpi": 200, "savefig.bbox": "tight", "legend.frameon": False})
CHANCE = 1 / 31
ORDER = ["static_lr", "temporal_lr", "ssm", "dfine", "gru"]
SYNTHETIC = False


def _save(fig, out):
    if SYNTHETIC:   # results from make_synthetic.py are a pipeline test, never findings
        fig.text(0.5, 0.5, "SYNTHETIC DATA\nPIPELINE TEST", ha="center", va="center", fontsize=30,
                 color="#990000", alpha=0.18, rotation=20, weight="bold")
    fig.savefig(out); plt.close(fig)


def _models(df):
    return [m for m in ORDER if m in df.model.unique()]


def _curve(ax, df, x, models, label_end=True, ylabel="Held-out accuracy"):
    """Mean across splits, band = min..max across splits (few, overlapping splits -> descriptive)."""
    for m in models:
        g = df[df.model == m].groupby(x).accuracy
        mu, lo, hi = g.mean(), g.min(), g.max()
        c = cfg.COLORS[m]
        ax.fill_between(mu.index, lo, hi, color=c, alpha=0.15, lw=0)
        ax.plot(mu.index, mu.values, color=c, marker=cfg.MARKERS[m], ms=7, label=cfg.LABELS[m],
                markeredgecolor="white", markeredgewidth=1)
        if label_end:
            ax.annotate(cfg.LABELS[m], (mu.index[-1], mu.values[-1]), xytext=(8, 0),
                        textcoords="offset points", va="center", fontsize=9, color="#191919")
    ax.axhline(CHANCE, color="#9c9c9c", ls=":", lw=1)
    ax.text(ax.get_xlim()[0], CHANCE, " chance (1/31)", va="bottom", fontsize=8, color="#666666")
    ax.set_ylabel(ylabel)
    ax.set_ylim(0, 1.02)
    ax.grid(axis="y", color="#e6e6e6", lw=0.8)


def fig_heatmap(data_path, out):
    import preprocess as pp
    X, y, _ = pp.load_single_letters(data_path)
    Xw = pp.window_and_bin(X)
    c = pp.CHAR_LIST.index("a") if "a" in pp.CHAR_LIST else 0
    trial = Xw[np.where(y == c)[0][0]]                     # (T, C) sqrt counts, one real trial
    mean_c = Xw[y == c].mean(0)
    order = np.argsort(np.argmax(mean_c, 0))               # sort electrodes by peak time of class mean
    t = (np.arange(trial.shape[0]) + 0.5) * cfg.BIN_MS + cfg.WIN_START_MS
    fig, ax = plt.subplots(figsize=(6.4, 3.6))
    im = ax.imshow(trial[:, order].T, aspect="auto", cmap="Greys", origin="lower",
                   extent=[t[0] - cfg.BIN_MS / 2, t[-1] + cfg.BIN_MS / 2, 0, trial.shape[1]])
    ax.set_xlabel("Time from go cue (ms)")
    ax.set_ylabel("Electrode (sorted by peak time)")
    ax.set_title("Single attempted-handwriting trial, character 'a'", fontsize=11, loc="left")
    cb = fig.colorbar(im, ax=ax, pad=0.02)
    cb.set_label(f"sqrt(threshold crossings / {cfg.BIN_MS} ms)")
    _save(fig, out)


def fig_train(df, out):
    d = df[(df.n_channels == df.n_channels.max()) & (df.mask_fraction == 0)]
    fig, ax = plt.subplots(figsize=(6.4, 4.2))
    _curve(ax, d, "n_train_per_character", _models(d))
    ax.set_xscale("log"); ax.set_xticks(cfg.N_TRAIN_LIST); ax.set_xticklabels(cfg.N_TRAIN_LIST)
    ax.set_xlim(1.7, 40)
    ax.set_xlabel("Training trials per character (log scale)")
    ax.set_title("Exp 1 - training-data scarcity", loc="left", fontsize=11)
    _save(fig, out)


def fig_channels(df, out):
    d = df[(df.n_train_per_character == cfg.N_TRAIN_FULL) & (df.mask_fraction == 0)]
    fig, ax = plt.subplots(figsize=(6.4, 4.2))
    _curve(ax, d, "n_channels", _models(d))
    ax.set_xticks(cfg.N_CHANNELS_LIST); ax.set_xlim(8, 240)
    ax.set_xlabel("Observed electrodes (random nested subsets)")
    ax.set_title("Exp 2 - spatial scarcity (20 trials/char)", loc="left", fontsize=11)
    _save(fig, out)


def fig_mask(df, out):
    d = df[df.experiment.isin(["full", "masking"])].copy()
    d["pct"] = 100 * d.mask_fraction
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.2))
    _curve(axes[0], d, "pct", _models(d), label_end=False)
    axes[0].set_xlabel("Missing time bins at test (%)")
    axes[0].set_title("Exp 3 - temporal scarcity (trained on complete trials)", loc="left", fontsize=11)
    base = d[d.mask_fraction == 0].set_index(["model", "split_id"]).accuracy
    d["rel"] = d.accuracy / d.set_index(["model", "split_id"]).index.map(base).values
    for m in _models(d):
        g = d[d.model == m].groupby("pct").rel.mean()
        axes[1].plot(g.index, g.values, color=cfg.COLORS[m], marker=cfg.MARKERS[m], ms=7,
                     markeredgecolor="white", label=cfg.LABELS[m])
    axes[1].set_ylim(0, 1.05); axes[1].grid(axis="y", color="#e6e6e6", lw=0.8)
    axes[1].set_xlabel("Missing time bins at test (%)")
    axes[1].set_ylabel("Accuracy / unmasked accuracy")
    axes[1].set_title("Relative retention", loc="left", fontsize=11)
    axes[1].legend(loc="lower left", fontsize=9)
    for a in axes:
        a.set_xticks([0, 25, 50, 75, 90])
    fig.tight_layout(); _save(fig, out)


def fig_complexity(df, out):
    d = df[df.experiment == "full"]
    s = d.groupby("model").agg(acc=("accuracy", "mean"), lo=("accuracy", "min"), hi=("accuracy", "max"),
                               params=("parameter_count", "median"),
                               train_s=("training_time_sec", "mean"))
    fig, ax = plt.subplots(figsize=(6.4, 4.2))
    for m in _models(d):
        r = s.loc[m]
        ax.errorbar(r.params, r.acc, yerr=[[r.acc - r.lo], [r.hi - r.acc]], fmt=cfg.MARKERS[m],
                    color=cfg.COLORS[m], ms=9, capsize=3, markeredgecolor="white", label=cfg.LABELS[m])
        ax.annotate(f"{cfg.LABELS[m]}\n{r.train_s:.0f} s fit", (r.params, r.acc), xytext=(8, -4),
                    textcoords="offset points", fontsize=8.5, color="#191919", va="top")
    ax.set_xscale("log"); ax.set_xlabel("Fitted parameters, full pipeline (log scale)")
    ax.set_ylabel("Held-out accuracy (20 trials/char, 192 ch)")
    ax.grid(axis="y", color="#e6e6e6", lw=0.8)
    ax.set_title("Accuracy vs. complexity", loc="left", fontsize=11)
    ax.legend(loc="lower right", fontsize=9)
    _save(fig, out)
    return s


def paired_table(df):
    """Paired differences d_i = acc(A, split i) - acc(B, split i) per condition."""
    rows = []
    pairs = [("ssm", "gru"), ("ssm", "dfine"), ("dfine", "gru"), ("ssm", "temporal_lr"),
             ("ssm", "static_lr"), ("temporal_lr", "gru")]
    key = ["experiment", "n_train_per_character", "n_channels", "mask_fraction"]
    piv = df.pivot_table(index=key + ["split_id"], columns="model", values="accuracy")
    for a, b in pairs:
        if a not in piv or b not in piv:
            continue
        dd = (piv[a] - piv[b]).dropna().groupby(level=key)
        for k, v in dd:
            rows.append(dict(zip(key, k), comparison=f"{a} - {b}", mean_diff=v.mean(),
                             min_diff=v.min(), max_diff=v.max(), n_splits=len(v),
                             a_wins=int((v > 0).sum())))
    return pd.DataFrame(rows)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--results", default=str(cfg.RESULTS_DIR / "results.csv"))
    ap.add_argument("--data", default=str(cfg.DATA_PATH))
    ap.add_argument("--figdir", default=str(cfg.FIG_DIR))
    a = ap.parse_args()
    fd = Path(a.figdir); fd.mkdir(parents=True, exist_ok=True)
    df = pd.read_csv(a.results)
    global SYNTHETIC
    SYNTHETIC = df.data_file.astype(str).str.contains("synthetic").any()
    if Path(a.data).exists():
        fig_heatmap(a.data, fd / "fig1_neural_heatmap.png")
    fig_train(df, fd / "fig2_training_trials.png")
    fig_channels(df, fd / "fig3_channels.png")
    fig_mask(df, fd / "fig4_masking.png")
    s = fig_complexity(df, fd / "fig5_complexity.png")
    pt = paired_table(df)
    pt.to_csv(Path(a.results).with_name("paired_differences.csv"), index=False)
    summ = df.groupby(["experiment", "model", "n_train_per_character", "n_channels", "mask_fraction"]) \
        .accuracy.agg(["mean", "min", "max", "count"]).reset_index()
    summ.to_csv(Path(a.results).with_name("summary.csv"), index=False)
    pd.set_option("display.width", 200)
    print(summ.to_string(index=False))
    print("\nComplexity:\n", s.round(3).to_string())
    print("\nPaired differences (accuracy points):\n", pt.round(3).to_string(index=False))


if __name__ == "__main__":
    main()
