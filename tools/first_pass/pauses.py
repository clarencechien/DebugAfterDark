"""pauses of one take: silences >=0.18 s (merging breaths/blips <0.25 s between two silences); capping of long ones.
python3 pauses.py cap in.wav out.wav   -> pauses >1.2 s shortened to 1.0 s, 10 ms crossfade"""
import numpy as np,soundfile as sf,sys
def runs(x,sr):
    h=int(.01*sr);d=20*np.log10(np.sqrt((x[:len(x)//h*h].reshape(-1,h)**2).mean(1))+1e-7);d-=np.percentile(d,90);q=d<-32;o=[];i=0;n=len(q)
    while i<n:
        j=i
        while j<n and q[j]==q[i]: j+=1
        if q[i]: o.append([i,j])
        i=j
    o=[r for r in o if r[1]-r[0]>=5]; m=[]
    for r in o:
        if m and r[0]-m[-1][1]<25 and d[m[-1][1]:r[0]].max()<-20: m[-1][1]=r[1]
        else: m.append(r)
    return [(a*.01,b*.01) for a,b in m if b-a>=18 and a>0 and b<n]
def cap(src,dst,over=1.2,to=1.0):
    x,sr=sf.read(src);out=[];p=0;cut=0;xf=int(.01*sr);n=0
    for a,b in runs(x,sr):
        d=b-a; new=to if d>over else d
        if d-new<.05: continue
        s=int((a+new/2)*sr); e=int((b-new/2)*sr); seg=x[p:s].copy()
        out.append((seg,)); p=e; cut+=d-new; n+=1
    out.append((x[p:].copy(),)); y=out[0][0]
    for (s,) in out[1:]:
        r=np.linspace(0,1,xf); y=np.concatenate([y[:-xf],y[-xf:]*(1-r)+s[:xf]*r,s[xf:]])
    sf.write(dst,y,sr,subtype='PCM_16'); return n,round(cut,1)
if __name__=='__main__': print(cap(sys.argv[2],sys.argv[3]))
