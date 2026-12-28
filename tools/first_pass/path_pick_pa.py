"""Pick one take per segment jointly (DP over adjacent voice similarity, pitch, pace, brightness, ASR, clarity, vowel brightness, pauses).
usage: path_pick_pa.py <segdir> <ban, e.g. s14:2,s03:1 or ''> <script.json>"""
import json,glob,os,sys,numpy as np,soundfile as sf,warnings
from concurrent.futures import ThreadPoolExecutor
warnings.filterwarnings('ignore')
from scipy.signal import welch, resample_poly
D=sys.argv[1]; BAN=set(sys.argv[2].split(',')) if len(sys.argv)>2 else set()
C=D+'/emb_cache.json'; cache=json.load(open(C)) if os.path.exists(C) else {}
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__))); import isl,pauses,clarity,re,vowel,gate,low,d1,hiss
TXT={s['id']:s['text'] for s in json.load(open(sys.argv[3]))['segments']}
L=json.load(open(D+'/select_log.json'))['segments']
if any('centroid' not in t for s in L for t in s['takes']): sys.exit('select_log.json 沒有 centroid：先用 --consistency 重跑 tools/select_takes.py')
def feat(f):
    k=f"pa4:{f}:{os.path.getmtime(D+'/'+f)}"
    if k in cache: return k,cache[k]
    x,sr=sf.read(D+'/'+f)
    fr,p=welch(x,sr,nperseg=2048); b=lambda a,c:p[(fr>=a)&(fr<c)].sum()
    return k,dict(e=d1.embed(vowel.load(D+'/'+f),gate.push(TGT-M[f]),M[f]).tolist(),cl=10*np.log10(b(2500,6000)/b(300,2500)))
fs=[t['file'] for s in L for t in s['takes']]; M={t['file']:t['affect']['f0_median_hz'] for s in L for t in s['takes']}; TGT=float(np.median(list(M.values())))
with ThreadPoolExecutor(3) as ex: res=dict(zip(fs,ex.map(feat,fs)))
cache={k:v for k,v in res.values()}; json.dump(cache,open(C,'w'))
F={f:v for f,(k,v) in res.items()}
I={}
for f in fs:
    o,l,g=isl.isl(D+'/'+f); I[f]=len(o)/l*60
CL={};EX={};VB={};LONG={};LOW={};HI={}; F0M=float(np.median(list(M.values())))
for s in L:
    pn=len(re.findall('[，。？！、]|<short',TXT[s['id']]))
    for t in s['takes']:
        x,sr=sf.read(D+'/'+t['file']); r=pauses.runs(x,sr); LONG[t['file']]=sum(b-a-1.0 for a,b in r if b-a>1.2); CL[t['file']]=float(clarity.m(clarity.rd(D+'/'+t['file']))['clar']); y=vowel.load(D+'/'+t['file']); VB[t['file']]=vowel.vb(y)[1]; LOW[t['file']]=low.share(y,gate.push(F0M-M[t['file']])); HI[t['file']]=hiss.hiss(y); EX[t['file']]=max(0,len(r)-pn*.85), round(sum(max(0,b-a-.75) for a,b in r),1)
for b in BAN:
    if b and not re.fullmatch(r's\d\d:\d+',b): sys.exit(f'ban 格式是 s14:2，看不懂 {b}')
T=[[t for t in s['takes'] if f"{s['id'][:3]}:{t['file'].split('take')[1].split('.')[0]}" not in BAN] for s in L]
for s,ts in zip(L,T):
    k=gate.syllables(TXT[s['id']])
    for t in ts: t['syl']=k/(sf.info(D+'/'+t['file']).duration-LONG[t['file']])  # 語速照 pauses.py cap 之後的長度算
