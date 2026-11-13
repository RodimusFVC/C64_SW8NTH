"""Memories of Green: time map from the user's full MIDI (as performed) to the record (2026-11-11).
User: "The pacing seems slow" -> measured: the MIDI's music lasts 326.5 s, the record's 302.8 s, and the
MIDI drags in places (0:00-0:40, 3:00-4:00, 4:20-4:40 at 67-82 % of the record's pace).
Method:
  1. coarse: DTW (chroma) between the current render (= MIDI timing) and the record.
  2. note pairs: each MIDI note -> the nearest record note of the same pitch (basic-pitch on the record
     re-tuned to concert pitch, transcribe/11_memories_of_green/bp_tuned) near the coarse position.
  3. smooth map: knots every KNOT_STEP s of MIDI time, median offset of the pairs within +-KNOT_WIN s, made
     monotonic; refit twice with a tighter pairing window.
  The smoothing (+-KNOT_WIN s) keeps the timing inside a phrase as played; only the pace between
  phrases follows the record.
Output: transcribe/11_memories_of_green/mog_full_timemap.npy = [[midi_s...], [rec_s...]], used by
arrange.memories_full(retime=True)."""
import os; ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..')) + os.sep   # repo root (2026-11-12 GitHub: was an absolute path)
import csv, sys, numpy as np

MIDI = ROOT + 'sources/Original Songs/Memories_Of_Green.mid'
REC = ROOT + 'sources/Original Songs/08 - Memories of Green.flac'
# the render of the MIDI as performed: regenerate with arrange.memories_full() (NOT retime=True) before running this
REN = ROOT + 're/transcribe/renders/11_memories_of_green_prg_preview.wav'
BP = ROOT + 're/transcribe/11_memories_of_green/bp_tuned/mog_tuned_basic_pitch.csv'
OUT = ROOT + 're/transcribe/11_memories_of_green/mog_full_timemap.npy'
KNOT_WIN = float(sys.argv[1]) if len(sys.argv) > 1 else 1.0    # tried 2.0 first: 48 % of notes on a record note
KNOT_STEP = float(sys.argv[2]) if len(sys.argv) > 2 else 0.5
SMOOTH_S = float(sys.argv[3]) if len(sys.argv) > 3 else 3.0     # Gaussian sigma on the offset (s)
PACE = (0.75, 1.4)     # record s per MIDI s, allowed range after smoothing (the raw fit swung 0.4-2.2 = stutter)


def midi_onsets():
    import mido
    t, out = 0.0, []
    for m in mido.MidiFile(MIDI):
        t += m.time
        if m.type == 'note_on' and m.velocity > 0:
            out.append((t, m.note))
    return out


def coarse_map():
    import librosa
    sr, hop = 22050, 1024
    rec, _ = librosa.load(REC, sr=sr)
    ren, _ = librosa.load(REN, sr=sr)
    A = librosa.feature.chroma_cqt(y=ren, sr=sr, hop_length=hop, bins_per_octave=36)
    B = librosa.feature.chroma_cqt(y=rec, sr=sr, hop_length=hop, bins_per_octave=36)
    _, wp = librosa.sequence.dtw(X=A, Y=B, metric='cosine')
    wp = wp[::-1] * hop / sr
    # render time = MIDI time + 1/60 (notes start at tick 1 + round(s * 60))
    x, idx = np.unique(wp[:, 0] - 1 / 60.0, return_index=True)
    return x, wp[idx, 1]


def fit(pairs, x0, x1):
    knots = np.arange(np.floor(x0), np.ceil(x1) + KNOT_STEP, KNOT_STEP)
    p = np.array(pairs)
    off = []
    for k in knots:
        sel = np.abs(p[:, 0] - k) <= KNOT_WIN
        off.append(np.median(p[sel, 1] - p[sel, 0]) if sel.sum() >= 3 else np.nan)
    off = np.array(off)
    good = ~np.isnan(off)
    off = np.interp(knots, knots[good], off[good])
    y = knots + off
    for i in range(1, len(y)):                      # monotonic, pace at least 40 % of the MIDI's
        y[i] = max(y[i], y[i - 1] + 0.4 * (knots[i] - knots[i - 1]))
    return knots, y


