"""Faithful CPU replay of guy-dar/mini-vec2vec linear_vec2vec.ipynb (pin 948de011ea) on dar-tau/nq-embeddings
(rev a18671087f). Notebook hyperparameters unchanged; only the 25,904 x 25,904 kNN in cell 10 is chunked to fit RAM.
Resumable: each stage writes to OUT and is skipped if present.  usage: mini_v2v_replay.py SRC TGT SEED OUT_DIR"""
import sys, os, json, time
import numpy as np, torch, torch.nn.functional as F
from scipy.linalg import orthogonal_procrustes
from scipy.optimize import quadratic_assignment
from sklearn.cluster import KMeans
torch.set_num_threads(1)
SRC, TGT, SEED, OUT = sys.argv[1], sys.argv[2], int(sys.argv[3]), sys.argv[4]
os.makedirs(OUT, exist_ok=True)
EMB = os.path.expanduser('~/.cache/huggingface/prh-translate')
tag = f'{SRC}_{TGT}_s{SEED}'
log_path = f'{OUT}/{tag}.json'
log = json.load(open(log_path)) if os.path.exists(log_path) else {'src': SRC, 'tgt': TGT, 'seed': SEED}
def save(): json.dump(log, open(log_path, 'w'), indent=1)
torch.manual_seed(SEED); np.random.seed(SEED)
def tensor(x): return torch.tensor(x).float()
def N(X): return F.normalize(X, dim=-1)
def cos_sim_matrix(X, Y): return N(X) @ N(Y).T
def sim(X, Y):
    X, Y = tensor(X), tensor(Y)
    H = torch.eye(len(X)) - (1/len(X)) * torch.ones((len(X), len(X)))
    return H @ X @ Y.T @ H
def procrustes(X, Y): return tensor(orthogonal_procrustes(X.numpy(), Y.numpy())[0])
def eval_all(X_eval, Y_eval, W):
    S = cos_sim_matrix(X_eval @ W, Y_eval)                    # rows: translated sources, cols: targets (notebook cell 22)
    true = S.diagonal().unsqueeze(1)
    rank = (S > true).sum(1).float() + 1                      # 1-indexed rank of true target
    return {'cos': round(torch.cosine_similarity(X_eval @ W, Y_eval, dim=-1).mean().item(), 4),
            'top1': round((rank == 1).float().mean().item(), 4), 'mean_rank': round(rank.mean().item(), 3)}
