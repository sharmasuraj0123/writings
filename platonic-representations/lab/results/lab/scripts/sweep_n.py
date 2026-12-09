"""Sample-size sensitivity: mutual kNN (k=10), max over layer pairs and last x last, for N in
{128, 256, 512, 1024} random subsets of WIT-1024 (3 seeds each; N=1024 is the full set, 1 run).
Each subset is re-prepared from raw features (remove_outliers + L2 norm on the subset), as the
paper's pipeline would on an N-sample dataset. Also the shuffled-pairs null at each N (seed 0).
usage: python -I sweep_n.py <vision_short> <lang_short> [...more pairs]  -> out/sweep_n.jsonl
"""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import align_lib as A
import torch

args = sys.argv[1:]
OUTF = os.path.join(A.C.OUT, "sweep_n.jsonl")
for v, l in zip(args[0::2], args[1::2]):
    vp = os.path.join(A.C.FEATS, "vision", v + ".pt"); lp = os.path.join(A.C.FEATS, "lang", l + ".pt")
    for n in (128, 256, 512, 1024):
        for seed in ((0,) if n == 1024 else (0, 1, 2)):
            g = torch.Generator().manual_seed(seed)
            idx = torch.randperm(1024, generator=g)[:n].sort().values
            xv, _ = A.load_prepared(vp, idx); xl, _ = A.load_prepared(lp, idx)
            G = A.mknn_grid(A.knn_layers(xv, 10), A.knn_layers(xl, 10))
            pi = torch.randperm(n, generator=torch.Generator().manual_seed(100 + seed))
            Gn = A.mknn_grid(A.knn_layers(xv, 10), A.knn_layers(xl[pi], 10))
            r = {"vision": v, "lang": l, "N": n, "seed": seed, "max": G.max().item(), "last": G[-1, -1].item(),
                 "null_max": Gn.max().item(), "null_last": Gn[-1, -1].item(), "chance_k_over_n": 10 / (n - 1)}
            print(json.dumps(r), flush=True)
            open(OUTF, "a").write(json.dumps(r) + "\n")
