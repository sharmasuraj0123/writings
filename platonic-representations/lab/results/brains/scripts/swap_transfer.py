# Mini "Plato's Key" check on CPU: rotate donor subject-token keys into a recipient LLM and swap them in.
# Mirrors the blog's recipe (orthogonal Procrustes + one global scale, closed form, fitted on facts both models
# recall; swap at the last subject token; success = recipient's top-1 next token is the donor fact's answer),
# but tiny: 2 models, 2 relations, ~200 hand-written facts, rotation fitted in a PCA subspace (n_train << width).
# usage: python -I swap_transfer.py <donor.npz> <recipient.npz> <recipient_hf_id> <outdir> [budget_s]
import sys, os, json, time, types, numpy as np, torch
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from facts import all_facts
torch.set_num_threads(1)
_orf = torch.library.register_fake
torch.library.register_fake = lambda op, *a, **k: ((lambda f: f) if not a else a[0]) if isinstance(op, str) and op.startswith('torchvision::') else _orf(op, *a, **k)
dn, rn, rid, outdir = sys.argv[1:5]; budget = float(sys.argv[5]) if len(sys.argv) > 5 else 480
os.makedirs(outdir, exist_ok=True); t0 = time.time()
D, R = np.load(dn), np.load(rn); facts = all_facts(); N = len(facts)
KA, KB = D['keys'].astype(np.float32), R['keys'].astype(np.float32)
ok = (D['pred'] == D['ansid']) & (R['pred'] == R['ansid'])
rng = np.random.default_rng(0)
# split by subject (facts are unique subjects within a relation)
idx = np.where(ok)[0]; rng.shuffle(idx)
ntr = int(0.6 * len(idx)); nva = int(0.15 * len(idx))
TR, VA, TE = np.sort(idx[:ntr]), np.sort(idx[ntr:ntr + nva]), np.sort(idx[ntr + nva:])
json.dump(dict(n_both_recall=int(ok.sum()), n_facts=N, n_train=len(TR), n_val=len(VA), n_test=len(TE)), open(f'{outdir}/split.json', 'w'))

def pairs(S):
    """recipient fact i gets donor subject j: same relation, different answer first-token (in recipient vocab)."""
    out = []
    for i in S:
        cands = [j for j in S if j != i and facts[j]['rel'] == facts[i]['rel'] and R['ansid'][j] != R['ansid'][i]]
        out.append((i, cands[rng.integers(len(cands))]))
    return out

def fit_map(lA, lB, k, mode='procrustes'):
    A, B = KA[TR, lA], KB[TR, lB]
    if mode == 'shuffled': B = B[rng.permutation(len(B))]
    mA, mB = A.mean(0), B.mean(0); Ac, Bc = A - mA, B - mB
    s = np.linalg.norm(Bc) / np.linalg.norm(Ac)
    PA = np.linalg.svd(Ac, full_matrices=False)[2][:k]   # k x dA
    PB = np.linalg.svd(Bc, full_matrices=False)[2][:k]   # k x dB
    a, b = Ac @ PA.T, Bc @ PB.T                           # n x k
    if mode == 'random':
        Rk = np.linalg.qr(rng.standard_normal((k, k)))[0]
    else:
        U, _, Vt = np.linalg.svd(b.T @ a); Rk = U @ Vt     # maps a-coords to b-coords
    return lambda z: mB + s * (PB.T @ (Rk @ (PA @ (z - mA))))

from transformers import AutoTokenizer, AutoModelForCausalLM
tok = AutoTokenizer.from_pretrained(rid); tok.padding_side = 'left'
if tok.pad_token is None: tok.pad_token = tok.eos_token
model = AutoModelForCausalLM.from_pretrained(rid, dtype=torch.float32).eval()
layers = model.model.layers if hasattr(model, 'model') else model.gpt_neox.layers
_cur = {}
def hook(mod, inp, out):
    h = out[0] if isinstance(out, tuple) else out
    for b, (p, v) in enumerate(zip(_cur['pos'], _cur['vec'])):
        h[b, p] = torch.from_numpy(v).to(h.dtype)
    return out

