"""DFINE encoder/decoder size sweep.

Hidden layers of the encoder (decoder mirrored):
   []             no hidden layer  -> a LINEAR embedding (tests whether nonlinearity matters)
   [16]           small
   [32, 32, 32]   default used in the main experiments
   [64, 64]       wider
   [128,128,128]  large
Run at 192 and 16 electrodes, 20 trials/char, all 3 splits, with the main-run training settings.
Records accuracy, held-out cross-entropy, parameters, largest |eigenvalue| of A, and accuracy with 50% / 75%
of test bins masked.   Output: results/dfine_arch.csv, figures/figS3_dfine_arch.png

  python analysis_dfine_arch.py [--reps 0 1 2]
"""
import argparse
import time
import numpy as np
import pandas as pd

import config as cfg
import preprocess as pp
import models as M

ARCHS = {"linear []": [], "[16]": [16], "[32,32,32] (default)": [32, 32, 32], "[64,64]": [64, 64],
         "[128,128,128]": [128, 128, 128]}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--reps", nargs="+", type=int, default=[0, 1, 2])
    a = ap.parse_args()
    X, y, _ = pp.load_single_letters(cfg.DATA_PATH)
    Xw = pp.window_and_bin(X)
    out = cfg.RESULTS_DIR / "dfine_arch.csv"
    rows = [] if not out.exists() else pd.read_csv(out).to_dict("records")
    done = {(r["split_id"], r["n_channels"], r["arch"]) for r in rows}
    for rep in a.reps:
        split = pp.make_split(y, rep)
        tr, te = pp.train_subset(split, cfg.N_TRAIN_FULL), split["test"]
        order = pp.channel_order(rep, Xw.shape[2])
        masks = pp.make_masks(len(te), Xw.shape[1], [0.5, 0.75], rep)
        for n_ch in (192, 16):
            ch = order[:n_ch]
            st = pp.Standardizer().fit(Xw[tr][:, :, ch])
            Xtr, Xte = st.transform(Xw[tr][:, :, ch]), st.transform(Xw[te][:, :, ch])
            for arch, layers in ARCHS.items():
                if (rep, n_ch, arch) in done:
                    continue
                cfg.DFINE_HIDDEN = layers
                t0 = time.time()
                m = M.build("dfine", cfg.BASE_SEED + rep)
                row = dict(split_id=rep, n_channels=n_ch, arch=arch, n_hidden_layers=len(layers),
                           width=layers[0] if layers else 0, diverged=False)
                try:
                    m.fit(Xtr, y[tr])
                    P = m.predict_proba(Xte)
                    row.update(params=m.n_params(), accuracy=float((P.argmax(1) == y[te]).mean()),
                               cross_entropy=float(-np.log(np.clip(P[np.arange(len(te)), y[te]], 1e-12, None)).mean()))
                except ValueError as e:    # latents overflowed to inf/nan: training diverged
                    print(f"  diverged: {str(e)[:80]}", flush=True)
                    row.update(diverged=True, params=sum(p.numel() for p in m.model.parameters()),
                               accuracy=np.nan, cross_entropy=np.nan)
                row.update(eig_max=float(np.nanmax(np.abs(np.linalg.eigvals(
                    np.nan_to_num(m.model.ldm.A.detach().numpy()))))), fit_sec=round(time.time() - t0, 1))
                for f in (0.5, 0.75):
                    mk = masks[f]
                    try:
                        row[f"acc_mask{int(100 * f)}"] = float(
                            (m.predict_proba(Xte * mk[:, :, None], mk).argmax(1) == y[te]).mean())
                    except (ValueError, AttributeError):
                        row[f"acc_mask{int(100 * f)}"] = np.nan
                rows.append(row)
                pd.DataFrame(rows).to_csv(out, index=False)
                print(f"[rep {rep}] ch={n_ch:3d} {arch:22s} acc {row['accuracy']:.3f}  CE {row['cross_entropy']:.2f}  "
                      f"diverged {row['diverged']}  "
                      f"|eig|max {row['eig_max']:.2f}  m50 {row['acc_mask50']:.2f} m75 {row['acc_mask75']:.2f}  "
                      f"params {row['params']}  ({row['fit_sec']}s)", flush=True)


if __name__ == "__main__":
    main()
