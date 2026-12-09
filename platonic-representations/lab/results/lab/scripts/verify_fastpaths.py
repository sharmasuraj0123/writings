"""Check align_lib fast paths against platonic-rep/metrics.py (unmodified) on real features,
and check that measure_alignment.compute_score's max equals max of our mutual-kNN grid.
usage: python -I verify_fastpaths.py <vision.pt> <lang.pt>
"""
import sys, os, json, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import align_lib as A
import torch
M = A.metrics.AlignmentMetrics
vp, lp = sys.argv[1], sys.argv[2]
xv, _ = A.load_prepared(vp); xl, _ = A.load_prepared(lp)
res = {"vision": A.short(vp), "lang": A.short(lp), "rows": []}
pairs = [(xv.shape[1] - 1, xl.shape[1] - 1), (xv.shape[1] // 2, xl.shape[1] // 2), (0, 1)]
for i, j in pairs:
    fa, fb = xv[:, i, :].contiguous(), xl[:, j, :].contiguous()
    t = time.time(); ref_m = M.measure("mutual_knn", fa, fb, topk=10); t_ref_m = time.time() - t
    fast_m = A.mutual_knn_from_knn(A.metrics.compute_nearest_neighbors(fa.clone(), 10),
                                   A.metrics.compute_nearest_neighbors(fb.clone(), 10))
    t = time.time(); ref_c = M.measure("cka", fa, fb); t_ref_c = time.time() - t
    Ka = A.centred_grams(xv[:, i:i+1, :])[0]; Kb = A.centred_grams(xl[:, j:j+1, :])[0]
    fast_c = A.cka_from_grams(Ka, Kb)
    t = time.time(); ref_n = M.measure("cknna", fa, fb, topk=10); t_ref_n = time.time() - t
    fast_n = A.cknna_fast(fa, fb, 10)
    res["rows"].append({"layers": [i, j], "mutual_knn": [ref_m, fast_m], "cka": [ref_c, fast_c],
                        "cknna": [ref_n, fast_n], "ref_seconds": [t_ref_m, t_ref_c, t_ref_n]})
# compute_score (paper function, unmodified) vs grid max
t = time.time()
best, ix = A.measure_alignment.compute_score(xl, xv, metric="mutual_knn", topk=10)
t_cs = time.time() - t
G = A.mknn_grid(A.knn_layers(xv, 10), A.knn_layers(xl, 10))
res["compute_score"] = {"best": best, "indices_lang_vision": list(ix), "seconds": t_cs,
                        "grid_max": G.max().item(), "grid_argmax_vision_lang": list(divmod(int(G.argmax()), G.shape[1]))}
print(json.dumps(res, indent=1))
with open(os.path.join(A.C.OUT, "verify_fastpaths.json"), "w") as f:
    json.dump(res, f, indent=1)