def run_swaps(P, lB, vec_fn):
    """P: list of (i, j). Swap vec_fn(j) into recipient prompt i at layer lB (hidden_states index), return hit rate."""
    if not P: return None
    top = []
    for c in range(0, len(P), 15):   # small batches; only last-position logits (full logits over 152k vocab blew the RSS cap)
        Pc = P[c:c + 15]
        enc = tok([facts[i]['prompt'] for i, _ in Pc], return_tensors='pt', padding=True)
        L = enc['input_ids'].shape[1]
        pos = [int(R['pos'][i] + (L - enc['attention_mask'][b].sum())) for b, (i, _) in enumerate(Pc)]
        _cur.update(pos=pos, vec=[vec_fn(j) for _, j in Pc])
        h = layers[lB - 1].register_forward_hook(hook)
        with torch.no_grad():
            hs = model.model(**enc).last_hidden_state[:, -1]
            top += model.lm_head(hs).argmax(-1).tolist()
        h.remove()
    top = np.array(top)
    hit = np.array([top[b] == R['ansid'][j] for b, (_, j) in enumerate(P)])
    own = np.array([top[b] == R['ansid'][i] for b, (i, _) in enumerate(P)])
    return dict(transfer=float(hit.mean()), kept_own=float(own.mean()), n=len(P))

K = min(len(TR) - 1, 96)
PV, PT = pairs(VA), pairs(TE)
grid = [2, 4, 6, 8, 10, 12, 14, 16]
gfile = f'{outdir}/val_grid.jsonl'
done = set()
if os.path.exists(gfile):
    for l in open(gfile): r = json.loads(l); done.add((r['lA'], r['lB']))
# self-swap ceiling per recipient layer (val), then the rotation grid; resumable, time-budgeted
for lB in grid:
    for lA in grid:
        if (lA, lB) in done: continue
        if time.time() - t0 > budget: print('budget hit; rerun to resume'); sys.exit(3)
        f = fit_map(lA, lB, K)
        r = run_swaps(PV, lB, lambda j: f(KA[j, lA]))
        r.update(lA=lA, lB=lB, k=K); open(gfile, 'a').write(json.dumps(r) + '\n'); done.add((lA, lB))
print('grid complete', time.time() - t0)
# final: pick best val pair, evaluate on test with controls; also mKNN-selected pair
tfile = f'{outdir}/test.json'
if os.path.exists(tfile): print('test exists'); sys.exit(0)
G = [json.loads(l) for l in open(gfile)]
best = max(G, key=lambda r: r['transfer']); lA, lB = best['lA'], best['lB']
res = dict(best_val=best)
res['rotation'] = run_swaps(PT, lB, lambda j, f=fit_map(lA, lB, K): f(KA[j, lA]))
res['self_swap'] = run_swaps(PT, lB, lambda j: KB[j, lB])
res['random_rotation'] = run_swaps(PT, lB, lambda j, f=fit_map(lA, lB, K, 'random'): f(KA[j, lA]))
res['shuffled_procrustes'] = run_swaps(PT, lB, lambda j, f=fit_map(lA, lB, K, 'shuffled'): f(KA[j, lA]))
res['rotation_k32'] = run_swaps(PT, lB, lambda j, f=fit_map(lA, lB, 32): f(KA[j, lA]))
res['rotation_k16'] = run_swaps(PT, lB, lambda j, f=fit_map(lA, lB, 16): f(KA[j, lA]))
mk = json.load(open(f'{outdir}/mknn.json')) if os.path.exists(f'{outdir}/mknn.json') else None
if mk:
    a, b = mk['argmax']
    if b >= 1 and b < len(layers):
        res['mknn_pair'] = dict(lA=a, lB=b, val=run_swaps(PV, b, lambda j, f=fit_map(a, b, K): f(KA[j, a])),
                                test=run_swaps(PT, b, lambda j, f=fit_map(a, b, K): f(KA[j, a])))
json.dump(res, open(tfile, 'w'), indent=1); print(json.dumps(res, indent=1)); print('wall', time.time() - t0)
