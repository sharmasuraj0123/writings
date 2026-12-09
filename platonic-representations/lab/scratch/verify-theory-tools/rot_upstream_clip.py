# Verifier check: F128 with the upstream remove_outliers (mean of per-row 0.95 quantiles), metrics.mutual_knn semantics.
import sys, json, numpy as np, torch
torch.set_num_threads(1)
FE=sys.argv[1]
def load(p,l): return torch.load(p)["feats"][:,l,:].float()
def rm(f,q=0.95): qv=torch.quantile(f.abs().flatten(start_dim=1),q,dim=1).mean(); return f.clamp(-qv,qv)
def prep(f): f=rm(f); return torch.nn.functional.normalize(f,dim=-1)
def knn(f,k=10): return (f@f.T).fill_diagonal_(-1e8).argsort(dim=1,descending=True)[:,:k]
def mknn(a,b,k=10):
    A,B=knn(a,k),knn(b,k); n=len(a); ma=torch.zeros(n,n); mb=torch.zeros(n,n); r=torch.arange(n).unsqueeze(1); ma[r,A]=1; mb[r,B]=1
    return ((ma*mb).sum(1)/k).mean().item()
g=torch.Generator().manual_seed(123); out={}
for name,p,l in [("vit",f"{FE}/vision/vit_base_patch16_224.augreg_in21k.pt",11),("pythia",f"{FE}/lang/EleutherAI_pythia-410m.pt",12)]:
    X=load(p,l); d=X.shape[1]; vals=[]
    for r in range(3):
        Q,_=torch.linalg.qr(torch.randn(d,d,generator=g)); vals.append(mknn(prep(X),prep(X@Q)))
    out[name]=vals; print(name,X.shape,vals,flush=True)
json.dump(out,open(sys.argv[2],'w'))
