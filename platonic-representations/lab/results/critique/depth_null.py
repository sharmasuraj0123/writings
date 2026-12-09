# Depth-confounder null check: model A and model B each have L independent Gaussian "layers" (no shared signal).
# Raw statistic = platonic-rep's max over all L x L layer pairs (measure_alignment.compute_score logic).
# Compared: (a) raw max, (b) per-pair scalar calibration then max, (c) aggregation-aware calibrate_layers (maxT).
# Calibration uses the Aristotelian `calibrated_similarity` package (read-only via sys.path).
import sys, types, json
sys.modules['torchaudio'] = types.ModuleType('torchaudio'); f = types.ModuleType('torchaudio.functional')
sys.modules['torchaudio.functional'] = f; sys.modules['torchaudio'].functional = f
sys.path.insert(0, '/home/coder/prh-ref/src/platonic-rep'); sys.path.insert(0, '/home/coder/prh-ref/src/Aristotelian')
import torch, torch.nn.functional as F
import metrics
from metrics import AlignmentMetrics as M
from calibrated_similarity import calibrate, calibrate_layers
N, d, K = 512, 512, 100
sims = {'mutual_knn_k10': lambda a, b: M.mutual_knn(a, b, topk=10), 'cka_biased': lambda a, b: M.cka(a, b)}
for L in [1, 2, 4]:  # L = 8 was started but stopped (too slow on 2 vCPUs); rows below are L = 1, 2, 4
    torch.manual_seed(L)
    prep = lambda x: F.normalize(metrics.remove_outliers(x, q=0.95), dim=-1)
    XA = [prep(torch.randn(N, d)) for _ in range(L)]; XB = [prep(torch.randn(N, d)) for _ in range(L)]
    r = dict(N=N, d=d, L=L, pairs=L * L, K=K)
    for name, s in sims.items():
        raw = [[float(s(a, b)) for b in XB] for a in XA]
        r[name + '_raw_max'] = max(max(row) for row in raw)
        r[name + '_raw_mean'] = sum(sum(row) for row in raw) / (L * L)
        g = torch.Generator().manual_seed(1)
        per = [float(calibrate(a, b, s, K=K, generator=g)[0]) for a in XA for b in XB]
        r[name + '_perpair_cal_max'] = max(per)
        r[name + '_perpair_cal_nonzero'] = sum(1 for v in per if v > 0)
        sc, p, tau = calibrate_layers(XA, XB, s, agg='max', K=K, generator=torch.Generator().manual_seed(2))
        r[name + '_maxT_cal'] = float(sc); r[name + '_maxT_p'] = float(p); r[name + '_maxT_tau'] = float(tau)
    print(json.dumps(r), flush=True)