def pair(on, rec, f, win):
    rt = np.array([r[0] for r in rec]); rp = np.array([r[1] for r in rec])
    out = []
    for s, m in on:
        r0 = f(s)
        sel = np.where((rp == m) & (np.abs(rt - r0) < win))[0]
        if len(sel):
            j = sel[np.argmin(np.abs(rt[sel] - r0))]
            out.append((s, rt[j]))
    return out


def score(on, rec, f, tol=0.08):
    rt = np.array([r[0] for r in rec]); rp = np.array([r[1] for r in rec])
    return np.mean([np.any((rp == m) & (np.abs(rt - f(s)) < tol)) for s, m in on])


def main():
    on = midi_onsets()
    rec = [(float(r[0]), int(r[2])) for r in csv.reader(open(BP)) if r[0][0].isdigit()]
    cx, cy = coarse_map()
    f = lambda s: np.interp(s, cx, cy)
    x0, x1 = on[0][0], on[-1][0]
    # baseline: best single linear map (as performed, uniformly scaled), for the report
    pr = pair(on, rec, f, 0.35)
    a, b = np.polyfit([p[0] for p in pr], [p[1] for p in pr], 1)
    print('as performed, best linear map (rec = %.4f * midi %+.2f): %.1f %% of MIDI notes on a record note (80 ms)'
          % (a, b, 100 * score(on, rec, lambda s: a * s + b)))
    print('coarse DTW map: %.1f %%' % (100 * score(on, rec, f)))
    for win in (0.35, 0.2, 0.12):
        pr = pair(on, rec, f, win)
        kx, ky = fit(pr, x0, x1)
        f = lambda s, kx=kx, ky=ky: np.interp(s, kx, ky)
        print('fit (pair window %.2f s, %d pairs): %.1f %%' % (win, len(pr), 100 * score(on, rec, f)))
    # smooth: the raw fit follows every rubato wobble (pace 0.4-2.2 within half a second); smooth the
    # offset, then clamp the pace so the piano never rushes or stalls inside a phrase
    raw = f
    off = ky - kx
    sig = SMOOTH_S / KNOT_STEP
    w = np.exp(-0.5 * (np.arange(-int(4 * sig), int(4 * sig) + 1) / sig) ** 2)
    pad = np.concatenate([np.full(len(w) // 2, off[0]), off, np.full(len(w) // 2, off[-1])])
    off = np.convolve(pad, w / w.sum(), 'valid')
    ky = kx + off
    for i in range(1, len(ky)):
        d = kx[i] - kx[i - 1]
        ky[i] = min(max(ky[i], ky[i - 1] + PACE[0] * d), ky[i - 1] + PACE[1] * d)
    f = lambda s, kx=kx, ky=ky: np.interp(s, kx, ky)
    sl = np.diff(ky) / np.diff(kx)
    print('within 250 ms: smoothed %.1f %%, raw fit %.1f %%, linear %.1f %%' % (100 * score(on, rec, f, 0.25), 100 * score(on, rec, raw, 0.25), 100 * score(on, rec, lambda s: a * s + b, 0.25)))
    print('smoothed (sigma %.1f s, pace %.2f-%.2f): %.1f %% (raw fit %.1f %%); pace min %.2f median %.2f max %.2f'
          % (SMOOTH_S, PACE[0], PACE[1], 100 * score(on, rec, f), 100 * score(on, rec, raw), sl.min(), np.median(sl), sl.max()))
    np.save(OUT, np.vstack([kx, ky]))
    print('MIDI %.1f-%.1f s -> record %.1f-%.1f s; saved %s' % (x0, x1, f(x0), f(x1), OUT))
    print('pace vs the MIDI per 20 s of MIDI time (>1 = the record is faster):')
    for t in np.arange(np.floor(x0), x1 - 20, 20):
        print('  midi %5.0f s  rec %6.1f s  %.2f' % (t, f(t), 20.0 / (f(t + 20) - f(t))))


if __name__ == '__main__':
    main()
