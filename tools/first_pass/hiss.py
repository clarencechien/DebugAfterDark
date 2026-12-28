"""子音有多尖：沒有聲帶振動的格子（ㄐㄓㄕㄙㄑ 這類），2.5 kHz 以上的能量跟說話主體比，超過 -6 dB 的部分平均每秒多少 dB。
判斷方法跟 tools/tame.py 一樣，但量的是還沒壓之前的錄音：數字越大，計、時、事這種字越尖，tame 要壓得越多。"""
import os,sys,numpy as np
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import vowel
def hiss(x,sr=24000):
    from scipy.signal import stft
    f,t,Z=stft(x,sr,nperseg=1024,noverlap=1024-240); P=abs(Z)**2+1e-14; b=lambda a,c:10*np.log10(P[(f>=a)&(f<c)].sum(0))
    body=b(100,4000); ref=np.median(body[body>np.percentile(body,40)]); v=np.where(b(80,1000)-ref<-12,b(2500,10000)-ref+6,0)
    return float(np.clip(v,0,None).sum()/(len(x)/sr))
def peaks(x,n=5,sr=24000):
    """最尖的幾個位置（秒, 比說話主體高幾 dB）"""
    from scipy.signal import stft
    f,t,Z=stft(x,sr,nperseg=1024,noverlap=1024-240); P=abs(Z)**2+1e-14; b=lambda a,c:10*np.log10(P[(f>=a)&(f<c)].sum(0))
    body=b(100,4000); ref=np.median(body[body>np.percentile(body,40)]); v=np.where(b(80,1000)-ref<-12,b(2500,10000)-ref,-99.); o=[]
    for i in np.argsort(v)[::-1]:
        if all(abs(t[i]-s)>.3 for s,_ in o): o.append((round(float(t[i]),1),round(float(v[i]),1)))
        if len(o)==n: break
    return o
if __name__=='__main__':
    for p in sys.argv[1:]: x=vowel.load(p); print(p.split('/')[-1],'%.0f'%hiss(x),peaks(x))
