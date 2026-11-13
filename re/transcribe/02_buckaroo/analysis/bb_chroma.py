import os; ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..', '..')) + os.sep   # repo root (2026-11-12 GitHub: was an absolute path)
import numpy as np, librosa
sr = 22050
rec, _ = librosa.load(ROOT + 'sources/Original Songs/Buckaroo Banzai End Credits (Textless Version) [MAgnTREVCXk].flac', sr=sr, mono=True)
ren, _ = librosa.load(ROOT + 're/transcribe/renders/02_buckaroo_banzai_prg_preview.wav', sr=sr, mono=True)
k, off = 129.31/128.5714, 4.39
def chroma(y, lo, hi):
    C = np.abs(librosa.cqt(y, sr=sr, fmin=librosa.note_to_hz('A0'), n_bins=88, hop_length=2048))
    f = librosa.cqt_frequencies(88, fmin=librosa.note_to_hz('A0')); m = (f >= lo) & (f < hi)
    ch = np.zeros(12)
    for i in np.where(m)[0]: ch[(i + 9) % 12] += C[i].mean()
    return ch / ch.sum()
print('window   low<250 corr   mid 250-2k corr   (beat-level: 2-beat windows, median corr)')
for t0 in range(20, 180, 20):
    r = rec[int(t0*sr):int((t0+20)*sr)]; a = (t0-off)/k; n = ren[int(a*sr):int((a+20/k)*sr)]
    lo = np.corrcoef(chroma(r, 30, 250), chroma(n, 30, 250))[0, 1]; mi = np.corrcoef(chroma(r, 250, 2000), chroma(n, 250, 2000))[0, 1]
    print('%3d-%3d   %.2f            %.2f' % (t0, t0+20, lo, mi))
