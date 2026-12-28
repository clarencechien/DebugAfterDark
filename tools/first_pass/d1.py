"""聲音離 D1 多遠：跟固定的基準比，不是跟同一集比，所以整集一起飄也看得出來。
基準 d1_base.json＝Clarence 說可以的 8 集、123 段（音高對齊後）的聲紋中心，加上這些段落離中心的平均和標準差。
z = 0 是一般過關段落，z 越大越不像 D1。
在 gate.py 和 path_pick_pa.py 裡用，不單獨跑。需要 resemblyzer。"""
import json,os,sys,warnings
warnings.filterwarnings('ignore')
import numpy as np
HERE=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,HERE)
_enc=None
def embed(x,shift,f0,sr=24000):
    """x 先照後製的方法把音高推 shift Hz（只重取樣），再算聲紋。"""
    global _enc
    import librosa
    from resemblyzer import VoiceEncoder,preprocess_wav
    _enc=_enc or VoiceEncoder('cpu',verbose=False); r=(f0+shift)/f0
    if abs(r-1)>.003:
        x=librosa.resample(np.asarray(x,'float32'),orig_sr=round(sr*r),target_sr=sr,res_type='soxr_hq')  # 不拉回原長：librosa 的拉長會留下雜音，反而蓋過聲紋的差別；差不到 5% 的速度不影響聲紋
    e=_enc.embed_utterance(preprocess_wav(librosa.resample(np.asarray(x,'float32'),orig_sr=sr,target_sr=16000),source_sr=16000)); return e/np.linalg.norm(e)
_b=None
def z(e):
    global _b
    if _b is None: _b=json.load(open(HERE+'/d1_base.json'))
    return (1-float(np.dot(e,_b['centre']))-_b['mean'])/_b['sd']
