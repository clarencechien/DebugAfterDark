"""交稿前的關卡：找出 Clarence 會退件的幾種聲音和稿子問題。FAIL 要重挑或重錄，WARN 要自己處理或在交稿時講明。
usage: gate.py <segdir> <script.json> [--mp3 final.mp3] [--pitch qa/pitch_align.json] [--script-only]
門檻來自 EP86-EP97 的回測，見同資料夾的 README.md。"""
import argparse,glob,json,os,re,sys
from concurrent.futures import ThreadPoolExecutor
import numpy as np
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import clarity,low,pauses,vowel

PITCH_DEAD=2.5
def push(d):
    """make_podcast.py --pitch-align 會推幾 Hz：離整集中位數 2.5 Hz 以內不推，超過的只推多出來的部分。"""
    return float(np.sign(d)*max(0,abs(d)-PITCH_DEAD))

LIANG=re.compile(r'(?<![的測數大流電產質重能力容用考份銷含音盡儘商衡少變總劑雨水巨定增減批海常熱當氣])量(?![化產測子體販級表])')
WHOLE_MAX=-18.5; LOW_MAX=11.5; D1_MAX=2.0
TRAPS={'矽谷':'避開這個詞','防護':'會聽成房屋，寫保護','四起':'會聽成四期，寫四件','校驗':'寫驗證','漏聽':'會聽成露天','原話':'會聽成原畫','自己架':'寫自己架設','孝親費':'會聽成校慶費','晚繳':'會聽成彎腳','自由行':'寫自助旅行','一成四':'會聽成層次，寫百分之十四'}

def syllables(text):
    """念出來的音節數。英文字母數會把有英文的段落算得太快（Hugging Face 是 4 個音節，不是 11 個字）。"""
    t=re.sub(r'<[^>]+>','',text); n=len(re.findall(r'[\u4e00-\u9fff0-9]',t))
    for w in re.findall(r'[A-Za-z]+',t): n+=len(w) if w.isupper() else max(1,len(re.findall(r'[aeiouy]+',w.lower().rstrip('e'))))
    return n

def year_flags(segs,year):
    """一月的集數最容易錯：十二月寫稿時的「今年」，播出時已經是去年。"""
    out=[]
    for s in segs:
        t=re.sub(r'<[^>]+>','，',s['text'])
        for m in re.finditer('今年|去年|明年|前年|後年',t):
            y=f"＝{year+dict(今年=0,去年=-1,明年=1,前年=-2,後年=2)[m.group()]}" if year else ''
            out.append(('年份',s['id'][:3],f'{m.group()}{y}，對嗎：…{t[max(0,m.start()-8):m.end()+12]}…'))
    return out

HAN=re.compile('^[\u4e00-\u9fff]{2,}$'); DIGIT=set('零一二三四五六七八九十百千萬億兩點')
def misheard(segs):
    """只要有一套辨識把一個詞聽成不同音的另一個詞，就列出來。EP100 的「助理」只有一套聽成「記憶力」，Clarence 聽出是念錯。
    segs：qa/stt_check.json 的 segments。同音、數字、長度差兩個字以上（多半是漏字或口氣詞）不列。"""
    from pypinyin import lazy_pinyin
    out=[]
    for s in segs:
        for f in s.get('flagged') or []:
            a=f.get('script') or ''
            H=[h for h in dict.fromkeys((f.get('whisper_heard'),f.get('gemini_heard'))) if h and HAN.match(h) and HAN.match(a)
               and abs(len(a)-len(h))<2 and not set(a+h)&DIGIT and lazy_pinyin(a)!=lazy_pinyin(h)]
            if H: out.append(('WARN',s['id'][:3],f"{f.get('episode_time') or ''} 「{a}」被聽成「{'」「'.join(H)}」（{'兩套' if f.get('by')=='both' else '只有一套'}），聽一次，真的念錯就換 take：…{f.get('context','')}…"))
    return out

def script_flags(segs):
    out=[]
    for s in segs:
        t=re.sub(r'<[^>]+>','，',s['text']); i=s['id'][:3]
        for m in LIANG.finditer(t): out.append(('FAIL',i,f'單字「量」會念成亮，寫「測量」：…{t[max(0,m.start()-6):m.end()+4]}…'))
        for k,v in TRAPS.items():
            if k in t: out.append(('WARN',i,f'「{k}」{v}'))
        if re.search(r'(^|[。？！])\s*報告',t): out.append(('WARN',i,'句首「報告」會聽成包括，寫「這份報告」'))
        for c in re.split(r'[，。？！、：；\n「」]',t):
            n=len(re.findall(r'\w',c))
            if n>=24: out.append(('WARN',i,f'{n} 個字沒有標點，斷點會隨機，加逗號或拆句：{c.strip()[:30]}'))
    return out

