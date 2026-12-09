"""Per-layer mean-pooled features + bits-per-byte from HF causal LMs over WIT-1024 captions,
mirroring platonic-rep/extract_features.py:extract_llm_features:
  texts = str(x['text'][0]); tokenizer via models.load_tokenizer (pad=eos if missing, left padding);
  feats = stack(hidden_states) masked-mean over tokens (pool='avg'), ALL hidden_states incl. embeddings;
  loss/bpb via utils.cross_entropy_loss + utils.cross_entropy_to_bits_per_unit (imported unmodified).
Differences: CPU fp32; texts batched in length-sorted order with per-batch 'longest' padding
(the paper pads all 1024 captions to the global longest); features stored as bfloat16;
resumable 128-text chunks under a wall-clock budget; models loaded directly (load_llm uses
device_map='auto', which needs accelerate).
Also handles: kind=encoder (BERT-style sentence encoder, mean pool over all hidden_states, no bpb)
              kind=cliptext (CLIP text tower, mean pool over all hidden_states, truncation at 77).
usage: python -I extract_lang.py <hf_id> <revision> <kind: causal|encoder|cliptext> [budget_s] [dtype: float32|bfloat16]
(bfloat16 weights+compute is used only for models too large for the 3 GB job cap in fp32, e.g. pythia-1b)
"""
import sys, os, time, glob
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lab_common as C
import torch
import utils as prh_utils               # platonic-rep/utils.py
from models import load_tokenizer       # platonic-rep/models.py

name, rev, kind = sys.argv[1], sys.argv[2], sys.argv[3]
budget = float(sys.argv[4]) if len(sys.argv) > 4 else 540
DT = getattr(torch, sys.argv[5]) if len(sys.argv) > 5 else torch.float32
CH, BS = 128, 16
t0 = time.time()
final = C.feat_path("lang", name)
if os.path.exists(final):
    print("exists", final); sys.exit(0)
cdir = final[:-3] + "_chunks"; os.makedirs(cdir, exist_ok=True)

ds = C.load_wit()
texts = [str(x["text"][0]) for x in ds.select_columns(["text"])]
N = len(texts)

if kind == "causal":
    from transformers import AutoModelForCausalLM
    tok = load_tokenizer(name) if rev == "main" else None
    if tok is None:
        from transformers import AutoTokenizer
        tok = AutoTokenizer.from_pretrained(name, revision=rev)
        if tok.pad_token is None: tok.pad_token = tok.eos_token
        tok.padding_side = "left"
    model = AutoModelForCausalLM.from_pretrained(name, revision=rev, dtype=DT,
                                                 output_hidden_states=True).eval()
    maxlen = None
elif kind == "encoder":
    from transformers import AutoModel, AutoTokenizer
    tok = AutoTokenizer.from_pretrained(name, revision=rev); tok.padding_side = "right"
    model = AutoModel.from_pretrained(name, revision=rev, dtype=torch.float32, output_hidden_states=True).eval()
    maxlen = 512
elif kind == "cliptext":
    from transformers import CLIPTextModel, AutoTokenizer
    tok = AutoTokenizer.from_pretrained(name, revision=rev); tok.padding_side = "right"
    model = CLIPTextModel.from_pretrained(name, revision=rev, dtype=torch.float32, output_hidden_states=True).eval()
    maxlen = 77
nparams = sum(p.numel() for p in model.parameters())

lens = [len(tok(t, truncation=maxlen is not None, max_length=maxlen)["input_ids"]) for t in texts]
order = sorted(range(N), key=lambda i: lens[i])

for s in range(0, N, CH):
    cp = os.path.join(cdir, f"{s:05d}.pt")
    if os.path.exists(cp):
        continue
    if time.time() - t0 > budget:
        print("budget hit; rerun to continue"); sys.exit(3)
    ts = time.time(); idx_chunk = order[s:s + CH]
    F, BPB, LOSS = [], [], []
    for b in range(0, len(idx_chunk), BS):
        idx = idx_chunk[b:b + BS]; bt = [texts[i] for i in idx]
        enc = tok(bt, padding="longest", return_tensors="pt",
                  truncation=maxlen is not None, max_length=maxlen)
        inp = {k: v.long() for k, v in enc.items() if k in ("input_ids", "attention_mask")}
        with torch.no_grad():
            out = model(**inp) if kind != "causal" else model(input_ids=inp["input_ids"], attention_mask=inp["attention_mask"])
        if kind == "causal":
            loss, avg_loss = prh_utils.cross_entropy_loss(inp, out)
            BPB.append(prh_utils.cross_entropy_to_bits_per_unit(loss, bt, unit="byte"))
            LOSS.append(avg_loss)
        feats = torch.stack(out["hidden_states"]).permute(1, 0, 2, 3)
        mask = inp["attention_mask"].unsqueeze(-1).unsqueeze(1)
        F.append(((feats.float() * mask).sum(2) / mask.sum(2)))
    d = {"idx": torch.tensor(idx_chunk), "feats": torch.cat(F).to(torch.bfloat16)}
    if kind == "causal":
        d["bpb"] = torch.cat(BPB); d["loss"] = torch.cat(LOSS)
    torch.save(d, cp)
    print(f"chunk {s} done in {time.time()-ts:.1f}s maxlen={max(lens[i] for i in idx_chunk)}", flush=True)

chunks = sorted(glob.glob(os.path.join(cdir, "*.pt")))
assert len(chunks) == (N + CH - 1) // CH
parts = [torch.load(c) for c in chunks]
idx = torch.cat([p["idx"] for p in parts]); inv = torch.empty_like(idx); inv[idx] = torch.arange(N)
feats = torch.cat([p["feats"] for p in parts])[inv]
save = {"feats": feats, "num_params": nparams, "model": name, "revision": rev, "kind": kind, "pool": "avg",
        "n_tokens": torch.tensor(lens), "layers": "hidden_states[0..L] (0 = embeddings)", "compute_dtype": str(DT)}
if kind == "causal":
    bpb = torch.cat([p["bpb"] for p in parts])[inv]; loss = torch.cat([p["loss"] for p in parts])[inv]
    save.update({"bpb_per_text": bpb, "loss_per_text": loss, "bpb": bpb.mean().item(), "loss": loss.mean().item()})
torch.save(save, final)
for c in chunks: os.remove(c)
os.rmdir(cdir)
print("saved", final, tuple(feats.shape), "params", nparams, "bpb", save.get("bpb"), "wall", round(time.time() - t0, 1))
