"""Synthetic-tensor checks of platonic-rep @ dcd76ba3c9 (read-only clone, imported via sys.path, never modified).
torchaudio is not installed in the lab venv, so a stub torchaudio.functional.edit_distance (plain Levenshtein)
is injected into sys.modules before `import metrics`. Run: flock ~/prh-ref/lab/.cpu.lock venv/bin/python -I code_checks.py
"""
import sys, types, math, time
import torch, torch.nn.functional as F, numpy as np

def lev(a, b):
    a, b = list(a), list(b); d = list(range(len(b) + 1))
    for i in range(1, len(a) + 1):
        prev, d[0] = d[0], i
        for j in range(1, len(b) + 1):
            cur = d[j]; d[j] = min(d[j] + 1, d[j - 1] + 1, prev + (a[i - 1] != b[j - 1])); prev = cur
    return d[len(b)]
ta = types.ModuleType('torchaudio'); taf = types.ModuleType('torchaudio.functional'); taf.edit_distance = lev
ta.functional = taf; sys.modules['torchaudio'] = ta; sys.modules['torchaudio.functional'] = taf
sys.path.insert(0, '/home/coder/prh-ref/src/platonic-rep')
import metrics
from metrics import AlignmentMetrics as AM, compute_nearest_neighbors, remove_outliers
torch.manual_seed(0); np.random.seed(0)
print('torch', torch.__version__)
print('T1 SUPPORTED_METRICS', AM.SUPPORTED_METRICS)

# T2: mutual_knn normalisation = |intersection|/k, not IoU
n, d, k = 256, 32, 10
A = F.normalize(torch.randn(n, d), dim=-1)
B = F.normalize(A + 0.8 * torch.randn(n, d), dim=-1)
code = AM.mutual_knn(A, B, topk=k)
kA, kB = compute_nearest_neighbors(A, k), compute_nearest_neighbors(B, k)
inter = [len(set(kA[i].tolist()) & set(kB[i].tolist())) for i in range(n)]
over_k = float(np.mean([x / k for x in inter])); iou = float(np.mean([x / (2 * k - x) for x in inter]))
print(f'T2 mutual_knn code={code:.4f}  mean|∩|/k={over_k:.4f}  mean IoU={iou:.4f}')

# T3: chance level of mutual_knn for independent features ~ k/(n-1)
for n_ in (1024,):
    R1 = F.normalize(torch.randn(n_, 256), dim=-1); R2 = F.normalize(torch.randn(n_, 256), dim=-1)
    vals = [AM.mutual_knn(F.normalize(torch.randn(n_, 256), dim=-1), F.normalize(torch.randn(n_, 256), dim=-1), topk=10) for _ in range(5)]
    print(f'T3 independent random features n={n_} k=10: mutual_knn mean={np.mean(vals):.4f} sd={np.std(vals):.4f}  k/(n-1)={10/(n_-1):.4f}')

# T4: cknna default topk=None
try:
    AM.cknna(A, B); print('T4 cknna(topk=None): no error')
except Exception as e:
    print('T4 cknna(topk=None) raises', type(e).__name__, '-', e)

# T5: cknna distance_agnostic=True
try:
    print('T5 cknna(distance_agnostic=True) =', AM.cknna(A, B, topk=10, distance_agnostic=True))
except Exception as e:
    print('T5 cknna(distance_agnostic=True) raises', type(e).__name__, '-', str(e)[:100])

# T6: code cknna (mask raw kernel, then unbiased HSIC) vs paper eqs. 16-18 (row-centre, then sum over mutual-kNN pairs)
def cknna_paper(X, Y, k):
    K, L = X @ X.T, Y @ Y.T
    nn_ = K.shape[0]
    def knn_mask(M):
        Mh = M.clone().fill_diagonal_(float('-inf')); idx = torch.topk(Mh, k, dim=1).indices
        return torch.zeros(nn_, nn_).scatter_(1, idx, 1.0)
    mK, mL = knn_mask(K), knn_mask(L)
    Kb = K - K.mean(dim=1, keepdim=True); Lb = L - L.mean(dim=1, keepdim=True)
    al = lambda P, Q, m: (m * P * Q).sum()
    return (al(Kb, Lb, mK * mL) / torch.sqrt(al(Kb, Kb, mK) * al(Lb, Lb, mL))).item()
