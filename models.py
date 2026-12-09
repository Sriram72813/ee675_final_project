"""Decoders with a common interface.

fit(X, y)                     X: (N, T, C) z-scored float32, y: (N,) int
predict(X, mask=None)         mask: (N, T) bool, True = observed. Missing bins are never read.
n_params()                    total fitted parameters of the full decoding pipeline
"""
import time
import numpy as np
import torch
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import GridSearchCV, StratifiedKFold
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

import config as cfg

torch.set_num_threads(cfg.N_THREADS)


# ---------------------------------------------------------------------------------
# Shared regularized multinomial logistic-regression readout
# ---------------------------------------------------------------------------------
class LRReadout:
    """StandardScaler + L2 multinomial LR; C chosen by stratified inner CV on training data only."""

    def fit(self, F, y):
        n_per_class = np.bincount(y).min()
        folds = int(min(5, max(2, n_per_class)))
        pipe = make_pipeline(StandardScaler(), LogisticRegression(max_iter=3000, tol=1e-3))
        self.gs = GridSearchCV(pipe, {"logisticregression__C": cfg.LR_CS},
                               cv=StratifiedKFold(folds, shuffle=True, random_state=0), n_jobs=1)
        self.gs.fit(F, y)
        self.model = self.gs.best_estimator_
        self.best_C = self.gs.best_params_["logisticregression__C"]
        return self

    def predict_proba(self, F):
        return self.model.predict_proba(F)

    def n_params(self):
        lr = self.model[-1]
        return lr.coef_.size + lr.intercept_.size


def masked_chunk_means(Z, mask, n_chunks):
    """Average (N,T,D) over n_chunks contiguous time chunks using observed bins only.
    A chunk with no observed bins gets 0 (= training mean after z-scoring)."""
    N, T, D = Z.shape
    m = np.ones((N, T), bool) if mask is None else mask
    edges = np.linspace(0, T, n_chunks + 1).astype(int)
    out = np.zeros((N, n_chunks, D), np.float32)
    for i in range(n_chunks):
        s, e = edges[i], edges[i + 1]
        w = m[:, s:e, None].astype(np.float32)
        cnt = w.sum(1)
        out[:, i] = np.where(cnt > 0, (Z[:, s:e] * w).sum(1) / np.maximum(cnt, 1), 0.0)
    return out.reshape(N, -1)


# ---------------------------------------------------------------------------------
# Model 1 / optional baseline: static and temporal logistic regression
# ---------------------------------------------------------------------------------
class ChunkLR:
    name = "static_lr"

    def __init__(self, n_chunks=1):
        self.n_chunks = n_chunks
        self.name = "static_lr" if n_chunks == 1 else "temporal_lr"

    def fit(self, X, y):
        self.ro = LRReadout().fit(masked_chunk_means(X, None, self.n_chunks), y)
        return self

    def predict_proba(self, X, mask=None):
        return self.ro.predict_proba(masked_chunk_means(X, mask, self.n_chunks))

    def n_params(self):
        return self.ro.n_params()


# ---------------------------------------------------------------------------------
# Model 2: linear Gaussian state-space model, EM + Kalman (RTS) smoothing
#   z_{t+1} = A z_t + w,  w ~ N(0, Q)
#   y_t     = C z_t + v,  v ~ N(0, R),  R diagonal
# ---------------------------------------------------------------------------------
def _sym(M):
    return 0.5 * (M + np.swapaxes(M, -1, -2))


