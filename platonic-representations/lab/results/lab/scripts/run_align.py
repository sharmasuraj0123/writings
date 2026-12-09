"""Vision x language alignment table over WIT-1024 (the `lab` topic).

For every (vision model, language model) feature pair in scratch/lab/feats, after the paper's
preprocessing (align_lib.load_prepared: metrics.remove_outliers q=0.95 + per-layer L2 norm):
  - mutual kNN (k = 1, 5, 10, 50) over the full layer grid: max over layer pairs (= the paper's
    measure_alignment.compute_score), argmax, and last-layer x last-layer value
  - linear CKA (biased, = metrics.cka default) grid: max and last x last
  - CKNNA (k=10, = metrics.cknna) grid: max and last x last
  - shuffled-pairs null: language rows permuted (seeds 0,1,2), mutual kNN k=10 max and last
Writes one JSON line per pair to out/align_pairs.jsonl; pairs already present are skipped
(resumable). usage: python -I run_align.py [budget_s]
"""
import sys, os, json, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import align_lib as A
import torch

budget = float(sys.argv[1]) if len(sys.argv) > 1 else 540
OUTF = os.path.join(A.C.OUT, "align_pairs.jsonl")
KS = [1, 5, 10, 50]
t0 = time.time()
done = set()
if os.path.exists(OUTF):
    for line in open(OUTF):
        r = json.loads(line); done.add((r["vision"], r["lang"]))
vis, lang = A.all_feature_files()


def cache(path):
    x, d = A.load_prepared(path)
    c = {"x": x, "L": x.shape[1], "knn": {k: A.knn_layers(x, k) for k in KS},
         "grams": A.centred_grams(x)}
    c["meta"] = {k: d[k] for k in ("num_params", "bpb", "loss") if k in d}
    return c


def cknna_grid(cv, cl, k=10):
    n = cv["x"].shape[0]
    def masks(c):
        out = []
        for i in range(c["L"]):
            f = c["x"][:, i, :]; K = f @ f.T
            Mh = K.clone().fill_diagonal_(float("-inf")); _, ix = torch.topk(Mh, k, dim=1)
            out.append((K, torch.zeros(n, n).scatter_(1, ix, 1)))
        return out
    mv, ml = masks(cv), masks(cl)
    hs = A._hsic_unbiased_fast
    sv = [hs(m * K, m * K) for K, m in mv]; sl = [hs(m * K, m * K) for K, m in ml]
    G = torch.empty(cv["L"], cl["L"])
    for i, (Kv, mvv) in enumerate(mv):
        for j, (Kl, mll) in enumerate(ml):
            m = mvv * mll
            G[i, j] = (hs(m * Kv, m * Kl) / (torch.sqrt(sv[i] * sl[j]) + 1e-6)).item()
    return G


def summ(G):
    a = int(G.argmax()); return {"max": G.max().item(), "argmax_vl": list(divmod(a, G.shape[1])),
                                 "last": G[-1, -1].item()}


lang_cache = {}
for vp in vis:
    todo = [lp for lp in lang if (A.short(vp), A.short(lp)) not in done]
    if not todo:
        continue
    cv = cache(vp)
    for lp in todo:
        if time.time() - t0 > budget:
            print("budget hit; rerun to continue"); sys.exit(3)
        ts = time.time()
        cl = cache(lp)
        r = {"vision": A.short(vp), "lang": A.short(lp), "LV": cv["L"], "LL": cl["L"],
             "vision_meta": cv["meta"], "lang_meta": cl["meta"]}
        for k in KS:
            r[f"mknn_k{k}"] = summ(A.mknn_grid(cv["knn"][k], cl["knn"][k]))
        Gc = torch.empty(cv["L"], cl["L"])
        for i in range(cv["L"]):
            for j in range(cl["L"]):
                Gc[i, j] = A.cka_from_grams(cv["grams"][i], cl["grams"][j])
        r["cka"] = summ(Gc)
        r["cknna_k10"] = summ(cknna_grid(cv, cl, 10))
        r["null_mknn_k10"] = []
        for seed in range(3):
            g = torch.Generator().manual_seed(seed); pi = torch.randperm(cl["x"].shape[0], generator=g)
            xs = cl["x"][pi]
            r["null_mknn_k10"].append(summ(A.mknn_grid(cv["knn"][10], A.knn_layers(xs, 10))))
        r["seconds"] = round(time.time() - ts, 1)
        with open(OUTF, "a") as f:
            f.write(json.dumps(r) + "\n")
        print(r["vision"], r["lang"], "mknn10 max %.4f last %.4f" % (r["mknn_k10"]["max"], r["mknn_k10"]["last"]),
              "s", r["seconds"], flush=True)
        del cl
    del cv
print("all pairs done", round(time.time() - t0, 1))
