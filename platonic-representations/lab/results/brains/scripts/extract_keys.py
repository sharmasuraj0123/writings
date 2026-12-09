# Extract last-subject-token hidden states (all layers) + next-token recall for each fact. One model per run.
# usage: python -I extract_keys.py <hf_model_id> <out.npz>
import sys, os, numpy as np, torch
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from facts import all_facts
from transformers import AutoTokenizer, AutoModelForCausalLM
torch.set_num_threads(1)
# torchvision 0.29.2 in the venv fails to register fake kernels on torch 2.15 (same workaround as lab/scripts/lab_common.py)
_orf = torch.library.register_fake
torch.library.register_fake = lambda op, *a, **k: ((lambda f: f) if not a else a[0]) if isinstance(op, str) and op.startswith('torchvision::') else _orf(op, *a, **k)
mid, out = sys.argv[1], sys.argv[2]
if os.path.exists(out): print('exists, skip', out); sys.exit(0)
tok = AutoTokenizer.from_pretrained(mid)
model = AutoModelForCausalLM.from_pretrained(mid, dtype=torch.float32); model.eval()
facts = all_facts()
keys, pred, ansid, pos_l = [], [], [], []
with torch.no_grad():
    for f in facts:
        p = f['prompt']; enc = tok(p, return_offsets_mapping=True, return_tensors='pt')
        end = p.rfind(f['subj']) + len(f['subj'])
        offs = enc['offset_mapping'][0].tolist()
        pos = max(i for i,(a,b) in enumerate(offs) if a < end)   # last token overlapping the subject
        o = model(input_ids=enc['input_ids'], output_hidden_states=True)
        keys.append(torch.stack([h[0, pos] for h in o.hidden_states]).half().numpy())
        pred.append(int(o.logits[0, -1].argmax()))
        ansid.append(tok(' ' + f['ans'], add_special_tokens=False)['input_ids'][0]); pos_l.append(pos)
keys = np.stack(keys); pred = np.array(pred); ansid = np.array(ansid)
np.savez(out, keys=keys, pred=pred, ansid=ansid, pos=np.array(pos_l))
rec = pred == ansid
print(mid, 'keys', keys.shape, 'recall', rec.sum(), '/', len(rec), 'capital', rec[:118].sum(), 'city', rec[118:].sum())
