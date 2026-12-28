"""vowel brightness: energy ratio 2-5 kHz vs 0.3-1.5 kHz (dB) summed over VOICED frames only
(80-1000 Hz energy within 15 dB of its 90th percentile, and low band stronger than 2.5-6 kHz). Lower = more muffled."""
import subprocess,sys,numpy as np
from scipy.signal import stft
def load(f,a=0,b=None):
    r=subprocess.run(['ffmpeg','-v','error','-ss',str(a),'-i',f]+(['-t',str(b-a)] if b else [])+['-ac','1','-ar','24000','-f','f32le','-'],capture_output=True).stdout
    return np.frombuffer(r,np.float32)
def vb(x):
    f,t,Z=stft(x,24000,nperseg=512,noverlap=256);P=abs(Z)**2+1e-14
    b=lambda a,c:P[(f>=a)&(f<c)].sum(0)
    lo=10*np.log10(b(80,1000)); v=(lo>np.percentile(lo,90)-15)&(lo>10*np.log10(b(2500,6000)))
    r=10*np.log10(b(2000,5000)/b(300,1500))[v]
    return 10*np.log10(b(2000,5000)[v].sum()/b(300,1500)[v].sum()),float(np.median(r))
if __name__=='__main__':
    for f in sys.argv[1:]: print(f.split('/')[-1],'%.1f %.1f'%vb(load(f)))