for noise in (0.3, 0.8, 2.0):
    Bn = F.normalize(A + noise * torch.randn(n, d), dim=-1)
    print(f'T6 noise={noise}: cknna(code,k=10)={AM.cknna(A, Bn, topk=10):.4f}  cknna(paper eqs16-18,k=10)={cknna_paper(A, Bn, 10):.4f}  mutual_knn={AM.mutual_knn(A, Bn, topk=10):.4f}')

# T7: cka docstring says unbiased; default is biased
print(f'T7 cka(default)={AM.cka(A, B):.4f}  unbiased_cka={AM.unbiased_cka(A, B):.4f}')

# T8: svcca is randomized (svd_lowrank + unseeded noise); two calls
print('T8 svcca two calls:', float(AM.svcca(A, B, cca_dim=10)), float(AM.svcca(A, B, cca_dim=10)), ' type:', type(AM.svcca(A, B)).__name__)
print('T8b lcs_knn return type:', type(AM.lcs_knn(A, B, topk=10)).__name__, ' edit_distance_knn type:', type(AM.edit_distance_knn(A, B, topk=10)).__name__)

# T9: remove_outliers: one threshold for a whole N x L x D tensor; clamps rather than drops
Lyr = 6; X = torch.randn(64, Lyr, 128) * torch.tensor([1, 2, 4, 8, 16, 32.]).view(1, Lyr, 1)
for exact in (False, True):
    Xc = remove_outliers(X.clone(), q=0.95, exact=exact)
    frac = [(Xc[:, l] != X[:, l]).float().mean().item() for l in range(Lyr)]
    print(f'T9 remove_outliers(q=0.95, exact={exact}) fraction of entries clamped per layer (scales 1..32):', [round(f, 3) for f in frac])

# T10: bf16 kernels create neighbour ties; neighbour sets in bf16 vs fp32 differ
Ab = F.normalize(torch.randn(1024, 1024), dim=-1)
S32 = Ab @ Ab.T; S16 = (Ab.bfloat16() @ Ab.bfloat16().T)
k_ = 10
v16 = S16.float().fill_diagonal_(-1e8).sort(dim=1, descending=True).values
ties = (v16[:, k_ - 1] == v16[:, k_]).float().mean().item()
n32, n16 = compute_nearest_neighbors(Ab, k_), compute_nearest_neighbors(Ab.bfloat16(), k_)
agree = np.mean([len(set(n32[i].tolist()) & set(n16[i].tolist())) / k_ for i in range(1024)])
print(f'T10 bf16 kernel: fraction of rows with a tie at the k-th/k+1-th neighbour = {ties:.3f}; mean overlap of fp32 vs bf16 10-NN sets for the SAME features = {agree:.4f}')

# T11: prepare_features hard-codes .cuda()
try:
    import importlib; sys.argv = ['x']
    ma = importlib.import_module('measure_alignment')
    ma.prepare_features(torch.randn(4, 2, 8))
    print('T11 prepare_features on CPU: ok')
except Exception as e:
    print('T11 prepare_features on CPU raises', type(e).__name__, '-', str(e)[:90])

# T12: compute_score keeps max over layer pairs, starts at 0 -> returns (0, None) if every score <= 0
try:
    xs = [F.normalize(torch.randn(64, 16), dim=-1)]; ys = [F.normalize(torch.randn(64, 16), dim=-1)]
    best = None
    for seed in range(200):
        torch.manual_seed(seed)
        xs = [torch.randn(64, 16)]; ys = [torch.randn(64, 16)]
        sc = AM.unbiased_cka(F.normalize(xs[0], dim=-1), F.normalize(ys[0], dim=-1))
        if sc < 0: best = (seed, sc); break
    print('T12 first seed with negative unbiased_cka:', best, '-> compute_score returns', ma.compute_score(xs, ys, metric='unbiased_cka'))
    arr = np.zeros((1, 1, 2))
    try:
        arr[0, 0] = None
    except Exception as e:
        print('T12b numpy float array [i,j] = None raises', type(e).__name__, '-', e)
except Exception as e:
    print('T12 error', type(e).__name__, e)
# NOTE: the T12b/T12c lines at the end of code_checks.txt came from this one-liner, run separately (no lock needed):
# python -I -c "import numpy as np; a=np.zeros((1,1,2)); a[0,0]=None; print(a[0,0]); None[::-1]"
