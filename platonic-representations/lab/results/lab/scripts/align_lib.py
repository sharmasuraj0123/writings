"""Alignment helpers for the `lab` topic.

Preprocessing mirrors platonic-rep/measure_alignment.py:compute_alignment with its default
precise=False: prepare_features -> metrics.remove_outliers(feats.float(), q=0.95, exact=False)
on the whole N x L x D tensor, then compute_score L2-normalises each layer (normalize=True).
The only change: prepare_features' `.cuda()` is skipped (CPU box), so remove_outliers is
called directly from the unmodified metrics.py.

Fast paths (verified equal to metrics.py on sampled pairs by verify_fastpaths.py):
  mutual_knn from cached per-layer kNN index matrices (metrics.compute_nearest_neighbors);
  linear CKA (biased HSIC, as metrics.cka) from cached centred Gram matrices;
  CKNNA (unbiased, as metrics.cknna) using 1^T K L 1 = (K 1).(L 1) instead of a full matmul.
"""
import os, sys, glob
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lab_common as C
import torch
import torch.nn.functional as F

metrics, measure_alignment = C.import_prh()


def load_prepared(path, idx=None):
    d = torch.load(path)
    x = d["feats"].float()
    if idx is not None:
        x = x[idx]
    x = metrics.remove_outliers(x, q=0.95, exact=False)
    x = F.normalize(x, p=2, dim=-1)          # per sample, per layer (compute_score normalize=True)
    return x, d


def all_feature_files():
    v = sorted(glob.glob(os.path.join(C.FEATS, "vision", "*.pt")))
    l = sorted(glob.glob(os.path.join(C.FEATS, "lang", "*.pt")))
    return v, l


def short(path):
    return os.path.basename(path)[:-3]


def knn_layers(x, k):
    """x: N x L x D normalised -> L x N x k (metrics.compute_nearest_neighbors per layer)."""
    return torch.stack([metrics.compute_nearest_neighbors(x[:, i, :].clone(), k) for i in range(x.shape[1])])


def mutual_knn_from_knn(ka, kb):
    """Same quantity as metrics.AlignmentMetrics.mutual_knn given the two kNN index sets."""
    n, k = ka.shape
    return ((ka[:, :, None] == kb[:, None, :]).any(-1).float().sum(1) / k).mean().item()


def mknn_grid(KA, KB):
    """KA: LA x N x k, KB: LB x N x k -> LA x LB grid of mutual kNN."""
    G = torch.empty(KA.shape[0], KB.shape[0])
    for i in range(KA.shape[0]):
        for j in range(KB.shape[0]):
            G[i, j] = mutual_knn_from_knn(KA[i], KB[j])
    return G


def centred_grams(x):
    """x: N x L x D -> L x N x N of H K H with K = x x^T (biased-HSIC centring)."""
    out = []
    for i in range(x.shape[1]):
        f = x[:, i, :]
        f = f - f.mean(0, keepdim=True)       # H X ; (HX)(HX)^T = H K H
        out.append(f @ f.T)
    return torch.stack(out)


def cka_from_grams(Ka, Kb):
    """metrics.cka(ip, biased): trace(KHLH)/(sqrt(trace(KHKH) trace(LHLH)) + 1e-6)."""
    kl = (Ka * Kb).sum(); kk = (Ka * Ka).sum(); ll = (Kb * Kb).sum()
    return (kl / (torch.sqrt(kk * ll) + 1e-6)).item()


def _hsic_unbiased_fast(K, L):
    m = K.shape[0]
    Kt = K.clone().fill_diagonal_(0); Lt = L.clone().fill_diagonal_(0)
    v = (Kt * Lt.T).sum() + Kt.sum() * Lt.sum() / ((m - 1) * (m - 2)) \
        - 2 * (Kt.sum(0) @ Lt.sum(1)) / (m - 2)
    return v / (m * (m - 3))


def cknna_fast(fa, fb, topk):
    """Same as metrics.AlignmentMetrics.cknna(fa, fb, topk) with unbiased=True, distance_agnostic=False."""
    n = fa.shape[0]
    K = fa @ fa.T; L = fb @ fb.T

    def mask_of(M):
        Mh = M.clone().fill_diagonal_(float("-inf"))
        _, ix = torch.topk(Mh, topk, dim=1)
        return torch.zeros(n, n).scatter_(1, ix, 1)

    mK, mL = mask_of(K), mask_of(L)
    def sim(mask, A, B):
        return _hsic_unbiased_fast(mask * A, mask * B)
    s_kl = sim(mK * mL, K, L); s_kk = sim(mK, K, K); s_ll = sim(mL, L, L)
    return s_kl.item() / (torch.sqrt(s_kk * s_ll) + 1e-6).item()
