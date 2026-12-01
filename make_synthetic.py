"""Write a synthetic file in the singleLetters.mat layout, for pipeline testing ONLY.
Class-specific latent trajectories -> nonlinear rate map -> Poisson counts, 10 ms bins.
Never use these numbers as results."""
import sys
import numpy as np
import scipy.io
from preprocess import CHAR_LIST

rng = np.random.default_rng(0)
n_trials, T, C, d = 27, 201, 192, 6
W = rng.normal(0, 0.6, (C, d))
base = rng.uniform(0.02, 0.15, C)
t = np.linspace(0, 1, 120)
out = {}
for ci, ch in enumerate(CHAR_LIST):
    freqs = rng.uniform(1, 4, d); phases = rng.uniform(0, 2 * np.pi, d)
    traj = np.sin(2 * np.pi * freqs * t[:, None] + phases)            # (120, d)
    cube = np.zeros((n_trials, T, C), np.uint8)
    for k in range(n_trials):
        warp = rng.uniform(0.85, 1.15)
        tt = np.clip(np.arange(120) * warp, 0, 119).astype(int)
        z = np.zeros((T, d)); z[55:175] = traj[tt] + rng.normal(0, 0.5, (120, d))
        rate = base * np.exp(np.tanh(z @ W.T))                        # nonlinear embedding
        cube[k] = rng.poisson(rate)
    out["neuralActivityCube_" + ch] = cube
scipy.io.savemat(sys.argv[1] if len(sys.argv) > 1 else "data/synthetic_singleLetters.mat", out,
                 do_compression=True)
print("wrote synthetic file")
