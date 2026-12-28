"""低沉沙啞的比例：有聲的格子裡，對齊音高後低於 75 Hz 的佔幾 %（氣泡音、壓低的喉音都落在這裡）。越高聽起來越低、越不乾淨。"""
import sys,os,numpy as np
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import vowel
def share(x,shift=0.,sr=24000,line=75.):
    n=int(.05*sr); h=int(.01*sr); w=np.hanning(n); fr=np.lib.stride_tricks.sliding_window_view(x,n)[::h]*w
    e=10*np.log10((fr**2).mean(1)+1e-12); fr=fr[e>np.percentile(e,90)-20]; N=4096; k=sr//55+1
    ac=np.fft.irfft(abs(np.fft.rfft(fr,N))**2)[:,:k]; wa=np.fft.irfft(abs(np.fft.rfft(w,N))**2)[:k]; ac=ac/(ac[:,:1]+1e-12)/(wa/wa[0])
    lo=sr//300; j=ac[:,lo:].argmax(1)+lo; f=(sr/j)[ac[np.arange(len(ac)),j]>.5]
    return float((f*(1+shift/np.median(f))<line).mean()*100)
if __name__=='__main__':
    for f in sys.argv[1:]: print(f.split('/')[-1],'%.1f%%'%share(vowel.load(f)))