allm=np.mean([F[t['file']]['e'] for s in T for t in s],0); allm/=np.linalg.norm(allm)
f0=np.median([t['affect']['f0_median_hz'] for s in T for t in s]); br=np.median([t['centroid'] for s in T for t in s]); cp=np.median([t['syl'] for s in T for t in s])
HM={t['file']:float(np.median([HI[u['file']] for u in s['takes']])) for s in L for t in s['takes']}  # 同一段稿子的 take 互相比：尖音多少跟稿子用字有關
def node(t):
    a=F[t['file']]; m=t['affect']['f0_median_hz']
    return .8*max(0,d1.z(a['e'])-1)+ .4*max(0,LOW[t['file']]-9)+ 1.3*max(0,-20-VB[t['file']])+ 1.3*max(0,VB[t['file']]+18.3)+ 1.0*max(0,-11.5-CL[t['file']])+.8*max(0,CL[t['file']]+9)+.25*EX[t['file']][0]+.15*EX[t['file']][1]+ .06*I[t['file']]+ 60*t['cer']/3+ 80*max(0,.972-np.dot(a['e'],allm))+ 1.0*max(0,abs(m-f0)-2)+ .08*max(0,HI[t['file']]-HM[t['file']])+ max(0,abs(t['centroid']-br)-300)/500+ 40*max(0,t['jitter']-.22)+ 20*max(0,abs(t["syl"]/cp-1)-.07)+ .5*max(0,-24-a['cl'])+(.4 if t['affect_flag'] else 0)
def edge(a,b):
    s=np.dot(F[a['file']]['e'],F[b['file']]['e']); return 45*max(0,.96-s)+max(0,abs(a['centroid']-b['centroid'])-200)/350+25*max(0,abs(a['syl']/b['syl']-1)-.07)+.08*(df:=abs(a['affect']['f0_median_hz']-b['affect']['f0_median_hz']))+.3*max(0,df-4)
c=[node(t) for t in T[0]]; bk=[]
for i in range(1,len(T)):
    n=[];q=[]
    for t in T[i]:
        o=[c[j]+edge(p,t) for j,p in enumerate(T[i-1])]; j=int(np.argmin(o)); n.append(o[j]+node(t)); q.append(j)
    c=n;bk.append(q)
j=int(np.argmin(c)); P=[j]
for q in bk[::-1]: j=q[j];P.append(j)
P=P[::-1]
print('median f0 %.1f bright %d syl/s %.2f'%(f0,br,cp)); prev=None
for s,ts,j in zip(L,T,P):
    t=ts[j]; a=F[t['file']]
    print(f"{t['file'][:-4]:24s} was {s['chosen'].split('.')[1]} cer {t['cer']:.3f} jit {t['jitter']:.3f} syl/s {t['syl']:.2f} f0 {t['affect']['f0_median_hz']} rng {t['affect']['f0_range_st']} br {t['centroid']} cl {a['cl']:.1f} sim {np.dot(a['e'],allm):.3f} adj {np.dot(F[prev]['e'],a['e']) if prev else 1:.3f} isl {I[t['file']]:.0f} pause {t['long_pauses_per_min']} VOW {VB[t['file']]:.1f} LOW {LOW[t['file']]:.0f}% D1 {d1.z(a['e']):+.1f} HISS {HI[t['file']]:.0f}/{HM[t['file']]:.0f} CLAR {CL[t['file']]:.1f} extra {EX[t['file']][0]:.0f} long {EX[t['file']][1]} {t['affect_flag']}"); prev=t['file']
print(' '.join(f"{s['id']}={t[j]['file'].split('.')[1]}" for s,t,j in zip(L,T,P)))
import sys
for s in L:
    print(s['id'],' '.join(f"{t['file'].split('take')[1].split('.')[0]}:{CL[t['file']]:.0f}/x{EX[t['file']][0]:.0f}/j{t['jitter']:.2f}/f{t['affect']['f0_median_hz']:.0f}/c{t['cer']:.3f}/s{np.dot(F[t['file']]['e'],allm):.2f}/D{d1.z(F[t['file']]['e']):.1f}" for t in s['takes']))
