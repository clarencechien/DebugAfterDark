"""chosen segments: pauses >= --min s (default 0.6) where the script has no punctuation (small whisper, word times; may be off by one character).
usage: midpause.py <segdir> <script.json> [--min 0.6] [--fix]   --fix shortens them in the chosen wav (takes stay intact)"""
import sys,re,json,glob,difflib,soundfile as sf
sys.path.insert(0,__import__('os').path.dirname(__import__('os').path.abspath(__file__)));import pauses
from concurrent.futures import ThreadPoolExecutor
from faster_whisper import WhisperModel
FIX='--fix' in sys.argv;MIN=float(sys.argv[sys.argv.index('--min')+1]) if '--min' in sys.argv else .6;D=sys.argv[1];S=json.load(open(sys.argv[2]))['segments'];m=WhisperModel('small',device='cpu',compute_type='int8',cpu_threads=2,num_workers=2)
def one(s):
    f=f"{D}/{s['id']}.wav";t=re.sub(r'<[^>]+>','，',s['text']);x,sr=sf.read(f)
    c=[];p=set()
    for ch in t:
        if re.match(r'\w',ch): c.append(ch)
        else: p.add(len(c))
    ws=[w for g in m.transcribe(f,language='zh',word_timestamps=True,initial_prompt='以下是繁體中文。')[0] for w in g.words]
    h=[];tm=[]
    for w in ws:
        q=re.findall(r'\w',w.word)
        for i,ch in enumerate(q): h.append(ch);tm.append(w.start+(w.end-w.start)*(i+.5)/len(q))
    mp={}
    for a,b,n in difflib.SequenceMatcher(None,h,c,False).get_matching_blocks():
        for k in range(n): mp[a+k]=b+k
    out=[];fix=[]
    for a,b in pauses.runs(x,sr):
        mid=(a+b)/2; i=sum(1 for z in tm if z<mid)
        # 停頓前後的字都要認得、而且在稿子裡相鄰，而且 3 個字以內沒有標點（辨識的時間會差一兩個字），才算確定位置；不確定的只列出來，--fix 不動
        # （EP96 s03「…的人說有。那你們…」後面正常的停頓就是這樣被剪短的）
        sure=i-1 in mp and i in mp and mp[i]==mp[i-1]+1 and not any(abs(mp[i]-q)<=3 for q in p)
        while i and i-1 not in mp: i-=1
        if not i: continue
        pos=mp[i-1]+1
        if not any(abs(pos-q)<=1 for q in p) and b-a>=MIN:
            keep=.25 if ''.join(c[max(0,pos-3):pos+2]).find('所以')>=0 or ''.join(c[max(0,pos-3):pos]) in('答案是',) else .13; sure and fix.append((a,b,keep)); out.append(('' if sure else '（位置不確定，自己聽）')+f"{''.join(c[max(0,pos-5):pos])}[{b-a:.2f}]{''.join(c[pos:pos+5])}")
    if FIX and fix:
        import numpy as np
        y=x[:int((fix[0][0]+fix[0][2]/2)*sr)]; xf=int(.01*sr)
        for k,(a,b,kp) in enumerate(fix):
            e=int((b-kp/2)*sr); n=int((fix[k+1][0]+fix[k+1][2]/2)*sr) if k+1<len(fix) else len(x); z=x[e:n]; r=np.linspace(0,1,xf)
            y=np.concatenate([y[:-xf],y[-xf:]*(1-r)+z[:xf]*r,z[xf:]])
        sf.write(f,y,sr,subtype='PCM_16')
    return s['id'],out
with ThreadPoolExecutor(2) as ex:
    for i,o in ex.map(one,S): print(i,len(o),' | '.join(o))
