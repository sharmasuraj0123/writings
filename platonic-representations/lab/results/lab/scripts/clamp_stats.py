"""How metrics.remove_outliers (q=0.95, exact=False, as measure_alignment.prepare_features) acts per layer.
It computes ONE threshold for the whole N x L x D tensor (mean over samples of the per-sample 95th
percentile of |x| over all layers and dims) and clamps every layer with it. This reports, per layer,
the fraction of entries clamped and the mean L2 norm before clamping.
usage: python -I clamp_stats.py  -> out/clamp_stats.json
"""
import sys, os, json, glob
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import align_lib as A
import torch

res = {}
for p in sorted(glob.glob(os.path.join(A.C.FEATS, "*", "*.pt"))):
    x = torch.load(p)["feats"].float()
    q_val = torch.quantile(x.abs().flatten(start_dim=1), 0.95, dim=1).mean().item()
    frac = (x.abs() > q_val).float().mean(dim=(0, 2)).tolist()
    norms = x.norm(dim=-1).mean(0).tolist()
    res[A.short(p)] = {"q_val": q_val, "frac_clamped_per_layer": [round(f, 4) for f in frac],
                       "mean_norm_per_layer": [round(n, 2) for n in norms]}
    print(A.short(p), "q_val %.3f" % q_val, "clamped first/last layer %.4f / %.4f" % (frac[0], frac[-1]), flush=True)
    del x
json.dump(res, open(os.path.join(A.C.OUT, "clamp_stats.json"), "w"), indent=1)
