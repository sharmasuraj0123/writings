"""theory topic, exp 1: does the PRH paper's idealised world (Sec. 4 / App. F) behave as derived?

A finite world of N discrete states with a symmetric co-occurrence distribution P_coor(z,z').
Each modality renders a state injectively as a random Gaussian vector (X: 64-d, Y: 32-d), or
lossily (Y_lossy: pairs of states share one rendering, i.e. a non-bijective observation).
A 2-layer MLP encoder per modality is trained *separately* on its own observations with
  (a) the population InfoNCE objective in its K->inf form (negatives = marginal p):
      L = -E_{(a,b)~P}[ s(a,b) - log sum_c p(c) exp(s(a,c)) ],  s(a,b) = <f(a), f(b)>
      whose optimum (Oord et al.; PRH App. F.1, tau=1) is s = PMI + c(a);
  (b) the population spectral contrastive loss of HaoChen et al. (2021):
      L = -2 E_{(a,b)~P} s(a,b) + E_{a,b ~ p x p} s(a,b)^2, optimum s ~ best rank-d fit of P/(p p).
Everything is exact (full population sums over N states), deterministic given the seed.
Outputs: correlation of each learned kernel with PMI and with exp(PMI) (off-diagonal),
mutual k-NN (k=5) between the X and Y kernels, and against the target kernels.
"""
import json, sys, time
import numpy as np
import torch

torch.set_num_threads(1)
OUT = sys.argv[1]
N, K = 48, 5
rng = np.random.default_rng(0)

# world: 6 clusters of 8 states, random within/between affinities, symmetric Sinkhorn to a random marginal
lab = np.repeat(np.arange(6), 8)
A = rng.random((N, N)); A = A + A.T
A = np.where(lab[:, None] == lab[None, :], 4 * A, 0.3 * A)
p = rng.dirichlet(5 * np.ones(N))
d = np.sqrt(p / A.sum(1))
for _ in range(20000):
    d = np.sqrt(d * p / (A @ d))
P = d[:, None] * A * d[None, :]          # joint, symmetric, marginal p
assert abs(P.sum() - 1) < 1e-9 and np.abs(P.sum(1) - p).max() < 1e-9
PMI = np.log(P / np.outer(p, p))
RATIO = P / np.outer(p, p)
off = ~np.eye(N, dtype=bool)

def knn(Kmat, k=K):
    Km = Kmat.copy(); np.fill_diagonal(Km, -np.inf)
    return np.argsort(-Km, axis=1)[:, :k]

def mknn(K1, K2, k=K):
    a, b = knn(K1, k), knn(K2, k)
    return float(np.mean([len(set(a[i]) & set(b[i])) / k for i in range(N)]))

def corr(K1, K2):
    return float(np.corrcoef(K1[off], K2[off])[0, 1])

def render(dim, seed, lossy=False):
    r = np.random.default_rng(seed)
    if lossy:  # states 2i and 2i+1 (same cluster) get one shared rendering: non-bijective
        base = r.standard_normal((N // 2, dim)); return np.repeat(base, 2, axis=0)
    return r.standard_normal((N, dim))

def train(X, loss, d_out, seed, steps=6000, lr=3e-3):
    torch.manual_seed(seed)
    Xt = torch.tensor(X, dtype=torch.float64)
    net = torch.nn.Sequential(torch.nn.Linear(X.shape[1], 256), torch.nn.GELU(),
                              torch.nn.Linear(256, d_out)).double()
    Pt, pt = torch.tensor(P), torch.tensor(p)
    opt = torch.optim.Adam(net.parameters(), lr=lr)
    for t in range(steps):
        f = net(Xt); S = f @ f.T
        if loss == "infonce":
            L = -(Pt * S).sum() + (pt * torch.logsumexp(S + torch.log(pt)[None, :], dim=1)).sum()
        else:
            L = -2 * (Pt * S).sum() + (pt[:, None] * pt[None, :] * S ** 2).sum()
        opt.zero_grad(); L.backward(); opt.step()
    with torch.no_grad():
        f = net(Xt); S = (f @ f.T).numpy()
    return S, float(L.item())

res = {"N": N, "k": K, "chance_mknn": K / (N - 1),
       "PMI_psd_after_best_shift": None, "runs": []}
# is PMI + C PSD for some C (App. F.2)? check min eigenvalue of PMI projected off the ones vector
J = np.eye(N) - np.ones((N, N)) / N
res["min_eig_centered_PMI"] = float(np.linalg.eigvalsh(J @ PMI @ J).min())
res["mknn_PMI_vs_RATIO"] = mknn(PMI, RATIO)  # monotone transform: identical neighbour sets
t0 = time.time()
for loss in ["infonce", "spectral"]:
    for d_out in [N, 8]:
        SX, LX = train(render(64, 1), loss, d_out, seed=1)
        SY, LY = train(render(32, 2), loss, d_out, seed=2)
        SYl, _ = train(render(32, 2, lossy=True), loss, d_out, seed=3)
        SX2, _ = train(render(64, 11), loss, d_out, seed=4)   # second X model: new rendering + seed
        target = PMI if loss == "infonce" else RATIO
        res["runs"].append({
            "loss": loss, "d": d_out, "final_loss_X": LX, "final_loss_Y": LY,
            "corr_X_PMI": corr(SX, PMI), "corr_Y_PMI": corr(SY, PMI),
            "corr_X_RATIO": corr(SX, RATIO), "corr_Y_RATIO": corr(SY, RATIO),
            "mknn_X_Y": mknn(SX, SY), "mknn_X_X2": mknn(SX, SX2),
            "mknn_X_Ylossy": mknn(SX, SYl), "corr_X_Ylossy": corr(SX, SYl),
            "mknn_X_target": mknn(SX, target), "corr_X_Y": corr(SX, SY),
            "rowcentered_corr_X_PMI": corr(SX - SX.mean(1, keepdims=True), PMI - PMI.mean(1, keepdims=True)),
        })
        print(json.dumps(res["runs"][-1]), flush=True)
res["wall_s"] = time.time() - t0
json.dump(res, open(OUT, "w"), indent=1)
print("min_eig_centered_PMI", res["min_eig_centered_PMI"], "mknn_PMI_vs_RATIO", res["mknn_PMI_vs_RATIO"], "wall", res["wall_s"])
