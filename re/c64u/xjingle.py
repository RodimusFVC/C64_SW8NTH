#!/usr/bin/env python3
"""xjingle.py - v5 startup jingles: Jumpman.sid clips 23, 5, 16, widened to 8 SIDs.

The Jumpman player is NOT on the C64 disk. Each clip is run here (6502 emulator, PSID init + 60 Hz
play calls), its SID writes are recorded, and the 3-voice register stream is stored compactly in the
PRG (xjingle.inc). xintro.s plays that stream from the KERNAL IRQ and widens it on the fly:
  chip 0 ($D400/$D420): the original 3 voices, both sides
  chip 1 ($D480/$D4A0): octave up (frequency x2; kept as-is when x2 would overflow), quieter
  chip 2 ($D500/$D520): octave down (frequency /2)
  chip 3 ($D580/$D5A0): stereo chorus: left F + F/256, right F - F/256 (about 7 cents each way)
  volume ($D418): chips 1-3 get the filter bits as written and their own volume map.
widen() below is the reference model of that code: verify.py checks the PRG against it write for
write, and the preview WAVs are rendered from it.

Stream format (per clip):  reg val  (reg 0..24: a write)  ...  $C8+k (end of this tick, then k
ticks with no writes, k = 0..53)  ...  $FF (end of clip).
"""
import os, sys
ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..')) + os.sep   # repo root
sys.path.insert(0, ROOT + 're/fixed/tools')
from emu6502 import CPU
import xdata          # 2026-12-06: pal_scale

SID = ROOT + 'sources/Jumpman.sid'   # 2026-11-11 closeout (was: Jumpman.sid)
CLIPS = [23, 5, 16]           # startup (8 SIDs found), REU found, each song loaded
TAIL = 30                     # silent ticks kept at the end of each clip (release tails)
VOLS = (15, 6, 11, 10)        # chip volume at Jumpman's volume 15: original, up, down, chorus
TICK_END = 0xC8
END = 0xFF


def psid():
    d = open(SID, 'rb').read()
    assert d[:4] == b'PSID'
    off = d[6] << 8 | d[7]
    init, play = d[10] << 8 | d[11], d[12] << 8 | d[13]
    assert (d[8] << 8 | d[9]) == 0                      # load address in the data
    la = d[off] | d[off + 1] << 8
    assert d[18:22] == b'\0\0\0\0'                      # every song: 60 Hz play call (VBI, NTSC)
    return d[off + 2:], la, init, play


def jumpman_log(song, maxticks=3600):
    """[(tick, reg, val)]: tick 0 = init, tick t = t-th play call. Ends 2 s after the last write."""
    body, la, init, play = psid()
    m = bytearray(65536)
    m[la:la + len(body)] = body
    cpu = CPU(m)
    log, tick = [], [0]

    def onw(a, v):
        if 0xD400 <= a <= 0xD7FF:
            assert a <= 0xD418, 'Jumpman wrote %04X' % a
            log.append((tick[0], a - 0xD400, v))
    cpu.on_write = onw
    m[0x0300:0x0306] = bytes([0x20, 0, 0, 0x4C, 0x03, 0x03])

    def call(addr, a=0):
        m[0x0301] = addr & 0xFF
        m[0x0302] = addr >> 8
        cpu.pc, cpu.a, cpu.sp = 0x0300, a, 0xFF
        n = 0
        while cpu.pc != 0x0303:
            cpu.step()
            n += 1
            assert n < 2_000_000
    call(init, song - 1)
    last = 0
    for t in range(1, maxticks):
        tick[0] = t
        k = len(log)
        call(play)
        if len(log) > k:
            last = t
        if t - last > 120:
            break
    return [x for x in log if x[0] <= last]


def tune23(log):
    """User 2026-11-08: clip 23 "so off tune ... can you make it on key". Its top voice (voice 3)
    enters on G4 ($1900) and slides UP for 62 ticks (+4/tick, to about G4 +55 cents) over the held C and
    E, then snaps back to G4 ($190C). Same slide mirrored: start 248 below the landing note and glide up
    into it, +4/tick, landing at the same tick on the same value. Everything else untouched."""
    sweep = [(t, r, v) for t, r, v in log if r in (14, 15) and 121 <= t <= 186]
    # the original, asserted: hi 25 at 121, lo 0, 4, .. 248 at 123..185, then 48 (185), 12 (186)
    assert sweep == [(121, 15, 25)] + [(t, 14, 4 * (t - 123)) for t in range(123, 186)] + [(185, 14, 48), (186, 14, 12)], sweep[:4]
    land = 25 << 8 | 12                         # 6412 = G4 -5 cents (C4 -2, E4 -6 below it)
    F = {t: land - 248 + 4 * max(0, t - 123) for t in range(121, 186)}
    F[186] = land
    out, cur = [], None
    for t, r, v in log:
        if r in (14, 15) and 121 <= t <= 186:
            continue
        out.append((t, r, v))
    by = {}
    for x in out:
        by.setdefault(x[0], []).append(x)
    new = []
    for t in sorted(set(by) | set(F)):
        new += by.get(t, [])
        if t in F and F[t] != cur:              # write what changed, lo then hi
            if cur is None or (F[t] & 0xFF) != (cur & 0xFF):
                new.append((t, 14, F[t] & 0xFF))
            if cur is None or (F[t] >> 8) != (cur >> 8):
                new.append((t, 15, F[t] >> 8))
            cur = F[t]
    assert [x for x in new if not (x[1] in (14, 15) and 121 <= x[0] <= 186)] == out
    return new


