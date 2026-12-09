"""Per-layer CLS features from timm ViTs over WIT-1024, mirroring
platonic-rep/extract_features.py:extract_lvm_features (timm transform from
resolve_data_config; return_nodes blocks.{i}.add_1 == output of blocks[i]; CLS = token 0).
Differences: CPU fp32 compute, forward hooks instead of torchvision FX (FX unusable here),
features stored as bfloat16, resumable 64-image chunks under a wall-clock budget.
usage: python -I extract_vision.py <timm_model_name> [budget_seconds]
"""
import sys, os, time, glob
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lab_common as C
import torch, timm
from timm.data import resolve_data_config, create_transform

name = sys.argv[1]
budget = float(sys.argv[2]) if len(sys.argv) > 2 else 540
CH = 64
t0 = time.time()
final = C.feat_path("vision", name)
if os.path.exists(final):
    print("exists", final); sys.exit(0)
cdir = final[:-3] + "_chunks"; os.makedirs(cdir, exist_ok=True)

ds = C.load_wit()
N = len(ds)
model = timm.create_model(name, pretrained=True).eval()
nparams = sum(p.numel() for p in model.parameters())
cfg = resolve_data_config(model.pretrained_cfg, model=model)
transform = create_transform(**cfg)
outs = {}
hooks = [b.register_forward_hook(lambda m, i, o, k=k: outs.__setitem__(k, o)) for k, b in enumerate(model.blocks)]

for s in range(0, N, CH):
    cp = os.path.join(cdir, f"{s:05d}.pt")
    if os.path.exists(cp):
        continue
    if time.time() - t0 > budget:
        print("budget hit; rerun to continue"); sys.exit(3)
    ts = time.time(); feats = []
    for b in range(s, min(s + CH, N), 16):
        ims = torch.stack([transform(ds[j]["image"].convert("RGB")) for j in range(b, min(b + 16, N))])
        with torch.no_grad():
            outs.clear(); model(ims)
        feats.append(torch.stack([outs[k][:, 0, :] for k in range(len(model.blocks))]).permute(1, 0, 2))
    torch.save(torch.cat(feats).to(torch.bfloat16), cp)
    print(f"chunk {s} done in {time.time()-ts:.1f}s", flush=True)

chunks = sorted(glob.glob(os.path.join(cdir, "*.pt")))
assert len(chunks) == (N + CH - 1) // CH
feats = torch.cat([torch.load(c) for c in chunks])
assert feats.shape[0] == N
torch.save({"feats": feats, "num_params": nparams, "model": name,
            "hf_hub_id": model.pretrained_cfg.get("hf_hub_id"), "data_cfg": {k: str(v) for k, v in cfg.items()},
            "pool": "cls", "layers": "blocks[0..L-1] outputs"}, final)
for c in chunks: os.remove(c)
os.rmdir(cdir)
print("saved", final, tuple(feats.shape), "params", nparams)
