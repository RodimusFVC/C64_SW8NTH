#!/usr/bin/env python3
"""Decode Swinth songs.
 (A) timeline: parse raw/songNN.sidlog (SID writes logged while running the REAL player code in tools/emu6502.py)
     into per-voice note lists -> out/songs/NN_<title>.txt (+ .csv)
 (B) static: walk the event stream in songs.bin (base $A000) per voice start pointer -> command histogram, data extents.
usage: decode_songs.py [N ...]   (default all)   -- writes out/songs/*, out/songs/summary.json"""
import os; ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..')) + os.sep   # repo root (2026-11-12 GitHub: was an absolute path)
import sys, os, math, json, collections
OUT = ROOT + 're/fixed/'
RAW = OUT + 'raw/'; SD = OUT + 'songs/'
TITLES = {1: "Theme from 'Stationary Ark' (adapted)", 2: "'Saturdays in Silezia'", 3: "'Spiral' excerpt - Vangelis", 4: "'Tubular Bells' - Oldfield",
          5: "Closing theme from 'Magic Shadows'", 6: "Theme from Clockwork Orange - Carlos", 7: "'Oxygene 2' - Jarre", 8: "'Canon' - Pachelbel", 9: "'Enola Gay' - OMD"}
SLUG = {1: 'stationary_ark', 2: 'saturdays_in_silezia', 3: 'spiral', 4: 'tubular_bells', 5: 'magic_shadows', 6: 'clockwork_orange', 7: 'oxygene_2', 8: 'canon', 9: 'enola_gay'}
NTSC = 1022727.0; PAL = 985248.0; HZ = 60.0
NAMES = ['C', 'C#', 'D', 'D#', 'E', 'F', 'F#', 'G', 'G#', 'A', 'A#', 'B']

