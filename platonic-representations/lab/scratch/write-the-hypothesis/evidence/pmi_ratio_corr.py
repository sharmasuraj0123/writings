"""Rebuild the pmi_world.py toy world (numpy only, same seed and steps, no training) and
report how correlated the two target kernels PMI and RATIO = exp(PMI) are with each other."""
import json, sys
import numpy as np
N = 48
rng = np.random.default_rng(0)
lab = np.repeat(np.arange(6), 8)
A = rng.random((N, N)); A = A + A.T
A = np.where(lab[:, None] == lab[None, :], 4 * A, 0.3 * A)
p = rng.dirichlet(5 * np.ones(N))
d = np.sqrt(p / A.sum(1))
for _ in range(20000):
    d = np.sqrt(d * p / (A @ d))
P = d[:, None] * A * d[None, :]
PMI = np.log(P / np.outer(p, p)); RATIO = P / np.outer(p, p)
off = ~np.eye(N, dtype=bool)
J = np.eye(N) - np.ones((N, N)) / N
out = {"corr_PMI_RATIO_offdiag": float(np.corrcoef(PMI[off], RATIO[off])[0, 1]),
       "min_eig_centered_PMI": float(np.linalg.eigvalsh(J @ PMI @ J).min()),
       "PMI_offdiag_min": float(PMI[off].min()), "PMI_offdiag_max": float(PMI[off].max()),
       "PMI_diag_mean": float(np.diag(PMI).mean())}
json.dump(out, open(sys.argv[1], "w"), indent=1); print(out)
