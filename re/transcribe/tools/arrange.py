"""arrange.py - build 8-SID draft arrangements on top of Synth Sample's original 3 voices.

Original voices are kept VERBATIM (the real player's register log for the fixed data).
New parts are generated as note lists, then turned into register streams for extra SID
chips (3 voices each), rendered with sidsynth and exported to MIDI.

usage: python arrange.py canon|clockwork|tubular|all
"""
import os; ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..')) + os.sep   # repo root (2026-11-12 GitHub: was an absolute path)
import sys, os, csv, math, json
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sidsynth as S

FIX = ROOT + 're/fixed/'
OUTD = ROOT + 're/transcribe/'
C64U = ROOT + 're/c64u/'
NAMES = ['C', 'C#', 'D', 'D#', 'E', 'F', 'F#', 'G', 'G#', 'A', 'A#', 'B']
PC = {n: i for i, n in enumerate(NAMES)}
PC.update({'Db': 1, 'Eb': 3, 'Gb': 6, 'Ab': 8, 'Bb': 10})


def nm(m):
    return NAMES[m % 12] + str(m // 12 - 1)


def freq_reg(m, cents=0.0):
    hz = 440.0 * 2 ** ((m - 69 + cents / 100.0) / 12.0)
    return max(0, min(65535, int(round(hz * 16777216.0 / S.CLK))))


def load_notes(song_slug):
    rows = list(csv.DictReader(open(FIX + 'songs/' + song_slug + '.csv')))
    out = []
    for r in rows:
        if not r['midi']:
            continue                    # rest / silence rows (no pitch)
        out.append(dict(v=int(r['voice']), t=int(r['tick']), g=int(r['gate_ticks']), m=int(r['midi']),
                        wave=int(r['wave']), ad=int(r['ad']), sr=int(r['sr'])))
    return out


class Inst:
    def __init__(self, name, wave, ad, sr, pw=0x800, vib_cents=0.0, vib_hz=5.5, vib_delay=10, gm=80, gain=1.0):
        self.__dict__.update(locals())
        del self.__dict__['self']


def part_events(notes, inst, voice):
    """notes: list of (tick, gate_ticks, midi). -> register writes for one voice slot."""
    b = 7 * voice
    ev = []
    notes = sorted(notes)
    for i, (t, g, m) in enumerate(notes):
        g = max(1, g)
        nxt = notes[i + 1][0] if i + 1 < len(notes) else None
        if nxt is not None and t + g >= nxt:
            g = max(1, nxt - t - 1)          # leave a gate-off tick so the next note retriggers
        fr = freq_reg(m)
        ev += [(t, b + 5, inst.ad), (t, b + 6, inst.sr), (t, b + 2, inst.pw & 0xFF), (t, b + 3, (inst.pw >> 8) & 0x0F),
               (t, b + 0, fr & 0xFF), (t, b + 1, fr >> 8), (t, b + 4, inst.wave | 1)]
        if inst.vib_cents > 0:
            end = (nxt if nxt is not None else t + g + 400)
            for k in range(inst.vib_delay, end - t):
                c = inst.vib_cents * math.sin(2 * math.pi * inst.vib_hz * k / S.TICK_HZ)
                f2 = freq_reg(m, c)
                ev += [(t + k, b + 0, f2 & 0xFF), (t + k, b + 1, f2 >> 8)]
        ev.append((t + g, b + 4, inst.wave))
    return ev


def build_chips(parts, master_vol_events=()):
    """parts: list of (name, inst, notes). Packs 3 per chip. Returns list of (events, [names], [insts])."""
    chips = []
    for i in range(0, len(parts), 3):
        grp = parts[i:i + 3]
        ev = [(0, 24, 15), (0, 23, 0)]
        ev += [e for e in master_vol_events]
        for v, (name, inst, notes) in enumerate(grp):
            ev += part_events(notes, inst, v)
        chips.append((ev, [p[0] for p in grp], [p[1] for p in grp]))
    return chips


def export_midi(path, layers):
    """layers: list of (name, gm_program, notes[(tick,gate,midi)])"""
    import pretty_midi
    pm = pretty_midi.PrettyMIDI(initial_tempo=120)
    for name, prog, notes in layers:
        ins = pretty_midi.Instrument(program=prog, name=name)
        for n in notes:
            t, g, m = n[:3]
            ins.notes.append(pretty_midi.Note(velocity=90, pitch=int(m), start=t / S.TICK_HZ, end=(t + max(g, 2)) / S.TICK_HZ))
        pm.instruments.append(ins)
    pm.write(path)


def triad(root_pc, quality):
    iv = {'maj': (0, 4, 7), 'min': (0, 3, 7), 'dim': (0, 3, 6), '7': (0, 4, 7, 10), 'm7sus4': (0, 5, 7, 10), 'sus4': (0, 5, 7)}[quality]
    return [(root_pc + i) % 12 for i in iv]


def voice_chord(pcs, lo, hi, prev=None):
    """Pick one pitch per pc (first 3 pcs) inside [lo,hi], minimising movement from prev voicing."""
    import itertools
    cands = []
    for pc in pcs[:3]:
        cands.append([m for m in range(lo, hi + 1) if m % 12 == pc])
    best = None
    for combo in itertools.product(*cands):
        s = sorted(combo)
        if s[-1] - s[0] > 12:
            continue
        cost = sum(abs(a - b) for a, b in zip(s, prev)) if prev else abs(sum(s) / len(s) - (lo + hi) / 2)
        if best is None or cost < best[0]:
            best = (cost, s)
    return best[1]


def finish(song, slug, nticks, orig_ev, chips, notes_orig, report, end_tick, next_cmd, solo=False, copy_min=None):
    """chips: [dict(vol=0..15, follow=bool, parts=[(name, inst, notes)] (<=3))] = extra logical
    chips 1..3. Real SIDs have no per-voice volume, so level = chip volume (vol/15 replaces the
    old per-part render gains). Rendered through xdata.XRef = exactly what the PRG plays."""
    sys.path.insert(0, C64U)
    import xdata as X
    os.makedirs(OUTD + 'renders', exist_ok=True)
    os.makedirs(OUTD + 'midi', exist_ok=True)
    os.makedirs(C64U + 'specs', exist_ok=True)
    jchips = []
    evs = []                                   # per voice slot (3 per chip), None = unused
    for ch in chips:
        jparts = []
        for name, inst, notes in ch['parts']:
            idict = dict(wave=inst.wave, ad=inst.ad, sr=inst.sr, pw=inst.pw, vs=X.vib_shift(inst.vib_cents), vd=inst.vib_delay)
            e = X.encode_events(notes, idict, freq_reg)
            evs.append(e)
            jparts.append(dict(name=name, inst=idict, notes=[list(n) for n in notes], stream=b''.join(e).hex()))
        evs += [None] * (3 - len(ch['parts']))
        jchips.append(dict(vol=ch['vol'], follow=ch.get('follow', False), parts=jparts))
    if copy_min == 'auto':                     # smallest blob over a few copy thresholds (same playback)
        blob, starts, relocs = min((X.encode_song(evs, copy_min=c) for c in (X.COPY_MIN, 16, 24, 32, 48, 64, 96)), key=lambda r: len(r[0]))
    else:
        blob, starts, relocs = X.encode_song(evs)
    spec_chips = [dict(vol=ch['vol'], follow=ch.get('follow', False), starts=starts[3 * i:3 * i + 3]) for i, ch in enumerate(chips)]
    songs = {song: dict(blob=blob, chips=spec_chips)}
    log = X.run_song(songs, song, orig_ev, end_tick, nticks, next_cmd)
    x0 = S.render_chip(orig_ev, nticks)
    if not solo:                               # solo song: no Synth Sample original underneath
        S.write_wav(OUTD + 'renders/%s_original.wav' % slug, [(x0, 0.0, 1.0)])
    chans = [(x0, 0.0, 1.0)]
    for c in range(len(chips)):
        ev = [(t, r, v) for t, cc, r, v in log if cc == c + 1]
        chans.append((S.render_chip(ev, nticks), 0.0, 1.0))
    # stereo twins are exact copies in this build -> preview is centred (mono)
    S.write_wav(OUTD + 'renders/%s_prg_preview.wav' % slug, chans)
    layers = []
    for v in ((1, 2, 3) if not solo else ()):
        layers.append(('SS voice %d (original)' % v, 80, [(n['t'], n['g'], n['m']) for n in notes_orig if n['v'] == v]))
    for ch in chips:
        for name, inst, notes in ch['parts']:
            layers.append((name, inst.gm, notes))
    export_midi(OUTD + 'midi/%s_8sid_draft.mid' % slug, layers)
    nbytes = len(blob)
    json.dump(dict(song=song, slug=slug, solo=solo, end_tick=end_tick, chips=jchips, blob=blob.hex(), starts=starts, relocs=relocs,
                   uncompressed=sum(len(p['stream']) // 2 for c in jchips for p in c['parts'])),
              open(C64U + 'specs/%s.json' % slug, 'w'))
    report['chips'] = 1 + len(chips)
    report['voices'] = 3 + sum(len(ch['parts']) for ch in chips)
    report['stream_bytes'] = nbytes
    report['chip_volumes'] = [ch['vol'] for ch in chips]
    report['parts'] = [dict(chip=ci + 1, name=n, notes=len(ns), wave='$%02X' % i.wave, ad='$%02X' % i.ad, sr='$%02X' % i.sr,
                            vib_shift=X.vib_shift(i.vib_cents), vib_delay=i.vib_delay)
                       for ci, ch in enumerate(chips) for n, i, ns in ch['parts']]
    json.dump(report, open(OUTD + 'renders/%s_report.json' % slug, 'w'), indent=1)
    print(json.dumps(report, indent=1)[:3000])


def end_tick_of(path):
    for ln in open(path):
        if ln.startswith('# end tick='):
            return int(ln.split('=')[1].split()[0])


# ---------------------------------------------------------------- Canon (song 8)
def canon():
    slug = '08_canon'
    notes = load_notes(slug)
    ev = S.load_sidlog(FIX + 'raw/song08.sidlog')
    T0, BAR, BEAT = 61, 256, 64
    END = T0 + 16 * BAR                     # bar 17 downbeat = final chord
    nticks = END + 400
    v3 = [(n['t'], n['g'], n['m']) for n in notes if n['v'] == 3]
    v2 = [(n['t'], n['g'], n['m']) for n in notes if n['v'] == 2]
    final_g = max(n['g'] for n in notes if n['t'] >= END)
    vln = Inst('violin', 0x20, 0x58, 0xA9, vib_cents=14, vib_hz=5.2, vib_delay=12, gm=40, gain=0.45)
    parts = []
    for k, (name, final_m) in enumerate([('Violin II (SS melody, canon +2 bars)', 69), ('Violin III (SS melody, canon +4 bars)', 66)]):
        d = (k + 1) * 2 * BAR
        ns = [(t + d, g, m) for t, g, m in v3 if t + d < END]
        ns.append((END, final_g, final_m))
        parts.append((name, vln, ns))
    cello = Inst('cello', 0x20, 0x39, 0x89, vib_cents=8, vib_hz=5.0, vib_delay=15, gm=42, gain=0.5)
    parts.append(('Cello (SS bass -1 oct)', cello, [(t, g, m - 12) for t, g, m in v2]))
    # cembalo: chord per beat from the ground bass (I V vi iii IV I IV V)
    qual = {2: 'maj', 9: 'maj', 11: 'min', 6: 'min', 7: 'maj'}
    hp = Inst('cembalo', 0x40, 0x08, 0x08, pw=0x300, gm=6, gain=0.28)
    chords = [[], [], []]
    prev = None
    for t, g, m in v2:
        if t >= END:
            continue                        # final chord is added below (was duplicated at END)
        pcs = triad(m % 12, qual[m % 12])
        vc = voice_chord(pcs, 62, 76, prev)
        prev = vc
        for i in range(3):
            chords[i].append((t, 20, vc[i]))
    pcs = triad(2, 'maj'); vc = voice_chord(pcs, 62, 76, prev)
    for i in range(3):
        chords[i].append((END, final_g, vc[i]))
    for i in range(3):
        parts.append(('Cembalo chord tone %d' % (i + 1), hp, chords[i]))
    chips = [dict(vol=7, parts=parts[0:3]), dict(vol=4, parts=parts[3:6])]   # strings 0.45-0.5, cembalo 0.28
    report = dict(song=8, title='Canon (Pachelbel)', map='SS melody = medley of 2-bar units of the score Violin I (score bars 3-4,7-8,11-12,...); bass = 16 bars of the ground. Canon voices = SS melody delayed 2/4 bars (Pachelbel canon offsets, verified in score bars 8-14).')
    finish(8, slug, nticks, ev, chips, notes, report, end_tick_of(FIX + 'raw/song08.sidlog'), 9)


# ---------------------------------------------------------------- Clockwork Orange (song 6)
CW_CHORDS = {  # score bar -> (first half, second half) of 6/8 bar; from chord symbols
    1: ('C', 'C'), 2: ('Fm', 'Fm'), 3: ('C/E', 'C/D'), 4: ('C', 'C'), 5: ('Cm/Eb', 'Cm/Eb'), 6: ('Ab', 'Ab'), 7: ('G', 'G'),
    8: ('G', 'Am7sus4'), 9: ('Gm/Bb', 'Gm/Bb'), 10: ('Cm', 'D'), 11: ('Gm', 'Gm'), 12: ('Eb', 'Bb/F'), 13: ('Eb', 'Eb'),
    14: ('Fm/Ab', 'Bb7'), 15: ('Eb', 'Bb/D'), 16: ('Eb', 'Bb'), 17: ('Cm', 'Cm'), 18: ('Fm', 'G7'), 19: ('Cm', 'Cm'),
    20: ('Fm/A', 'G7/B'), '19b': ('Cm', 'Cm'), '20b': ('Fm/Ab', 'G7/B'), 21: ('Cm', 'Cm'), 22: ('C7', 'C7'), 23: ('C', 'C'), 24: ('C', 'C')}
CW_ORDER = list(range(1, 21)) + list(range(1, 19)) + ['19b', '20b', 21, 22, 23, 24]


def parse_chord(s):
    main, _, bass = s.partition('/')
    root = main[:2] if len(main) > 1 and main[1] in 'b#' else main[:1]
    rest = main[len(root):]
    q = {'': 'maj', 'm': 'min', '7': '7', 'm7sus4': 'm7sus4'}[rest]
    return PC[root], q, (PC[bass] if bass else None)


def clockwork():
    slug = '06_clockwork_orange'
    notes = load_notes(slug)
    ev = S.load_sidlog(FIX + 'raw/song06.sidlog')
    T0, BAR, HALF = 61, 120, 60
    last = max(n['t'] + n['g'] for n in notes)
    nticks = last + 400
    timeline = []                                  # (tick, chord str)
    for i, b in enumerate(CW_ORDER):
        a, c = CW_CHORDS[b]
        timeline += [(T0 + i * BAR, a), (T0 + i * BAR + HALF, c)]
    # check: every SS bass note vs chord tones at that time
    v2 = [(n['t'], n['g'], n['m']) for n in notes if n['v'] == 2]
    v1 = [(n['t'], n['g'], n['m']) for n in notes if n['v'] == 1]
    ok = 0; miss = []
    for t, g, m in v2:
        ch = [c for tt, c in timeline if tt <= t][-1]
        r, q, bs = parse_chord(ch)
        tones = set(triad(r, q)) | ({bs} if bs is not None else set())
        if m % 12 in tones:
            ok += 1
        else:
            miss.append('%s@bar%d(%s)' % (nm(m), (t - T0) // BAR + 1, ch))
    # pad: merge repeated chords
    pad = Inst('pad', 0x20, 0x90, 0xC9, gm=89, gain=0.33, vib_cents=6, vib_hz=4.0, vib_delay=20)
    segs = []
    for i, (t, c) in enumerate(timeline):
        if segs and segs[-1][1] == c:
            continue
        segs.append([t, c])
    pv = [[], [], []]; prev = None
    for i, (t, c) in enumerate(segs):
        t_end = segs[i + 1][0] if i + 1 < len(segs) else last
        r, q, bs = parse_chord(c)
        vc = voice_chord(triad(r, q), 55, 69, prev); prev = vc
        for k in range(3):
            pv[k].append((t, t_end - t - 1, vc[k]))
    parts = [('Pad chord tone %d (score chord symbols)' % (k + 1), pad, pv[k]) for k in range(3)]
    sub = Inst('sub bass', 0x10, 0x18, 0xA8, gm=38, gain=0.7)
    parts.append(('Sub bass (SS bass -1 oct)', sub, [(t, g, m - 12) for t, g, m in v2]))
    brass = Inst('melody double', 0x10, 0x26, 0x98, gm=61, gain=0.32, vib_cents=10, vib_hz=5.5, vib_delay=14)
    parts.append(('Melody double (SS melody +1 oct)', brass, [(t, g, m + 12) for t, g, m in v1]))
    chips = [dict(vol=5, parts=parts[0:3]), dict(vol=10, parts=[parts[3]]), dict(vol=5, parts=[parts[4]])]  # pad .33, sub .7, double .32
    report = dict(song=6, title='Clockwork Orange (Carlos)', bars=len(CW_ORDER), form='bars 1-20, 1-18, 2nd ending 19-20, coda 21-24 (44 bars of 6/8, 120 ticks)',
                  bass_vs_chords='%d/%d SS bass notes are chord tones' % (ok, len(v2)), bass_misses=miss)
    finish(6, slug, nticks, ev, chips, notes, report, end_tick_of(FIX + 'raw/song06.sidlog'), 7)


# ---------------------------------------------------------------- Stationary Ark (song 1)
def stationary():
    """Song 1. Source: the recording (John Mills-Cockell), transcribed with basic-pitch.
    Recording +6 semitones = Synth Sample's key; its 8-bar cycle C|Em|C|Am|F|C|Bb-A|Em matches
    SS's C|Em|C|Am|F|C|Em|Em (SS replaced Bb-A with Em; we keep SS's). SS melody phrase A
    (E D C F E A G B) is the record's melody at 14 s. Record textures used: 8th-note pulse on one
    chord tone (E6 in the intro, C5 over C, B4 over Em, A4 over Am), sustained chords, and the
    melody sitting in octaves 4-5 (SS moved most of it to octaves 6-7)."""
    slug = '01_stationary_ark'
    notes = load_notes(slug)
    ev = S.load_sidlog(FIX + 'raw/song01.sidlog')
    T0, E8, BAR = 82, 21, 168
    end_tick = end_tick_of(FIX + 'raw/song01.sidlog')
    nticks = end_tick + 400
    bass = sorted([(n['t'], n['m']) for n in notes if n['v'] in (1, 3)])
    mel = sorted([(n['t'], n['g'], n['m']) for n in notes if n['v'] == 2])
    # chord per bar = root of the bar's 2nd 8th (bass pattern 5-1-5-1 / root anticipation on 8th 8)
    root_q = {4: ('Em', [4, 7, 11]), 0: ('C', [0, 4, 7]), 9: ('Am', [9, 0, 4]), 5: ('F', [5, 9, 0])}
    chord = {}
    for t, m in bass:
        if t >= T0 and (t - T0) % BAR == E8:
            chord[(t - T0) // BAR] = root_q[m % 12]
    nbars = max(chord) + 1
    # SS melody check: E chords are minor (G natural 24x, no G#)
    # pad: from the first C (bar 4), chord changes merged
    pad = Inst('string pad', 0x20, 0x90, 0xC9, gm=49, vib_cents=6, vib_hz=4.0, vib_delay=20)
    segs = []
    for b in range(4, nbars):
        if not segs or segs[-1][1] != chord[b][0]:
            segs.append([T0 + b * BAR, chord[b][0], chord[b][1]])
    pv = [[], [], []]; prev = None
    for i, (t, name, pcs) in enumerate(segs):
        t_end = segs[i + 1][0] if i + 1 < len(segs) else end_tick
        vc = voice_chord(pcs, 55, 69, prev); prev = vc
        for k in range(3):
            pv[k].append((t, max(2, t_end - t - 1), vc[k]))
    # pulse: 8ths on one chord tone, as on the record
    pulse_note = {'C': 72, 'Em': 71, 'Am': 69, 'F': 72}
    seq = Inst('pulse sequencer', 0x40, 0x08, 0x04, pw=0x800, gm=81)
    pulse = []
    for b in range(nbars):
        m = 88 if b < 4 else pulse_note[chord[b][0]]          # E6 pulse in the intro (record 0-4 s)
        for k in range(8):
            t = T0 + b * BAR + k * E8
            if t < end_tick:
                pulse.append((t, 10, m))
    # melody double in the record's register: phrase A (bars < 14) +1 oct, the rest -2 oct
    lead = Inst('melody (record register)', 0x20, 0x28, 0xA9, gm=81, vib_cents=10, vib_hz=5.5, vib_delay=14)
    dbl = [(t, g, m + 12 if (t - T0) // BAR < 14 else m - 24) for t, g, m in mel]
    parts_pad = [('Pad chord tone %d (SS harmony)' % (k + 1), pad, pv[k]) for k in range(3)]
    chips = [dict(vol=5, follow=True, parts=parts_pad),
             dict(vol=6, follow=True, parts=[('Pulse 8ths (record texture, SS chords)', seq, pulse)]),
             dict(vol=6, follow=True, parts=[('Melody double in record register (SS melody)', lead, dbl)])]
    report = dict(song=1, title="Theme from 'Stationary Ark' (Mills-Cockell)", bars=nbars,
                  cycle='C|Em|C|Am|F|C|Em|Em x12 after a 4-bar Em intro; record has Bb-A in bar 7 (SS: Em, kept)',
                  key='recording +6 semitones', pad_changes=len(segs), pulse_notes=len(pulse),
                  melody_double_range='%s-%s' % (nm(min(m for _, _, m in dbl)), nm(max(m for _, _, m in dbl))))
    finish(1, slug, nticks, ev, chips, notes, report, end_tick, 2)


# ---------------------------------------------------------------- Oxygene 2 (song 7)
OX_SEQ = [74, 79, 81, 82, 86, 82, 81, 74, 79, 81, 82, 81, 79, 81, 79, 74, 79, 67]   # score bars 1-3 "Sequence"
# Synthe 2 countermelody, score bars 59-147, two dotted-quarter halves per bar; '-' = tied/held
OX_COUNTER = {
    59: 'D5 -', 60: 'C5 Bb4', 61: 'A4 -', 62: '- Bb4', 63: '- A4', 64: '- G4', 65: 'F4 -', 66: 'G4 A4',
    67: 'G4 -', 68: 'Bb4 -', 69: 'D5 -', 70: 'C5 Bb4', 71: '- A4', 72: 'Bb4 -', 73: 'G4 F4', 74: '- Eb4',
    75: '- D4', 76: 'F4 -', 77: 'Bb4 -', 78: 'A4 -', 79: '- F4', 80: '- -', 81: 'G4 -', 82: '- -',
    83: 'Bb4 -', 84: '- -', 85: 'D4 -', 86: 'G4 -', 87: '- -', 88: 'Bb4 -', 89: '- D5', 90: '- C5',
    91: 'D5 C5', 92: '- Bb4', 93: '- A4', 94: '- A4', 95: 'F4 -', 96: '- G4', 97: 'Bb4 -', 98: 'G4 F4',
    99: '- Eb4', 100: '- D4', 101: '- A4', 102: '- -', 103: '- -', 104: '- D5', 105: '- C5', 106: '- Bb4',
    107: '- -', 108: 'G4 -', 109: '- -', 110: 'F4 -', 111: '- Bb4', 112: 'D5 -', 113: '- A4', 114: '- F4',
    115: '- G4', 116: '- A4', 117: '- G4', 118: '- -', 119: '- -', 120: '- -', 121: '- C4', 122: '- Bb3',
    123: '- A3', 124: '- D4', 125: '- F4', 126: '- C4', 127: '- A4', 128: 'G4 D4', 129: '- Bb4', 130: '- G4',
    131: '- Bb4', 132: 'D5 C5', 133: '- Bb4', 134: '- A4', 135: '- G4', 136: '- A4', 137: '- F4', 138: 'G4 F4',
    139: 'Eb4 -', 140: 'D4 -', 141: 'G4 -', 142: '- -', 143: '- -', 144: '- -', 145: '- -', 146: '- -', 147: '- -'}


def pname(s):
    n = s[:-1]; o = int(s[-1])
    return 12 * (o + 1) + PC[n]


def oxygene():
    """Song 7. Source: score screenshots (Synthe 1/2 + Basse, 6/8, G minor, dotted q = 115).
    SS bar = 60 ticks (8th = 10). SS sections: 0-2 bass | 3-18 sequence (score C) | 19-26 chord hits
    (D) | 27-50 pads (A) x3 | 51-66 sequence | 67-82 hits (E) | 83-97 pads | 98-198 melody with echo
    (score 59-147; SS bars 98-163 = score 59-124, SS 164-198 = score 113-147: SS plays 113-124 twice).
    Added: the score's 3-bar sequence loop under bars 0-97 ("continuer la sequence en boucle" until
    the coda); the fifth under every SS dyad (dyads are root+third: Gm F Eb Dm..., the score's chord
    stacks are unreadable in the screenshots, so the fifth is derived, not read); the Synthe 2
    countermelody under the melody; the bass at the score's octave (SS bass +12)."""
    slug = '07_oxygene_2'
    notes = load_notes(slug)
    ev = S.load_sidlog(FIX + 'raw/song07.sidlog')
    T0, BAR, E8 = 61, 60, 10
    end_tick = end_tick_of(FIX + 'raw/song07.sidlog')
    nticks = end_tick + 400
    raw = [r for r in csv.DictReader(open(FIX + 'songs/' + slug + '.csv')) if r['midi']]
    # sequence loop
    seqi = Inst('sequence (pp)', 0x40, 0x06, 0x00, pw=0x600, gm=81)
    seq = [(T0 + k * E8, 6, OX_SEQ[k % 18]) for k in range((98 * BAR) // E8)]
    # fifth under each dyad, with that dyad's own instrument
    v1 = {int(r['tick']): r for r in raw if r['voice'] == '1'}
    v2 = {int(r['tick']): r for r in raw if r['voice'] == '2'}
    fifth = []
    for t in sorted(set(v1) & set(v2)):
        a, b = int(v1[t]['midi']), int(v2[t]['midi'])
        lo = min(a, b)
        assert abs(a - b) in (3, 4)
        r = v2[t]
        ins = dict(wave=int(r['wave']), ad=int(r['ad']), sr=int(r['sr']), pw=0x800, vs=0, vd=0)
        fifth.append((t, int(r['gate_ticks']), lo - 5, ins))
    fifth_inst = Inst('dyad fifth', 0x10, 0xAE, 0xEE, gm=89)
    # countermelody: resolve the score's half-bars, then follow SS's bar order
    score_half = []                       # (score_bar, half, pitch, attacked)
    held = None
    for sb in range(59, 148):
        for h, tok in enumerate(OX_COUNTER[sb].split()):
            if tok == '-':
                score_half.append((sb, h, held, False))
            else:
                held = pname(tok); score_half.append((sb, h, held, True))
    idx = {(sb, h): i for i, (sb, h, _, _) in enumerate(score_half)}
    ss_bars = [(b, b - 39) for b in range(98, 164)] + [(b, b - 51) for b in range(164, 199)]
    attacks = []
    prev_i = None
    for b, sb in ss_bars:
        for h in (0, 1):
            i = idx[(sb, h)]
            _, _, m, att = score_half[i]
            if att or prev_i is None or i != prev_i + 1:
                attacks.append((T0 + b * BAR + h * 30, m))
            prev_i = i
    counter = []
    for k, (t, m) in enumerate(attacks):
        t_next = attacks[k + 1][0] if k + 1 < len(attacks) else end_tick
        counter.append((t, max(4, t_next - t - 3), m))
    ctr = Inst('Synthe 2 countermelody', 0x20, 0x6A, 0xB9, gm=89, vib_cents=8, vib_hz=5.0, vib_delay=20)
    # bass at the score's octave
    bass = [(n['t'], n['g'], n['m'] + 12) for n in notes if n['v'] == 3]
    bassi = Inst('bass (score octave)', 0x10, 0x09, 0x00, gm=38)
    chips = [dict(vol=6, parts=[('Sequence loop pp (score bars 1-3)', seqi, seq),
                                ('Synthe 2 countermelody (score 59-147)', ctr, counter)]),
             dict(vol=9, parts=[('Fifth under SS dyads (derived)', fifth_inst, fifth)]),
             dict(vol=7, parts=[('Bass at score octave (SS bass +12)', bassi, bass)])]
    report = dict(song=7, title="'Oxygene 2' (Jarre)", ss_bars=199, sequence_notes=len(seq), dyad_fifths=len(fifth),
                  counter_notes=len(counter), counter_range='%s-%s' % (nm(min(m for _, _, m in counter)), nm(max(m for _, _, m in counter))),
                  mapping='SS 98-163 = score 59-124; SS 164-198 = score 113-147',
                  caveat='score chord stacks unreadable in the screenshots: the added fifths are derived from SS dyads (root+third)')
    finish(7, slug, nticks, ev, chips, notes, report, end_tick, 8)


# ---------------------------------------------------------------- Enola Gay (song 9)
def enola():
    """Song 9. Source: lead sheet (melody + chord symbols F | Dm | Bb | C, 2 bars each).
    SS: 8th = 13 ticks, bar = 104, bass from tick 269; nine passes of the 8-bar loop (bars 0-71).
    SS v1: riff (bars 0-7), 'Orch.' line (8-15, 32-39), vocal melody an octave BELOW the sheet
    (16-31, 40-71). SS v2 = arpeggio + noise drums.
    Added: pad on the sheet's chords (= SS bass roots); SS v1 doubled +1 octave from bar 8 (the
    sheet's register); SS's own intro riff continued quietly under bars 8-71 (the sheet's lower line
    answers the vocal with riff fragments)."""
    slug = '09_enola_gay'
    notes = load_notes(slug)
    ev = S.load_sidlog(FIX + 'raw/song09.sidlog')
    T0, BAR = 269, 104
    end_tick = end_tick_of(FIX + 'raw/song09.sidlog')
    nticks = end_tick + 400
    v1 = sorted([(n['t'], n['g'], n['m']) for n in notes if n['v'] == 1])
    loop = [('F', [5, 9, 0]), ('F', None), ('Dm', [2, 5, 9]), ('Dm', None), ('Bb', [10, 2, 5]), ('Bb', None), ('C', [0, 4, 7]), ('C', None)]
    pad = Inst('pad', 0x20, 0x80, 0xB9, gm=89, vib_cents=6, vib_hz=4.5, vib_delay=20)
    pv = [[], [], []]; prev = None
    for b in range(0, 73, 2):
        name, pcs = loop[b % 8]
        t = T0 + b * BAR
        t_end = min(t + 2 * BAR, end_tick) if b < 72 else end_tick
        vc = voice_chord(pcs, 57, 70, prev); prev = vc
        for k in range(3):
            pv[k].append((t, max(2, t_end - t - 2), vc[k]))
    dbl = [(t, g, m + 12) for t, g, m in v1 if t >= T0 + 8 * BAR]
    lead = Inst('melody double (sheet register)', 0x20, 0x28, 0xA9, gm=81, vib_cents=8, vib_hz=5.5, vib_delay=16)
    riff8 = [(t - T0, g, m) for t, g, m in v1 if t < T0 + 8 * BAR]           # SS intro riff, 8 bars
    riff = [(T0 + c * 8 * BAR + dt, g, m) for c in range(1, 9) for dt, g, m in riff8 if T0 + c * 8 * BAR + dt < T0 + 72 * BAR]
    riffi = Inst('riff (SS intro, continued)', 0x10, 0x3D, 0xED, gm=81)
    chips = [dict(vol=5, parts=[('Pad chord tone %d (sheet chords)' % (k + 1), pad, pv[k]) for k in range(3)]),
             dict(vol=6, parts=[('SS melody +1 oct (sheet register), bars 8-72', lead, dbl)]),
             dict(vol=4, parts=[('SS intro riff continued under bars 8-71', riffi, riff)])]
    report = dict(song=9, title="'Enola Gay' (OMD)", bars=73, loop='F F | Dm Dm | Bb Bb | C C x9', pad_chords=len(pv[0]),
                  melody_double_notes=len(dbl), riff_notes=len(riff))
    finish(9, slug, nticks, ev, chips, notes, report, end_tick, 0x91)


# ---------------------------------------------------------------- Tubular Bells (song 4)
def tubular():
    slug = '04_tubular_bells'
    notes = load_notes(slug)
    ev = S.load_sidlog(FIX + 'raw/song04.sidlog')
    last = max(n['t'] + n['g'] for n in notes)
    nticks = last + 400
    mvol = [(t, r, v & 15) for t, r, v in ev if r == 24]
    bass = [(n['t'], n['g'], n['m']) for n in notes if n['v'] == 2 and n['m'] < 50]
    riff = sorted([(n['t'], n['g'], n['m']) for n in notes if n['v'] == 1 or (n['v'] == 2 and n['m'] >= 60)])
    t_bass = bass[0][0]
    # A natural minor diatonic triads
    qual = {9: 'min', 11: 'dim', 0: 'maj', 2: 'min', 4: 'min', 5: 'maj', 7: 'maj'}
    pad = Inst('organ pad', 0x20, 0x80, 0xB9, gm=19, gain=0.3, vib_cents=5, vib_hz=4.5, vib_delay=20)
    # harmony changes only on structural bass notes (>= quarter) that leave the current triad;
    # short passing notes (C D E C B between A and G) do not change the chord.
    changes = []
    cur = None
    for t, g, m in bass:
        if g < 24:
            continue
        if cur is not None and m % 12 in cur:
            continue
        pcs = triad(m % 12, qual.get(m % 12, 'maj'))
        if m % 12 == 11:
            pcs = [7, 11, 2]                    # B in bass: G/B (score: G+B dyads)
        cur = set(pcs)
        changes.append((t, pcs))
    pv = [[], [], []]; prev = None
    for i, (t, pcs) in enumerate(changes):
        t_end = changes[i + 1][0] if i + 1 < len(changes) else last
        vc = voice_chord(pcs, 55, 69, prev); prev = vc
        for k in range(3):
            pv[k].append((t, max(2, t_end - t - 1), vc[k]))
    glock = Inst('glockenspiel', 0x10, 0x06, 0x06, gm=9, gain=0.3)
    parts = [('Glockenspiel (SS riff +1 oct, from bass entry)', glock, [(t, 6, m + 12) for t, g, m in riff if t >= t_bass])]
    parts += [('Organ pad tone %d (diatonic on SS bass)' % (k + 1), pad, pv[k]) for k in range(3)]
    chips = [dict(vol=5, follow=True, parts=parts[1:4]), dict(vol=5, follow=True, parts=parts[0:1])]  # pad .3, glock .3; follow SS volume ramp
    report = dict(song=4, title='Tubular Bells (Oldfield)', riff_notes=len(riff), bass_notes=len(bass), bass_entry_tick=t_bass,
                  bass_roots=sorted({nm(m) for _, _, m in bass}),
                  chord_changes=['%d:%s' % ((t - 61) // 12, '-'.join(NAMES[p] for p in pcs)) for t, pcs in changes])
    finish(4, slug, nticks, ev, chips, notes, report, end_tick_of(FIX + 'raw/song04.sidlog'), 5)


# ---------------------------------------------------------------- Buckaroo Banzai (Swinth 2 test, solo song)
BB_MIDI = ROOT + 'sources/Original Songs/Adventures_Of_Buckaroo_Banzai-Adventures_Of_Buckaroo_Banzai.mid'


def midi_tracks(path, scale=1.0):
    """MIDI -> {track index: [(tick, gate, midi, velocity)]}, 60 Hz ticks. Each note is placed by
    rounding its absolute time, so rounding error never accumulates (123 BPM = 29.27 ticks/beat).
    scale: time factor (tempo change), e.g. 123/129.31 plays the MIDI at the recording's tempo."""
    import pretty_midi
    import warnings
    with warnings.catch_warnings():
        warnings.simplefilter('ignore')
        pm = pretty_midi.PrettyMIDI(path)
    out = {}
    for i, ins in enumerate(pm.instruments):
        out[i] = sorted((1 + int(round(n.start * scale * S.TICK_HZ)), max(1, int(round((n.end - n.start) * scale * S.TICK_HZ))), n.pitch, n.velocity)
                        for n in ins.notes)
    return out


def allocate(notes, nslots, mono, steal=0, is_free=None):
    """Split a track into nslots monophonic lines. mono: a new note cuts the sounding one (the
    encoder shortens its gate); chords at the same tick keep the highest note. Otherwise a note
    takes a free line (preferring the line it used last), and is dropped when none is free.
    steal > 0: when no line is free, take the line whose note ends soonest if it ends within steal
    ticks (a legato hand-over: the encoder shortens the old note) instead of dropping the new one.
    is_free(k, t, g): extra test for lines shared with notes placed earlier (another part)."""
    lines = [[] for _ in range(nslots)]
    busy = [0] * nslots
    dropped = 0
    for t, g, m, vel in notes:
        if mono:
            ln = lines[0]
            if ln and ln[-1][0] >= t - 2:          # same onset (chord / doubled note): keep the higher
                if m > ln[-1][2]:
                    ln[-1] = (t, g, m, vel)
                else:
                    dropped += 1
                continue
            ln.append((t, g, m, vel))
            continue
        free = [k for k in range(nslots) if busy[k] <= t and (is_free is None or is_free(k, t, g))]
        if not free and steal:
            cand = [j for j in range(nslots) if is_free is None or is_free(j, t, g)]   # never a line another part uses
            if cand:
                k = min(cand, key=lambda j: busy[j])
                if busy[k] - t <= steal:
                    free = [k]
        if not free:
            dropped += 1
            continue
        k = free[0]
        lines[k].append((t, g, m, vel)); busy[k] = t + g
    return lines, dropped


def buckaroo_v1():
    """(first draft, kept for reference: the MIDI's parts as sequenced)
    Swinth 2 test, played as a SOLO song in slot 2 (no Synth Sample song underneath).
    Source: fan MIDI sequence (tracks: 0 bass, 1 'gunshot' ticks, 2 march piano, 3 flute lead,
    4 crystal, 5 choir pad, 6 rain arpeggio; 7-9 synth strings = the ending from ~192 s).
    9 voices (chips 1-3). Main theme and ending never overlap, so the ending reuses the voices
    with per-note instrument changes. SID has no per-voice volume: velocity sets the sustain
    level of sustained sounds; quiet decaying parts sit on the quiet chip."""
    sys.path.insert(0, C64U)
    import xdata as X
    slug = '02_buckaroo_banzai'
    tr = midi_tracks(BB_MIDI)

    def idict(i, s=None):
        sr = i.sr if s is None else (s << 4) | (i.sr & 15)
        return dict(wave=i.wave, ad=i.ad, sr=sr, pw=i.pw, vs=X.vib_shift(i.vib_cents), vd=i.vib_delay)

    def sus(vel, vmax, lo=5):                     # velocity -> sustain level lo..15
        return max(lo, min(15, int(round(15 * vel / vmax))))

    # instruments (wave without gate bit, AD, SR); starting points, tuned by ear later
    flute = Inst('flute lead', 0x10, 0x48, 0xC8, vib_cents=12, vib_hz=5.0, vib_delay=14, gm=73)
    bass = Inst('bass', 0x40, 0x08, 0x54, pw=0x400, gm=33)
    piano = Inst('march piano', 0x40, 0x0B, 0x00, pw=0x600, gm=0)
    choir = Inst('choir pad', 0x20, 0xA0, 0xCA, vib_cents=6, vib_hz=4.0, vib_delay=24, gm=91)
    tick = Inst('ticks (gunshot track)', 0x80, 0x04, 0x00, gm=115)
    rain = Inst('rain arpeggio', 0x40, 0x06, 0x00, pw=0x200, gm=96)
    crystal = Inst('crystal', 0x10, 0x09, 0x00, gm=98)
    strings = Inst('synth strings', 0x20, 0x85, 0xC9, vib_cents=10, vib_hz=5.0, vib_delay=20, gm=51)
    lowstr = Inst('low strings', 0x20, 0x84, 0xCA, gm=51)

    rep = dict(song=2, title='The Adventures of Buckaroo Banzai (fan MIDI sequence)', solo=True, dropped={})
    slots = [[] for _ in range(9)]                 # 3 per chip

    def put(track, slot_ids, inst, mono, vel_sus=None, pitch=None):
        lines, dr = allocate(tr[track], len(slot_ids), mono)
        rep['dropped'][str(track)] = dr
        for k, ln in zip(slot_ids, lines):
            for t, g, m, vel in ln:
                d = idict(inst, sus(vel, vel_sus) if vel_sus else None)
                slots[k].append((t, g, pitch if pitch is not None else m, d))

    # chip 1 (loud): flute lead, bass, march piano   | ending: track 7 melody, track 9 bass + pedal
    put(3, [0], flute, True)
    put(0, [1], bass, True)
    put(2, [2], piano, True)
    # chip 2 (pad): choir, 3 lines                    | ending: track 7 pedal, track 8 pedal + melody
    put(5, [3, 4, 5], choir, False, vel_sus=60)
    # chip 3 (quiet): ticks, rain arpeggio, crystal  | ending: third line of track 9
    put(1, [6], tick, True, pitch=96)              # noise, high register = a soft tick
    put(6, [7], rain, True)
    put(4, [8], crystal, True)
    # ending (tracks 7-9 start at ~192.6 s; main parts end by ~187.3 s)
    put(7, [3, 0], strings, False, vel_sus=67)
    put(8, [4, 5], strings, False, vel_sus=67)
    put(9, [2, 1, 6], lowstr, False, vel_sus=96)

    names = ['flute lead / strings melody', 'bass / low strings', 'march piano / low strings pedal',
             'choir 1 / strings pedal', 'choir 2 / strings pedal 8va', 'choir 3 / strings melody 8va',
             'ticks / low strings fifth', 'rain arpeggio', 'crystal']
    defaults = [flute, bass, piano, choir, choir, choir, tick, rain, crystal]
    for k in range(9):
        sl = sorted(slots[k], key=lambda n: n[:3])
        for a, b in zip(sl, sl[1:]):
            assert b[0] > a[0], ('slot %d: two notes on tick %d' % (k, b[0]))
        slots[k] = sl
    vols = [15, 11, 8]
    chips = [dict(vol=vols[c], follow=False, parts=[(names[3 * c + v], defaults[3 * c + v], slots[3 * c + v]) for v in range(3)])
             for c in range(3)]
    last = max(t + g for sl in slots for t, g, m, d in sl)
    nticks = last + X.RING + 120
    rep.update(notes={names[k]: len(slots[k]) for k in range(9)}, last_note_end_tick=last, seconds=round(last / 60.0, 1),
               chip_volumes=vols)
    finish(2, slug, nticks, [], chips, [], rep, nticks + 1, 3, solo=True)


def buckaroo(cand=False):
    """cand=True (2026-11-11, user: current version 'ok ... could be better', don't replace it until we
    agree): candidate built alongside, slug 10_buckaroo_banzai_cand (own preview WAV + spec; build.py
    does not use it). See buckaroo_cand_changes() below for what it changes and why.
    Swinth 2 test, SOLO song in slot 2. Notes from the fan MIDI; parts, registers, tempo and
    sounds from the recording ('Buckaroo Banzai End Credits (Textless Version)'), measured with
    transcribe/02_buckaroo/ (basic-pitch notes, beat tracking, drum bands, harmonic profiles):
    - tempo 129.31 BPM (MIDI 123): the MIDI is time-scaled, same structure (main theme ~178 s).
    - drums: a march hit on EVERY beat, kick + snare/clap bands equally strong (the MIDI's quiet
      'gunshot' quarter notes were the sequencer's stand-in) -> kick and snare voices.
    - bass: recording plays the line an octave ABOVE the MIDI (A2, not A1); bright, falling
      harmonics (filtered-saw type), plucky 8ths (~8 dB drop per 8th) -> saw, fast decay.
    - 'bounce': a plucked line two octaves above the bass on every 8th (A3), marimba-like decay;
      not in the MIDI at all -> bass +24 on a triangle pluck.
    - lead: an octave ABOVE the MIDI flute (C#6 not C#5), mellow (f0-dominant, h2 -11 dB, h3 -16 dB)
      -> pulse 37% (h2 -8, h3 -17), sustained, vibrato.
    - choir pad 2 lines, rain arpeggio and crystal kept; march piano and gunshot ticks dropped.
    Ending (strings, no drums in the recording either) as in buckaroo_v1."""
    sys.path.insert(0, C64U)
    import xdata as X
    slug = '02_buckaroo_banzai' if not cand else '10_buckaroo_banzai_cand'   # was: slug = '02_buckaroo_banzai'
    BPM_REC, BPM_MIDI = 129.31, 123.0002214
    # 28 ticks per beat = 128.57 BPM (0.6 % under the record): whole-tick 8ths (14) and 16ths (7),
    # so repeated bars encode identically and the LZ can share them (song must fit 8 KB)
    BPM_PLAY = 3600.0 / 28
    scale = BPM_MIDI / BPM_PLAY
    tr = midi_tracks(BB_MIDI, scale)
    bt = 28.0                                       # ticks per beat
    qerr = []

    def quant(notes):                               # main theme: onsets + lengths to the 16th grid
        out = []
        for t, g, m, v in notes:
            tq = 1 + int(round((t - 1) / 7.0)) * 7
            qerr.append(abs(tq - t))
            out.append((tq, max(3, int(round(g / 7.0)) * 7 - 1), m, v))
        return out
    for k in range(7):
        tr[k] = quant(tr[k])

    def idict(i, s=None):
        sr = i.sr if s is None else (s << 4) | (i.sr & 15)
        return dict(wave=i.wave, ad=i.ad, sr=sr, pw=i.pw, vs=X.vib_shift(i.vib_cents), vd=i.vib_delay)

    def sus(vel, vmax, lo=5):
        return max(lo, min(15, int(round(15 * vel / vmax))))

    lead = Inst('lead (whistle)', 0x40, 0x28, 0xD8, pw=0x600, vib_cents=14, vib_hz=5.0, vib_delay=12, gm=80)
    if cand:                                        # quieter lead (sustain 13 -> 7; measured: 1-2 kHz share 47% -> 25%, record 8%; sustain 5 gave 20%
                                                    # but risks burying the tune), see buckaroo_cand_changes
        lead = Inst('lead (whistle)', 0x40, 0x28, 0x78, pw=0x600, vib_cents=14, vib_hz=5.0, vib_delay=12, gm=80)
    bass = Inst('synth bass', 0x20, 0x06, 0x60, gm=38)
    bounce = Inst('bounce pluck', 0x10, 0x05, 0x00, gm=12)
    kick = Inst('kick', 0x40, 0x05, 0x00, pw=0x800, gm=116)
    snare = Inst('snare/clap', 0x80, 0x05, 0x00, gm=115)
    choir = Inst('choir pad', 0x20, 0xA0, 0xCA, vib_cents=6, vib_hz=4.0, vib_delay=24, gm=91)
    rain = Inst('rain arpeggio', 0x40, 0x06, 0x00, pw=0x200, gm=96)
    crystal = Inst('crystal', 0x10, 0x09, 0x00, gm=98)
    strings = Inst('synth strings', 0x20, 0x85, 0xC9, vib_cents=10, vib_hz=5.0, vib_delay=20, gm=51)
    lowstr = Inst('low strings', 0x20, 0x84, 0xCA, gm=51)

    rep = dict(song=2, title='The Adventures of Buckaroo Banzai (end credits)' + (' CANDIDATE' if cand else ''), solo=True, tempo_bpm=round(BPM_PLAY, 2), dropped={})
    slots = [[] for _ in range(9)]

    def put(notes, slot_ids, inst, mono, key, vel_sus=None, shift=0, pitch=None, loud=None, steal=0):
        """loud=(vel, inst2): notes at or above that velocity use inst2 instead."""
        lines, dr = allocate(notes, len(slot_ids), mono, steal,
                             lambda j, t, g: all(b[0] + b[1] + 2 < t or b[0] > t + g + 2 for b in slots[slot_ids[j]]))
        rep['dropped'][key] = dr
        for k, ln in zip(slot_ids, lines):
            for t, g, m, vel in ln:
                i = loud[1] if loud and vel >= loud[0] else inst
                slots[k].append((t, g, pitch if pitch is not None else m + shift, idict(i, sus(vel, vel_sus) if vel_sus else None)))

    # beat grid from the MIDI's own beat track (the 'gunshot' quarter notes), snapped to the grid
    # FIX 2026-11-07 (user: 'timing gets all weird about 1:15'): the MIDI's beat track sits on the
    # OFF-beats from beat 61 to 189 and 316 on (the recording's drums stay on the beat throughout:
    # measured, 0/4/8/12 pattern in every window). Snapping a hit that lies half-way between two
    # beats rounds either way, so beats went missing / doubled once the fan's timing hovered at .5.
    # Now: drums on the fixed grid, on every beat within 15 ticks (~half a beat) of a beat-track
    # note (keeps the breaks where that track rests).
    # was: beats = sorted({1 + int(round(round((t - 1) / bt) * bt)) for t, g, m, v in tr[1]})
    nb = int(max(t for t, g, m, v in tr[1]) / bt) + 2
    beats = [1 + 28 * b for b in range(nb) if any(abs(t - (1 + 28 * b)) <= 15 for t, g, m, v in tr[1])]
    drums = [(t, 4, 0, 100) for t in beats]
    # chip 1 (vol 15): lead, bass, kick | chip 2 (vol 11): snare, bounce, rain | chip 3 (vol 9): choir x2, crystal
    # FIX 2026-11-07 (user: 'the part at 1:06 is kinda slow, the lower synth is not keeping up'):
    # the MIDI hands the melody to the choir track (velocity >= 35; the pad chords are 9-31) at
    # beats 143-159 while the lead rests, an octave below the lead's register. The recording plays
    # that passage on the high lead, as in the first cycle. The choir's 500 ms attack never opened on
    # those short notes. Now: choir melody notes with no lead note sounding -> lead voice (+12, the
    # lead's register); the rest of the choir melody (a lower line under the lead, ~2:06) keeps the
    # choir voices but with a fast-attack sound.
    # was: put(tr[3], [0], lead, True, 'lead', shift=12)
    lead_span = [(t, t + g) for t, g, m, v in tr[3]]
    to_lead = [n for n in tr[5] if n[3] >= 35 and n[2] >= 57 and not any(a < n[0] + n[1] and b > n[0] for a, b in lead_span)]
    tr[5] = [n for n in tr[5] if n not in to_lead]
    rep['choir_melody_to_lead'] = len(to_lead)
    # FIX 2 2026-11-07 (user: 'at 1:06-1:07 it's skipping a note'): that choir passage was played in
    # loosely (B5/C#6 a 16th apart at beat 144, others off the 8th grid). It is the lead's phrase from
    # beats 15.5-31.5, note for note, exactly one cycle (127.5 beats = 3570 ticks) later -> use the
    # lead's clean first-cycle notes there instead.
    # was: put(sorted(tr[3] + to_lead), [0], lead, True, 'lead', shift=12)
    src = [(t + 3570, g, m, v) for t, g, m, v in tr[3] if 1 + int(15.3 * 28) <= t < 1 + int(31.5 * 28)]
    assert [n[2] for n in src] == [n[2] for n in sorted(to_lead)], 'replacement phrase differs from the choir passage'
    rep['phrase_check'] = dict(choir=[m for t, g, m, v in sorted(to_lead)], lead_cycle1=[m for t, g, m, v in src])
    LEAD_SLOT, BOUNCE_SLOT = (0, 4) if not cand else (4, 0)   # cand: lead to chip 2, bounce to chip 1
    # was: put(sorted(tr[3] + src), [0], lead, True, 'lead', shift=12)
    put(sorted(tr[3] + src), [LEAD_SLOT], lead, True, 'lead', shift=12)
    # same problem at ~2:06 (beats 270-285): the choir doubles the lead an octave down, played up to a
    # quarter beat early -> lands a 16th ahead of the lead. Use the lead's own notes, -12, instead.
    w0, w1 = 1 + 265 * 28, 1 + 290 * 28
    loose = [n for n in tr[5] if n[3] >= 35 and w0 <= n[0] < w1]
    dbl_src = [(t, g, m - 12, 50) for t, g, m, v in tr[3] if loose and min(n[0] for n in loose) - 14 <= t <= max(n[0] for n in loose) + 14]
    rep['loose_double_replaced'] = [len(loose), len(dbl_src)]
    tr[5] = sorted([n for n in tr[5] if n not in loose] + dbl_src)
    if cand:
        buckaroo_cand_changes(tr, rep)
    put(tr[0], [1], bass, True, 'bass', shift=12)
    put(drums, [2], kick, True, 'kick', pitch=33)
    put(drums, [3], snare, True, 'snare', pitch=88)
    # was: put(tr[0], [4], bounce, True, 'bounce', shift=24)
    put(tr[0], [BOUNCE_SLOT], bounce, True, 'bounce', shift=24)
    put(tr[6], [5], rain, True, 'rain')
    choirmel = Inst('choir melody (fast attack)', 0x20, 0x26, 0xA9, vib_cents=8, vib_hz=5.0, vib_delay=16, gm=91)
    # was: put(tr[5], [6, 7], choir, False, 'choir', vel_sus=60)
    # FIX 2026-11-07: 3-note pad chords on 2 lines lost the chord's 3rd/7th about 9 times; the crystal
    # voice is idle most of the time, so the choir may borrow it whenever it is free (crystal first).
    # was: put(tr[5], [6, 7], choir, ...); put(tr[4], [8], crystal, True, 'crystal')
    put(tr[4], [8], crystal, True, 'crystal')
    put(tr[5], [6, 7, 8], choir, False, 'choir', vel_sus=60, loud=(35, choirmel), steal=14)
    end0 = min(t for t, g, m, v in tr[7])
    assert all(t + g < end0 for k in range(9) for t, g, m, d in slots[k]), 'main theme overlaps the ending'
    # FIX 2026-11-07 (user: 'the section at 3:15 is also missing notes'): legato hand-overs in the
    # string melody need a third line while the pedal holds; with 2 lines the new note was dropped
    # (3:15.8, 3:16.6, 3:18.0, 3:18.9, ...). Now the drum voices (idle in the ending) give each string
    # track a third line, and a note that would be dropped cuts a note that is about to end instead.
    # was: put(tr[7], [6, 0], strings, ...); put(tr[8], [7, 8], strings, ...); steal off
    put(tr[7], [6, 0, 2], strings, False, 'strings 1', vel_sus=67, steal=28)
    put(tr[8], [7, 8, 3], strings, False, 'strings 2 (8va)', vel_sus=67, steal=28)
    put(tr[9], [1, 4, 5], lowstr, False, 'low strings', vel_sus=96, steal=28)

    names = ['lead / strings melody', 'synth bass / low strings', 'kick / strings',
             'snare / clap / strings 8va', 'bounce pluck / low strings', 'rain arpeggio / low strings',
             'choir 1 / strings pedal', 'choir 2 / strings pedal 8va', 'crystal / strings melody 8va']
    defaults = [lead, bass, kick, snare, bounce, rain, choir, choir, crystal]
    if cand:
        names[0], names[4] = 'bounce pluck / strings melody', 'lead / low strings'
        defaults[0], defaults[4] = bounce, lead
    for k in range(9):
        sl = sorted(slots[k], key=lambda n: n[:3])
        for a, b in zip(sl, sl[1:]):
            assert b[0] > a[0], ('slot %d: two notes on tick %d' % (k, b[0]))
        slots[k] = sl
    vols = [15, 11, 9]
    chips = [dict(vol=vols[c], follow=False, parts=[(names[3 * c + v], defaults[3 * c + v], slots[3 * c + v]) for v in range(3)])
             for c in range(3)]
    last = max(t + g for sl in slots for t, g, m, d in sl)
    nticks = last + X.RING + 120
    rep.update(quant_err_ticks=dict(mean=round(sum(qerr) / len(qerr), 2), over2=sum(1 for e in qerr if e > 2), n=len(qerr)))
    rep.update(notes={names[k]: len(slots[k]) for k in range(9)}, beats=len(beats), last_note_end_tick=last,
               seconds=round(last / 60.0, 1), chip_volumes=vols)
    finish(2, slug, nticks, [], chips, [], rep, nticks + 1, 3, solo=True, copy_min='auto')


def buckaroo_cand_changes(tr, rep):
    """Candidate changes (2026-11-11), measured against the recording (transcribe/02_buckaroo/analysis/bb_*.py: beat-synchronous
    chroma, record beats = transcribe/02_buckaroo/beats.npy, record beat i = our beat i+4, the B section
    sits a further 2 beats later on the record). In each of the 3 cycles the bass runs
    Eb | C | Ab (8 beats) | Eb | C | Ab | A:
    1. the record goes Ab (4) -> Db (4) where the MIDI holds Ab for 8 beats -> 2nd half of that Ab = Db.
    2. the record's second C is G (bass G2: Eb | G | Ab | A climbs into the A section) -> G.
    3. the record's figure over this B section (beats Eb..A), in 8ths, same in all 3 cycles:
       on the beat Eb4, off the beat Bb3 (Ab3 over Ab), plus a high Bb5 pedal over Eb / C / G.
       The MIDI's 16th Eb arpeggio (G4 Eb4 Eb5 Bb4, the 'rain' part) is replaced there by the low
       figure; the Bb5 pedal goes on the crystal voice (idle in this section).
    tr: MIDI tracks after quantising (pitches before the +12 bass shift). Edits tr[0], tr[4], tr[6]."""
    bass = sorted(tr[0])
    runs = []                                       # [pitch, [notes]]
    for n in bass:
        if runs and runs[-1][0] == n[2]:
            runs[-1][1].append(n)
        else:
            runs.append([n[2], [n]])
    pat = [27, 24, 32, 27, 24, 32, 33]              # Eb1 C1 Ab1 Eb1 C1 Ab1 A1 (MIDI octave)
    hits = [i for i in range(len(runs) - len(pat) + 1) if [r[0] for r in runs[i:i + len(pat)]] == pat]
    assert len(hits) == 3, ('B section bass pattern found %d times' % len(hits), hits)
    newbass = {}
    win = []
    for i in hits:
        ab = runs[i + 2][1]
        a0, a1 = ab[0][0], ab[-1][0] + ab[-1][1]
        assert 220 <= a1 - a0 <= 228, ('first Ab run is not 8 beats', a1 - a0)
        mid = a0 + 112
        for n in ab:
            if n[0] >= mid:
                newbass[n] = (n[0], n[1], 25, n[3])          # Ab1 -> Db1
        for n in runs[i + 4][1]:
            newbass[n] = (n[0], n[1], 31, n[3])              # C1 -> G1
        win.append((runs[i][1][0][0], runs[i + 6][1][0][0]))
    rep['cand_bass_changed'] = len(newbass)
    tr[0] = sorted(newbass.get(n, n) for n in bass)
    chord_at = []                                   # (tick, pitch class) of the edited bass
    for t, g, m, v in tr[0]:
        chord_at.append((t, m % 12))

    def chord(t):
        c = None
        for tt, pc in chord_at:
            if tt <= t:
                c = pc
            else:
                break
        return c
    fig, ped = [], []
    for w0, w1 in win:
        for t in range(w0, w1, 14):                 # 8ths (28 ticks per beat)
            pc = chord(t)
            onbeat = (t - w0) % 28 == 0
            fig.append((t, 10, 63 if onbeat else (56 if pc == 8 else 58), 80))     # Eb4 | Bb3 / Ab3
            if pc in (3, 0, 7):                     # Eb, C, G: high Bb5 pedal
                ped.append((t, 8, 82, 80))
    old = len(tr[6])
    tr[6] = sorted([n for n in tr[6] if not any(w0 <= n[0] < w1 for w0, w1 in win)] + fig)
    assert not any(w0 <= n[0] < w1 for n in tr[4] for w0, w1 in win), 'crystal is not idle in the B section'
    tr[4] = sorted(tr[4] + ped)
    rep['cand_figure'] = dict(rain_before=old, rain_after=len(tr[6]), figure=len(fig), pedal=len(ped), windows=win)


# ---------------------------------------------------------------- Swinth 2 batch 2 (2026-11-08)
LAB_MIDI = ROOT + 'sources/Original Songs/labyrinth.mid'
MG_MIDI = ROOT + 'sources/Original Songs/08 - Memories of Green.mid'
BR_MIDI = ROOT + 'sources/Original Songs/11 - Blade Runner (end titles).mid'


def _solo(X, slots):
    """Shared helpers for the solo-song arrangements: instrument dict, free-line test, placement."""
    def idict(i):
        return dict(wave=i.wave, ad=i.ad, sr=i.sr, pw=i.pw, vs=X.vib_shift(i.vib_cents), vd=i.vib_delay)

    def free(k, t, g):
        return all(b[0] + b[1] + 2 < t or b[0] > t + g + 2 for b in slots[k])

    def put(notes, ids, inst, mono, shift=0.0, steal=0, pitch=None, check=True):
        """notes (t, g, m, vel) -> lines on slots ids. Returns dropped count."""
        lines, dr = allocate(sorted(notes), len(ids), mono, steal, (lambda j, t, g: free(ids[j], t, g)) if check else None)
        for k, ln in zip(ids, lines):
            for t, g, m, v in ln:
                slots[k].append((t, g, (pitch if pitch is not None else m) + shift, idict(inst)))
        return dr
    return idict, free, put


def _check_slots(slots):
    for k in range(len(slots)):
        sl = sorted(slots[k], key=lambda n: n[:3])
        for a, b in zip(sl, sl[1:]):
            assert b[0] > a[0], ('slot %d: two notes on tick %d' % (k, b[0]))
        slots[k] = sl


def labyrinth():
    """Swinth 2: Labyrinth (incidental music), SOLO song 13. Source: labyrinth.mid only (no recording
    supplied). C minor, 117 BPM as written (absolute 60 Hz timing). The MIDI doubles every part on two
    tracks, so 4 real parts: Cm(add9) arpeggio in 8ths (pad + harp an octave up), melody (sci-fi lead +
    strings), C2+C3 bass, and a counter-run.
    My calls: the melody is lead + strings in unison, strings 7 cents sharp (chorus); the pad arpeggio
    rings on 2 alternating voices so each note overlaps the next; the harp gets a soft echo 3 eighths
    later on the quiet chip."""
    sys.path.insert(0, C64U)
    import xdata as X
    slug = '13_labyrinth'
    tr = midi_tracks(LAB_MIDI)
    slots = [[] for _ in range(9)]
    idict, free, put = _solo(X, slots)
    e8 = 60.0 * 60.0 / 117.0 / 2.0                 # 8th note in ticks
    lead = Inst('sci-fi lead', 0x40, 0x26, 0xA8, pw=0x700, vib_cents=10, vib_hz=5.0, vib_delay=18, gm=81)
    strings = Inst('strings (unison, +7 cents)', 0x20, 0x86, 0xB9, vib_cents=6, vib_hz=4.5, vib_delay=24, gm=49)
    hum = Inst('hum bass C2', 0x20, 0x95, 0xEA, gm=89)
    hum8 = Inst('hum bass C3', 0x10, 0x95, 0xEA, gm=89)
    run = Inst('counter-run', 0x40, 0x08, 0x68, pw=0x500, gm=103)
    harp = Inst('harp', 0x10, 0x09, 0x00, gm=46)
    pad = Inst('pad arpeggio', 0x20, 0x47, 0x89, gm=88)
    rep = dict(song=13, title='Labyrinth (incidental music, MIDI)', solo=True, dropped={})
    rep['dropped']['lead'] = put(tr[1], [0], lead, True)
    rep['dropped']['strings'] = put(tr[3], [1], strings, True, shift=0.07)
    rep['dropped']['bass C2'] = put([n for n in tr[4] if n[2] < 42], [2], hum, True)
    rep['dropped']['run'] = put(tr[5], [3], run, True)
    rep['dropped']['harp'] = put(tr[2], [4], harp, True)
    rep['dropped']['bass C3'] = put([n for n in tr[4] if n[2] >= 42], [5], hum8, True)
    ring = [(t, int(round(2 * e8)) - 1, m, v) for t, g, m, v in tr[0]]          # each note rings 2 eighths
    rep['dropped']['pad'] = put(ring, [6, 7], pad, False)
    d = int(round(3 * e8))
    rep['dropped']['harp echo'] = put([(t + d, g, m, v) for t, g, m, v in tr[2]], [8], harp, True)
    _check_slots(slots)
    names = ['sci-fi lead', 'strings (unison)', 'hum bass C2', 'counter-run', 'harp', 'hum bass C3', 'pad arp 1', 'pad arp 2', 'harp echo']
    defaults = [lead, strings, hum, run, harp, hum8, pad, pad, harp]
    vols = [15, 11, 8]
    chips = [dict(vol=vols[c], follow=False, parts=[(names[3 * c + v], defaults[3 * c + v], slots[3 * c + v]) for v in range(3)]) for c in range(3)]
    last = max(t + g for sl in slots for t, g, m, d in sl)
    nticks = last + X.RING + 120
    rep.update(notes={names[k]: len(slots[k]) for k in range(9)}, seconds=round(last / 60.0, 1), chip_volumes=vols)
    finish(13, slug, nticks, [], chips, [], rep, nticks + 1, 0x0A, solo=True, copy_min='auto')


def memories_opening():
    """(first version, kept: the MIDI's 40 s only; user 2026-11-08: "if you can make memories of green
    the full song, that'd be better" -> memories() below)
    Swinth 2: Memories of Green (Vangelis, Blade Runner), SOLO song 11. Notes: '08 - Memories of
    Green.mid' (63 piano notes + two 'effect' tracks). Measured against the recording (08 - Memories of
    Green.flac, 305 s): the MIDI is the record's OPENING ~40 s only (same F#6-C#6-D6 motif, D/A bass
    entry), played ~3.5 % slower and starting 3 s later; the record is tuned 28 cents flat.
    -> MIDI time x0.965, 3 s earlier, every pitch -28 cents (it is a solo song: no Synth Sample to
    match). Piano on 4 voices (the oldest note gives way, as a decaying piano note would); the A6
    'drip' and the high F# chimes keep their own voices; soft echoes of both on the quiet chip."""
    sys.path.insert(0, C64U)
    import xdata as X
    slug = '11_memories_of_green'
    tr = midi_tracks(MG_MIDI, 0.965)
    sh = 180                                       # 3 s earlier
    for k in tr:
        tr[k] = [(t - sh, g, m, v) for t, g, m, v in tr[k]]
        assert all(n[0] >= 1 for n in tr[k])
    slots = [[] for _ in range(9)]
    idict, free, put = _solo(X, slots)
    TUNE = -0.28
    piano = Inst('piano', 0x40, 0x0B, 0x00, pw=0x600, gm=0)
    drip = Inst('drip (A6)', 0x10, 0x05, 0x00, gm=12)
    chime = Inst('chime', 0x10, 0x0A, 0x00, gm=14)
    rep = dict(song=11, title='Memories of Green (opening, MIDI + recording)', solo=True, dropped={}, tuning_cents=-28, time_scale=0.965)
    rep['dropped']['piano'] = put(tr[1], [0, 1, 2, 3], piano, False, shift=TUNE, steal=100000)
    rep['dropped']['drip'] = put(tr[0], [4], drip, True, shift=TUNE)
    rep['dropped']['chime'] = put(tr[2], [5], chime, True, shift=TUNE)
    rep['dropped']['drip echo'] = put([(t + 22, g, m, v) for t, g, m, v in tr[0]], [6], drip, True, shift=TUNE)
    rep['dropped']['chime echo'] = put([(t + 30, g, m, v) for t, g, m, v in tr[2]], [7], chime, True, shift=TUNE)
    rep['dropped']['chime echo 2'] = put([(t + 60, g, m, v) for t, g, m, v in tr[2]], [8], chime, True, shift=TUNE)
    _check_slots(slots)
    names = ['piano 1', 'piano 2', 'piano 3', 'piano 4', 'drip (A6)', 'chime', 'drip echo', 'chime echo', 'chime echo 2']
    defaults = [piano, piano, piano, piano, drip, chime, drip, chime, chime]
    vols = [13, 13, 7]
    chips = [dict(vol=vols[c], follow=False, parts=[(names[3 * c + v], defaults[3 * c + v], slots[3 * c + v]) for v in range(3)]) for c in range(3)]
    last = max(t + g for sl in slots for t, g, m, d in sl)
    nticks = last + X.RING + 180
    rep.update(notes={names[k]: len(slots[k]) for k in range(9)}, seconds=round(last / 60.0, 1), chip_volumes=vols)
    finish(11, slug, nticks, [], chips, [], rep, nticks + 1, 0x0A, solo=True, copy_min='auto')


def bladerunner():
    """Swinth 2: Blade Runner (end titles), SOLO song 12. Notes: '11 - Blade Runner (end titles).mid'
    (15 tracks). Measured against the recording (11 - Blade Runner (end titles).flac, 279 s;
    transcribe/12_blade_runner/):
    - tempo 113.16 BPM, steady (tambourine 16ths, 12-266 s); the MIDI runs at 119.
      -> 32 ticks per beat = 112.5 BPM (0.6 % under): 16ths land on whole ticks (8).
    - structure: per-beat chroma alignment + the recording's bass notes show one extra INSTRUMENTAL
      pass of the chord progression before the theme (bass C ... G, F, Ab ... C; theme enters at 62 s,
      MIDI beat 48 -> recording beat ~118). -> timeline = MIDI beats 0-112 without the melody
      (intro pass), then MIDI beats 48-440 (+64 beats). ~269 s.
    - pitch bends (RPN ranges: drone +-12, Saw Bend +-24 semitones) played as tied notes: the intro
      drone glides down an octave onto G2/C3, the C6 swells swoop down from up to 2 octaves above.
    Voices: lead (theme), sequencer bass, timpani/toms/kick | 3 pad voices (chords; drone; later the
    octave-down strings) | tambourine/maracas/snare/crash, FX (swells, tinkles, metal pad, harp runs),
    counter-melody (Saw track) / slow strings."""
    sys.path.insert(0, C64U)
    import xdata as X
    import pretty_midi
    import warnings
    slug = '12_blade_runner'
    with warnings.catch_warnings():
        warnings.simplefilter('ignore')
        pm = pretty_midi.PrettyMIDI(BR_MIDI)
    MB = 60.0 / 119.0                              # MIDI seconds per beat
    TPB = 32
    INTRO_END, MAIN_FROM, SHIFT = 112, 48, 64

    def tk(B):
        return 1 + int(round(B * TPB))

    def notes_of(i, passes=('intro', 'main')):
        """MIDI track i -> [(t, g, m, vel, b_midi, B_new)] on the new timeline."""
        out = []
        for n in pm.instruments[i].notes:
            b = n.start / MB
            d = (n.end - n.start) / MB
            for p in passes:
                if p == 'intro' and b < INTRO_END - 1e-6:
                    B = b
                elif p == 'main' and b >= MAIN_FROM - 1e-6:
                    B = b + SHIFT
                else:
                    continue
                out.append((tk(B), max(1, int(round(d * TPB))), n.pitch, n.velocity, b, B))
        return sorted(out)

    def plain(ns):
        return [n[:4] for n in ns]

    slots = [[] for _ in range(9)]
    idict, free, put = _solo(X, slots)
    lead = Inst('CS-80 brass lead', 0x20, 0x68, 0xC9, vib_cents=12, vib_hz=5.0, vib_delay=20, gm=62)
    bass = Inst('sequencer bass', 0x20, 0x08, 0xA8, gm=38)
    drum = Inst('timpani / toms / kick', 0x40, 0x07, 0x00, pw=0x800, gm=47)
    # was: pad = Inst('string pad', 0x40, 0x96, 0xBA, pw=0x500, vib_cents=5, vib_hz=4.0, vib_delay=30, gm=50)
    # user 2026-11-08 "at 25 seconds in ... missing a lot of notes": the first chord (25.6 s) buried the
    # 16th bass + tambourine (250-500 Hz band 0.34-0.55 of the mix vs 0.07-0.12 on the record) -> sustain 11 -> 5
    pad = Inst('string pad', 0x40, 0x96, 0x3A, pw=0x500, vib_cents=5, vib_hz=4.0, vib_delay=30, gm=50)   # 2nd pass: sustain 5 still 0.30 of the mix -> 3
    drone = Inst('bend drone', 0x20, 0xA0, 0xF8, gm=62)
    slowstr = Inst('slow strings', 0x20, 0x96, 0xB9, vib_cents=6, vib_hz=4.5, vib_delay=24, gm=49)
    # was: hat = Inst('tambourine / maracas', 0x80, 0x01, 0x00, gm=54)
    # 4-8 kHz band 0.007-0.018 of the mix vs 0.03-0.10 on the record -> decay 1 -> 4 (the tambourine rings)
    hat = Inst('tambourine / maracas', 0x80, 0x06, 0x00, gm=54)   # 2nd pass: decay 4 left 4-8 kHz at 0.013 -> 6
    snare = Inst('snare', 0x80, 0x08, 0x00, gm=38)
    crash = Inst('crash', 0x80, 0x0A, 0x00, gm=49)
    ride = Inst('ride', 0x80, 0x06, 0x00, gm=51)
    swell = Inst('saw bend swell', 0x20, 0x99, 0xCA, gm=81)
    tinkle = Inst('tinkle', 0x10, 0x07, 0x00, gm=14)
    metal = Inst('metal pad', 0x40, 0x09, 0x00, pw=0x200, gm=93)
    harp = Inst('harp run', 0x10, 0x04, 0x00, gm=46)
    saw8 = Inst('saw counter-melody', 0x20, 0x58, 0xB9, vib_cents=8, vib_hz=5.0, vib_delay=20, gm=81)
    rep = dict(song=12, title='Blade Runner (end titles)', solo=True, tempo_bpm=112.5, dropped={})

    def bend_range(i):
        cc = pm.instruments[i].control_changes
        rpn = None
        for c in cc:
            if c.number == 101:
                rpn = (c.value, rpn[1] if rpn else None)
            elif c.number == 100:
                rpn = (rpn[0] if rpn else None, c.value)
            elif c.number == 6 and rpn == (0, 0):
                return c.value
        return 2

    def bent(i, passes, inst, step=12.0):
        """Notes of track i with its pitch bends -> tied segments [(t, g, m_float, idict, tied)] per note."""
        rng = bend_range(i)
        pbs = sorted((b.time, b.pitch) for b in pm.instruments[i].pitch_bends)
        res = []
        for t, g, m, v, b, B in notes_of(i, passes):
            s0 = b * MB
            dur = g / TPB * MB
            segs, last, st = [], None, None
            for k in range(g):
                sec = s0 + k / g * dur
                val = 0
                for tt, pv in pbs:
                    if tt <= sec + 1e-4:
                        val = pv
                    else:
                        break
                c = val / 8192.0 * rng * 100.0
                if last is None or (abs(c - last) >= step and k - st >= 2):
                    segs.append([t + k, None, m + c / 100.0])
                    last, st = c, k
            for a, nx in zip(segs, segs[1:]):
                a[1] = nx[0] - a[0]
            segs[-1][1] = t + g - segs[-1][0]
            d = idict(inst)
            res.append([(a[0], max(1, a[1]), a[2], d, j + 1 < len(segs)) for j, a in enumerate(segs)])
        return res, rng

    def place_bent(groups, k, key):
        n_ok = n_dr = 0
        for grp in groups:
            t0, t1 = grp[0][0], grp[-1][0] + grp[-1][1]
            if free(k, t0, t1 - t0):
                slots[k].extend(grp); n_ok += 1
            else:
                n_dr += 1
        rep['dropped'][key] = n_dr

    # S0 lead: theme (track 3, top note) + the closing arpeggio of track 7 (from beat 378)
    mel = plain(notes_of(3, ('main',))) + [n[:4] for n in notes_of(7, ('main',)) if n[4] >= 377.9]
    rep['dropped']['lead'] = put(mel, [0], lead, True, check=False)
    # S1 sequencer bass (track 12; track 13 doubles it)
    rep['dropped']['bass'] = put(plain(notes_of(12)), [1], bass, True, check=False)
    # S2 timpani (track 11) + kick / toms (drum track): one pitched drum voice, kick > tom > timpani
    PR = {36: 3, 41: 2, 45: 2, 47: 2}
    dr = [(t, g, 28 if m == 36 else m, v, PR[m]) for t, g, m, v, b, B in notes_of(14) if m in PR]
    dr += [(t, g, m, v, 1) for t, g, m, v, b, B in notes_of(11)]
    best = {}
    for n in dr:
        if n[0] not in best or n[4] > best[n[0]][4]:
            best[n[0]] = n
    rep['dropped']['drums (same tick)'] = len(dr) - len(best)
    put([(t, 6, m, v) for t, g, m, v, p in best.values()], [2], drum, True, check=False)
    # S3-S5: intro drone (bent), C2 drone, chords (track 4)
    dg, rep['bend_range_drone'] = bent(0, ('intro',), drone, step=15.0)
    # G2+C3 at beat 3: C3 -> S3, G2 -> S4; C2 at 40 -> S5
    for grp, n in zip(dg, sorted(pm.instruments[0].notes, key=lambda n: (n.start, n.pitch))):
        k = {48: 3, 43: 4, 36: 5}.get(n.pitch)
        if k is not None and n.start / MB < INTRO_END:
            place_bent([grp], k, 'drone %d' % n.pitch)
    rep['dropped']['chords'] = put(plain(notes_of(4)), [3, 4, 5], pad, False)
    # S6: tambourine / maracas / snare / crash / ride (drum track), one noise voice
    HP = {49: (5, crash, 90, 24), 38: (4, snare, 72, 4), 40: (4, snare, 76, 4), 51: (3, ride, 104, 3), 54: (2, hat, 100, 2), 70: (1, hat, 96, 2)}
    hits = {}
    for t, g, m, v, b, B in notes_of(14):
        if m in HP and (t not in hits or HP[m][0] > HP[hits[t]][0]):
            hits[t] = m
    hold = 0
    nh = 0
    for t in sorted(hits):
        p, inst, pitch, gate = HP[hits[t]]
        if t < hold and p < 4:                      # a crash rings for 3/4 beat: hats wait
            nh += 1
            continue
        slots[6].append((t, gate, pitch, idict(inst)))
        if hits[t] == 49:
            hold = t + 24
    rep['dropped']['hats under crash'] = nh
    # S7 FX: Saw Bend swells (bent), tinkles, metal pad, harp runs; S8 counter-melody; S5 slow strings
    # (shared voices: mono=False, because allocate()'s mono path ignores what other parts placed)
    sg, rep['bend_range_swell'] = bent(1, ('intro', 'main'), swell, step=12.0)
    seen = set()
    sg = [g for g in sg if not (g[0][0] in seen or seen.add(g[0][0]))]
    place_bent(sg, 7, 'swells')
    rep['dropped']['saw counter'] = put(plain(notes_of(8, ('main',))), [8, 5], saw8, False)
    rep['dropped']['slow strings'] = put([n[:4] for n in notes_of(7, ('main',)) if n[4] < 377.9], [5, 8], slowstr, False)
    rep['dropped']['metal pad'] = put(plain(notes_of(5, ('main',))), [7, 8, 5], metal, False)
    rep['dropped']['tinkle'] = put(plain(notes_of(10)), [7, 8], tinkle, False)
    # harp runs: 4 notes per 16th (chromatic glissandi) -> one note every 2 ticks, in run direction
    groups = {}
    for t, g, m, v, b, B in notes_of(9, ('main',)):
        groups.setdefault(t, []).append(m)
    ts = sorted(groups)
    run = []
    for j, t in enumerate(ts):
        ms = sorted(groups[t])
        mean = sum(ms) / len(ms)
        nxt = sum(groups[ts[j + 1]]) / len(groups[ts[j + 1]]) if j + 1 < len(ts) and ts[j + 1] - t <= 16 else None
        if nxt is not None and nxt < mean:
            ms = ms[::-1]
        for q, m in enumerate(ms[:4]):
            run.append((t + 2 * q, 2, m, 60))
    rep['dropped']['harp run notes'] = put(run, [7, 5, 2], harp, False)
    _check_slots(slots)
    names = ['lead (theme / closing arpeggio)', 'sequencer bass', 'timpani / toms / kick',
             'pad 1 / drone C3', 'pad 2 / drone G2', 'pad 3 / drone C2 / slow strings',
             'tambourine / maracas / snare / crash', 'FX: swells / tinkles / metal / harp', 'counter-melody / slow strings']
    defaults = [lead, bass, drum, pad, pad, pad, hat, swell, saw8]
    # was: vols = [15, 10, 9]   (3rd mix pass 2026-11-08: tambourine chip up, pad chip down)
    # 4th: chip 2 at 12 lifted the intro tinkles (500-1000 Hz 0.23 vs 0.07), not the tambourine -> back to 9
    vols = [15, 8, 9]
    chips = [dict(vol=vols[c], follow=False, parts=[(names[3 * c + v], defaults[3 * c + v], slots[3 * c + v]) for v in range(3)]) for c in range(3)]
    last = max(t + g for sl in slots for t, g, m, d, *_ in sl)
    nticks = last + X.RING + 180
    rep.update(notes={names[k]: len(slots[k]) for k in range(9)}, seconds=round(last / 60.0, 1), chip_volumes=vols)
    finish(12, slug, nticks, [], chips, [], rep, nticks + 1, 0x0A, solo=True, copy_min='auto')


MG_BP = OUTD + '11_memories_of_green/bp_tuned/mog_tuned_basic_pitch.csv'


def mg_detected(t_from, budget):
    """Recording notes after t_from s: basic-pitch on the record re-tuned +28 cents (onset 0.35, frame
    0.22), cleaned: reverb re-detections (same pitch again within 0.15 s) merged, overtones (12, 19, 24
    above a louder note starting within 60 ms) dropped, then the strongest notes kept up to budget.
    -> [(sec, dur, pitch, amp)]"""
    rows = []
    for r in csv.reader(open(MG_BP)):
        try:
            rows.append((float(r[0]), float(r[1]), int(r[2]), float(r[3])))
        except ValueError:
            pass
    rows = sorted(x for x in rows if x[0] >= t_from)
    out = []
    lastp = {}
    for s0, e0, p, a in rows:
        j = lastp.get(p)
        if j is not None and s0 - out[j][0] < 0.15:       # reverb re-detection: extend the first
            q = out[j]
            out[j] = (q[0], max(q[1], e0), p, max(q[3], a))
            continue
        lastp[p] = len(out)
        out.append((s0, e0, p, a))
    keep = []
    for s0, e0, p, a in out:
        if any(abs(s1 - s0) <= 0.06 and p - p1 in (12, 19, 24) and a1 >= a for s1, e1, p1, a1 in out):
            continue
        keep.append((s0, max(0.1, e0 - s0), p, a))
    keep.sort(key=lambda x: -x[3])
    return sorted(keep[:budget])


def memories():
    """Swinth 2: Memories of Green (Vangelis, Blade Runner), SOLO song 11, FULL length (user: "if you can
    make memories of green the full song, that'd be better").
    - opening (to the end of the MIDI, ~41 s of the record): the MIDI's notes, placed on the record's
      timing (fitted, 29 of 63 piano notes matched on the re-tuned detection: rec = 1.005 * midi - 3.25)
    - the rest (to 305 s): the record's notes, detected (mg_detected). Rubato piano with reverb: this is
      the rough part; the louder notes are kept so the song fits the 8 KB song buffer.
    - tuning: the record is 28 cents flat -> every pitch -28 cents (solo song).
    - voices: piano 5 (oldest note gives way), A6 'drip' + chimes 1, and on the quiet chip echoes of the
      two busiest piano lines and of the drip, 0.3 s later (the compressor stores them as copies)."""
    sys.path.insert(0, C64U)
    import xdata as X
    slug = '11_memories_of_green'
    A_, B_ = 1.005, -3.25
    tr = midi_tracks(MG_MIDI)
    for k in tr:                                   # MIDI ticks -> record ticks
        tr[k] = [(1 + int(round(((t - 1) / 60.0 * A_ + B_) * 60)), max(1, int(round(g * A_))), m, v) for t, g, m, v in tr[k]]
        tr[k] = [n for n in tr[k] if n[0] >= 1]
    t_open = max(t + g for k in tr for t, g, m, v in tr[k]) / 60.0
    slots = [[] for _ in range(9)]
    idict, free, put = _solo(X, slots)
    TUNE = -0.28
    piano = Inst('piano', 0x40, 0x0B, 0x00, pw=0x600, gm=0)
    drip = Inst('drip (A6) / chime', 0x10, 0x07, 0x00, gm=12)
    rep = dict(song=11, title='Memories of Green (full: MIDI opening + recording)', solo=True, dropped={}, tuning_cents=-28,
               midi_to_record=[A_, B_], opening_until_s=round(t_open, 1))
    BUDGET = int(sys.argv[2]) if len(sys.argv) > 2 else 1400   # 1400 of 2186 cleaned notes = 7.8 KB (8 KB buffer)
    det = mg_detected(t_open - 1.0, BUDGET)
    dnotes = [(1 + int(round(s0 * 60)), max(2, int(round(d * 60))), p, int(a)) for s0, d, p, a in det]
    drips = [n for n in dnotes if n[2] == 93]
    pnotes = [n for n in dnotes if n[2] != 93]
    rep['detected'] = dict(kept=len(det), drips=len(drips), piano=len(pnotes), budget=BUDGET)
    rep['dropped']['piano'] = put(tr[1] + pnotes, [0, 1, 2, 3, 4], piano, False, shift=TUNE, steal=100000)
    rep['dropped']['drip/chime'] = put(tr[0] + drips + tr[2], [5], drip, False, shift=TUNE)
    D = 18                                          # echo delay 0.3 s
    for k_src, k_dst in ((0, 6), (1, 7), (5, 8)):
        slots[k_dst] = [(t + D, g, m, d) for t, g, m, d in slots[k_src]]
    _check_slots(slots)
    names = ['piano 1', 'piano 2', 'piano 3', 'piano 4', 'piano 5', 'drip (A6) / chime', 'echo piano 1', 'echo piano 2', 'echo drip']
    defaults = [piano] * 5 + [drip, piano, piano, drip]
    vols = [13, 13, 6]
    chips = [dict(vol=vols[c], follow=False, parts=[(names[3 * c + v], defaults[3 * c + v], slots[3 * c + v]) for v in range(3)]) for c in range(3)]
    last = max(t + g for sl in slots for t, g, m, d in sl)
    nticks = last + X.RING + 180
    rep.update(notes={names[k]: len(slots[k]) for k in range(9)}, seconds=round(last / 60.0, 1), chip_volumes=vols)
    finish(11, slug, nticks, [], chips, [], rep, nticks + 1, 0x0A, solo=True, copy_min='auto')



MG2_MIDI = ROOT + 'sources/Original Songs/Memories_Of_Green.mid'


def memories_full(retime=False):
    """retime=True (2026-11-11, user: "The pacing seems slow. did you compare to the real song?" - I had
    not): the MIDI's music lasts 326.5 s, the record's 302.8 s, and it drags at 0:00-0:40, 3:00-4:00,
    4:20-4:40. Every note start/end (pedal included) goes through the time map from
    tools/mog_timemap.py (transcribe/11_memories_of_green/mog_full_timemap.npy): the record's pace per
    phrase, smoothed over ~3 s so the timing inside a phrase stays as played. Slug
    11_memories_of_green_retimed (own preview + spec; build.py does not use it until agreed)."""
    """Swinth 2: Memories of Green, SOLO song 11, from the user's full MIDI (2026-11-08, after the
    detected version was "pretty awful"): 'Memories_Of_Green.mid', one track, 741 piano notes, 331 s, a
    free-time performance (tempo 120 throughout, the rubato is in the note times) with sustain pedal
    (CC64, 61 spans); no program change (why it was silent on the user's player).
    -> played as performed (its own timing, not the record's), concert pitch (it is not the record).
    Pedal: a note released while the pedal is down sounds until the pedal comes up (the gate stays on,
    so the piano decay runs out instead of being cut). Piano on all 9 voices (up to 7 keys held, 14
    ringing with the pedal): the oldest sounding note gives way. Replaces memories() (kept above)."""
    sys.path.insert(0, C64U)
    import xdata as X
    import mido
    slug = '11_memories_of_green' if not retime else '11_memories_of_green_retimed'   # was: slug = '11_memories_of_green'
    mf = mido.MidiFile(MG2_MIDI)
    t, on, raw, ped, pd = 0.0, {}, [], [], None
    for m in mf:                                    # iterating a MidiFile gives delta times in seconds
        t += m.time
        if m.type == 'control_change' and m.control == 64:
            if m.value >= 64 and pd is None:
                pd = t
            elif m.value < 64 and pd is not None:
                ped.append((pd, t)); pd = None
        elif m.type == 'note_on' and m.velocity > 0:
            if m.note in on:                        # re-struck before its note-off: end the first here
                s0, v0 = on.pop(m.note); raw.append((s0, t, m.note, v0))
            on[m.note] = (t, m.velocity)
        elif m.type in ('note_off', 'note_on') and m.note in on:
            s0, v0 = on.pop(m.note); raw.append((s0, t, m.note, v0))
    if pd is not None:
        ped.append((pd, t))
    assert not on and len(raw) >= 741, (len(on), len(raw))

    def pedal_end(e):
        for a, b in ped:
            if a <= e < b:
                return b
        return e
    tm = (lambda x: x)
    if retime:
        kx, ky = np.load(OUTD + '11_memories_of_green/mog_full_timemap.npy')
        assert np.all(np.diff(ky) > 0)
        sh = ky[0] - 1.0                            # record's first note at 1 s of the song (MIDI's at 5.0 s)
        tm = (lambda x: float(np.interp(x, kx, ky, left=None, right=None)) - sh if kx[0] <= x <= kx[-1]
              else (ky[0] + (x - kx[0]) if x < kx[0] else ky[-1] + (x - kx[-1])) - sh)
    notes = []
    for s0, e0, m, v in sorted(raw):
        e1 = pedal_end(e0)
        # was: notes.append((1 + int(round(s0 * 60)), max(2, int(round((e1 - s0) * 60))), m, v))
        notes.append((1 + int(round(tm(s0) * 60)), max(2, int(round((tm(e1) - tm(s0)) * 60))), m, v))
    slots = [[] for _ in range(9)]
    idict, free, put = _solo(X, slots)
    piano = Inst('piano', 0x40, 0x0B, 0x00, pw=0x600, gm=0)
    rep = dict(song=11, title='Memories of Green (full, user MIDI)' + (' RETIMED to the record' if retime else ''), solo=True, dropped={}, midi_notes=len(raw), pedal_spans=len(ped))
    # was: rep['dropped']['piano'] = put(notes, list(range(9)), piano, False, steal=100000)
    # (allocate()'s steal takes the line ending soonest, which can be a note of the same chord -> two
    #  notes on one tick.) Own rule: a free line (the one used longest ago), else the line whose note
    #  STARTED longest ago (the most decayed piano note); never a line started within 3 ticks.
    pd_ = idict(piano)
    start, busy, stolen = [-99] * 9, [0] * 9, 0
    for t, g, m, v in notes:
        # a pedalled note older than the piano decay (AD $0B: ~2.4 s, 144 ticks) is silent: its line counts as free
        fr = [k for k in range(9) if busy[k] + 2 < t or start[k] < t - 144]   # was: if busy[k] + 2 < t
        if fr:
            k = min(fr, key=lambda j: busy[j])
        else:
            cand = [j for j in range(9) if start[j] < t - 3]
            assert cand, t
            k = min(cand, key=lambda j: start[j])
            stolen += 1
        slots[k].append((t, g, m, pd_))
        start[k], busy[k] = t, t + g
    rep['dropped']['piano'] = 0
    rep['stolen (oldest note cut, still sounding)'] = stolen
    _check_slots(slots)
    names = ['piano %d' % (k + 1) for k in range(9)]
    vols = [13, 13, 13]
    chips = [dict(vol=vols[c], follow=False, parts=[(names[3 * c + v], piano, slots[3 * c + v]) for v in range(3)]) for c in range(3)]
    last = max(t + g for sl in slots for t, g, m, d in sl)
    nticks = last + X.RING + 180
    rep.update(notes={names[k]: len(slots[k]) for k in range(9)}, seconds=round(last / 60.0, 1), chip_volumes=vols)
    finish(11, slug, nticks, [], chips, [], rep, nticks + 1, 0x0A, solo=True, copy_min='auto')



SIS_MIDI = ROOT + 'sources/Original Songs/Saturdays In Silezia (XG).mid'


def saturdays():
    """Song 2: 'Saturdays in Silezia'. User 2026-11-11: MIDI 'Saturdays In Silezia (XG).mid' - "the
    instruments are GAWD AWFUL CHOICES - so don't replicate those. Keep ours and try to use that to do
    some fill". SS's 3 voices stay verbatim; the MIDI only supplies NOTES for the fill.
    Measured: the MIDI is SS's song exactly, +1 semitone in SS, SS tick = MIDI time x 60 - 35, 150 BPM
    (8th = 12 ticks), both end at tick 12348/12349. SS already plays nearly every pitched MIDI note
    (popcorn lead 272/272, guitar 897/898, strings 188/196, waspy synth 288/294, feedback guitar 32/32,
    exact pitch within 3 ticks); it lacks 382 of the 844 bass notes (v3 leaves the bass for the other
    parts, ~3.5 notes a bar) and has no drums (MIDI: 1996 hits).
    Fill: the missing bass notes on SS's own bass sound (v3: saw, AD $05 SR $0F, 12-tick gate), and the
    drum track on SID sounds: kick (+ toms), snare = SS's own noise drum (Enola Gay v2: $80 AD $14 SR $0F),
    cymbals (crash > open hat > closed hat > ride > Hi-Q shaker; a crash rings 24 ticks)."""
    import pretty_midi
    import warnings
    slug = '02_saturdays_in_silezia'
    notes = load_notes(slug)
    ev = S.load_sidlog(FIX + 'raw/song02.sidlog')
    end_tick = end_tick_of(FIX + 'raw/song02.sidlog')
    nticks = end_tick + 400
    with warnings.catch_warnings():
        warnings.simplefilter('ignore')
        pm = pretty_midi.PrettyMIDI(SIS_MIDI)
    OFF, TR = -35, 1

    def tk(sec):
        return int(round(sec * 60)) + OFF
    ss = {}
    for n in notes:
        ss.setdefault(n['t'], set()).add(n['m'])

    def in_ss(t, m):
        return any(m in ss.get(t + d, ()) for d in range(-3, 4))
    # checks of the measured alignment
    pop = pm.instruments[2].notes
    assert sum(in_ss(tk(n.start), n.pitch + TR) for n in pop) == len(pop) == 272
    # bass fill: MIDI bass notes SS does not play
    bn = sorted((tk(n.start), n.pitch + TR) for n in pm.instruments[0].notes)
    miss = [(t, m) for t, m in bn if not in_ss(t, m)]
    bfill = []
    for i, (t, m) in enumerate(miss):
        nxt = miss[i + 1][0] if i + 1 < len(miss) else t + 99
        bfill.append((t, max(2, min(12, nxt - t - 1)), m))
    sbass = Inst("bass fill (SS's v3 bass sound)", 0x20, 0x05, 0x0F, gm=38)
    # drums
    dr = [(tk(n.start), n.pitch) for n in pm.instruments[6].notes]
    assert pm.instruments[6].is_drum
    TOM = {41: 31, 43: 33, 45: 35, 47: 38, 48: 40, 50: 43}
    kick = Inst('kick / toms', 0x40, 0x06, 0x00, pw=0x800, gm=47)
    kicks = {}
    for t, p in dr:
        if p == 36:
            kicks[t] = 24
        elif p in TOM and t not in kicks:
            kicks[t] = TOM[p]
    kl = [(t, 5, kicks[t]) for t in sorted(kicks)]
    snare = Inst("snare (SS's Enola Gay noise drum)", 0x80, 0x14, 0x0F, gm=38)
    sn = {}
    for t, p in dr:
        if p == 34 or (p == 54 and t not in sn):
            sn[t] = p
    sl = [(t, 6, 67) for t in sorted(sn)]
    CY = {49: (5, 100, 24), 46: (4, 100, 6), 42: (3, 100, 2), 51: (2, 94, 3), 15: (1, 104, 2)}   # priority, pitch, gate
    hats = {}
    for t, p in dr:
        if p in CY and (t not in hats or CY[p][0] > CY[hats[t]][0]):
            hats[t] = p
    cl, hold, nheld = [], 0, 0
    for t in sorted(hats):
        pr, m, g = CY[hats[t]]
        if t < hold and pr < 5:
            nheld += 1
            continue
        cl.append((t, g, m))
        if hats[t] == 49:
            hold = t + 24
    cymline = cl                                   # one sound for the voice (a part has one instrument)
    cymbal = Inst('cymbals (crash / open hat / closed hat / ride / shaker)', 0x80, 0x03, 0x00, gm=42)
    chips = [dict(vol=15, parts=[("Bass fill: MIDI bass notes SS leaves out (SS's bass sound)", sbass, bfill)]),
             dict(vol=10, parts=[('Kick / toms (MIDI drums)', kick, kl), ("Snare (MIDI drums, SS's noise drum)", snare, sl),
                                 ('Cymbals (MIDI drums)', cymbal, cymline)])]
    report = dict(song=2, title="'Saturdays in Silezia'", midi_offset_ticks=OFF, transpose=TR,
                  bass_fill=len(bfill), bass_in_ss=len(bn) - len(miss), kick=len(kl), snare=len(sl), cymbals=len(cymline),
                  hats_under_crash=nheld)
    finish(2, slug, nticks, ev, chips, notes, report, end_tick, 3)



def magic():
    """Song 5: closing theme from 'Magic Shadows'. Source (user 2026-11-11): 'Harry Forbes - Magic Shadows
    theme song.flac' (59.7 s; channel-ID voice at 2-4 s, ignored; music 10-57 s). Transcribed with
    basic-pitch on a copy re-tuned +37 cents (the record is 37 cents flat): transcribe/05_magic_shadows/.
    Measured: the record plays SS's progression twice at about SS's tempo (8th ~0.3 s; SS 20 ticks =
    0.33 s); SS plays it once. Chords from the record's notes, matching SS's melody:
    A | C#m | Em (G natural, = SS's held G4 at 781) | A | D | F#m | D | Bm (SS: D5 held) | E (SS: G#5) | A.
    Record textures used: the chord repeated in 8ths in the middle register (C#4 / E4 / D4 / F#4 / B3),
    and the bass an octave below SS's on C#, E, D, F#, B (C#2 E2 D2 F#2 B1).
    Added: pad on those chords, 8th pulse on the record's chord tone, bass octave-down in SS's rhythm."""
    slug = '05_magic_shadows'
    notes = load_notes(slug)
    ev = S.load_sidlog(FIX + 'raw/song05.sidlog')
    end_tick = end_tick_of(FIX + 'raw/song05.sidlog')
    nticks = end_tick + 400
    bass = sorted((n['t'], n['g'], n['m']) for n in notes if n['v'] == 3)
    assert bass[0][0] == 141 and len(bass) == 55
    QUAL = {9: ('A', [9, 1, 4]), 1: ('C#m', [1, 4, 8]), 2: ('D', [2, 6, 9]), 6: ('F#m', [6, 9, 1]), 11: ('Bm', [11, 2, 6])}
    PULSE = {'A': 61, 'C#m': 61, 'Em': 64, 'D': 62, 'F#m': 66, 'Bm': 59, 'E': 64}
    segs = []
    for t, g, m in bass:
        if m % 12 == 4:
            name, pcs = ('Em', [4, 7, 11]) if t < 1500 else ('E', [4, 8, 11])
        else:
            name, pcs = QUAL[m % 12]
        if not segs or segs[-1][1] != name:
            segs.append([t, name, pcs])
    assert [x[1] for x in segs] == ['A', 'C#m', 'Em', 'A', 'D', 'F#m', 'D', 'Bm', 'E', 'A'], segs
    pad = Inst('string pad', 0x20, 0x90, 0xC9, gm=49, vib_cents=6, vib_hz=4.0, vib_delay=20)
    pv, prev = [[], [], []], None
    for i, (t, name, pcs) in enumerate(segs):
        t_end = segs[i + 1][0] if i + 1 < len(segs) else end_tick
        vc = voice_chord(pcs, 57, 69, prev); prev = vc
        for k in range(3):
            pv[k].append((t, max(2, t_end - t - 1), vc[k]))
    seq = Inst('repeated chord tone (record texture)', 0x40, 0x08, 0x04, pw=0x600, gm=48)
    pulse = []
    for i, (t, name, pcs) in enumerate(segs):
        t_end = segs[i + 1][0] if i + 1 < len(segs) else end_tick
        for tt in range(t, t_end, 20):
            pulse.append((tt, 10, PULSE[name]))
    low = Inst('bass, record register (octave below SS)', 0x10, 0x08, 0xA9, gm=33)
    sub = [(t, g, m - 12) for t, g, m in bass if m % 12 in (1, 4, 2, 6, 11)]
    chips = [dict(vol=5, parts=[('Pad chord tone %d (record chords)' % (k + 1), pad, pv[k]) for k in range(3)]),
             dict(vol=6, parts=[('8th pulse, chord tone (record texture)', seq, pulse)]),
             dict(vol=8, parts=[('Bass octave down where the record has it', low, sub)])]
    report = dict(song=5, title="Closing theme from 'Magic Shadows' (Harry Forbes)", chords=' | '.join(x[1] for x in segs),
                  record_tuning_cents=-37, pad_changes=len(segs), pulse_notes=len(pulse), sub_bass_notes=len(sub))
    finish(5, slug, nticks, ev, chips, notes, report, end_tick, 6)



def spiral():
    """Song 3: 'Spiral' excerpt (Vangelis). Source (user 2026-11-11): 'Vangelis - Spiral (Audio)
    [I-0Z5D7eRh8].flac' (419 s; user: "very busy. The excerpt doesn't start until like 3:00").
    Measured: the record is E minor +34 cents (SS is F minor: SS = record +0.66 semitone); ~123 BPM vs
    SS's 112.5. 170-300 s re-pitched +0.66 and transcribed (transcribe/03_spiral/). The record matches
    SS's form: long F drone (16th F2 bass, C3/F3 pulse, an F1 underneath), then F / Db alternation with
    the melody re-struck in 16ths (G4 G4 G4 ..., C4 C4 ...), then the descending bass Eb C/Ab Bb G -> F
    in open fifths. SS: drone bars 0-15, Db/F 16-27, descent 28-34, again 35-58, F 59-62 (64-tick bars).
    Added on SS's harmony and timing: pad (Fm / Db triads, open fifths + octave on the descent, so it
    never fights the melody's parallel line), SS's melody re-struck in 16ths in its own register (the
    record's texture), F1 under the F2 drone bars."""
    slug = '03_spiral'
    notes = load_notes(slug)
    ev = S.load_sidlog(FIX + 'raw/song03.sidlog')
    end_tick = end_tick_of(FIX + 'raw/song03.sidlog')
    nticks = end_tick + 400
    T0, BAR, E16 = 61, 64, 8
    v1 = sorted((n['t'], n['g'], n['m']) for n in notes if n['v'] == 1)
    v3 = sorted((n['t'], n['m']) for n in notes if n['v'] == 3)
    root = {}
    for t, m in v3:
        root.setdefault((t - T0) // BAR, m)
    nbars = max(root) + 1
    assert nbars == 63 and root[0] == 41 and root[16] == 49 and [root[b] % 12 for b in range(28, 35)] == [5, 3, 1, 0, 10, 8, 7]
    v2_from = min(n['t'] for n in notes if n['v'] == 2)
    assert v2_from == 333 and (v2_from - T0) // BAR == 4   # pad enters in SS's voice-2 bar (bar 4)
    segs = []
    for b in range(4, nbars):
        r = root[b] % 12
        # was: name = {5: 'Fm', 1: 'Db'}.get(r, 'fifth %d' % r)
        # the descent's Db (bars 30, 54) has the melody on G4 F4 Eb4: a Db triad's Ab would rub -> fifth
        desc = 28 <= b <= 34 or 52 <= b <= 58
        name = {5: 'Fm', 1: 'Db'}.get(r, 'fifth %d' % r) if not (desc and r != 5) else 'fifth %d' % r
        if not segs or segs[-1][1] != name:
            segs.append([T0 + b * BAR, name, r])
    pad = Inst('string pad', 0x20, 0x90, 0xC9, gm=49, vib_cents=6, vib_hz=4.0, vib_delay=20)
    pv, prev = [[], [], []], None
    for i, (t, name, r) in enumerate(segs):
        t_end = segs[i + 1][0] if i + 1 < len(segs) else end_tick
        if name == 'Fm':
            vc = voice_chord([5, 8, 0], 55, 68, prev)
        elif name == 'Db':
            vc = voice_chord([1, 5, 8], 55, 68, prev)
        else:                                       # open fifth + octave, root in 53..64
            lo = next(m for m in range(53, 65) if m % 12 == r)
            vc = [lo, lo + 7, lo + 12]
        prev = vc
        for k in range(3):
            pv[k].append((t, max(2, t_end - t - 1), vc[k]))
    seq = Inst('melody re-struck in 16ths (record texture)', 0x40, 0x06, 0x00, pw=0x600, gm=81)
    rs = []
    for i, (t, g, m) in enumerate(v1):
        t_next = v1[i + 1][0] if i + 1 < len(v1) else t + g
        for tt in range(t, min(t + max(g, E16), t_next), E16):
            rs.append((tt, 4, m))
    low = Inst('F1 under the drone (record)', 0x10, 0x09, 0xA9, gm=33)
    sub = [(T0 + b * BAR, BAR - 4, 29) for b in range(nbars) if root[b] == 41]
    chips = [dict(vol=5, parts=[('Pad chord tone %d (Fm / Db / fifths)' % (k + 1), pad, pv[k]) for k in range(3)]),
             dict(vol=6, parts=[('SS melody re-struck in 16ths (record texture)', seq, rs)]),
             dict(vol=8, parts=[('F1 under the F2 drone (record)', low, sub)])]
    report = dict(song=3, title="'Spiral' excerpt (Vangelis)", bars=nbars, record_key='E minor +34 cents (SS +0.66 st)',
                  pad_changes=len(segs), chords=' | '.join(x[1] for x in segs), restruck_notes=len(rs), sub_notes=len(sub))
    finish(3, slug, nticks, ev, chips, notes, report, end_tick, 4)


if __name__ == '__main__':
    which = sys.argv[1] if len(sys.argv) > 1 else 'all'
    for f in ([stationary, canon, clockwork, oxygene, enola, tubular] if which == 'all' else [globals()[which]]):
        f()
