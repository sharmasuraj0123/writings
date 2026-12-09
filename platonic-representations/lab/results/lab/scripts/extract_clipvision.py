"""Per-layer CLS features from a HF CLIP image tower over WIT-1024 (same weights family as the
CLIP text tower extracted by extract_lang.py ... cliptext), mirroring the timm path in
platonic-rep/extract_features.py:extract_lvm_features (CLS = token 0 of every transformer block
output). HF CLIPVisionModel hidden_states[0] is the (pre-layernormed) patch embedding, so we keep
hidden_states[1..L] = the L block outputs, matching timm's blocks.{i}.add_1 return nodes.
Preprocessing: CLIPImageProcessor of the same checkpoint (resize 224 / centre-crop / CLIP mean-std).
Differences vs paper: HF instead of timm, CPU fp32, bfloat16 storage.
usage: python -I extract_clipvision.py <hf_id> <revision> [budget_s]
"""
import sys, os, time, glob
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lab_common as C
import torch
from transformers import CLIPVisionModel, CLIPImageProcessor

name, rev = sys.argv[1], sys.argv[2]
budget = float(sys.argv[3]) if len(sys.argv) > 3 else 1500
CH = 64
t0 = time.time()
final = C.feat_path("vision", name + "__image")
if os.path.exists(final):
    print("exists", final); sys.exit(0)
cdir = final[:-3] + "_chunks"; os.makedirs(cdir, exist_ok=True)
ds = C.load_wit(); N = len(ds)
model = CLIPVisionModel.from_pretrained(name, revision=rev, dtype=torch.float32).eval()
proc = CLIPImageProcessor.from_pretrained(name, revision=rev)
nparams = sum(p.numel() for p in model.parameters())
for s in range(0, N, CH):
    cp = os.path.join(cdir, f"{s:05d}.pt")
    if os.path.exists(cp):
        continue
    if time.time() - t0 > budget:
        print("budget hit; rerun to continue"); sys.exit(3)
    ts = time.time(); feats = []
    for b in range(s, min(s + CH, N), 16):
        ims = [ds[j]["image"].convert("RGB") for j in range(b, min(b + 16, N))]
        px = proc(images=ims, return_tensors="pt")["pixel_values"]
        with torch.no_grad():
            out = model(pixel_values=px, output_hidden_states=True)
        hs = out.hidden_states[1:]
        feats.append(torch.stack([h[:, 0, :] for h in hs]).permute(1, 0, 2))
    torch.save(torch.cat(feats).to(torch.bfloat16), cp)
    print(f"chunk {s} done in {time.time()-ts:.1f}s", flush=True)
chunks = sorted(glob.glob(os.path.join(cdir, "*.pt")))
assert len(chunks) == (N + CH - 1) // CH
feats = torch.cat([torch.load(c) for c in chunks]); assert feats.shape[0] == N
torch.save({"feats": feats, "num_params": nparams, "model": name, "revision": rev, "pool": "cls",
            "layers": "hidden_states[1..L] (block outputs)"}, final)
for c in chunks: os.remove(c)
os.rmdir(cdir)
print("saved", final, tuple(feats.shape), "params", nparams, "wall", round(time.time() - t0, 1))
