"""DFINE (Abbaspourazad*, Erturk* et al., Nat. Biomed. Eng. 2023) as a handwriting decoder.

The model code is the official torchDFINE implementation, vendored unchanged in
third_party/torchDFINE (see UPSTREAM_COMMIT.txt and LICENSE.md). We replace only the
trainer (which needs yacs/tensorboard) with a minimal loop that reproduces its defaults:
Adam, gradient clipping at 1, k-step-ahead MSE loss with k = 1..4, L2 on NN weights.

Pipeline: y_t --MLP encoder--> a_t (manifold latent) --Kalman (linear LDM)--> x_t (dynamic latent)
Unsupervised training; then smoothed x_t is read out with the same LR readout as the linear SSM.
Missing observations are handled natively: the Kalman gain is zeroed at masked steps.
"""
import sys
from types import SimpleNamespace as NS
import numpy as np
import torch

import config as cfg
from models import LRReadout, masked_chunk_means

sys.path.insert(0, str(cfg.ROOT / "third_party" / "torchDFINE"))
from DFINE import DFINE  # noqa: E402


def make_config(dim_y, seed):
    model = NS(hidden_layer_list=cfg.DFINE_HIDDEN, activation="tanh", dim_y=dim_y,
               dim_a=cfg.DFINE_DIM_A, dim_x=cfg.DFINE_DIM_X, init_A_scale=1, init_C_scale=1,
               init_W_scale=0.5, init_R_scale=0.5, init_cov=1, is_W_trainable=True,
               is_R_trainable=True, ldm_kernel_initializer="default",
               nn_kernel_initializer="xavier_normal", supervise_behv=False)
    loss = NS(scale_l2=cfg.DFINE_L2, steps_ahead=cfg.DFINE_STEPS_AHEAD)
    return NS(model=model, loss=loss, seed=seed)


class DFINEDecoder:
    name = "dfine"

    def __init__(self, seed=0, n_chunks=cfg.LATENT_CHUNKS):
        self.seed, self.n_chunks = seed, n_chunks

    def _train_forward(self, y):
        """Like DFINE.forward but without the (unused in the loss) smoothing pass."""
        m = self.model
        n, T, _ = y.shape
        a_hat = m.encoder(y.reshape(-1, m.dim_y)).view(n, T, m.dim_a)
        _, x_filter, _, _, _, _ = m.ldm(a=a_hat, mask=torch.ones(n, T, 1), do_smoothing=False)
        return dict(x_filter=x_filter, A=m.ldm.A, C=m.ldm.C)

    def fit_dynamics(self, X, verbose=False):
        torch.manual_seed(self.seed)
        rng = np.random.default_rng(self.seed)
        self.model = DFINE(make_config(X.shape[2], self.seed))
        opt = torch.optim.Adam(self.model.parameters(), lr=cfg.DFINE_LR, eps=1e-8)
        sched = torch.optim.lr_scheduler.StepLR(opt, step_size=max(1, cfg.DFINE_STEPS // 8), gamma=0.7)
        Xt = torch.tensor(X, dtype=torch.float32)
        self.loss_trace = []
        self.model.train()
        for step in range(cfg.DFINE_STEPS):
            idx = rng.choice(len(X), size=min(cfg.DFINE_BATCH, len(X)), replace=False)
            yb = Xt[idx]
            mv = self._train_forward(yb)
            loss, ld = self.model.compute_loss(yb, mv)
            opt.zero_grad(); loss.backward()
            torch.nn.utils.clip_grad_norm_(self.model.parameters(), 1.0)
            opt.step(); sched.step()
            self.loss_trace.append(float(ld["model_loss"].detach()))
            if verbose and step % 50 == 0:
                print(f"DFINE step {step:4d}  k-step MSE sum = {self.loss_trace[-1]:.4f}")
        self.model.eval()
        return self

    @torch.no_grad()
    def latents(self, X, mask=None):
        y = torch.tensor(np.ascontiguousarray(X), dtype=torch.float32)
        m = None if mask is None else torch.tensor(mask, dtype=torch.float32).unsqueeze(-1)
        out = []
        for s in range(0, len(y), 256):
            mv = self.model(y[s:s + 256].contiguous(), None if m is None else m[s:s + 256].contiguous())
            out.append(mv["x_smooth"].numpy())
        return np.concatenate(out, 0)

    def fit(self, X, y):
        self.fit_dynamics(X)
        self.ro = LRReadout().fit(masked_chunk_means(self.latents(X), None, self.n_chunks), y)
        return self

    def predict_proba(self, X, mask=None):
        return self.ro.predict_proba(masked_chunk_means(self.latents(X, mask), None, self.n_chunks))

    def n_params(self):
        return sum(p.numel() for p in self.model.parameters()) + self.ro.n_params()
