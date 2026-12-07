"""xdata.py - extra-voice data format for the Swinth 8-SID build, plus a Python reference
player that mirrors xplayer.s in behaviour (write for write, in order).

The reference is what the preview WAVs are rendered from, and verify.py checks the
emulated 6502 player's SID writes against it, so preview == C64.
v1 (hardware-validated, frozen copy in release/v1_2026-11-07_hw_validated/src) had ops 00-05;
v2 adds op 06 COPY. Streams without COPY play exactly as in v1.

Logical chips: 0 = Synth Sample's own SID (player at $9000, untouched logic),
1..3 = extra chips. Every logical chip is written to a LEFT and a RIGHT twin.

Stream format, one byte stream per extra voice (all counts in 60 Hz ticks):
  00                        END    voice stops (no further writes)
  01 wave ad sr pwl pwh vs vd  INST  write AD/SR/PW now; remember wave, vibrato shift vs
                                     (0 = off; depth = +-2*(F>>vs)), vibrato delay vd ticks
  02 n                      WAIT   next event n ticks later (1..255)
  03 lo hi                  WAIT16
  04 fl fh g w              NOTE   freq=fh:fl, gate on; gate off after g ticks; next event after w
  05 fl fh gl gh wl wh      NOTE16 same with 16-bit g, w
  06 al ah nl nh            COPY   play the n bytes at address a, then continue after this op.
                                   Not nested: a COPY source never contains a COPY.
Per tick per active voice: (1) gate countdown -> gate off at 0; (2) wait countdown ->
fetch events at 0; (3) vibrato: if vs and F: after vd ticks from note start write
F + TRI[ph]*D, ph cycles 0..11 (TRI period 12 ticks = 5 Hz).

Song header (pointed to by SONGTAB[song-1], 0 = no extras):
  nchips, then per chip: vol, follow, [16-byte volume map if follow], 3 x voice ptr (0 = unused)
follow=1: every tick, after Synth Sample's player, chip $D418 = map[last SS volume & 15].

Each song's streams live in one blob. Inside the blob, COPY addresses are blob offsets;
build.py relocates them to absolute addresses (relocs = byte offsets of the address words).
"""
import math

TRI = [0, 1, 2, 2, 2, 1, 0, -1, -2, -2, -2, -1]
RING = 300        # ticks the last note of a stream keeps its voice (vibrato) alive
COPY_MIN = 8      # only replace runs longer than this many bytes (a COPY costs 5)


def pal_scale(f):
    """2026-12-06 PAL/NTSC: a frequency written on a PAL machine with retune on (xplayer.s fscale):
    f + (39 f + 512) >> 10, at most $FFFF. 1 + 39/1024 = 1.038086 ~ NTSC/PAL clock 1.038040."""
    return min(f + ((39 * f + 512) >> 10), 0xFFFF)


def vib_shift(cents):
    """depth amplitude = 2*(F>>s)/F ~= 2/2^s  ->  cents ~= 1731*2/2^s"""
    if not cents:
        return 0
    return max(5, min(12, int(round(math.log2(3462.0 / cents)))))


def inst_event(inst):
    pw = inst['pw']
    return bytes([1, inst['wave'], inst['ad'], inst['sr'], pw & 0xFF, (pw >> 8) & 0x0F, inst['vs'], inst['vd']])


def encode_events(notes, inst, freq_of):
    """notes: [(tick, gate, midi)] or [(tick, gate, midi, inst_override)];
    inst: dict(wave, ad, sr, pw, vs, vd). -> list of event bytes.
    An override emits INST before that note when it differs from the current instrument
    (3-tuple note lists encode exactly as in v1)."""
    notes = sorted(notes, key=lambda n: n[:3])
    ev = []
    t0 = notes[0][0]
    assert t0 >= 1
    cur = notes[0][3] if len(notes[0]) > 3 else inst
    ev.append(inst_event(cur))
    w = t0 - 1                       # first fetch happens on tick 1
    while w > 0:
        if w <= 255:
            ev.append(bytes([2, w])); w = 0
        else:
            k = min(w, 65535); ev.append(bytes([3, k & 0xFF, k >> 8])); w -= k
    for i, n in enumerate(notes):
        t, g, m = n[:3]
        if len(n) > 3 and n[3] != cur:
            cur = n[3]; ev.append(inst_event(cur))
        nxt = notes[i + 1][0] if i + 1 < len(notes) else None
        g = max(1, g)
        tied = len(n) > 4 and n[4]              # v5: tied into the next note (pitch bend segments)
        if nxt is not None and t + g >= nxt and not tied:
            g = max(1, nxt - t - 1)
        wt = (nxt - t) if nxt is not None else g + RING
        if tied:                                # gate still counting when the next note is fetched:
            assert nxt is not None              # no gate-off, no retrigger, only the pitch changes
            g = wt + 1
        assert wt >= 1 and g < 65536 and wt < 65536, (t, g, wt)
        f = freq_of(m)
        if g <= 255 and wt <= 255:
            ev.append(bytes([4, f & 0xFF, f >> 8, g, wt]))
        else:
            ev.append(bytes([5, f & 0xFF, f >> 8, g & 0xFF, g >> 8, wt & 0xFF, wt >> 8]))
    ev.append(bytes([0]))
    return ev


