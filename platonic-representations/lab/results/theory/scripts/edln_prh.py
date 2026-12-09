"""theory topic, exp 2: Ziyin & Chuang's perfect PRH in embedded deep linear nets (EDLN), small scale.

Two EDLNs f(x) = M_O W_D ... W_1 M_I x, D = 4 trainable square layers of width d = 6,
trained on different invertible "views" Z_A x and Z_B x of the same data with the same labels
y = V x + eps (full-rank Gaussian label noise). Frozen M_I, M_O and Z are random and different
for A and B; initialisations differ. Three training regimes:
  sgd      : minibatch SGD (batch 4), lr 0.003, no weight decay      (theory: perfect alignment)
  gd       : full-batch GD on 4096 samples, lr 0.003 (gradient-flow proxy, little noise)
  sgd_wd   : as sgd plus weight decay 1e-3                          (theory: alignment breaks)
  sgd_wd_strong : as sgd plus weight decay 3e-2
Alignment between hidden layers i of A and j of B: cosine between the two uncentred Gram
matrices on 512 test inputs (the measure Neural Thermodynamics App. A.4 describes), plus the
same for the raw inputs (Z_A x vs Z_B x) as a baseline. Fresh online samples each SGD step. Init: random orthogonal times diag(exp(U(-0.4,0.4))) per
layer (imbalanced, so gradient flow's conserved quantities differ between nets); total gradient
norm clipped at 10.
"""
import json, sys, time
import numpy as np

OUT = sys.argv[1]
d, D = 6, 4
rng = np.random.default_rng(0)
def rand_inv(r):
    Q, _ = np.linalg.qr(r.standard_normal((d, d)))
    return Q @ np.diag(np.exp(r.uniform(-0.7, 0.7, d))) @ np.linalg.qr(r.standard_normal((d, d)))[0]
V = rand_inv(rng)
Sig_x = np.diag(np.exp(rng.uniform(-0.5, 0.5, d)))
noise_sd = 0.5
Xtest = rng.standard_normal((512, d)) @ np.sqrt(Sig_x)

def gram_cos(H1, H2):
    G1, G2 = H1 @ H1.T, H2 @ H2.T
    return float((G1 * G2).sum() / np.linalg.norm(G1) / np.linalg.norm(G2))

def make_net(seed):
    r = np.random.default_rng(seed)
    return dict(Z=rand_inv(r), MI=rand_inv(r), MO=rand_inv(r),
                W=[np.linalg.qr(r.standard_normal((d, d)))[0] @ np.diag(np.exp(r.uniform(-0.4, 0.4, d))) for _ in range(D)])

def hidden(net, X):
    h = X @ net["Z"].T @ net["MI"].T
    out = []
    for W in net["W"]:
        h = h @ W.T; out.append(h)
    return out  # layer outputs h^1..h^D (before M_O)

def step(net, X, Y, lr, wd):
    hs = [X @ net["Z"].T @ net["MI"].T]
    for W in net["W"]:
        hs.append(hs[-1] @ W.T)
    pred = hs[-1] @ net["MO"].T
    g = 2 * (pred - Y) @ net["MO"] / len(X)        # dL/dh^D
    grads = [None] * D
    for i in reversed(range(D)):
        grads[i] = g.T @ hs[i]
        g = g @ net["W"][i]
    gn = np.sqrt(sum((gr ** 2).sum() for gr in grads))
    scale = min(1.0, 10.0 / (gn + 1e-12))   # clip total grad norm at 10 (only bites in early transients)
    for i in range(D):
        net["W"][i] -= lr * (scale * grads[i] + wd * net["W"][i])
    return float(((pred - Y) ** 2).sum(1).mean())

def run(regime, steps, seedA, seedB):
    A, B = make_net(seedA), make_net(seedB)
    r = np.random.default_rng(seedA * 100 + seedB)
    Xfix = r.standard_normal((4096, d)) @ np.sqrt(Sig_x)
    Yfix = Xfix @ V.T + noise_sd * r.standard_normal((4096, d))
    lr, wd = 0.003, {"sgd_wd": 1e-3, "sgd_wd_strong": 3e-2}.get(regime, 0.0)
    for t in range(steps):
        if regime == "gd":
            X, Y = Xfix, Yfix
        else:
            X = r.standard_normal((4, d)) @ np.sqrt(Sig_x)
            Y = X @ V.T + noise_sd * r.standard_normal((4, d))
        # each net sees its own view of the same x; labels shared. The view is applied inside step via Z.
        la = step(A, X, Y, lr, wd)
        lb = step(B, X, Y, lr, wd)
    HA, HB = hidden(A, Xtest), hidden(B, Xtest)
    grid = [[gram_cos(HA[i], HB[j]) for j in range(D - 1)] for i in range(D - 1)]   # strictly hidden layers
    base = gram_cos(Xtest @ A["Z"].T, Xtest @ B["Z"].T)
    within = [gram_cos(HA[0], HA[i]) for i in range(1, D - 1)]
    return dict(regime=regime, steps=steps, seeds=[seedA, seedB], final_loss=[la, lb],
                hidden_grid=grid, mean_cross=float(np.mean(grid)), min_cross=float(np.min(grid)),
                input_baseline=base, within_A=within)

res = {"d": d, "D": D, "noise_sd": noise_sd, "runs": []}
t0 = time.time()
for regime in ["sgd", "gd", "sgd_wd", "sgd_wd_strong"]:
    for (sa, sb) in [(1, 2), (3, 4)]:
        out = run(regime, steps=60000 if regime != "gd" else 20000, seedA=sa, seedB=sb)
        res["runs"].append(out)
        print(regime, sa, sb, "mean_cross=%.4f min=%.4f input_base=%.4f loss=%s" %
              (out["mean_cross"], out["min_cross"], out["input_baseline"], out["final_loss"]), flush=True)
res["wall_s"] = time.time() - t0
json.dump(res, open(OUT, "w"), indent=1)
print("wall", res["wall_s"])
