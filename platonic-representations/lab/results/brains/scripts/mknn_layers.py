# Mutual-kNN (platonic-rep/metrics.py, unmodified) between donor and recipient subject-token keys, every layer pair,
# on the TRAIN split used by swap_transfer.py. usage: python -I mknn_layers.py <donor.npz> <recipient.npz> <outdir>
import sys, os, json, types, numpy as np, torch
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
torch.set_num_threads(1)
ta = types.ModuleType('torchaudio'); taf = types.ModuleType('torchaudio.functional'); ta.functional = taf
sys.modules['torchaudio'] = ta; sys.modules['torchaudio.functional'] = taf
sys.path.insert(0, os.path.expanduser('~/prh-ref/src/platonic-rep'))
import metrics
dn, rn, outdir = sys.argv[1:4]
D, R = np.load(dn), np.load(rn)
ok = (D['pred'] == D['ansid']) & (R['pred'] == R['ansid'])
rng = np.random.default_rng(0); idx = np.where(ok)[0]; rng.shuffle(idx); TR = np.sort(idx[:int(0.6 * len(idx))])
A = torch.from_numpy(D['keys'][TR].astype(np.float32)); B = torch.from_numpy(R['keys'][TR].astype(np.float32))
nA, nB = A.shape[1], B.shape[1]; M = np.zeros((nA, nB))
for a in range(nA):
    for b in range(nB):
        M[a, b] = metrics.AlignmentMetrics.mutual_knn(torch.nn.functional.normalize(A[:, a], dim=-1),
                                                      torch.nn.functional.normalize(B[:, b], dim=-1), topk=10)
a, b = np.unravel_index(M.argmax(), M.shape)
json.dump(dict(argmax=[int(a), int(b)], max=float(M.max()), n_train=len(TR), k=10, matrix=M.round(4).tolist(),
               best_lB_per_lA=[int(x) for x in M.argmax(1)]), open(f'{outdir}/mknn.json', 'w'))
print('mknn argmax (lA,lB)=', (int(a), int(b)), 'score', M.max().round(3), 'nA,nB', nA, nB)
print('row-wise argmax lB:', M.argmax(1).tolist())
