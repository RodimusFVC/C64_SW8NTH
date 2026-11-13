import os; ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..', '..')) + os.sep   # repo root (2026-11-12 GitHub: was an absolute path)
import sys, numpy as np, librosa
sr = 22050
rec, _ = librosa.load(ROOT + 'sources/Original Songs/Buckaroo Banzai End Credits (Textless Version) [MAgnTREVCXk].flac', sr=sr)
bands = [(20,120),(120,250),(250,500),(500,1000),(1000,2000),(2000,4000),(4000,8000)]
rb = np.load(ROOT + 're/transcribe/02_buckaroo/beats.npy')
def prof(y, t0, t1):
    s = np.abs(librosa.stft(y[int(t0*sr):int(t1*sr)], n_fft=4096))**2
    f = librosa.fft_frequencies(sr=sr, n_fft=4096); e = np.array([s[(f>=a)&(f<b)].sum() for a,b in bands]); return e/e.sum()
# main theme beats 8..360 (ours) <-> record beats 4..356
r = prof(rec, rb[4], rb[356])
print('            ' + ' '.join('%5d' % b[0] for b in bands))
print('record      ' + ' '.join('%5.2f' % x for x in r))
for f in sys.argv[1:]:
    y, _ = librosa.load(f, sr=sr)
    n = prof(y, (1 + 28 * 8) / 60, (1 + 28 * 360) / 60)
    print('%-11s ' % f.split('/')[-1][:11] + ' '.join('%5.2f' % x for x in n), ' low<250 %.2f' % n[:2].sum())
print('record low<250 %.2f' % r[:2].sum())
