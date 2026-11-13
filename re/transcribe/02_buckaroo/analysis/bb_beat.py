import os; ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..', '..')) + os.sep   # repo root (2026-11-12 GitHub: was an absolute path)
import numpy as np, librosa
D = ROOT + 're/transcribe/02_buckaroo/'; SC = ROOT + 're/transcribe/02_buckaroo/analysis/'
sr, hop = 22050, 256
rec, _ = librosa.load(ROOT + 'sources/Original Songs/Buckaroo Banzai End Credits (Textless Version) [MAgnTREVCXk].flac', sr=sr)
ren, _ = librosa.load(ROOT + 're/transcribe/renders/02_buckaroo_banzai_prg_preview.wav', sr=sr)
rb = np.load(D + 'beats.npy'); per = np.diff(rb).mean()
rb = np.concatenate([rb[0] - per * np.arange(8, 0, -1), rb])          # extend 8 beats back
nb = int(180 / (28 / 60.)); qb = (1 + 28 * np.arange(nb + 1)) / 60.
def bchroma(y, bt, lo, hi):
    C = np.abs(librosa.cqt(y, sr=sr, hop_length=hop, fmin=librosa.note_to_hz('C1'), n_bins=84))
    f = librosa.cqt_frequencies(84, fmin=librosa.note_to_hz('C1')); m = (f >= lo) & (f < hi)
    out = []
    for a, b in zip(bt[:-1], bt[1:]):
        s = C[m, int(a * sr / hop):int(b * sr / hop)].mean(1); ch = np.zeros(12)
        for j, i in enumerate(np.where(m)[0]): ch[i % 12] += s[j]
        out.append(np.nan_to_num(ch / (np.linalg.norm(ch) + 1e-9)))
    return np.array(out)
for lo, hi, nm in ((30, 250, 'bass'), (250, 2000, 'mid')):
    R, Q = bchroma(rec, rb, lo, hi), bchroma(ren, qb, lo, hi)
    np.save(SC + 'bb_%s_R.npy' % nm, R); np.save(SC + 'bb_%s_Q.npy' % nm, Q)
    res = []
    for sh in range(-24, 25):     # rec beat index = our beat + sh
        pr = [(R[b + sh] * Q[b]).sum() for b in range(len(Q)) if 0 <= b + sh < len(R)]
        res.append((np.mean(pr), sh))
    res.sort(reverse=True); print(nm, [(round(a, 3), s) for a, s in res[:5]])
