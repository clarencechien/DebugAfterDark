"""統計語助詞（嗯、呃、痾，稿子沒寫、語音自己加的）和小錯誤（兩套辨識都聽成同一個錯的字），找離群的集和段落。只給數字，不擋交稿。
usage: slips.py <episode 資料夾，要有 qa/stt_check.json> [...]
離群：集＝每千字次數高於中位數 + 3 個標準差（用 MAD 估）；段＝次數高到平常幾乎不會發生（Poisson p < 0.002）。"""
import json,math,os,re,sys
import numpy as np
FILL=re.compile('[嗯呃痾]')
def tail(k,m): return 1-sum(math.exp(-m)*m**i/math.factorial(i) for i in range(k))
def episode(d):
    out=[]; S={s['id']:re.sub('<[^>]+>','',s['text']) for s in json.load(open(d+'/script.json'))['segments']}
    for s in json.load(open(d+'/qa/stt_check.json'))['segments']:
        t=S.get(s['id'],''); g=s.get('gemini_text') or ''
        fl=[(m.group(),g[max(0,m.start()-8):m.end()+8]) for m in FILL.finditer(g)]; extra=max(0,len(fl)-len(FILL.findall(t)))
        err=[(f.get('script'),f.get('heard'),f.get('episode_time')) for f in s['flagged'] if f.get('by')=='both' and f.get('whisper_heard')==f.get('gemini_heard')]
        out.append(dict(id=s['id'],n=len(re.findall(r'[\w]',t)),fill=extra,err=len(err),fl=fl,errs=err))
    return out
def main():
    R={os.path.basename(os.path.normpath(d)) if 'repo-episode' not in d else d.split('/')[-3]:episode(d) for d in sys.argv[1:]}
    for key,name in(('fill','語助詞'),('err','小錯誤')):
        rate={e:sum(s[key] for s in v)/sum(s['n'] for s in v)*1000 for e,v in R.items()}
        x=np.array(list(rate.values())); med=np.median(x); mad=1.4826*np.median(abs(x-med)); lim=med+3*mad
        base=sum(s[key] for v in R.values() for s in v)/sum(s['n'] for v in R.values() for s in v)
        print(f'## {name}：每千字中位數 {med:.2f}，離群線 {lim:.2f}')
        for e,v in R.items(): print(f"{e[:22]:22s} {sum(s[key] for s in v):3d} 次  每千字 {rate[e]:.2f}{'  ← 離群' if rate[e]>lim else ''}")
        for e,v in R.items():
            for s in v:
                if s[key]>=2 and tail(s[key],base*s['n'])<.002: print('段落離群',e[:6],s['id'],s[key],'次',s['fl'] if key=='fill' else s['errs'])
if __name__=='__main__': main()
