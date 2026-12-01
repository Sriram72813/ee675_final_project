"""Turn results/results.csv into facts.json for the slide generator.
Every sentence is computed from the results; nothing is hard-coded about who wins.

  python slide_facts.py [--results results/results.csv] [--out results/facts.json]
"""
import argparse
import json
from pathlib import Path
import pandas as pd

import config as cfg

L = cfg.LABELS


def pct(x):
    return f"{100 * x:.0f}%"


def best(series):
    return series.idxmax(), series.max()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--results", default=str(cfg.RESULTS_DIR / "results.csv"))
    ap.add_argument("--out", default=None)
    a = ap.parse_args()
    df = pd.read_csv(a.results)
    out = Path(a.out) if a.out else Path(a.results).with_name("facts.json")
    C = df.n_channels.max()
    f = {"synthetic": bool(df.data_file.astype(str).str.contains("synthetic").any()),
         "n_splits": int(df.split_id.nunique()), "models": [m for m in cfg.MODELS if m in set(df.model)]}

    # ---- Exp 1 -------------------------------------------------------------
    e1 = df[(df.n_channels == C) & (df.mask_fraction == 0)].groupby(["n_train_per_character", "model"]) \
        .accuracy.mean().unstack()
    lo, hi = e1.index.min(), e1.index.max()
    bl, bla = best(e1.loc[lo]); bh, bha = best(e1.loc[hi])
    f["exp1"] = {"table": {str(k): {m: round(v, 3) for m, v in r.items()} for k, r in e1.iterrows()},
                 "best_low": bl, "best_high": bh}
    s = [f"{lo} trials/char: best {L[bl]} {pct(bla)}"]
    if "gru" in e1:
        s[0] += f" (GRU {pct(e1.loc[lo, 'gru'])})"
    s.append(f"{hi} trials/char: best {L[bh]} {pct(bha)}" +
             (f" (SSM {pct(e1.loc[hi, 'ssm'])})" if "ssm" in e1 and bh != "ssm" else ""))
    gains = (e1.loc[hi] - e1.loc[lo]).sort_values(ascending=False)
    s.append(f"Largest gain from more data: {L[gains.index[0]]} (+{100 * gains.iloc[0]:.0f} pts)")
    if "ssm" in e1 and "gru" in e1:
        dif = e1["ssm"] - e1["gru"]
        sign = (dif > 0).astype(int).diff().fillna(0)
        if (sign != 0).any():
            k = sign[sign != 0].index[0]
            s.append(f"SSM-GRU crossover between {e1.index[e1.index.get_loc(k) - 1]} and {k} trials/char")
        else:
            s.append("No SSM-GRU crossover in this range: " +
                     ("SSM ahead at every size" if (dif > 0).all() else "GRU ahead at every size"))
    f["exp1"]["bullets"] = s

    # ---- Exp 2 -------------------------------------------------------------
    e2 = df[(df.n_train_per_character == cfg.N_TRAIN_FULL) & (df.mask_fraction == 0)] \
        .groupby(["n_channels", "model"]).accuracy.mean().unstack()
    c_lo = e2.index.min()
    b2, b2a = best(e2.loc[c_lo])
    ret = (e2.loc[c_lo] / e2.loc[C]).sort_values(ascending=False)
    # channels needed by each model to reach 90% of its own full-channel accuracy
    need = {m: int(e2.index[(e2[m] >= 0.9 * e2.loc[C, m]).values][0]) for m in e2}
    f["exp2"] = {"table": {str(k): {m: round(v, 3) for m, v in r.items()} for k, r in e2.iterrows()},
                 "bullets": [f"{c_lo} electrodes: best {L[b2]} {pct(b2a)}",
                             f"Best retention at {c_lo} ch: {L[ret.index[0]]} keeps {pct(ret.iloc[0])} of its 192-ch accuracy",
                             "Electrodes to reach 90% of own max: " +
                             ", ".join(f"{L[m]} {need[m]}" for m in f["models"] if m in need)]}

    few = [m for m in f["models"] if need.get(m, C) <= C // 3]
    drop = (e2.loc[C] - e2.loc[c_lo]).sort_values(ascending=False)
    if few:
        f["exp2"]["takeaway"] = (f"Electrodes are redundant: {', '.join(L[m] for m in few)} reach 90% of their "
                                 f"192-electrode accuracy with <= {max(need[m] for m in few)} electrodes; "
                                 f"{L[drop.index[0]]} loses most at {c_lo} (-{100 * drop.iloc[0]:.0f} pts).")
    else:
        f["exp2"]["takeaway"] = (f"Accuracy keeps rising with electrode count for every model; "
                                 f"{L[drop.index[0]]} loses most at {c_lo} electrodes (-{100 * drop.iloc[0]:.0f} pts).")

    # ---- Exp 3 -------------------------------------------------------------
    e3 = df[df.experiment.isin(["full", "masking"])].groupby(["mask_fraction", "model"]).accuracy.mean().unstack()
    rel = e3 / e3.loc[0.0]
    b50, _ = best(e3.loc[0.5]); b90, b90a = best(e3.loc[0.9])
    f["exp3"] = {"table": {str(k): {m: round(v, 3) for m, v in r.items()} for k, r in e3.iterrows()},
                 "bullets": [f"50% missing: best {L[b50]} {pct(e3.loc[0.5, b50])}",
                             f"90% missing: best {L[b90]} {pct(b90a)}",
                             "Retained at 50% missing: " + ", ".join(f"{L[m]} {pct(rel.loc[0.5, m])}"
                                                                    for m in f["models"])]}

    # ---- Complexity --------------------------------------------------------
    full = df[df.experiment == "full"].groupby("model").agg(acc=("accuracy", "mean"),
                                                            params=("parameter_count", "median"),
                                                            fit=("training_time_sec", "mean"))
    f["complexity"] = {m: {"acc": round(r.acc, 3), "params": int(r.params), "fit_s": round(r.fit, 1)}
                       for m, r in full.iterrows()}
    bm = full.acc.idxmax()
    cheaper = full[(full.acc >= full.acc.max() - 0.02)].params.idxmin()
    f["complexity_bullet"] = (f"Most accurate: {L[bm]} ({pct(full.acc[bm])}, {int(full.params[bm]):,} params); "
                              f"cheapest within 2 pts: {L[cheaper]} ({int(full.params[cheaper]):,} params)")

    # ---- Paired SSM-GRU differences ------------------------------------------
    piv = df.pivot_table(index=["experiment", "n_train_per_character", "n_channels", "mask_fraction", "split_id"],
                         columns="model", values="accuracy")
    if {"ssm", "gru"} <= set(piv.columns):
        d = (piv.ssm - piv.gru).groupby(level=[0, 1, 2, 3]).agg(["mean", "min", "max", "count"])
        f["paired_ssm_gru"] = [dict(zip(["experiment", "n_train", "n_channels", "mask"], k),
                                    mean=round(r["mean"], 3), min=round(r["min"], 3), max=round(r["max"], 3),
                                    n=int(r["count"])) for k, r in d.iterrows()]
    # ---- all paired comparisons (per-split differences) ----------------------
    from plot_results import paired_table
    pt = paired_table(df)
    f["paired"] = {f"{r.comparison}|{r.experiment}|{r.n_train_per_character}|{r.n_channels}|{r.mask_fraction}":
                   {"mean": round(r.mean_diff, 3), "min": round(r.min_diff, 3), "max": round(r.max_diff, 3),
                    "wins": int(r.a_wins), "n": int(r.n_splits)} for r in pt.itertuples()}

    # ---- latent-recovery diagnostic (latent_recovery.py), if run --------------
    lr_files = sorted(Path(a.results).parent.glob("latent_recovery_s*.csv"))
    if lr_files:
        lr = pd.concat([pd.read_csv(p) for p in lr_files])
        lr["value"] = lr.value.replace([float("inf"), float("-inf")], -1e9).clip(lower=-1e9)   # diverged fits
        g = lr.groupby(["analysis", "model", "x"]).value.agg(["mean", "min", "max", "count"]).reset_index()
        f["latent"] = {f"{r.analysis}|{r.model}|{r.x:g}": {"mean": float(r["mean"]), "min": float(r["min"]),
                                                          "max": float(r["max"]), "n": int(r["count"])}
                       for _, r in g.iterrows()}
    json.dump(f, open(out, "w"), indent=1)
    print(json.dumps({k: v for k, v in f.items() if k != "paired_ssm_gru"}, indent=1)[:4000])


if __name__ == "__main__":
    main()
