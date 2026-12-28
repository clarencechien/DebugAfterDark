"""clarity: 2.5-6 kHz vs 0.3-2.5 kHz energy (dB) of the active frames; lower = more muffled."""
import sys,json,glob,numpy as np,soundfile as sf,subprocess,io
from scipy.signal import stft
def rd(f,a=None,b=None):
    c=['ffmpeg','-v','error']+(['-ss',str(a)] if a is not None else [])+['-i',f]+(['-t',str(b-a)] if b else [])+['-ac','1','-ar','24000','-f','f32le','-']
    return np.frombuffer(subprocess.run(c,capture_output=True).stdout,np.float32)
def m(x):
    f,t,Z=stft(x,24000,nperseg=512,noverlap=256);P=abs(Z)**2+1e-14
    b=lambda a,c:P[(f>=a)&(f<c)].sum(0)
    tot=b(100,6000);ref=np.percentile(10*np.log10(tot),90);act=10*np.log10(tot)>ref-35
    low=10*np.log10(b(80,1000));hi=10*np.log10(b(2500,6000)); 
    un=act&(low<np.percentile(low[act],80)-12)
    cl=10*np.log10(b(2500,6000)[act].sum()/b(300,2500)[act].sum())
    mid=10*np.log10(b(1000,2500)[act].sum()/b(100,1000)[act].sum())
    return dict(clar=round(cl,1),mid=round(mid,1),cons=round(float(np.median(hi[un])-ref),1) if un.sum()>5 else None,n=int(un.sum()))
