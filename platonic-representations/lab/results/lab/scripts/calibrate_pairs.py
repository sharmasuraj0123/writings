"""Aristotelian null-calibrated scores on the lab features, using the UNMODIFIED
Aristotelian/calibrated_similarity.calibrate_layers (Algorithm 2: same permutation across all
Y layers, max aggregation, K permutations, alpha=0.05, smax=1).

Speed trick (no change to the package): instead of raw features we pass per-layer "handle"
tensors H_l = [row_index, layer_index] (n x 2). calibrate_layers permutes rows of Y handles
exactly as it would permute features, so inside sim() column 0 of Y is the permutation pi and
column 1 is the layer. sim() then evaluates the real metric on cached data:
  mutual kNN: kNN indices of Y[pi] = inv(pi)[knn_Y[pi]]  (exact; no re-sorting)
  linear CKA: centred Gram of Y[pi] = G_Y[pi][:, pi]       (exact)
check mode verifies both against the metric computed on real permuted features.
(env AGGS=max limits the aggregations; default max,mean)
usage: python -I calibrate_pairs.py <metric: mknn|cka> <K> <vision_short> <lang_short> [...pairs]
       python -I calibrate_pairs.py check
-> out/calibrated.jsonl
"""
import sys, os, json, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import align_lib as A
import torch
from calibrated_similarity import calibrate_layers   # ~/prh-ref/src/Aristotelian (sys.path via lab_common)
import calibrated_similarity

OUTF = os.path.join(A.C.OUT, "calibrated.jsonl")


def load(kind, s):
    x, d = A.load_prepared(os.path.join(A.C.FEATS, kind, s + ".pt"))
    return x


def handles(n, L):
    return [torch.stack([torch.arange(n, dtype=torch.float32), torch.full((n,), float(l))], 1) for l in range(L)]


def make_sim(metric, xv, xl, k=10):
    if metric == "mknn":
        KV, KL = A.knn_layers(xv, k), A.knn_layers(xl, k)
        def sim(hx, hy):
            i = int(hx[0, 1]); j = int(hy[0, 1]); pi = hy[:, 0].long()
            inv = torch.empty_like(pi); inv[pi] = torch.arange(pi.numel())
            return A.mutual_knn_from_knn(KV[i], inv[KL[j][pi]])
    else:
        GV, GL = A.centred_grams(xv), A.centred_grams(xl)
        def sim(hx, hy):
            i = int(hx[0, 1]); j = int(hy[0, 1]); pi = hy[:, 0].long()
            return A.cka_from_grams(GV[i], GL[j][pi][:, pi])
    return sim


if sys.argv[1] == "check":
    xv = load("vision", "vit_tiny_patch16_224.augreg_in21k"); xl = load("lang", "EleutherAI_pythia-70m")
    M = A.metrics.AlignmentMetrics
    pi = torch.randperm(1024, generator=torch.Generator().manual_seed(7))
    out = {}
    for metric in ("mknn", "cka"):
        sim = make_sim(metric, xv, xl)
        hx, hy = handles(1024, xv.shape[1]), handles(1024, xl.shape[1])
        fast = sim(hx[-1], hy[-1][pi])
        ref = M.measure("mutual_knn" if metric == "mknn" else "cka", xv[:, -1, :].contiguous(),
                        xl[pi][:, -1, :].contiguous(), **({"topk": 10} if metric == "mknn" else {}))
        out[metric] = {"handle_trick": fast, "metrics_py_on_permuted_features": ref}
    print(json.dumps(out, indent=1))
    json.dump(out, open(os.path.join(A.C.OUT, "calibrate_check.json"), "w"), indent=1)
    sys.exit(0)

metric, K = sys.argv[1], int(sys.argv[2])
rest = sys.argv[3:]
for v, l in zip(rest[0::2], rest[1::2]):
    t = time.time()
    xv, xl = load("vision", v), load("lang", l)
    sim = make_sim(metric, xv, xl)
    n = xv.shape[0]
    gen = torch.Generator().manual_seed(0)
    res = {}
    for agg in os.environ.get("AGGS", "max,mean").split(","):
        # same generator seed per aggregation so both see the same permutations
        gen.manual_seed(0)
        tcal, p, tau = calibrate_layers(handles(n, xv.shape[1]), handles(n, xl.shape[1]), sim,
                                        agg=agg, K=K, alpha=0.05, smax=1.0, generator=gen)
        res[agg] = {"calibrated": tcal.item(), "p": p.item(), "tau": tau.item()}
    # raw observed aggregates for reference
    S = torch.tensor([[sim(hx, hy) for hy in handles(n, xl.shape[1])] for hx in handles(n, xv.shape[1])])
    r = {"metric": metric, "K": K, "vision": v, "lang": l, "raw_max": S.max().item(), "raw_mean": S.mean().item(),
         "raw_last": S[-1, -1].item(), **{f"{a}_{kk}": vv for a in res for kk, vv in res[a].items()},
         "package_version": calibrated_similarity.__version__, "seconds": round(time.time() - t, 1)}
    print(json.dumps(r), flush=True)
    open(OUTF, "a").write(json.dumps(r) + "\n")