def encode_voice(notes, inst, freq_of):
    """v1 form: one uncompressed stream."""
    return b''.join(encode_events(notes, inst, freq_of))


def encode_song(streams_events, compress=True, copy_min=COPY_MIN):
    """streams_events: list (per voice, None allowed) of event lists.
    -> (blob, starts[offset|None], relocs[offsets of COPY address words])
    Greedy LZ over whole events: a run of upcoming events that already exists as
    consecutive literal events earlier in the blob is replaced by COPY."""
    blob = bytearray()
    lit = []            # literal events in blob order: (offset, bytes, contiguous_with_previous)
    starts, relocs = [], []
    for evs in streams_events:
        if evs is None:
            starts.append(None); continue
        starts.append(len(blob))
        i = 0
        prev_literal_end = None
        while i < len(evs):
            best = (0, 0, 0)                     # (bytes, n_events, lit_index)
            if compress:
                for j in range(len(lit)):
                    if lit[j][1] != evs[i]:
                        continue
                    n, nb = 0, 0
                    while (i + n < len(evs) and j + n < len(lit) and lit[j + n][1] == evs[i + n]
                           and (n == 0 or lit[j + n][2]) and nb + len(evs[i + n]) <= 65535):
                        nb += len(evs[i + n]); n += 1
                    if nb > best[0]:
                        best = (nb, n, j)
            if best[0] > copy_min:            # copy_min > COPY_MIN: longer literal runs -> longer later copies
                nb, n, j = best
                a = lit[j][0]
                relocs.append(len(blob) + 1)
                blob += bytes([6, a & 0xFF, a >> 8, nb & 0xFF, nb >> 8])
                prev_literal_end = None
                i += n
            else:
                e = evs[i]
                lit.append((len(blob), e, prev_literal_end == len(blob)))
                blob += e
                prev_literal_end = len(blob)
                i += 1
    assert len(blob) < 65536
    return bytes(blob), starts, relocs