def tune23_steady(log):
    """User 2026-11-08, second pass: the mirrored slide was "still sour ... it should be a perfect third".
    Measured: the opening warble of voice 1 (4 values B3+19..C4-2 cycling at 15 Hz) averages to C4 -41
    cents, and any 1-second glide over the held chord is sour. Now every voice holds its landing note
    (Jumpman's own final values) from the moment it enters: C4 $10C0, E4 $150C, G4 $190C. Gates,
    envelopes, waveforms and timing untouched."""
    land = {0: 0x10C0, 7: 0x150C, 14: 0x190C}
    fr = [(t, r, v) for t, r, v in log if r in (0, 1, 7, 8, 14, 15)]
    for o, L in land.items():               # the original ends on exactly these values (asserted)
        lo = [v for t, r, v in fr if r == o][-1]
        hi = [v for t, r, v in fr if r == o + 1][-1]
        assert (hi << 8 | lo) == L, (o, hi, lo)
    gates = [(t, r) for t, r, v in log if r in (4, 11, 18) and v & 1]
    assert gates == [(0, 4), (0, 4), (60, 11), (121, 18)], gates
    first = {o: min(t for t, r, v in fr if r in (o, o + 1)) for o in land}
    assert first == {0: 0, 7: 60, 14: 121}, first
    out = []
    done = set()
    for t, r, v in log:
        if r in (0, 1, 7, 8, 14, 15):
            o = r - r % 7
            if o not in done:               # first frequency write of this voice: the landing note
                done.add(o)
                out += [(t, o, land[o] & 0xFF), (t, o + 1, land[o] >> 8)]
            continue
        out.append((t, r, v))
    return out


def tune16_steady(log):
    """User 2026-11-11 (hardware): the clip after each load is "the wrong clip a lot of the time".
    Measured in VICE (13 loads): the plays differ, level in steps. Clip 16 gates voice 1 on at tick 0
    with AD $00 / SR $41 (release 1 active just before: attack 0 is the faster rate = SID ADSR delay
    bug, up to 33 ms, random per chip), then at tick 1 raises sustain 4 -> 8 (AD $11 SR $81). A real
    SID does not climb to a raised sustain: an envelope already at 4 drains to 0 (a blip), one still
    delayed attacks to 8 (loud). 8 SIDs flip independently. The approved preview (sidsynth holds the
    old level) = all four octave steps at sustain 4.
    -> no gate-on at tick 0; tick 1 gates on with AD $11 and SR $41 (sustain 4, release 1 as before):
    release 1 -> attack 1 is the same rate (no delay bug), no sustain raise. Everything else untouched."""
    t01 = [(t, r, v) for t, r, v in log if t <= 1]
    assert t01 == [(0, 4, 0x00), (0, 11, 0x00), (0, 18, 0x00), (0, 5, 0x00), (0, 2, 0x88), (0, 3, 0x88), (0, 1, 0x10),
                   (0, 6, 0x41), (0, 4, 0x41), (0, 24, 0x0F), (1, 5, 0x11), (1, 6, 0x81), (1, 2, 0xCC), (1, 3, 0xCC),
                   (1, 0, 0x3D), (1, 1, 0x43), (1, 4, 0x41)], t01
    out = []
    for x in log:
        if x == (0, 4, 0x41):
            continue                        # was: gate on at tick 0
        if x == (1, 6, 0x81):
            x = (1, 6, 0x41)                # was: sustain 8
        out.append(x)
    assert len(out) == len(log) - 1
    return out


# was: TUNE = {23: tune23}   (mirrored slide, first retune; still sour)
# was (to 2026-11-11): TUNE = {23: tune23_steady}
TUNE = {23: tune23_steady, 16: tune16_steady}


def clip_log(clip):
    """The clip as played: Jumpman's writes, with the user's tuning fixes."""
    log = jumpman_log(clip)
    return TUNE[clip](log) if clip in TUNE else log


