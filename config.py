"""Experiment settings. Edit here; every other module reads from this file."""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent
_default = ROOT / "data" / "singleLetters.npz"
if not _default.exists():
    _default = ROOT / "data" / "singleLetters.mat"
DATA_PATH = Path(os.environ.get("HW_DATA", _default))
RESULTS_DIR = ROOT / "results"
FIG_DIR = ROOT / "figures"
CKPT_DIR = ROOT / "checkpoints"

# ---- trial window -----------------------------------------------------------
# Cubes are 10 ms bins. GO_BIN is the go-cue bin inside each cube; it is
# verified against the continuous time series by `python preprocess.py --inspect`.
GO_BIN = 50
WIN_START_MS = 0          # relative to go cue
WIN_END_MS = 1200         # relative to go cue (most characters last 0.7-1.3 s)
RAW_BIN_MS = 10
BIN_MS = 20               # re-bin to 20 ms -> T = 60 steps
SQRT_TRANSFORM = True

# ---- experiment grid ----------------------------------------------------------
N_TEST_PER_CLASS = 7               # 27 trials/class -> 20 train pool + 7 test
N_TRAIN_LIST = [2, 5, 10, 20]      # Exp 1
N_CHANNELS_LIST = [16, 64, 128, 192]  # Exp 2 (at N_TRAIN_FULL)
MASK_FRACTIONS = [0.0, 0.25, 0.5, 0.75, 0.9]  # Exp 3 (test-time masking)
N_TRAIN_FULL = 20
N_REPS = 3
BASE_SEED = 675

# ---- models -------------------------------------------------------------------
MODELS = ["static_lr", "temporal_lr", "ssm", "dfine", "gru"]
TEMPORAL_CHUNKS = 5        # temporal LR baseline
LATENT_CHUNKS = 10         # readout of latent trajectories (SSM / DFINE)
LR_CS = [1e-4, 1e-3, 1e-2, 1e-1, 1.0]   # inverse L2 strength grid (inner CV on train only)

SSM_DIM = 32               # chosen on training-pool validation (8: .742, 16: .852, 32: .865)
SSM_EM_ITERS = 20

GRU_HIDDEN = 64
GRU_STEPS = 3000          # fixed number of Adam steps (same budget at every data size)
GRU_BATCH = 32
GRU_LR = 1e-3
GRU_WD = 1e-2
GRU_DROPOUT = 0.3
GRU_INPUT_NOISE = 2.0     # white-noise augmentation (chosen on validation)
GRU_POOL = "mean"         # mean of hidden states over time (validation .71 vs .34 for last)

DFINE_DIM_A = 16
DFINE_DIM_X = 16
DFINE_HIDDEN = [32, 32, 32]
DFINE_STEPS = 600
DFINE_BATCH = 32
DFINE_LR = 0.02
DFINE_L2 = 2e-3            # torchDFINE default
DFINE_STEPS_AHEAD = [1, 2, 3, 4]  # torchDFINE default for unsupervised training

N_THREADS = int(os.environ.get("HW_THREADS", 4))

COLORS = {  # validated categorical palette, fixed order; consistent across all figures
    "ssm": "#257de0",
    "gru": "#f47230",
    "dfine": "#00b894",
    "temporal_lr": "#f2a600",
    "static_lr": "#ee7fac",
}
MARKERS = {"ssm": "o", "gru": "s", "dfine": "D", "temporal_lr": "^", "static_lr": "v"}
LABELS = {
    "static_lr": "Static LR",
    "temporal_lr": "Temporal LR",
    "ssm": "Linear SSM (EM)",
    "dfine": "DFINE",
    "gru": "GRU",
}