def kalman_smooth(Y, mask, A, C, Q, r, mu0, V0, need_cross=False, need_ll=False):
    """Batched information-form Kalman filter + RTS smoother.

    Y: (N,T,p), mask: (N,T) bool or None. r: diagonal of R (p,).
    Missing steps skip the measurement update (state is propagated by A only).
    Returns smoothed means (N,T,d), covariances (N or 1,T,d,d), lag-one cross-covariances
    Cov(z_{t+1}, z_t | Y) (N or 1,T-1,d,d) and total log-likelihood.
    """
    N, T, p = Y.shape
    d = A.shape[0]
    Nc = 1 if mask is None else N   # covariances are shared across trials when nothing is masked
    Rinv = 1.0 / r
    J = (C.T * Rinv) @ C                     # C' R^-1 C  (d,d)
    H = (Y * Rinv) @ C                       # C' R^-1 y_t  (N,T,d)
    I = np.eye(d)
    xf = np.zeros((N, T, d)); Pf = np.zeros((Nc, T, d, d))
    xp = np.zeros((N, T, d)); Pp = np.zeros((Nc, T, d, d))
    x_prior = np.broadcast_to(mu0, (N, d)).copy()
    P_prior = np.broadcast_to(V0, (Nc, d, d)).copy()
    ll = 0.0
    logdetR = np.log(r).sum()
    for t in range(T):
        xp[:, t], Pp[:, t] = x_prior, P_prior
        Pinv = np.linalg.inv(P_prior)
        Ppost = _sym(np.linalg.inv(Pinv + J))
        info = np.einsum("nij,nj->ni", Pinv, x_prior) if Nc > 1 else x_prior @ Pinv[0].T
        x_post = np.einsum("nij,nj->ni", Ppost, info + H[:, t]) if Nc > 1 else (info + H[:, t]) @ Ppost[0].T
        if need_ll:
            e = Y[:, t] - x_prior @ C.T
            g = (e * Rinv) @ C
            quad = (e * e * Rinv).sum(1) - (np.einsum("ni,nij,nj->n", g, Ppost, g) if Nc > 1
                                            else np.einsum("ni,ij,nj->n", g, Ppost[0], g))
            ld = logdetR + np.linalg.slogdet(P_prior)[1] + np.linalg.slogdet(Pinv + J)[1]
            lln = -0.5 * (quad + ld + p * np.log(2 * np.pi))
            ll += (lln * (mask[:, t] if mask is not None else 1)).sum()
        if mask is not None:
            obs = mask[:, t]
            x_post = np.where(obs[:, None], x_post, x_prior)
            Ppost = np.where(obs[:, None, None], Ppost, P_prior)
        xf[:, t], Pf[:, t] = x_post, Ppost
        x_prior = x_post @ A.T
        P_prior = _sym(A @ Ppost @ A.T + Q)
    # RTS smoother
    xs = xf.copy(); Ps = Pf.copy()
    Pcross = np.zeros((Nc, max(T - 1, 0), d, d)) if need_cross else None
    for t in range(T - 2, -1, -1):
        Ppred = _sym(A @ Pf[:, t] @ A.T + Q)           # P_{t+1|t}
        G = Pf[:, t] @ A.T @ np.linalg.inv(Ppred)      # (Nc,d,d)
        xpred = xf[:, t] @ A.T
        diff = xs[:, t + 1] - xpred
        xs[:, t] = xf[:, t] + (np.einsum("nij,nj->ni", G, diff) if Nc > 1 else diff @ G[0].T)
        Ps[:, t] = _sym(Pf[:, t] + G @ (Ps[:, t + 1] - Ppred) @ np.swapaxes(G, -1, -2))
        if need_cross:
            Pcross[:, t] = Ps[:, t + 1] @ np.swapaxes(G, -1, -2)
    return xs, Ps, Pcross, ll


class LinearSSM:
    name = "ssm"

    def __init__(self, d=None, n_iter=None, n_chunks=None):
        self.d = d or cfg.SSM_DIM
        self.n_iter = n_iter or cfg.SSM_EM_ITERS
        self.n_chunks = n_chunks or cfg.LATENT_CHUNKS

    # ---- PCA initialization ----
    def _init(self, Y):
        N, T, p = Y.shape
        Yf = Y.reshape(-1, p)
        U, S, Vt = np.linalg.svd(Yf - Yf.mean(0), full_matrices=False)
        C = Vt[: self.d].T * (S[: self.d] / np.sqrt(len(Yf)))     # p x d, latents ~ unit variance
        Z = (Yf @ np.linalg.pinv(C).T).reshape(N, T, self.d)
        Z0, Z1 = Z[:, :-1].reshape(-1, self.d), Z[:, 1:].reshape(-1, self.d)
        A = np.linalg.lstsq(Z0, Z1, rcond=None)[0].T
        E = Z1 - Z0 @ A.T
        Q = _sym(E.T @ E / len(E)) + 1e-4 * np.eye(self.d)
        r = np.maximum(((Yf - Z.reshape(-1, self.d) @ C.T) ** 2).mean(0), 1e-3)
        mu0 = Z[:, 0].mean(0)
        V0 = _sym(np.cov(Z[:, 0].T)) + 1e-3 * np.eye(self.d)
        return A, C, Q, r, mu0, V0

    def fit_dynamics(self, Y, verbose=False, callback=None):
        Y = Y.astype(np.float64)
        N, T, p = Y.shape
        self.d = min(self.d, p)      # latent dim cannot exceed observed channels (matters at 16 ch)
        d = self.d
        A, C, Q, r, mu0, V0 = self._init(Y)
        self.ll_trace = []
        for it in range(self.n_iter):
            xs, Ps, Pc, ll = kalman_smooth(Y, None, A, C, Q, r, mu0, V0, need_cross=True, need_ll=True)
            self.ll_trace.append(ll)
            # Sufficient statistics (covariances shared across trials -> multiply by N)
            Sxx_t = Ps[0] * N + np.einsum("nti,ntj->tij", xs, xs)          # (T,d,d) sum_n E[z_t z_t']
            Sx1x = Pc[0] * N + np.einsum("nti,ntj->tij", xs[:, 1:], xs[:, :-1])  # sum_n E[z_{t+1} z_t']
            S00 = Sxx_t[:-1].sum(0); S11 = Sxx_t[1:].sum(0); S10 = Sx1x.sum(0)
            A = S10 @ np.linalg.inv(S00)
            Q = _sym((S11 - A @ S10.T) / (N * (T - 1))) + 1e-6 * np.eye(d)
            Syx = np.einsum("ntp,nti->pi", Y, xs)
            Sall = Sxx_t.sum(0)
            C = Syx @ np.linalg.inv(Sall)
            r = np.maximum(((Y ** 2).sum((0, 1)) - np.einsum("pi,pi->p", C, Syx)) / (N * T), 1e-4)
            mu0 = xs[:, 0].mean(0)
            dx = xs[:, 0] - mu0
            V0 = _sym(Ps[0, 0] + dx.T @ dx / N) + 1e-6 * np.eye(d)
            if verbose:
                print(f"EM iter {it:2d}  loglik/(NT) = {ll / (N * T):.4f}")
            if callback is not None:      # analysis hook: called with the parameters after each M-step
                callback(it, ll / (N * T), (A, C, Q, r, mu0, V0))
        self.A, self.C, self.Q, self.r, self.mu0, self.V0 = A, C, Q, r, mu0, V0
        return self

    def latents(self, X, mask=None):
        xs, *_ = kalman_smooth(X.astype(np.float64), mask, self.A, self.C, self.Q, self.r,
                               self.mu0, self.V0)
        return xs.astype(np.float32)

    def fit(self, X, y):
        self.fit_dynamics(X)
        self.ro = LRReadout().fit(masked_chunk_means(self.latents(X), None, self.n_chunks), y)
        return self

    def predict_proba(self, X, mask=None):
        return self.ro.predict_proba(masked_chunk_means(self.latents(X, mask), None, self.n_chunks))

    def n_params(self):
        d, p = self.d, self.C.shape[0]
        ssm = d * d + p * d + d * (d + 1) // 2 + p + d + d * (d + 1) // 2   # A, C, Q, R(diag), mu0, V0
        return ssm + self.ro.n_params()


