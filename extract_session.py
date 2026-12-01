"""Run this on YOUR computer after downloading handwritingBCIData.tar.gz from Dryad
(https://doi.org/10.5061/dryad.wh70rxwmv) and extracting it.

    python extract_session.py path/to/handwritingBCIData/Datasets/t5.2019.05.08/singleLetters.mat

Writes singleLetters_t5.2019.05.08.npz (uint8 counts + trial metadata, typically < 25 MB) that you can
upload to the repo as data/singleLetters.npz via GitHub's web "Add file > Upload files" button.
Needs only numpy + scipy.
"""
import sys
from pathlib import Path
import numpy as np
import scipy.io

src = Path(sys.argv[1])
dat = scipy.io.loadmat(str(src))
out = {}
for k, v in dat.items():
    if k.startswith("neuralActivityCube_"):
        v = np.asarray(v)
        if np.allclose(v, np.round(v)) and v.min() >= 0 and v.max() < 256:
            out[k] = v.astype(np.uint8)          # raw threshold-crossing counts (expected)
        else:
            print(f"note: {k} is not raw counts (min {v.min():.2f}); keeping float32")
            out[k] = v.astype(np.float32)
for k in ["goPeriodOnsetTimeBin", "delayPeriodOnsetTimeBin", "blockList", "blockNumsTimeSeries"]:
    if k in dat:
        out[k] = np.asarray(dat[k]).astype(np.int64)
if "characterCues" in dat:
    out["characterCues"] = np.array([str(np.squeeze(c)) for c in np.asarray(dat["characterCues"]).ravel()])
if "neuralActivityTimeSeries" in dat:   # kept only to verify the go-cue bin; drop if file too big
    ts = np.asarray(dat["neuralActivityTimeSeries"])
    out["neuralActivityTimeSeries"] = ts.astype(np.uint8) if ts.max() < 256 else ts.astype(np.uint16)
session = src.parent.name
dst = Path(f"singleLetters_{session}.npz")
np.savez_compressed(dst, **out)
print(f"wrote {dst}  ({dst.stat().st_size / 1e6:.1f} MB);  cubes:",
      {k[19:]: v.shape for k, v in out.items() if k.startswith('neuralActivityCube_')}.__len__(), "characters")
