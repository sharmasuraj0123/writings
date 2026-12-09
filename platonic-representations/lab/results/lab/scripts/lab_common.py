"""Shared helpers for the `lab` topic replication (PRH, taken apart).

- Makes timm importable: the venv's torchvision 0.29.2 was built for torch 2.14 and its
  import dies registering fake kernels for `torchvision::nms` on torch 2.15. We skip those
  fake-kernel registrations in-process (no file in the venv is modified). Only pure-Python
  torchvision pieces (transforms, FrozenBatchNorm2d) are used by timm here.
- Imports platonic-rep's own metrics.py / utils.py / measure_alignment.compute_score from the
  read-only clone via sys.path. metrics.py imports torchaudio.functional (used only by
  edit_distance_knn); torchaudio is not installed, so a stub module is placed in sys.modules.
"""
import os, sys, time, json, types

LAB = os.path.expanduser("~/prh-ref/lab")
SRC = os.path.expanduser("~/prh-ref/src")
FEATS = os.path.join(LAB, "scratch", "lab", "feats")
OUT = os.path.join(LAB, "results", "lab", "out")
os.makedirs(FEATS, exist_ok=True)
os.makedirs(OUT, exist_ok=True)

import torch
torch.set_num_threads(1)  # brief: 1 torch thread (guard also sets env)

_orig_register_fake = torch.library.register_fake
def _register_fake(op, *a, **k):
    if isinstance(op, str) and op.startswith("torchvision::"):
        return (lambda f: f) if not a else a[0]
    return _orig_register_fake(op, *a, **k)
torch.library.register_fake = _register_fake

def import_prh():
    """Import platonic-rep metrics + measure_alignment with a temporary torchaudio stub
    (only metrics.edit_distance_knn uses torchaudio; we never call that metric). The stub is
    removed again right after import so transformers' availability probes are unaffected."""
    ta = types.ModuleType("torchaudio"); taf = types.ModuleType("torchaudio.functional")
    ta.functional = taf; sys.modules["torchaudio"] = ta; sys.modules["torchaudio.functional"] = taf
    try:
        import metrics, measure_alignment
    finally:
        sys.modules.pop("torchaudio", None); sys.modules.pop("torchaudio.functional", None)
    return metrics, measure_alignment

sys.path.insert(0, os.path.join(SRC, "platonic-rep"))
sys.path.insert(0, os.path.join(SRC, "Aristotelian"))


def load_wit():
    from datasets import load_dataset
    return load_dataset("minhuh/prh", revision="wit_1024", split="train")


def feat_path(kind, name):
    return os.path.join(FEATS, kind, name.replace("/", "_") + ".pt")


def log_json(fname, obj):
    with open(os.path.join(OUT, fname), "a") as f:
        f.write(json.dumps(obj) + "\n")