A = torch.load(f'{EMB}/{SRC}.pt', map_location='cpu', weights_only=True).float()
B = torch.load(f'{EMB}/{TGT}.pt', map_location='cpu', weights_only=True).float()
n = len(A) - 8192
mA, mB = A[:n].mean(0), B[:n].mean(0)
X_train, X_eval = N(A[:n // 2] - mA), N(A[n:] - mA)
Y_train, Y_eval = N(B[n // 2:n] - mB), N(B[n:] - mB)
Y_pair_train = N(B[:n // 2] - mB)                             # oracle only: same texts as X_train
del A, B
log['sizes'] = {'train_src': len(X_train), 'train_tgt': len(Y_train), 'eval': len(X_eval)}
if 'baselines' not in log:
    log['baselines'] = {'identity': eval_all(X_eval, Y_eval, torch.eye(X_eval.shape[1])) if X_eval.shape[1] == Y_eval.shape[1] else None,
                        'oracle_procrustes_paired': eval_all(X_eval, Y_eval, procrustes(X_train, Y_pair_train))}
    save()
del Y_pair_train
# Step 1 (cells 6-8): 30 x [KMeans(20) on 10k subsamples + best-of-30 2-opt QAP]
cpath = f'{OUT}/{tag}_centers.pt'
if not os.path.exists(cpath):
    t = time.time(); c1s, c2s = [], []
    for i in range(30):
        Xs, Ys = X_train[torch.randperm(len(X_train))[:10_000]], Y_train[torch.randperm(len(Y_train))[:10_000]]
        k1 = KMeans(n_clusters=20, random_state=SEED * 1000 + i).fit(Xs.numpy())
        k2 = KMeans(n_clusters=20, random_state=SEED * 1000 + 500 + i).fit(Ys.numpy())
        c1, c2 = k1.cluster_centers_, k2.cluster_centers_
        K1, K2 = sim(c1, c1).numpy(), sim(c2, c2).numpy()
        quad = None
        for r in range(30):
            q = quadratic_assignment(K1, K2, method='2opt', options={'P0': 'randomized', 'maximize': True, 'rng': SEED * 100000 + i * 100 + r})
            if quad is None or quad.fun < q.fun: quad = q
        c1s.append(tensor(c1)); c2s.append(tensor(c2[quad.col_ind]))
    torch.save({'c1': torch.cat(c1s), 'c2': torch.cat(c2s)}, cpath); log['t_anchor_s'] = round(time.time() - t, 1); save()
C = torch.load(cpath, weights_only=True)
# Step 1b-2 (cells 9-13): relative reps, top-50 neighbours (chunked), mean, Procrustes
if 'initial' not in log:
    t = time.time()
    sim1, sim2 = N(cos_sim_matrix(X_train, C['c1'])), N(cos_sim_matrix(Y_train, C['c2']))
    Y_matched = torch.empty_like(X_train)
    for s in range(0, len(sim1), 2000):
        top = (sim1[s:s + 2000] @ sim2.T).topk(dim=-1, k=50).indices
        Y_matched[s:s + 2000] = Y_train[top].mean(1)
    W = procrustes(X_train, Y_matched); torch.save(W, f'{OUT}/{tag}_W0.pt')
    log['initial'] = eval_all(X_eval, Y_eval, W); log['t_initial_s'] = round(time.time() - t, 1); save()
W = torch.load(f'{OUT}/{tag}_W0.pt', weights_only=True)
# Refine-1 (cell 17): 100 iters, 1000 samples, k=50, W = 0.5 W + 0.5 W_new
if 'refine1' not in log:
    t = time.time(); traj = []
    for it in range(100):
        sp = X_train[torch.randperm(len(X_train))[:1000]]
        nb = cos_sim_matrix(sp @ W, Y_train).topk(dim=-1, k=50).indices
        W = 0.5 * W + 0.5 * procrustes(sp, Y_train[nb].mean(1))
        if it % 10 == 9: traj.append([it + 1, eval_all(X_eval, Y_eval, W)['top1']])
    torch.save(W, f'{OUT}/{tag}_W1.pt')
    sv = torch.linalg.svdvals(W)
    log['refine1'] = eval_all(X_eval, Y_eval, W); log['refine1_top1_traj'] = traj
    log['refine1_W_singular_values_min_max'] = [round(sv.min().item(), 4), round(sv.max().item(), 4)]
    log['t_refine1_s'] = round(time.time() - t, 1); save()
W = torch.load(f'{OUT}/{tag}_W1.pt', weights_only=True)
# Refine-2 (cell 19): KMeans(500) on X, KMeans(500, init=centers1 @ W) on Y, Procrustes on centroids, average
if 'refine2' not in log:
    t = time.time()
    k1 = KMeans(n_clusters=500, random_state=SEED).fit(X_train.numpy()); c1 = tensor(k1.cluster_centers_)
    k2 = KMeans(n_clusters=500, init=(c1 @ W).numpy(), n_init=1).fit(Y_train.numpy()); c2 = tensor(k2.cluster_centers_)
    W = 0.5 * W + 0.5 * procrustes(c1, c2); torch.save(W, f'{OUT}/{tag}_W2.pt')
    sv = torch.linalg.svdvals(W)
    log['refine2'] = eval_all(X_eval, Y_eval, W)
    log['refine2_W_singular_values_min_max'] = [round(sv.min().item(), 4), round(sv.max().item(), 4)]
    log['t_refine2_s'] = round(time.time() - t, 1); save()
print(json.dumps(log, indent=1))
