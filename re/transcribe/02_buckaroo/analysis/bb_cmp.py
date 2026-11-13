import os; ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..', '..')) + os.sep   # repo root (2026-11-12 GitHub: was an absolute path)
import numpy as np, librosa, sys
rec, sr = librosa.load(ROOT + 'sources/Original Songs/Buckaroo Banzai End Credits (Textless Version) [MAgnTREVCXk].flac', sr=22050, mono=True)
ren, _ = librosa.load(ROOT + 're/transcribe/renders/02_buckaroo_banzai_prg_preview.wav', sr=22050, mono=True)
print('len rec %.1f s  ren %.1f s' % (len(rec)/sr, len(ren)/sr))
# render plays at 128.57 vs record 129.31: render time = rec time * 129.31/128.57 (plus offset; find by onset xcorr)
k = 129.31/128.5714
def env(y):
    o = librosa.onset.onset_strength(y=y, sr=sr, hop_length=512); return (o-o.mean())/o.std()
er, en = env(rec), env(librosa.effects.time_stretch(ren, rate=k))
c = np.correlate(er[:3000], en[:2000], 'full'); lag = c.argmax()-1999
print('offset rec-ren %.2f s' % (lag*512/sr))
bands = [(20,120),(120,250),(250,500),(500,1000),(1000,2000),(2000,4000),(4000,8000)]
def prof(y, t0, t1):
    s = np.abs(librosa.stft(y[int(t0*sr):int(t1*sr)], n_fft=4096))**2
    f = librosa.fft_frequencies(sr=sr, n_fft=4096); e = np.array([s[(f>=a)&(f<b)].sum() for a,b in bands]); return e/e.sum()
off = lag*512/sr
print('window(rec s)   ' + ' '.join('%5d' % b[0] for b in bands) + '   (rec / ren share)')
for t0 in range(0, int(len(rec)/sr)-20, 20):
    r = prof(rec, t0, t0+20); a = (t0-off)/k
    if a < 0 or (a+20/k)*sr > len(ren): continue
    n = prof(ren, a, a+20/k)
    print('%3d-%3d rec ' % (t0, t0+20) + ' '.join('%5.2f' % x for x in r)); print('        ren ' + ' '.join('%5.2f' % x for x in n))
    cr = librosa.feature.chroma_cqt(y=rec[int(t0*sr):int((t0+20)*sr)], sr=sr).mean(1); cn = librosa.feature.chroma_cqt(y=ren[int(a*sr):int((a+20/k)*sr)], sr=sr).mean(1)
    print('        chroma corr %.2f' % np.corrcoef(cr, cn)[0,1])
