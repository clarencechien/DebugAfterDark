"""word islands: speech chunk <=0.7 s with a dead gap (<-45 dB re speech level, 0.08-0.45 s) on BOTH sides = sounds pasted in."""
import glob,numpy as np,soundfile as sf,json,re,sys
def isl(f,hi=.7):
    x,sr=sf.read(f); h=int(.01*sr); r=np.sqrt((x[:len(x)//h*h].reshape(-1,h)**2).mean(1)+1e-14); d=20*np.log10(r); d-=np.percentile(d,90)
    q=d<-32; ch=[];i=0;n=len(q); runs=[]
    while i<n:
        j=i
        while j<n and q[j]==q[i]: j+=1
        runs.append((bool(q[i]),i,j)); i=j
    m=[]                      # ignore silences <0.08 s
    for s,a,b in runs:
        s=s and (b-a)>=8
        if m and m[-1][0]==s: m[-1][2]=b
        else: m.append([s,a,b])
    out=[]
    for k in range(1,len(m)-1):
        s,a,b=m[k]
        if not s and b-a<=hi*100 and b-a>=12:
            g1=m[k-1][2]-m[k-1][1]; g2=m[k+1][2]-m[k+1][1]
            if g1<=45 and g2<=45: out.append((a/100,(b-a)/100,g1/100,g2/100))
    gaps=sum(1 for s,a,b in m if s and b-a<=45)
    return out,len(x)/sr,gaps
if __name__=='__main__':
    for g in sys.argv[1:]:
        tot=t=gp=0
        for f in sorted(glob.glob(g)):
            if g.endswith('s??_*.wav') and 'take' in f: continue
            o,l,p=isl(f); tot+=len(o);t+=l;gp+=p; print(f.split('/')[-1][:-4],len(o),'gaps/min %.0f'%(p/l*60),[(a) for a,_,_,_ in o])
        print('==',g[-60:],'islands/min %.2f'%(tot/t*60),'short gaps/min %.1f'%(gp/t*60))
