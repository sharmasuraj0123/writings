"""theory topic, exp 4: identifiability "up to an invertible linear map" (Roeder et al. 2021; Park et al. 2024;
B&L Prop. 4(iii)) vs "up to a rotation" (Zimmermann et al. 2021; B&L Thm 1) -- what does each do to the
kernel metrics PRH uses?  Real WIT-1024 features extracted by the `lab` topic (read only):
vit_base_patch16_224.augreg_in21k (last block, CLS) and EleutherAI/pythia-410m (layer 12 of 24, mean pool).
For a representation X we form X' = X A with A = U diag(s) V^T, U,V random orthogonal, s log-uniform with
condition number kappa (kappa = 1 is a pure rotation), then apply the PRH paper's preprocessing
(elementwise clip at the 0.95 quantile of |x|, L2-normalise rows) to both, and report mutual k-NN (k=10,
the paper's definition: mean |N_k(i) ∩ N'_k(i)| / k on inner-product neighbours, self excluded) and
linear CKA (biased HSIC); the same two scores without the clipping step ("noclip_*"). Cross-model vit-vs-pythia scores on the same preprocessing are a reference.
"""
import json, sys
import numpy as np
import torch
torch.set_num_threads(1)
FE, OUT = sys.argv[1], sys.argv[2]
def load(path, layer):
    return torch.load(path)["feats"][:, layer, :].float().numpy().astype(np.float64)
def prep(X):
    t = np.quantile(np.abs(X), 0.95); X = np.clip(X, -t, t)
    return X / np.linalg.norm(X, axis=1, keepdims=True)
def prep_noclip(X):
    return X / np.linalg.norm(X, axis=1, keepdims=True)
def knn(X, k=10):
    S = X @ X.T; np.fill_diagonal(S, -np.inf); return np.argsort(-S, axis=1)[:, :k]
def mknn(X, Y, k=10):
    a, b = knn(X, k), knn(Y, k)
    return float(np.mean([len(set(a[i]) & set(b[i])) / k for i in range(len(X))]))
def cka(X, Y):
    X = X - X.mean(0); Y = Y - Y.mean(0)
    return float(np.linalg.norm(X.T @ Y) ** 2 / (np.linalg.norm(X.T @ X) * np.linalg.norm(Y.T @ Y)))
rng = np.random.default_rng(0)
V = load(f"{FE}/vision/vit_base_patch16_224.augreg_in21k.pt", 11)
L = load(f"{FE}/lang/EleutherAI_pythia-410m.pt", 12)
res = {"n": len(V), "ref_vit_vs_pythia": {"mknn": mknn(prep(V), prep(L)), "cka": cka(prep(V), prep(L)),
                                        "noclip_mknn": mknn(prep_noclip(V), prep_noclip(L)), "noclip_cka": cka(prep_noclip(V), prep_noclip(L))},
       "chance_mknn": 10 / 1023, "transforms": []}
for name, X in [("vit", V), ("pythia", L)]:
    d = X.shape[1]
    for kappa in [1, 3, 10, 100, 1000]:
        rows = []
        for rep in range(3):
            U = np.linalg.qr(rng.standard_normal((d, d)))[0]; W = np.linalg.qr(rng.standard_normal((d, d)))[0]
            s = np.exp(rng.uniform(0, np.log(kappa), d)) if kappa > 1 else np.ones(d)
            Xa = X @ (U * s) @ W.T
            rows.append((mknn(prep(X), prep(Xa)), cka(prep(X), prep(Xa)),
                         mknn(prep_noclip(X), prep_noclip(Xa)), cka(prep_noclip(X), prep_noclip(Xa))))
        r = np.array(rows)
        res["transforms"].append({"model": name, "kappa": kappa, "mknn_mean": float(r[:, 0].mean()),
                                  "mknn_min": float(r[:, 0].min()), "cka_mean": float(r[:, 1].mean()),
                                  "noclip_mknn_mean": float(r[:, 2].mean()), "noclip_cka_mean": float(r[:, 3].mean())})
        print(res["transforms"][-1], flush=True)
print("ref", res["ref_vit_vs_pythia"])
json.dump(res, open(OUT, "w"), indent=1)
