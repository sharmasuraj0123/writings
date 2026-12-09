# Null check: independent Gaussian features (no shared structure) scored with platonic-rep's own metrics.
# torchaudio is not installed in the lab venv and metrics.py imports it at top level (used only by edit-distance
# metrics), so a stub module is inserted; the clone is imported read-only via sys.path, never modified.
import sys, types, json, time
sys.modules['torchaudio'] = types.ModuleType('torchaudio'); f = types.ModuleType('torchaudio.functional')
sys.modules['torchaudio.functional'] = f; sys.modules['torchaudio'].functional = f
sys.path.insert(0, '/home/coder/prh-ref/src/platonic-rep')
import torch, torch.nn.functional as F
import metrics
from metrics import AlignmentMetrics as M
torch.manual_seed(0)
N = 1024; out = []
for dA, dB in [(64, 64), (1024, 1024), (1024, 4096), (4096, 4096), (8192, 8192)]:
    A = torch.randn(N, dA); B = torch.randn(N, dB)
    # same preprocessing as measure_alignment.prepare_features (q=0.95 clamp) + compute_score (L2 normalise)
    A = F.normalize(metrics.remove_outliers(A, q=0.95), dim=-1); B = F.normalize(metrics.remove_outliers(B, q=0.95), dim=-1)
    r = dict(N=N, dA=dA, dB=dB,
             cka_biased=M.cka(A, B), cka_unbiased=M.unbiased_cka(A, B),
             mutual_knn_k10=M.mutual_knn(A, B, topk=10), cknna_k10=M.cknna(A, B, topk=10))
    out.append(r); print(json.dumps(r))
print("chance level for mutual_knn k=10 with N=1024: k/(N-1) =", 10/1023)