def vol_map(vol):
    return bytes([(o * vol + 7) // 15 for o in range(16)])


class XRef:
    """Reference model of xplayer.s. Logs writes as (tick, chip, reg, val), chip 1..3.
    songs: {song_no: dict(blob=bytes, chips=[dict(vol, follow, starts=[off|None]*3)])}
    (v1-style 'streams' entries are converted: each stream becomes its own blob region.)"""
    NV = 9

    # 2026-12-06: pal=True = retune on (PAL machine): every frequency pair written scaled (pal_scale).
    # was: def __init__(self, songs):
    def __init__(self, songs, pal=False):
        self.pal = pal
        self.songs = {}
        for n, sp in songs.items():
            if 'blob' in sp:
                self.songs[n] = sp
            else:                                       # v1 spec: concatenate streams
                blob = bytearray(); chips = []
                for ch in sp['chips']:
                    st = []
                    for s in ch['streams']:
                        if s:
                            st.append(len(blob)); blob += s
                        else:
                            st.append(None)
                    chips.append(dict(vol=ch['vol'], follow=ch['follow'], starts=st))
                self.songs[n] = dict(blob=bytes(blob), chips=chips)
        self.log = []
        self.tick = 0
        self.ovol = 0
        self.cur = None
        n = self.NV
        self.act = [0] * n; self.wave = [0] * n; self.F = [0] * n; self.D = [0] * n
        self.vs = [0] * n; self.vd = [0] * n; self.vdc = [0] * n; self.ph = [0] * n
        self.wait = [0] * n; self.gate = [0] * n; self.pos = [0] * n
        self.cc = [0] * n; self.cr = [0] * n

    def w(self, v, reg, val):
        self.log.append((self.tick, 1 + v // 3, (v % 3) * 7 + reg, val & 0xFF))

    def wf(self, v, f):
        """2026-12-06: frequency pair, lo then hi (xplayer.s wfreq), scaled when pal."""
        if self.pal:
            f = pal_scale(f)
        self.w(v, 0, f & 0xFF); self.w(v, 1, f >> 8)

    def wchip(self, c, reg, val):
        self.log.append((self.tick, 1 + c, reg, val & 0xFF))

    def cmd(self, x):
        """x = Swinth command byte as passed in X ($91, 2..9, $0A stop, 0 uninstall)."""
        for v in range(self.NV - 1, -1, -1):            # release everything that sounded (8..0, as xplayer.s)
            if self.wave[v]:
                self.w(v, 4, self.wave[v] & 0xFE)
            self.act[v] = 0
        song = 0 if x == 0 else ((x - 1) & 15) + 1
        if x >= 0x100:                                  # v5: song n >= 10 (xsong = n, player gets stop)
            song = x & 0xFF
        elif song > 9:                                  # v5: $0A.. = stop (xplayer: index >= 9 -> no song);
            song = None                                 # only mattered once a song 10 exists
        spec = self.songs.get(song)
        self.cur = spec
        if not spec:
            return
        for c, ch in enumerate(spec['chips']):
            self.wchip(c, 0x15, 0); self.wchip(c, 0x16, 0); self.wchip(c, 0x17, 0)
            self.wchip(c, 0x18, ch['vol'])
            for k in range(3):
                v = 3 * c + k
                s = ch['starts'][k]
                self.F[v] = 0; self.vs[v] = 0; self.gate[v] = 0; self.wait[v] = 1
                self.pos[v] = s or 0; self.cc[v] = 0
                self.act[v] = 1 if s is not None else 0

    def fetch(self, v):
        b = self.cur['blob'][self.pos[v]]; self.pos[v] += 1
        if self.cc[v]:
            self.cc[v] -= 1
            if self.cc[v] == 0:
                self.pos[v] = self.cr[v]
        return b

    def tick_once(self):
        spec = self.cur
        if not spec:
            return
        for v in range(3 * len(spec['chips'])):
            if not self.act[v]:
                continue
            if self.gate[v]:                            # (1)
                self.gate[v] = (self.gate[v] - 1) & 0xFFFF
                if self.gate[v] == 0:
                    self.w(v, 4, self.wave[v])
            self.wait[v] = (self.wait[v] - 1) & 0xFFFF  # (2)
            if self.wait[v] == 0:
                while True:
                    op = self.fetch(v)
                    if op == 0:
                        self.act[v] = 0; break
                    if op == 1:
                        self.wave[v] = self.fetch(v)
                        ad = self.fetch(v); self.w(v, 5, ad)
                        sr = self.fetch(v); self.w(v, 6, sr)
                        a = self.fetch(v); self.w(v, 2, a)
                        a = self.fetch(v); self.w(v, 3, a)
                        self.vs[v] = self.fetch(v); self.vd[v] = self.fetch(v)
                        continue
                    if op == 2:
                        self.wait[v] = self.fetch(v); break
                    if op == 3:
                        lo = self.fetch(v); self.wait[v] = lo | self.fetch(v) << 8; break
                    if op in (4, 5):
                        fl = self.fetch(v); fh = self.fetch(v)
                        if op == 4:
                            self.gate[v] = self.fetch(v); self.wait[v] = self.fetch(v)
                        else:
                            lo = self.fetch(v); self.gate[v] = lo | self.fetch(v) << 8
                            lo = self.fetch(v); self.wait[v] = lo | self.fetch(v) << 8
                        self.F[v] = fl | fh << 8
                        # 2026-12-06 was: self.w(v, 0, fl); self.w(v, 1, fh); self.w(v, 4, self.wave[v] | 1)
                        self.wf(v, self.F[v]); self.w(v, 4, self.wave[v] | 1)
                        self.D[v] = self.F[v] >> self.vs[v] if self.vs[v] else 0
                        self.vdc[v] = self.vd[v]; self.ph[v] = 0
                        break
                    if op == 6:
                        al = self.fetch(v); ah = self.fetch(v); nl = self.fetch(v); nh = self.fetch(v)
                        assert self.cc[v] == 0, 'nested COPY'
                        self.cr[v] = self.pos[v]
                        self.pos[v] = al | ah << 8
                        self.cc[v] = nl | nh << 8
                        continue
                    raise ValueError('bad op %d' % op)
                if not self.act[v]:
                    continue
            if self.vs[v] and self.F[v]:                # (3)
                if self.vdc[v] == 0:
                    f2 = (self.F[v] + TRI[self.ph[v]] * self.D[v]) & 0xFFFF
                    # 2026-12-06 was: self.w(v, 0, f2 & 0xFF); self.w(v, 1, f2 >> 8)
                    self.wf(v, f2)
                    self.ph[v] = self.ph[v] + 1 if self.ph[v] < 11 else 0
                else:
                    self.vdc[v] -= 1
        for c, ch in enumerate(spec['chips']):
            if ch['follow']:
                self.wchip(c, 0x18, vol_map(ch['vol'])[self.ovol & 15])


def run_song(songs, song_no, orig_ev, end_tick, nticks, next_cmd):
    """Reference run for previews: cmd(song) at tick 0, ticks 1..nticks; at end_tick the
    Swinth main loop issues next_cmd (gate-offs land on end_tick). orig_ev feeds ovol."""
    cmdv = 0x91 if song_no == 1 else song_no
    if song_no >= 10:                           # v5: songs 10+ are commanded as $100|n (xsong)
        cmdv = 0x100 | song_no
    X = XRef(songs)
    vol_at = {}
    for t, r, v in orig_ev:
        if r == 24:
            vol_at[t] = v
    X.tick = 0
    X.cmd(cmdv)
    for t in range(1, nticks):
        X.tick = t
        if t in vol_at:
            X.ovol = vol_at[t]
        X.tick_once()
        if t == end_tick:
            X.cmd(next_cmd)
    return X.log