def note_of(reg, clk, a4=440.0):
    if reg <= 0: return None
    hz = reg * clk / 16777216.0
    m = 69 + 12 * math.log2(hz / a4); n = round(m); cents = (m - n) * 100
    return NAMES[n % 12] + str(n // 12 - 1), n, cents, hz

# ---------- (A) timeline ----------
def parse_log(path):
    ev = []; head = ''; end = None
    for ln in open(path):
        if ln.startswith('# cmd'): head = ln.strip()
        elif ln.startswith('# end'): end = ln.strip()
        else:
            t, r, v = ln.split(); ev.append((int(t), int(r), int(v)))
    return head, end, ev

def timeline(ev, clk):
    regs = [0] * 25
    V = [dict(lo=0, hi=0, pwlo=0, pwhi=0, ctrl=0, ad=0, sr=0, on=None, notes=[]) for _ in range(3)]
    glob = []   # (tick, text)
    last_end = 0
    for t, r, v in ev:
        regs[r] = v
        if r <= 0x12 and r not in (0x0E, 0x0F, 0x10, 0x11, 0x12):
            pass
        if r <= 0x14:
            vi, off = divmod(r, 7)
            d = V[vi]
            if off == 0: d['lo'] = v
            elif off == 1: d['hi'] = v
            elif off == 2: d['pwlo'] = v
            elif off == 3: d['pwhi'] = v
            elif off == 5: d['ad'] = v
            elif off == 6: d['sr'] = v
            elif off == 4:
                old = d['ctrl']; d['ctrl'] = v
                if (v & 1) and not (old & 1):    # gate on
                    d['on'] = dict(t=t, freq=d['hi'] << 8 | d['lo'], wave=v & 0xFE, ad=d['ad'], sr=d['sr'], pw=(d['pwhi'] & 15) << 8 | d['pwlo'], f2=[])
                elif not (v & 1) and (old & 1) and d['on']:
                    n = d['on']; n['off'] = t; d['notes'].append(n); d['on'] = None
                elif (v & 1) and (old & 1) and d['on'] and (v & 0xFE) != d['on']['wave']:
                    d['on']['f2'].append((t, 'wave->$%02X' % (v & 0xFE)))
            if off in (0, 1) and d['on'] is not None:
                fr = d['hi'] << 8 | d['lo']
                if d['on']['f2'] == [] or d['on']['f2'][-1][1] != 'freq-moves':
                    if fr != d['on']['freq'] and t > d['on']['t']: d['on']['f2'].append((t, 'freq-moves'))
        else:
            glob.append((t, r, v))
        last_end = t
    for d in V:
        if d['on']: d['on']['off'] = last_end; d['notes'].append(d['on'])
    return V, glob

def fmt_note(n, clk, ticks_per_s=HZ):
    nm = note_of(n['freq'], clk)
    s = '%-4s' % (nm[0] if nm else '--')
    cents = '%+4.0f' % nm[2] if nm else '   '
    return s, cents

def write_song(N, head, end, ev):
    fin = 'finished=1' in (end or '')
    ticks = int(end.split('tick=')[1].split()[0]) if end else 0
    V, glob = timeline(ev, NTSC)
    # pitch calibration: which clock gives smaller |cents|
    def dev(clk):
        c = []
        for d in V:
            for n in d['notes']:
                nm = note_of(n['freq'], clk)
                if nm and n['freq'] > 200: c.append(abs(nm[2]))
        return (sum(c) / len(c) if c else 0, max(c) if c else 0)
    dn, dp = dev(NTSC), dev(PAL)
    lines = []
    lines.append('# Song %d: %s' % (N, TITLES[N]))
    lines.append('# %s ; total ticks %d (%.1f s @60Hz NTSC, %.1f s @50Hz) %s' % (head, ticks, ticks / 60.0, ticks / 50.0, '' if fin else 'NOT FINISHED (hit cap)'))
    lines.append('# note names: A4=440, NTSC clk 1022727 Hz; cents deviation of the freq register from nearest note shown. mean|cents| NTSC=%.1f (max %.0f)  PAL(985248)=%.1f (max %.0f)' % (dn[0], dn[1], dp[0], dp[1]))
    lines.append('# columns: tick  sec  note  cents  freq_reg  gate_ticks  wave  AD/SR  pw  extras   (gate_ticks = ticks from gate-on to gate-off; next-note spacing is separate)')
    csv = ['voice,tick,sec,note,midi,cents,freq_reg,gate_ticks,wave,ad,sr,pw,flags']
    summ = dict(song=N, title=TITLES[N], ticks=ticks, sec60=ticks / 60.0, finished=fin, mean_cents_ntsc=dn[0], mean_cents_pal=dp[0], voices=[])
    for vi, d in enumerate(V):
        ns = d['notes']
        lines.append('')
        lines.append('## SID voice %d (player slot x=%d): %d notes' % (vi + 1, vi * 7, len(ns)))
        waves = collections.Counter('$%02X' % n['wave'] for n in ns)
        adsrs = collections.Counter('%02X%02X' % (n['ad'], n['sr']) for n in ns)
        summ['voices'].append(dict(notes=len(ns), waves=dict(waves), adsr=dict(adsrs), first_tick=ns[0]['t'] if ns else None,
                                   last_off=ns[-1]['off'] if ns else None,
                                   min_note=min((note_of(n['freq'], NTSC)[1] for n in ns if n['freq'] > 0), default=None),
                                   max_note=max((note_of(n['freq'], NTSC)[1] for n in ns if n['freq'] > 0), default=None)))
        prev = None
        for n in ns:
            nm = note_of(n['freq'], NTSC)
            name = nm[0] if nm else '--'; cents = nm[2] if nm else 0
            ex = []
            if n['f2']: ex.append(','.join('%s@+%d' % (k, t - n['t']) for t, k in n['f2'][:3]) + ('...' if len(n['f2']) > 3 else ''))
            if prev is not None and n['t'] - prev['off'] < 0: ex.append('overlap')
            gt = n['off'] - n['t']
            pw = ('%03X' % n['pw']) if (n['wave'] & 0x40) else '---'
            lines.append('%6d %8.3f  %-4s %+4.0f  $%04X  %5d  $%02X  %02X%02X  %s  %s' % (n['t'], n['t'] / 60.0, name, cents, n['freq'], gt, n['wave'], n['ad'], n['sr'], pw, ' '.join(ex)))
            csv.append('%d,%d,%.3f,%s,%s,%.0f,%d,%d,%d,%d,%d,%d,%s' % (vi + 1, n['t'], n['t'] / 60.0, name, nm[1] if nm else '', cents, n['freq'], gt, n['wave'], n['ad'], n['sr'], n['pw'], ';'.join(ex)))
            prev = n
    # global (filter/volume) changes, compressed
    lines.append('')
    lines.append('## Global SID registers ($D415-$D418) changes (tick: reg=val)  [only changes; ramps are summarised]')
    lastv = {}; cnt = collections.Counter(); out = []
    for t, r, v in glob:
        if lastv.get(r) != v:
            cnt[r] += 1
            if len(out) < 60: out.append('%d: $D4%02X=$%02X' % (t, r, v))
        lastv[r] = v
    lines += out
    lines.append('(%s ... changes per reg: %s)' % ('first 60 shown' if sum(cnt.values()) > 60 else 'all shown', ', '.join('$D4%02X:%d' % (k, c) for k, c in sorted(cnt.items()))))
    summ['global_changes'] = {('$D4%02X' % k): c for k, c in cnt.items()}
    ioi = collections.Counter()
    allon = sorted(set(n['t'] for d in V for n in d['notes']))
    for a, b in zip(allon, allon[1:]): ioi[b - a] += 1
    summ['top_onset_gaps_ticks'] = ioi.most_common(6)
    lines.insert(4, '# most common gaps between successive note onsets (any voice), ticks:count -> ' + ', '.join('%d:%d' % kv for kv in ioi.most_common(6)))
    fn = SD + '%02d_%s' % (N, SLUG[N])
    open(fn + '.txt', 'w').write('\n'.join(lines) + '\n'); open(fn + '.csv', 'w').write('\n'.join(csv) + '\n')
    return summ

# ---------- (B) static walk ----------
LEN = {0: 5, 1: 4, 2: 2, 3: 3, 4: 2, 5: 11, 6: 8, 7: 10, 8: 7, 9: 6, 10: 3, 11: 1, 12: 1, 13: 3, 14: 5, 15: 2, 16: 1}
CMDNAME = {0: 'note+extra', 1: 'note', 2: 'gap', 3: 'adsr', 4: 'wave', 5: 'slide-note', 6: 'filter', 7: 'pulse', 8: 'loop', 9: 'volume', 10: 'call', 11: 'gate-off',
           12: 'end/ret', 13: 'glide-rate', 14: 'vibrato', 15: 'call-section', 16: 'silence'}
def s16(lo, hi): v = lo | hi << 8; return v - 65536 if v & 0x8000 else v
def static_walk(songs, N):
    base = 0xA000
    tbl = [[songs[n * 8 + i * 2] | songs[n * 8 + i * 2 + 1] << 8 for i in range(3)] for n in range(11)]
    res = []
    for vi in range(3):
        start = base + tbl[N - 1][vi] + 1          # first event = pointer + 1
        seen = {}; todo = [start]; hist = collections.Counter(); bad = []
        while todo:
            a = todo.pop()
            while True:
                if a in seen: break
                if not (base <= a < base + len(songs)): bad.append(a); break
                c = songs[a - base]
                if c not in LEN: bad.append(a); break
                seen[a] = c; hist[c] += 1; L = LEN[c]
                if c == 8:
                    off = s16(songs[a - base + 1], songs[a - base + 2]); todo.append(a + off + 7)
                elif c == 10:
                    off = s16(songs[a - base + 1], songs[a - base + 2]); todo.append(a + off + 3)
                elif c == 12: break
                elif c == 15:
                    p = songs[a - base + 1]
                    if p: todo.append(base + tbl[p - 1][vi] + 1)
                a += L
        ad = sorted(seen)
        res.append(dict(voice=vi + 1, start='$%04X' % start, events=len(seen), lo='$%04X' % ad[0], hi='$%04X' % ad[-1], hist={CMDNAME[k]: v for k, v in sorted(hist.items())}, bad=['$%04X' % b for b in bad]))
    return tbl, res

if __name__ == '__main__':
    todo = [int(a) for a in sys.argv[1:]] or list(range(1, 10))
    songs = open(OUT + 'songs.bin', 'rb').read()
    allsum = []
    for N in todo:
        head, end, ev = parse_log(RAW + 'song%02d.sidlog' % N)
        s = write_song(N, head, end, ev)
        tbl, st = static_walk(songs, N)
        s['table_ptrs'] = ['$%04X' % (0xA000 + p) for p in tbl[N - 1]]; s['static'] = st
        allsum.append(s)
        print('song', N, 'ticks', s['ticks'], 'notes', [v['notes'] for v in s['voices']], 'bad', [x['bad'] for x in st])
    json.dump(allsum, open(SD + 'summary.json', 'w'), indent=1)
