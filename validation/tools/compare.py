"""compare.py EXP.csv COLUMN LABEL=FDS_devc.csv ... -> table + PNG. EXP has 2 header rows (units, names)."""
import sys, numpy as np, csv
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
def load(path, skip, col):
    rows=list(csv.reader(open(path)))
    names=[c.strip().strip('"') for c in rows[skip-1]]
    i=names.index(col)
    a=np.array([[float(r[0]),float(r[i])] for r in rows[skip:] if r and r[0].strip()])
    return a[:,0],a[:,1]
exp,col=sys.argv[1],sys.argv[2]
te,ye=load(exp,2,col)
plt.figure(figsize=(7,4)); plt.plot(te,ye,'k.',label='experiment')
res={}
for arg in sys.argv[3:]:
    lab,p=arg.split('=',1); t,y=load(p,2,col); res[lab]=(t,y); plt.plot(t,y,label=lab)
    yi=np.interp(te,t,y); m=te<=t.max()
    print(f"{lab:8s} peak={y.max():8.3f} (exp {ye.max():8.3f})  mean|err|={np.mean(abs(yi[m]-ye[m])):.3f}  rms={np.sqrt(np.mean((yi[m]-ye[m])**2)):.3f}")
labs=list(res)
if len(labs)==2:
    (t1,y1),(t2,y2)=res[labs[0]],res[labs[1]]
    n=min(len(y1),len(y2)); print("max |diff| between",labs, np.max(abs(y1[:n]-y2[:n])) if len(t1)==len(t2) else "grids differ")
plt.xlabel('s'); plt.ylabel(col); plt.legend(); plt.grid(alpha=.3); plt.savefig(sys.argv[1].rsplit('.',1)[0]+f'_{col}.png',dpi=110)
