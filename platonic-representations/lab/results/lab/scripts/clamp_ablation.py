"""Effect of the paper's outlier clamp (metrics.remove_outliers q=0.95, exact=False) vs no clamp (q=1)
on mutual kNN k=10 (max over layers, last x last) and linear CKA (max, last x last).
usage: python -I clamp_ablation.py <vision_short> <lang_short> [...] -> out/clamp_ablation.jsonl"""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import align_lib as A
import torch, torch.nn.functional as F
OUTF = os.path.join(A.C.OUT, "clamp_ablation.jsonl")
a = sys.argv[1:]
def prep(kind, s, q):
    x = torch.load(os.path.join(A.C.FEATS, kind, s + ".pt"))["feats"].float()
    return F.normalize(A.metrics.remove_outliers(x, q=q, exact=False), p=2, dim=-1)
for v, l in zip(a[0::2], a[1::2]):
    r = {"vision": v, "lang": l}
    for q in (0.95, 1):
        xv, xl = prep("vision", v, q), prep("lang", l, q)
        G = A.mknn_grid(A.knn_layers(xv, 10), A.knn_layers(xl, 10))
        gv, gl = A.centred_grams(xv), A.centred_grams(xl)
        C = torch.tensor([[A.cka_from_grams(gv[i], gl[j]) for j in range(gl.shape[0])] for i in range(gv.shape[0])])
        r[f"q{q}"] = {"mknn10_max": G.max().item(), "mknn10_last": G[-1, -1].item(), "cka_max": C.max().item(), "cka_last": C[-1, -1].item()}
    print(json.dumps(r), flush=True); open(OUTF, "a").write(json.dumps(r) + "\n")
