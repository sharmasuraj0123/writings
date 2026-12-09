"""CKNNA (platonic-rep/metrics.py AlignmentMetrics.cknna, unmodified, unbiased=True) vs k, on
last-layer x last-layer features, plus mean off-diagonal cosine (anisotropy) of each space.
Tests the Aristotelian repo's note (commit 43d92f5a1e) that this CKNNA is not bounded by 1 at large k.
usage: python -I cknna_k_sweep.py <vision_short> <lang_short> [...pairs] -> out/cknna_k_sweep.jsonl
"""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import align_lib as A
import torch

M = A.metrics.AlignmentMetrics
OUTF = os.path.join(A.C.OUT, "cknna_k_sweep.jsonl")
args = sys.argv[1:]


def aniso(f):
    S = f @ f.T; n = S.shape[0]
    return ((S.sum() - S.diag().sum()) / (n * (n - 1))).item()


for v, l in zip(args[0::2], args[1::2]):
    xv, _ = A.load_prepared(os.path.join(A.C.FEATS, "vision", v + ".pt"))
    xl, _ = A.load_prepared(os.path.join(A.C.FEATS, "lang", l + ".pt"))
    fa, fb = xv[:, -1, :].contiguous(), xl[:, -1, :].contiguous()
    r = {"vision": v, "lang": l, "layers": "last x last", "aniso_vision": aniso(fa), "aniso_lang": aniso(fb), "cknna": {}}
    for k in (10, 50, 100, 300, 512, 768, 1023):
        r["cknna"][k] = M.measure("cknna", fa, fb, topk=k)
    r["cka_biased"] = M.measure("cka", fa, fb)
    r["unbiased_cka"] = M.measure("unbiased_cka", fa, fb)
    print(json.dumps(r), flush=True)
    open(OUTF, "a").write(json.dumps(r) + "\n")
