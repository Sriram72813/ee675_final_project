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
from matplotlib.ticker import NullLocator, ScalarFormatter, FuncFormatter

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
    ends = []
    for m in models:
        g = df[df.model == m].groupby(x).accuracy
        mu, lo, hi = g.mean(), g.min(), g.max()
        c = cfg.COLORS[m]
        ax.fill_between(mu.index, lo, hi, color=c, alpha=0.15, lw=0)
        ax.plot(mu.index, mu.values, color=c, marker=cfg.MARKERS[m], ms=7, label=cfg.LABELS[m],
                markeredgecolor="white", markeredgewidth=1)
        ends.append([mu.values[-1], mu.index[-1], m])
    if label_end:   # direct labels at line ends, pushed apart so they never overlap
        ends.sort(key=lambda e: e[0])
        gap = 0.055
        ys = [e[0] for e in ends]
        for i in range(1, len(ys)):
            ys[i] = max(ys[i], ys[i - 1] + gap)
        if ys and ys[-1] > 1.0:     # cap at the top, push only the crowded cluster down
            ys[-1] = 1.0
            for i in range(len(ys) - 2, -1, -1):
                ys[i] = min(ys[i], ys[i + 1] - gap)
        for (y0, x0, m), y in zip(ends, ys):
            xt = x0 * 1.12 if ax.get_xscale() == "log" else x0 + 0.03 * np.ptp(ax.get_xlim())
            ax.text(xt, y, cfg.LABELS[m], va="center", ha="left", fontsize=9, color="#191919")
    ax.axhline(CHANCE, color="#9c9c9c", ls=":", lw=1)
    ax.text(ax.get_xlim()[0], CHANCE, " chance (1/31)", va="bottom", fontsize=8, color="#666666")
    ax.set_ylabel(ylabel)
    ax.set_ylim(0, 1.02)
    ax.grid(axis="y", color="#e6e6e6", lw=0.8)


def fig_heatmap(data_path, out):
    """Left: one raw trial. Right: trial average of held-out half. Electrode order = peak time of the
    OTHER half's average (cross-validated sort, so the diagonal is not an artefact of sorting)."""
    import preprocess as pp
    from scipy.ndimage import gaussian_filter1d
    X, y, _ = pp.load_single_letters(data_path)
    Xw = pp.window_and_bin(X)
    c = pp.CHAR_LIST.index("a")
    idx = np.where(y == c)[0]
    sort_half, show_half = idx[::2], idx[1::2]
    sm = lambda A: gaussian_filter1d(A, 2, axis=-2)        # display-only smoothing (sigma = 40 ms)
    z = lambda A: (A - A.mean(0)) / (A.std(0) + 1e-6)
    mean_sort = z(sm(Xw[sort_half].mean(0)))
    order = np.argsort(np.argmax(mean_sort, 0))
    trial = Xw[show_half[0]][:, order]
    avg = z(sm(Xw[show_half].mean(0)))[:, order]
    ext = [cfg.WIN_START_MS, cfg.WIN_END_MS, 0, Xw.shape[2]]
    fig, axes = plt.subplots(1, 2, figsize=(10, 3.8), sharey=True)
    im0 = axes[0].imshow(trial.T, aspect="auto", cmap="Greys", origin="lower", interpolation="nearest", extent=ext)
    axes[0].set_title("One trial, character 'a' (raw sqrt counts)", loc="left", fontsize=11)
    axes[0].set_ylabel("Electrode (sorted by peak time)")
    im1 = axes[1].imshow(avg.T, aspect="auto", cmap="Greys", origin="lower", interpolation="nearest",
                         extent=ext, vmin=-1, vmax=2.5)
    axes[1].set_title(f"Average of {len(show_half)} held-out trials (z-scored)", loc="left", fontsize=11)
    for ax in axes:
        ax.set_xlabel("Time from go cue (ms)")
    fig.colorbar(im0, ax=axes[0], pad=0.02, fraction=0.05)
    fig.colorbar(im1, ax=axes[1], pad=0.02, fraction=0.05)
    fig.tight_layout(); _save(fig, out)


def fig_train(df, out):
    d = df[(df.n_channels == df.n_channels.max()) & (df.mask_fraction == 0)]
    fig, ax = plt.subplots(figsize=(6.4, 4.2))
    ax.set_xscale("log"); ax.set_xlim(1.7, 45)
    _curve(ax, d, "n_train_per_character", _models(d))
    ax.xaxis.set_minor_locator(NullLocator())
    ax.set_xticks(cfg.N_TRAIN_LIST); ax.set_xticklabels(cfg.N_TRAIN_LIST)
    ax.set_xlim(1.7, 45)
    ax.set_xlabel("Training trials per character (log scale)")
    ax.set_title("Exp 1 - training-data scarcity", loc="left", fontsize=11)
    _save(fig, out)


def fig_channels(df, out):
    d = df[(df.n_train_per_character == cfg.N_TRAIN_FULL) & (df.mask_fraction == 0)]
    fig, ax = plt.subplots(figsize=(6.4, 4.2))
    ax.set_xlim(8, 255)
    _curve(ax, d, "n_channels", _models(d))
    ax.set_xticks(cfg.N_CHANNELS_LIST); ax.set_xlim(8, 255)
    ax.set_xlabel("Observed electrodes (random nested subsets)")
    ax.set_title("Exp 2 - spatial scarcity (20 trials/char)", loc="left", fontsize=11)
    _save(fig, out)


def fig_mask(df, out):
    d = df[df.experiment.isin(["full", "masking"])].copy()
    d["pct"] = 100 * d.mask_fraction
    fig, axes = plt.subplots(1, 2, figsize=(10, 4.6))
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
    fig, ax = plt.subplots(figsize=(5.6, 5.0))
    for m in _models(d):
        r = s.loc[m]
        ax.errorbar(r.params, r.acc, yerr=[[r.acc - r.lo], [r.hi - r.acc]], fmt=cfg.MARKERS[m],
                    color=cfg.COLORS[m], ms=9, capsize=3, markeredgecolor="white",
                    label=f"{cfg.LABELS[m]}  ({r.train_s:.0f} s fit)")
    ax.set_xscale("log"); ax.set_xlabel("Fitted parameters, full pipeline (log scale)")
    ax.xaxis.set_minor_formatter(FuncFormatter(lambda v, p: ""))
    ticks = [t for t in [1e3, 2e3, 5e3, 1e4, 2e4, 5e4, 1e5, 2e5, 5e5]
             if 0.8 * s.params.min() <= t <= 1.25 * s.params.max()]
    ax.set_xticks(ticks)
    ax.xaxis.set_major_formatter(FuncFormatter(lambda v, p: f"{v / 1000:,.0f}k"))
    ax.set_ylabel("Held-out accuracy (20 trials/char, 192 ch)")
    ax.grid(axis="y", color="#e6e6e6", lw=0.8)
    ax.set_title("Accuracy vs. complexity", loc="left", fontsize=11)
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.2), ncol=2, fontsize=9)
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