def encode(log):
    """Clip stream bytes (format above)."""
    by = {}
    for t, r, v in log:
        by.setdefault(t, []).append((r, v))
    ticks = sorted(by)
    assert ticks[0] == 0
    out = bytearray()
    for i, t in enumerate(ticks):
        for r, v in by[t]:
            assert 0 <= r <= 24
            out += bytes([r, v])
        k = (ticks[i + 1] - t - 1) if i + 1 < len(ticks) else TAIL
        while k > 53:                    # long gap: empty ticks of their own
            out.append(TICK_END + 53)
            k -= 54
        out.append(TICK_END + k)
    out.append(END)
    return bytes(out)


def vol_maps():
    """jv1..jv3: Jumpman volume nibble -> chip 1..3 volume."""
    return [[(v * VOLS[c] + 7) // 15 for v in range(16)] for c in (1, 2, 3)]


KIND = {0: 0, 1: 0, 7: 7, 8: 7, 14: 14, 15: 14}      # freq register -> voice offset


# 2026-12-06 PAL/NTSC: pal=True = retune on: chip 0 gets the shadow pair scaled (xdata.pal_scale), lo then
# hi, left and right; chips 1-3 are widened from the scaled pair (xintro.s jwpal). was: def widen(reg, val, fs, sl, sr):
def widen(reg, val, fs, sl, sr, pal=False):
    """One Jumpman write -> [(addr, val)] in the order xintro.s writes them. fs = 25-byte shadow
    (frequency registers), sl/sr = left/right bases of chips 0..3."""
    w = [(sl[0] + reg, val), (sr[0] + reg, val)]
    if pal and reg in KIND:
        fs[reg] = val
        o = KIND[reg]
        F = xdata.pal_scale(fs[o] | fs[o + 1] << 8)
        w = [(sl[0] + o, F & 0xFF), (sr[0] + o, F & 0xFF), (sl[0] + o + 1, F >> 8), (sr[0] + o + 1, F >> 8)]
        return w + widen_f(o, F, sl, sr)
    if reg == 24:
        hi = val & 0xF0
        for c, vm in zip((1, 2, 3), vol_maps()):
            x = hi | vm[val & 15]
            w += [(sl[c] + 24, x), (sr[c] + 24, x)]
    elif reg in KIND:
        fs[reg] = val
        o = KIND[reg]
        F = fs[o] | fs[o + 1] << 8
        w += widen_f(o, F, sl, sr)
    else:
        for c in (1, 2, 3):
            w += [(sl[c] + reg, val), (sr[c] + reg, val)]
    return w


def widen_f(o, F, sl, sr):
    """2026-12-06: chips 1-3 from frequency F of voice offset o (was inline in widen)."""
    up = F if F & 0x8000 else F << 1
    dn = F >> 1
    cl = (F + (F >> 8)) & 0xFFFF
    cr = (F - (F >> 8)) & 0xFFFF
    w = [(sl[1] + o, up & 0xFF), (sr[1] + o, up & 0xFF), (sl[1] + o + 1, up >> 8), (sr[1] + o + 1, up >> 8)]
    w += [(sl[2] + o, dn & 0xFF), (sr[2] + o, dn & 0xFF), (sl[2] + o + 1, dn >> 8), (sr[2] + o + 1, dn >> 8)]
    w += [(sl[3] + o, cl & 0xFF), (sl[3] + o + 1, cl >> 8), (sr[3] + o, cr & 0xFF), (sr[3] + o + 1, cr >> 8)]
    return w


def play_model(stream, sl, sr, pal=False):      # 2026-12-06: pal (was: stream, sl, sr)
    """Reference player: [(tick, addr, val)], tick 0 = first IRQ after jplay. Mirrors jtick."""
    fs = [0] * 25                       # jplay clears the shadow
    out, pos, wt, t = [], 0, 0, 0
    while True:
        if wt:
            wt -= 1
        else:
            while True:
                b = stream[pos]
                pos += 1
                if b == END:
                    return out, t
                if b >= TICK_END:
                    wt = b - TICK_END
                    break
                v = stream[pos]
                pos += 1
                out += [(t, a, x) for a, x in widen(b, v, fs, sl, sr, pal)]
        t += 1


def gen_inc(path):
    """xjingle.inc: clip table + streams + volume maps. Returns total bytes."""
    L, n = [], 0
    L.append('jclipL: .byte %s' % ','.join('<jc%d' % c for c in CLIPS))
    L.append('jclipH: .byte %s' % ','.join('>jc%d' % c for c in CLIPS))
    for i, vm in enumerate(vol_maps()):
        L.append('jv%d: .byte %s' % (i + 1, ','.join(str(x) for x in vm)))
    for c in CLIPS:
        s = encode(clip_log(c))                 # was: encode(jumpman_log(c))
        n += len(s)
        for k in range(0, len(s), 24):
            L.append('%s .byte %s' % (('jc%d:' % c) if k == 0 else '     ', ','.join('$%02X' % x for x in s[k:k + 24])))
    open(path, 'w').write('\n'.join(L) + '\n')
    return n