def main():
    p=argparse.ArgumentParser(); p.add_argument('segdir'); p.add_argument('script'); p.add_argument('--mp3'); p.add_argument('--pitch'); p.add_argument('--script-only',action='store_true'); p.add_argument('--year',type=int,help='播出年份；沒給就讀 script.json 旁邊 episode.json 的 published')
    a=p.parse_args(); segs=json.load(open(a.script))['segments']; out=script_flags(segs)
    ep=os.path.join(os.path.dirname(os.path.abspath(a.script)),'episode.json'); year=a.year
    if not year and os.path.exists(ep):
        m=re.match(r'\d{4}',str(json.load(open(ep)).get('published') or '')); year=int(m.group()) if m else None
    out+=year_flags(segs,year)
    if not a.script_only:
        stt=os.path.join(os.path.dirname(os.path.abspath(a.script)),'qa','stt_check.json')
        if os.path.exists(stt): out+=misheard(json.load(open(stt))['segments'])
        else: out.append(('WARN','聽寫','沒有 qa/stt_check.json，沒查念錯的詞；先跑 tools/stt_check.py'))
        import soundfile as sf
        log=json.load(open(a.segdir+'/select_log.json'))['segments']
        T=[next(t for t in s['takes'] if t['file']==s['chosen']) for s in log]; ids=[s['id'] for s in log]
        f0=np.array([t['affect']['f0_median_hz'] for t in T]); syl={s['id']:syllables(s['text']) for s in segs}
        shift=[x['shift_hz'] for x in json.load(open(a.pitch))['segments']] if a.pitch else [push(d) for d in np.median(f0)-f0]
        def one(k):
            i=ids[k]; f=f'{a.segdir}/{i}.wav'; x,sr=sf.read(f); y=vowel.load(f)
            return vowel.vb(y)[1],pauses.runs(x,sr),syl[i]/(len(x)/sr),low.share(y,float(shift[k]))
        with ThreadPoolExecutor(4) as ex: R=list(ex.map(one,range(len(ids))))
        cps=[r[2] for r in R]
        try:
            import d1
            Z=[d1.z(d1.embed(vowel.load(f'{a.segdir}/{i}.wav'),float(shift[k]),float(f0[k]))) for k,i in enumerate(ids)]
            for i,z in zip(ids,Z):
                if z>=D1_MAX: out.append(('WARN',i[:3],f'聲音離 D1 {z:.1f} 個標準差（{D1_MAX:.0f} 以上），跟前後段連著聽，像換了一個人才重挑'))
            out.append(('ok','D1',f'整集平均離 D1 {np.mean(Z):+.1f} 個標準差（過關的 10 集是 -0.5 到 +0.5）'))
        except ImportError as e: out.append(('WARN','D1',f'沒有量聲音離 D1 多遠：缺 {e.name}'))
        for k,(i,(vb,runs,_,lo)) in enumerate(zip(ids,R)):
            n=i[:3]
            if vb<=-22: out.append(('FAIL' if k==0 else 'WARN',n,f'母音偏悶 {vb:.1f} dB（-22 以下）'))
            if lo>=LOW_MAX: out.append(('WARN',n,f'低沉沙啞的聲音佔 {lo:.1f}%（{LOW_MAX} 以上），可能聽起來太低、不乾淨'))
            for b,e in runs:
                if e-b>=1.7: out.append(('FAIL',n,f'{b:.0f} 秒處停了 {e-b:.1f} 秒'))
            d=[cps[k]/cps[j]-1 for j in (k-1,k+1) if 0<=j<len(cps)]
            both=min(map(abs,d)) if len(d)==2 and d[0]*d[1]>0 else 0
            pace=f'比前後兩段都{"快" if d[0]>0 else "慢"} {both:.0%} 以上'
            if both>=.10 and abs(shift[k])>=2.5: out.append(('FAIL',n,f'{pace}，音高又推 {shift[k]:+.1f} Hz，會像另一個人'))
            elif both>=.085 and d[0]>0: out.append(('FAIL',n,f'{pace}，重挑或補錄'))
            elif both>=.08: out.append(('WARN',n,pace))
            elif abs(shift[k])>=3.5: out.append(('WARN',n,f'音高推了 {shift[k]:+.1f} Hz'))
    if a.mp3:
        x=vowel.load(a.mp3,3.6,45); v,c=vowel.vb(x)[1],clarity.m(x)['clar']
        out.append(('FAIL' if v<=-21 or v>=-17.5 or c<=-12.8 else 'ok','開場',f'成品前 45 秒 母音 {v:.1f} dB（-21 以下太悶、-17.5 以上太尖）、清晰度 {c:.1f} dB（要高於 -12.8）'))
        w=vowel.vb(vowel.load(a.mp3,60,600))[1]
        out.append(('WARN' if w>=WHOLE_MAX else 'ok','整集',f'1 到 10 分鐘 母音 {w:.1f} dB（{WHOLE_MAX} 以上整集偏尖）'))
    for o in sorted(out,key=lambda o:('FAIL','WARN','年份','ok').index(o[0])): print(*o)
    n=sum(o[0]=='FAIL' for o in out); print(f'== FAIL {n}  WARN {sum(o[0]=="WARN" for o in out)}'); sys.exit(1 if n else 0)

if __name__=='__main__': main()
