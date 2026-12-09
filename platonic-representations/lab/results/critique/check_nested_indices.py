# Verify that cave_umwelten's precomputed WIT-1M gallery index files are strictly nested.
import numpy as np, json, sys
d = sys.argv[1]
S = [10000, 50000, 100000, 500000, 1000000]
a = {s: np.load(f"{d}/gallery_indices_{s}.npy") for s in S}
out = {"files": {}, "nested": {}}
for s in S:
    x = a[s]
    out["files"][s] = dict(n=int(x.shape[0]), dtype=str(x.dtype), min=int(x.min()), max=int(x.max()), unique=int(len(np.unique(x))))
for s, t in zip(S, S[1:]):
    out["nested"][f"{s}<={t}"] = bool(np.isin(a[s], a[t]).all())
print(json.dumps(out, indent=1))
