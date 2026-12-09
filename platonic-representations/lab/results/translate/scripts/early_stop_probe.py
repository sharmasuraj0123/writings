# Re-creates the val_res key names produced by vec2vec train.py:529-547 + eval_utils.create_heatmap
# and runs the pinned EarlyStopper logic (eval_utils.py:380-399, train.py:551-559) on them.
import warnings, numpy as np
sup, unsup, k, tkb = 'gtr', 'gte', 16, 4
heat = {}
for s, t in [(unsup, sup), (sup, unsup)]:   # create_heatmap(translator, ins, cfg.sup_emb, cfg.unsup_emb,...) -> tgt=sup? keys use src_tgt
    for name in [f'{s}_{t}_top_1_acc', f'{s}_{t}_top_{k}_acc', f'{s}_{t}_rank', f'{s}_{t}_rank_var',
                 f'{s}_{t}_heatmap_top_1_acc', f'{s}_{t}_heatmap_top_{k}_acc']:
        heat[name] = 1.0
val_res = {f'val/rec_{f}_cos': 0.9 for f in (sup, unsup)}
for tf, f in [(sup, unsup), (unsup, sup)]:
    for m in ['mse', 'cos', 'std', 'vsp', 'cos_var', 'vsp_var', 'cos_se', 'vsp_se']:
        val_res[f'val/{f}_{tf}_{m}'] = 0.5
for kk in heat:
    val_res[f'val/{kk} (avg. {tkb} batches)'] = heat[kk]
matched = [kk for kk in val_res if 'top_rank' in kk]
print('keys:', len(val_res), 'keys containing top_rank:', matched)
class EarlyStopper:
    def __init__(self, patience=1, min_delta=0, increase=True):
        self.patience, self.min_delta, self.counter = patience, min_delta, 0
        self.opt_val = float('-inf') if increase else float('inf'); self.increase = increase
    def early_stop(self, val):
        if self.increase and val > (self.opt_val + self.min_delta): self.opt_val = val; self.counter = 0
        elif not self.increase and val < (self.opt_val - self.min_delta): self.opt_val = val; self.counter = 0
        else:
            self.counter += 1
            if self.counter >= self.patience: return True
        return False
es = EarlyStopper(patience=20, min_delta=0.0, increase=False)
saves = 0
with warnings.catch_warnings():
    warnings.simplefilter('ignore')
    for epoch in range(1000):
        if epoch >= 80:
            score = np.mean([v for kk, v in val_res.items() if 'top_rank' in kk])
            if es.early_stop(score):
                print('score', score, '-> early stop at epoch', epoch); break
            if es.counter == 0 and score < es.opt_val: saves += 1
print('best-model saves via save_everything:', saves)