# ---------------------------------------------------------------------------------
# Model 3: GRU
# ---------------------------------------------------------------------------------
class _GRUNet(torch.nn.Module):
    def __init__(self, n_in, n_hidden, n_out, dropout, pool="last"):
        super().__init__()
        self.pool = pool
        self.gru = torch.nn.GRU(n_in, n_hidden, batch_first=True)
        self.drop = torch.nn.Dropout(dropout)
        self.out = torch.nn.Linear(n_hidden, n_out)

    def forward(self, x):
        h, _ = self.gru(x)
        feat = h[:, -1] if self.pool == "last" else h.mean(1)
        return self.out(self.drop(feat))


class GRUDecoder:
    """Missing bins at test time are mean-imputed (= 0 after training-set z-scoring)."""
    name = "gru"

    def __init__(self, seed=0):
        self.seed = seed

    def fit(self, X, y):
        torch.manual_seed(self.seed)
        rng = np.random.default_rng(self.seed)
        self.n_classes = int(y.max()) + 1
        self.net = _GRUNet(X.shape[2], cfg.GRU_HIDDEN, self.n_classes, cfg.GRU_DROPOUT, cfg.GRU_POOL)
        opt = torch.optim.AdamW(self.net.parameters(), lr=cfg.GRU_LR, weight_decay=cfg.GRU_WD)
        Xt, yt = torch.tensor(X), torch.tensor(y, dtype=torch.long)
        self.net.train()
        for step in range(cfg.GRU_STEPS):
            idx = rng.choice(len(y), size=min(cfg.GRU_BATCH, len(y)), replace=False)
            xb = Xt[idx]
            if cfg.GRU_INPUT_NOISE > 0:   # white-noise augmentation (as in Willett et al.'s RNN)
                xb = xb + cfg.GRU_INPUT_NOISE * torch.randn_like(xb)
            loss = torch.nn.functional.cross_entropy(self.net(xb), yt[idx])
            opt.zero_grad(); loss.backward()
            torch.nn.utils.clip_grad_norm_(self.net.parameters(), 1.0)
            opt.step()
        self.net.eval()
        return self

    @torch.no_grad()
    def predict_proba(self, X, mask=None):
        Xi = X if mask is None else X * mask[:, :, None]
        return torch.softmax(self.net(torch.tensor(Xi, dtype=torch.float32)), -1).numpy()

    def n_params(self):
        return sum(p.numel() for p in self.net.parameters())


def build(name, seed=0):
    if name == "static_lr":
        return ChunkLR(1)
    if name == "temporal_lr":
        return ChunkLR(cfg.TEMPORAL_CHUNKS)
    if name == "ssm":
        return LinearSSM()
    if name == "gru":
        return GRUDecoder(seed)
    if name == "dfine":
        from dfine_model import DFINEDecoder
        return DFINEDecoder(seed)
    raise ValueError(name)


def timed(fn, *a, **k):
    t0 = time.perf_counter()
    out = fn(*a, **k)
    return out, time.perf_counter() - t0
