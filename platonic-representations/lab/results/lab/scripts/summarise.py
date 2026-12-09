"""Turn out/align_pairs.jsonl into out/align_table.csv + out/summary.json (pure bookkeeping, no models).
usage: python3 -I summarise.py"""
import json, os, csv, statistics as st
OUT = os.path.expanduser("~/prh-ref/lab/results/lab/out")
rows = [json.loads(l) for l in open(os.path.join(OUT, "align_pairs.jsonl"))]
cols = ["vision", "lang", "LV", "LL", "lang_bpb", "mknn_k1_max", "mknn_k5_max", "mknn_k10_max", "mknn_k10_last",
        "mknn_k10_argmax_vl", "mknn_k50_max", "mknn_k50_last", "cka_max", "cka_last", "cknna_k10_max", "cknna_k10_last",
        "null_mknn_k10_max_mean", "null_mknn_k10_last_mean"]
with open(os.path.join(OUT, "align_table.csv"), "w", newline="") as f:
    w = csv.writer(f); w.writerow(cols)
    for r in rows:
        w.writerow([r["vision"], r["lang"], r["LV"], r["LL"], round(r["lang_meta"].get("bpb", float("nan")), 4),
                    *[round(r[f"mknn_k{k}"]["max"], 4) for k in (1, 5, 10)], round(r["mknn_k10"]["last"], 4),
                    "%d/%d" % tuple(r["mknn_k10"]["argmax_vl"]), round(r["mknn_k50"]["max"], 4), round(r["mknn_k50"]["last"], 4),
                    round(r["cka"]["max"], 4), round(r["cka"]["last"], 4), round(r["cknna_k10"]["max"], 4), round(r["cknna_k10"]["last"], 4),
                    round(st.mean(x["max"] for x in r["null_mknn_k10"]), 4), round(st.mean(x["last"] for x in r["null_mknn_k10"]), 4)])
s = {}
infl = [r["mknn_k10"]["max"] - r["mknn_k10"]["last"] for r in rows]
s["mknn10_max_minus_last"] = {"mean": st.mean(infl), "max": max(infl), "n_pairs_argmax_is_last_last": sum(
    1 for r in rows if r["mknn_k10"]["argmax_vl"] == [r["LV"] - 1, r["LL"] - 1])}
nm = [x["max"] for r in rows for x in r["null_mknn_k10"]]; nl = [x["last"] for r in rows for x in r["null_mknn_k10"]]
s["null_mknn10"] = {"max_over_layers_mean": st.mean(nm), "max_over_layers_range": [min(nm), max(nm)],
                    "last_last_mean": st.mean(nl), "last_last_range": [min(nl), max(nl)], "k_over_n_minus_1": 10 / 1023}
lad = ["EleutherAI_pythia-70m", "EleutherAI_pythia-160m", "EleutherAI_pythia-410m"]
s["pythia_ladder_mknn10_max"] = {}
for v in sorted({r["vision"] for r in rows}):
    d = {r["lang"]: r for r in rows if r["vision"] == v}
    s["pythia_ladder_mknn10_max"][v] = {l: round(d[l]["mknn_k10"]["max"], 4) for l in lad}
s["pythia_bpb"] = {l: next(r["lang_meta"]["bpb"] for r in rows if r["lang"] == l) for l in lad}
s["pythia_params"] = {l: next(r["lang_meta"]["num_params"] for r in rows if r["lang"] == l) for l in lad}
# rank of each language model per vision model, mknn10 max
s["best_lang_per_vision_mknn10"] = {v: max((r for r in rows if r["vision"] == v), key=lambda r: r["mknn_k10"]["max"])["lang"]
                                    for v in sorted({r["vision"] for r in rows})}
s["best_lang_per_vision_cka"] = {v: max((r for r in rows if r["vision"] == v), key=lambda r: r["cka"]["max"])["lang"]
                                 for v in sorted({r["vision"] for r in rows})}
s["ladder_monotone_all_metrics"] = {m: all(s2[lad[0]] < s2[lad[1]] < s2[lad[2]] for s2 in [
    {r["lang"]: r[m]["max"] for r in rows if r["vision"] == v} for v in sorted({r["vision"] for r in rows})])
    for m in ("mknn_k1", "mknn_k5", "mknn_k10", "mknn_k50", "cka", "cknna_k10")}
json.dump(s, open(os.path.join(OUT, "summary.json"), "w"), indent=1)
print(json.dumps(s, indent=1))
