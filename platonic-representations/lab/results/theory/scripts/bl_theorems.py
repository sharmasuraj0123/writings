"""theory topic, exp 3: an independent NumPy re-implementation (written from the paper's equations,
not from the authors' code, which was not executed) of Balestriero & LeCun's finite-world results:
  Prop. 1 / Thm 1: spectral JEPA solution = top-k eigenvectors of K = D^-1/2 Pi D^-1/2 (minus the
                   trivial one), scaled by p^-1/2; two injective renderings give the same solution
                   up to one rotation.
  Thm 2: min_Q (E_p ||Phi1 - Q Phi2||^2)^1/2 <= 2 sqrt2 / delta * min(sqrt(k) ||K1-K2||_2, ||K1-K2||_F).
Random worlds: n states (8..39), random marginal, symmetric affinity Sinkhorn-scaled to the marginal;
half clustered (small gaps). Mismatched second kernel = (1-t) Pi + t * unrelated kernel, same marginal.
"""
import json, sys
import numpy as np
OUT = sys.argv[1]
rng = np.random.default_rng(0)

def with_marginal(Kaff, p, iters=20000):
    d = np.sqrt(p / Kaff.sum(1))
    for _ in range(iters):
        d = np.sqrt(d * p / (Kaff @ d))
    return d[:, None] * Kaff * d[None, :]

def world(n, clustered):
    p = rng.dirichlet(np.ones(n)); A = rng.random((n, n)); A = A + A.T
    if clustered:
        lab = rng.integers(2, 6, size=1)[0]; lab = rng.integers(lab, size=n)
        A = np.where(lab[:, None] == lab[None, :], A, 10.0 ** -rng.uniform(0, 3) * A)
    return with_marginal(A, p), p

def norm_adj(Pi, p):
    return Pi / np.sqrt(np.outer(p, p))

def spectral(Pi, p, k):
    mu, U = np.linalg.eigh(norm_adj(Pi, p)); o = np.argsort(mu)[::-1]
    mu, U = mu[o], U[:, o]
    return U[:, 1:k + 1] / np.sqrt(p)[:, None], mu   # drop v0 = sqrt(p)

def rot_dist(H1, H2, p):
    u, _, vt = np.linalg.svd(H1.T @ (p[:, None] * H2)); Q = u @ vt
    return float(np.sqrt(p @ ((H1 - H2 @ Q.T) ** 2).sum(1)))

ratios, gaps_small = [], 0
for case in range(300):
    n, k = int(rng.integers(8, 40)), int(rng.integers(1, 6))
    Pi2, p = world(n, clustered=bool(case % 2))
    B = rng.random((n, n)); t = 10.0 ** -rng.uniform(0, 4)
    Pi1 = (1 - t) * Pi2 + t * with_marginal(B + B.T, p)
    H1, mu1 = spectral(Pi1, p, k); H2, mu2 = spectral(Pi2, p, k)
    mu2e = np.append(mu2, -np.inf); delta = mu2e[k] - mu2e[k + 1]
    E = norm_adj(Pi1, p) - norm_adj(Pi2, p)
    bound = 2 * np.sqrt(2) / delta * min(np.sqrt(k) * np.linalg.norm(E, 2), np.linalg.norm(E, "fro"))
    ratios.append(rot_dist(H1, H2, p) / bound)
ratios = np.array(ratios)
out = dict(thm2_worlds=len(ratios), thm2_violations=int((ratios > 1 + 1e-9).sum()),
           thm2_max_ratio=float(ratios.max()), thm2_median_ratio=float(np.median(ratios)))
# Thm 1: injective renderings (random relabelling into a larger observation space) -> same solution up to rotation
dists, resid = [], []
for trial in range(50):
    n, k = int(rng.integers(8, 40)), int(rng.integers(1, 6))
    Pi, p = world(n, clustered=False)
    mu = np.sort(np.linalg.eigvalsh(norm_adj(Pi, p)))[::-1]
    if mu[k] - mu[k + 1] < 1e-6:
        continue
    sols = []
    for m in (3, 5):
        g = rng.permutation(m * n)[:n]                    # injective rendering z -> observation id
        Px = np.zeros((m * n, m * n)); Px[np.ix_(g, g)] = Pi
        sup = np.flatnonzero(Px.sum(1) > 0)               # observations actually rendered
        H, _ = spectral(Px[np.ix_(sup, sup)], Px.sum(1)[sup], k)
        pos = {o: i for i, o in enumerate(sup)}
        sols.append(H[[pos[o] for o in g]])               # back to world-state order
    dists.append(rot_dist(sols[0], sols[1], p))
    # JEPA objective value check (Prop. 1): E_pi ||h(z)-h(z')||^2 = 2 sum_{i<=k} (1 - mu_i)
    h = sols[0]; diff = ((h[:, None, :] - h[None, :, :]) ** 2).sum(-1)
    resid.append(abs((Pi * diff).sum() - 2 * (1 - mu[1:k + 1]).sum()))
out.update(thm1_trials=len(dists), thm1_max_rotation_distance=float(max(dists)),
           prop1_max_objective_residual=float(max(resid)))
print(json.dumps(out, indent=1))
json.dump(out, open(OUT, "w"), indent=1)
