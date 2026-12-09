"""Does the paper's batching choice change Pythia features? platonic-rep/extract_features.py:51
tokenises all 1024 captions at once with padding="longest" and left padding (models.py:78), and
calls the model with input_ids + attention_mask only (no position_ids). This compares, for the
64 shortest captions, mean-pooled per-layer features computed
  (a) one caption at a time (no padding), vs
  (b) left-padded to the length of the longest of the 1024 captions (as the paper does).
Reports per-layer mean cosine similarity between (a) and (b) and the max abs difference in bpb.
usage: python -I padding_check.py <hf_id> -> out/padding_check.json
"""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lab_common as C
import torch
import torch.nn.functional as F
import utils as prh_utils
from models import load_tokenizer
from transformers import AutoModelForCausalLM

name = sys.argv[1]
ds = C.load_wit()
texts = [str(x["text"][0]) for x in ds.select_columns(["text"])]
tok = load_tokenizer(name)
lens = [len(tok(t)["input_ids"]) for t in texts]
Lmax = max(lens)
order = sorted(range(len(texts)), key=lambda i: lens[i])[:64]
model = AutoModelForCausalLM.from_pretrained(name, dtype=torch.float32, output_hidden_states=True).eval()


def run(bt, pad_to):
    enc = tok(bt, padding="max_length" if pad_to else "longest", max_length=pad_to, return_tensors="pt")
    inp = {k: enc[k].long() for k in ("input_ids", "attention_mask")}
    with torch.no_grad():
        out = model(**inp)
    loss, _ = prh_utils.cross_entropy_loss(inp, out)
    bpb = prh_utils.cross_entropy_to_bits_per_unit(loss, bt, unit="byte")
    feats = torch.stack(out["hidden_states"]).permute(1, 0, 2, 3)
    mask = inp["attention_mask"].unsqueeze(-1).unsqueeze(1)
    return (feats * mask).sum(2) / mask.sum(2), bpb


A_, B_, bA, bB = [], [], [], []
for i in order:
    f, b = run([texts[i]], None); A_.append(f); bA.append(b)
for s in range(0, 64, 8):
    bt = [texts[i] for i in order[s:s + 8]]
    f, b = run(bt, Lmax); B_.append(f); bB.append(b)
A_, B_ = torch.cat(A_), torch.cat(B_); bA, bB = torch.cat(bA), torch.cat(bB)
cos = F.cosine_similarity(A_, B_, dim=-1).mean(0).tolist()
res = {"model": name, "n_captions": 64, "caption_tokens_range": [lens[order[0]], lens[order[-1]]], "pad_to": Lmax,
       "per_layer_mean_cos_unpadded_vs_leftpadded": [round(c, 4) for c in cos],
       "bpb_unpadded_mean": bA.mean().item(), "bpb_leftpadded_mean": bB.mean().item(),
       "bpb_max_abs_diff": (bA - bB).abs().max().item()}
print(json.dumps(res, indent=1))
json.dump(res, open(os.path.join(C.OUT, "padding_check.json"), "w"), indent=1)
