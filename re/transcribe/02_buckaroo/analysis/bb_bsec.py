import os; ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..', '..')) + os.sep   # repo root (2026-11-12 GitHub: was an absolute path)
import numpy as np, librosa, sys
sys.argv = ['x']; exec(open(ROOT + 're/transcribe/02_buckaroo/analysis/bb_beat.py').read().split('for lo, hi, nm in')[0])
R = {nm: bchroma(rec, rb, lo, hi) for lo, hi, nm in ((30, 250, 'bass'), (250, 2000, 'mid'))}
for f in ('02_buckaroo_banzai_prg_preview', '10_buckaroo_banzai_cand_prg_preview'):
    y, _ = librosa.load(ROOT + 're/transcribe/renders/%s.wav' % f, sr=sr)
    out = []
    for lo, hi, nm in ((30, 250, 'bass'), (250, 2000, 'mid')):
        Q = bchroma(y, qb, lo, hi)
        # B sections, our beats 76-104 (+127.5 per cycle); record = our beat + 4 + 2 (rb is extended by 8 -> +8)
        bs = [b for c in (0, 127.5, 255) for b in range(int(76 + c), int(104 + c))]
        out.append('%s B-section %.3f  whole %.3f' % (nm, np.mean([(R[nm][b + 6 + 8 - 4 + 4 - 4 + 2] * Q[b]).sum() for b in bs]) if False else np.mean([(R[nm][b + 6] * Q[b]).sum() for b in bs]),
                   np.mean([(R[nm][b + 4] * Q[b]).sum() for b in range(len(Q)) if b + 4 < len(R[nm])])))
    print(f[:22], ' | '.join(out))
