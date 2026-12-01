"""Loading, windowing, transforms, splits, channel subsets and temporal masks.

Everything that is *fit* (z-scoring) is fit on training trials only, per fit.
"""
import argparse
import numpy as np
import scipy.io

import config as cfg

CHAR_LIST = ['a', 'b', 'c', 'd', 'e', 'f', 'g', 'h', 'i', 'j', 'k', 'l', 'm', 'n', 'o', 'p', 'q', 'r',
             's', 't', 'u', 'v', 'w', 'x', 'y', 'z', 'greaterThan', 'comma', 'apostrophe', 'tilde',
             'questionMark']
CHAR_ABBR = list("abcdefghijklmnopqrstuvwxyz") + ['>', ',', "'", '~', '?']


def _loadmat(path):
    if str(path).endswith(".npz"):            # compact export made by extract_session.py
        with np.load(path, allow_pickle=False) as z:
            return {k: z[k] for k in z.files}
    try:
        return scipy.io.loadmat(str(path))
    except NotImplementedError:  # MATLAB v7.3 -> HDF5
        import h5py
        out = {}
        with h5py.File(path, "r") as f:
            for k in f.keys():
                out[k] = np.array(f[k]).T  # h5py returns MATLAB arrays transposed
        return out


def load_single_letters(path=cfg.DATA_PATH):
    """Return counts (N, T_raw, C) float32, labels (N,), info dict."""
    dat = _loadmat(path)
    X, y, counts = [], [], {}
    for ci, ch in enumerate(CHAR_LIST):
        key = "neuralActivityCube_" + ch
        if key not in dat:
            raise KeyError(f"{key} missing from {path}")
        cube = np.asarray(dat[key], dtype=np.float32)
        X.append(cube)
        y.append(np.full(cube.shape[0], ci))
        counts[ch] = cube.shape[0]
    X = np.concatenate(X, 0)
    y = np.concatenate(y, 0)
    info = {"trials_per_class": counts, "keys": sorted(k for k in dat if not k.startswith("__")),
            "raw": dat}
    return X, y, info


def window_and_bin(X, go_bin=cfg.GO_BIN, start_ms=cfg.WIN_START_MS, end_ms=cfg.WIN_END_MS,
                   raw_ms=cfg.RAW_BIN_MS, bin_ms=cfg.BIN_MS, sqrt=cfg.SQRT_TRANSFORM):
    s = go_bin + start_ms // raw_ms
    e = go_bin + end_ms // raw_ms
    e = min(e, X.shape[1])
    f = bin_ms // raw_ms
    n = (e - s) // f
    Xw = X[:, s:s + n * f, :].reshape(X.shape[0], n, f, X.shape[2]).sum(2)
    is_counts = Xw.min() >= 0 and np.allclose(Xw, np.round(Xw))
    if sqrt and not is_counts:
        print("note: data are not non-negative counts -> skipping sqrt transform")
    return np.sqrt(Xw) if (sqrt and is_counts) else Xw


class Standardizer:
    """Per-channel z-score, statistics from training trials (all time bins)."""

    def fit(self, X):
        self.mu = X.mean((0, 1))
        self.sd = X.std((0, 1)) + 1e-3
        return self

    def transform(self, X):
        return ((X - self.mu) / self.sd).astype(np.float32)


# ---- splits ---------------------------------------------------------------------

def make_split(y, rep, n_test=cfg.N_TEST_PER_CLASS, seed=cfg.BASE_SEED):
    """Stratified split. Returns test indices and, per class, an ordered training pool
    so that nested subsets are the first k trials of every class."""
    rng = np.random.default_rng(seed + 1000 * rep)
    test, pool = [], []
    for c in np.unique(y):
        idx = rng.permutation(np.where(y == c)[0])
        test.append(idx[:n_test])
        pool.append(idx[n_test:])
    return {"test": np.concatenate(test), "pool": pool}


def train_subset(split, k):
    return np.concatenate([p[:k] for p in split["pool"]])


def channel_order(rep, n_channels=192, seed=cfg.BASE_SEED):
    """Random permutation; the first m entries are the m-channel subset (nested)."""
    return np.random.default_rng(seed + 7 + 1000 * rep).permutation(n_channels)


def make_masks(n_trials, T, fractions, rep, seed=cfg.BASE_SEED):
    """Nested random time-bin masks. True = observed. Exactly round(f*T) bins missing
    per trial; the bins missing at fraction f are a subset of those missing at f' > f."""
    rng = np.random.default_rng(seed + 13 + 1000 * rep)
    ranks = np.argsort(rng.random((n_trials, T)), axis=1).argsort(axis=1)
    return {f: ranks >= int(round(f * T)) for f in fractions}


def inspect(path=cfg.DATA_PATH):
    X, y, info = load_single_letters(path)
    dat = info["raw"]
    print("keys:", [k for k in info["keys"] if not k.startswith("neuralActivityCube_")])
    print("cube shape (first char):", dat["neuralActivityCube_a"].shape)
    print("trials per class:", info["trials_per_class"])
    print("total trials:", len(y), " classes:", len(np.unique(y)))
    print("dtype/int-valued:", X.dtype, np.allclose(X, np.round(X)), " max count:", X.max())
    m = X.mean((0, 2))
    print("population mean rate per 10ms bin (every 10th bin):", np.round(m[::10], 3))
    # Verify the go-cue bin by matching cubes to the continuous recording if available
    if "neuralActivityTimeSeries" in dat and "goPeriodOnsetTimeBin" in dat and "characterCues" in dat:
        ts = np.asarray(dat["neuralActivityTimeSeries"], dtype=np.float32)
        go = np.asarray(dat["goPeriodOnsetTimeBin"]).ravel().astype(int)
        cues = [str(np.squeeze(c)) for c in np.asarray(dat["characterCues"]).ravel()]
        first = [i for i, c in enumerate(cues) if c == "a"][0]
        cube0 = dat["neuralActivityCube_a"][0].astype(np.float32)
        best = None
        for off in range(0, 120):
            for base in (0, 1):  # MATLAB 1-based vs 0-based
                s = go[first] - base - off
                if s < 0 or s + cube0.shape[0] > ts.shape[0]:
                    continue
                err = np.abs(ts[s:s + cube0.shape[0]] - cube0).mean()
                if best is None or err < best[0]:
                    best = (err, off, base)
        print("go-cue offset inside cube (err, offset_bins, matlab_base):", best)
    return X, y, info


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--inspect", action="store_true")
    ap.add_argument("--data", default=str(cfg.DATA_PATH))
    a = ap.parse_args()
    inspect(a.data)
