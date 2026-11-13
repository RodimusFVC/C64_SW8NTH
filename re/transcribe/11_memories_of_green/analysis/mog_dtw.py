import os; ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..', '..')) + os.sep   # repo root (2026-11-12 GitHub: was an absolute path)
import numpy as np, librosa
sr, hop = 22050, 2048
rec, _ = librosa.load(ROOT + 'sources/Original Songs/08 - Memories of Green.flac', sr=sr)
ren, _ = librosa.load(ROOT + 're/transcribe/renders/11_memories_of_green_prg_preview.wav', sr=sr)
# record is pitched -28 cents per the earlier analysis; CQT chroma with tuning estimate handles it
def feat(y): return librosa.feature.chroma_cqt(y=y, sr=sr, hop_length=hop, bins_per_octave=36)
A, B = feat(ren), feat(rec)
D, wp = librosa.sequence.dtw(X=A, Y=B, metric='cosine')
wp = wp[::-1] * hop / sr
print('ren %.1f s, rec %.1f s' % (len(ren) / sr, len(rec) / sr))
print('ren_t  rec_t   local speed (rec s per ren s over the next 20 s)')
for t in range(0, int(len(ren) / sr) - 20, 20):
    i0 = np.searchsorted(wp[:, 0], t); i1 = np.searchsorted(wp[:, 0], t + 20)
    i1 = min(i1, len(wp) - 1)
    print('%5d  %6.1f   %.2f' % (t, wp[i0, 1], (wp[i1, 1] - wp[i0, 1]) / (wp[i1, 0] - wp[i0, 0] + 1e-9)))
