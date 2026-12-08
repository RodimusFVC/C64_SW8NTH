#!/usr/bin/env python3
"""verify.py - run swinth_8sid_test.prg's music path in the 6502 emulator and check:
  A. SID1 ($D400) writes are identical (tick, reg, value, order) to the unpatched
     swinth_fixed.prg running the same command sequence  -> original voices untouched
  B. SID1's right twin gets exactly the same writes
  C. every extra chip: left twin == right twin
  D. every extra chip == xdata.XRef reference (exact sequence)  -> PRG == preview WAVs
Command sequence = Swinth's real order: stop, $91, 2..9 (each starts the tick after the
player ends the previous song), plus a second session with SPACE (stop) pressed mid-song
in each extra song.
usage: python3 -I verify.py
"""
import json, os, sys
ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..')) + os.sep   # repo root
sys.path.insert(0, ROOT + 're/fixed/tools')
sys.path.insert(0, ROOT + 're/c64u')
from emu6502 import CPU
import xdata

HERE = ROOT + 're/c64u/'
NEW = ROOT + 're/build/swinth.prg'   # 2026-11-11 closeout (was: build_reu/)          # v3 REU build (needs song files)
NEW_SONGS = ROOT + 're/build/'
REF2 = ROOT + 're/c64u/ref/v2_pre_reu.prg'    # single-PRG build the user heard
V1 = ROOT + 'release/v1_2026-11-07_hw_validated/swinth_8sid_v1.prg'
# was: V1_SONGS_CHANGED = {1, 7, 9}
V1_SONGS_CHANGED = {1, 2, 3, 5, 7, 9}   # 3: Spiral fill; 2: Saturdays in Silezia fill, 5: Magic Shadows fill, 2026-11-11   # song numbers whose extras deliberately differ from v1 (new in v2)
# 2026-11-12 GitHub: made by prep_originals.py (same md5). was: OLD = 'release/swinth_fixed_2026-11-07/swinth_fixed.prg'   # 2026-11-11 closeout (was: swinth_fixed.prg)
OLD = ROOT + 're/prep/swinth_fixed.prg'
# 2026-11-12 GitHub: REF2 and V1 contain the original program, so they are not in the repository.
# Checks F and E are skipped when they are missing (they are frozen-build regressions).
SKIPPED = []
info = json.load(open(HERE + 'build_info.json'))
SL, SR = info['sids_l'], info['sids_r']
ORDER = [0x91, 2, 3, 4, 5, 6, 7, 8, 9]
# was: SONGS = {1: '01_stationary_ark', 4: '04_tubular_bells', ...}
SONGS = {1: '01_stationary_ark', 2: '02_saturdays_in_silezia', 3: '03_spiral', 4: '04_tubular_bells', 5: '05_magic_shadows', 6: '06_clockwork_orange', 7: '07_oxygene_2', 8: '08_canon', 9: '09_enola_gay'}
# v3.1 solo songs (no Synth Sample song underneath, own length). Checks A-F run with these song
# files hidden from the loader (= the disk before they were added); check G covers them.
# v4 (was): SOLO = {2: '02_buckaroo_banzai'}
# v5: files SONG-01..; Buckaroo is SONG-10. A song >= 10 is commanded as $100|n (Machine.cmd: xsong = n,
# player gets stop), the same way xnext does it. Songs 2, 3, 5 are placeholder files (0 chips).
# 2026-11-11 (user approved the candidate): was: SOLO = {10: '02_buckaroo_banzai', 11: '11_memories_of_green', 12: '12_blade_runner', 13: '13_labyrinth'}
# 2026-11-11 (user approved the retimed Memories of Green): was: SOLO = {10: '10_buckaroo_banzai_cand', 11: '11_memories_of_green', 12: '12_blade_runner', 13: '13_labyrinth'}
SOLO = {10: '10_buckaroo_banzai_cand', 11: '11_memories_of_green_retimed', 12: '12_blade_runner', 13: '13_labyrinth'}
import xjingle
SIDBASES = [b for b in info['sids_l'] + info['sids_r']]
# xcmd silence (2026-11-11): sidlo/sidhi order is L0 L1 L2 L3 R0 R1 R2 R3 (xtabs.inc), SID 7..0, register 24..0
SILENCE = [(SIDBASES[x] + r, 0) for x in range(7, -1, -1) for r in range(24, -1, -1)]


def chip_of(addr):
    for c in range(4):
        if SL[c] <= addr <= SL[c] + 0x18:
            return c, 'L', addr - SL[c]
        if SR[c] <= addr <= SR[c] + 0x18:
            return c, 'R', addr - SR[c]
    return None


class Machine:
    """songs_dir set = v3 REU build: emulate the REU (DMA via $DF01) and the KERNAL calls the loader
    uses (SETLFS/SETNAM/LOAD/CHROUT, trapped), then run the real startup path xinit -> relocator."""
    # 2026-12-06: vid = what paldetect answers (0 NTSC, 1 PAL, 2 PAL-N). was: (self, prg, songs_dir=None, skip=(), sid8=True, reu_kb=512)
    def __init__(self, prg, songs_dir=None, skip=(), sid8=True, reu_kb=512, vid=0):
        m = bytearray(65536)
        d = open(prg, 'rb').read()
        m[0x0801:0x0801 + len(d) - 2] = d[2:]
        m[0x01] = 0x37
        e = 0x0801 + len(d) - 2                 # LOAD sets $2D/$2E = end of program
        m[0x2D] = e & 0xFF; m[0x2E] = e >> 8
        self.m = m
        self.cpu = CPU(m)
        self.tick = 0
        self.log = []
        self.cpu.on_write = self.onw
        self.songs_dir = songs_dir
        self.prg, self.sid8, self.silences = prg, sid8, 0       # 2026-11-11: silence check in cmd()
        # v4 (was): self.skip = {'song%d' % n for n in skip} / self.reu = bytearray(1 << 19)
        self.skip = {'song-%02d' % n for n in skip}
        self.reu = bytearray(reu_kb * 1024)       # v5: addresses wrap at the size, like a real REU
        self.loads = []
        L = info['labels']
        # v5: things the emulator has no hardware for: the 8-SID probe (SID readback) gives the
        # answer asked for; waits on the jiffy clock / the jingle IRQ return at once.
        # was: self.ltraps = {L['sid8detect']: ('c', 0 if sid8 else 1), L['delay']: None, L['jwait']: None} if songs_dir else {}
        # 2026-12-06: paldetect (raster + CIA timing, no hardware here) answers vid in A
        self.ltraps = {L['sid8detect']: ('c', 0 if sid8 else 1), L['delay']: None, L['jwait']: None,
                       L['paldetect']: ('a', vid)} if songs_dir else {}
        self.dma = []
        self.chrout = []
        self.lfs = self.nam = None
        self.drv, self.st = [], []                # 2026-12-06 drive error channel calls
        self.ptrlog = None                        # 2026-12-07: set to [] to log sprite pointer writes
        if songs_dir:
            m[0xBA] = 8
            self.call(info['labels']['xinit'], ())      # loader, then JMP $1301 (relocator)
        else:
            self.call(0x1301, ())                       # the real relocator

    def onw(self, a, v):
        if 0x07F8 <= a <= 0x07FF and self.ptrlog is not None:   # 2026-12-07: sprite pointer writes (check P)
            self.ptrlog.append((a, v))
        if 0xD400 <= a <= 0xD7FF:
            self.log.append((self.tick, a, v))
        elif a == 0xDF01 and (v & 0x80) and self.songs_dir:
            m = self.m
            ca = m[0xDF02] | m[0xDF03] << 8
            ra = m[0xDF04] | m[0xDF05] << 8 | m[0xDF06] << 16
            n = m[0xDF07] | m[0xDF08] << 8 or 65536
            assert m[0xDF0A] == 0 and (v & 3) in (0, 1)
            ra %= len(self.reu)                  # v5: REU size detection relies on the wrap
            assert ra + n <= len(self.reu)
            if v & 3 == 0:
                self.reu[ra:ra + n] = m[ca:ca + n]
            else:
                m[ca:ca + n] = self.reu[ra:ra + n]
            self.dma.append(('stash' if v & 3 == 0 else 'fetch', ca, ra, n))

    def trap(self):
        c, m = self.cpu, self.m
        if c.pc == 0xFFBA:
            self.lfs = (c.a, c.x, c.y)
        elif c.pc == 0xFFBD:
            a = c.x | c.y << 8
            self.nam = bytes(m[a:a + c.a]).decode('ascii').lower()
        elif c.pc == 0xFFD2:
            self.chrout.append(c.a)
        elif c.pc == 0xFFF0:                      # 2026-12-06 PLOT (cursor): a line break in the log
            assert c.c == 0
            self.chrout.append(0x0D)
        # 2026-12-06 drive error channel (drvclr): OPEN / CHKIN / CHRIN (a status line) / CLRCHN / CLOSE
        elif c.pc == 0xFFC0:
            self.drv.append(('open', self.lfs, self.nam)); c.c = 0
        elif c.pc == 0xFFC6:
            self.drv.append(('chkin', c.x)); c.c = 0; self.st = list(b'62,FILE NOT FOUND,00,00\r')
        elif c.pc == 0xFFCF:
            c.a = self.st.pop(0); c.c = 0
            if c.a == 0x0D:
                self.drv.append(('read', 'status'))
        elif c.pc == 0xFFCC:
            self.drv.append(('clrchn',))
        elif c.pc == 0xFFC3:
            self.drv.append(('close', c.a))
        elif c.pc == 0xFFD5:
            path = os.path.join(self.songs_dir, self.nam + '.prg')
            self.loads.append(self.nam)
            if c.a == 0 and os.path.exists(path) and self.nam not in self.skip:
                d = open(path, 'rb').read()[2:]
                assert self.lfs[2] == 0
                a = c.x | c.y << 8
                m[a:a + len(d)] = d
                e = a + len(d); c.x = e & 0xFF; c.y = e >> 8; c.c = 0
            else:
                c.c = 1; c.a = 4
        else:
            return False
        lo = c.pull(); hi = c.pull(); c.pc = ((lo | hi << 8) + 1) & 0xFFFF   # RTS
        return True

    def call(self, pc, stops, x=None, maxsteps=5_000_000):
        c = self.cpu
        c.sp = 0xFF
        # 2026-12-06: sentinel $FFF3 (was $FFF0 = KERNAL PLOT, which the startup screen calls now). was:
        # if not stops: c.push(0xFF); c.push(0xEF); stops = (0xFFF0,)
        if not stops:                         # JSR-style: return to sentinel $FFF3
            c.push(0xFF); c.push(0xF2); stops = (0xFFF3,)
        c.pc = pc
        if x is not None:
            c.x = x
        n = 0
        while c.pc not in stops:
            if c.pc in self.ltraps:              # v5 label traps: RTS (optionally set carry)
                t = self.ltraps[c.pc]
                if t and t[0] == 'a':             # 2026-12-06
                    c.a = t[1]
                elif t:
                    c.c = t[1]
                lo = c.pull(); hi = c.pull(); c.pc = ((lo | hi << 8) + 1) & 0xFFFF
                continue
            if c.pc >= 0xFF81 and self.songs_dir and self.trap():
                continue
            c.step(); n += 1
            if n > maxsteps:
                raise Exception('runaway at %04X' % c.pc)

    def cmd(self, v):
        if v >= 0x100:                            # v5: song >= 10, as xnext commands it
            self.m[info['labels']['xsong']] = v & 0xFF
            v = 0x0A
        self.m[0x02DB] = v
        n0 = len(self.log)                        # 2026-11-11: was self.call(...) alone
        self.call(0x02DA, (0x02EE,))
        # xcmd's silence (8-SID edition): exactly one block of zero writes to all 25 registers of all 8
        # SIDs per command, in sidclr order. It is checked here and taken out of the log, so every
        # other check compares the music exactly as before.
        new = self.log[n0:]
        k = 0
        for i in range(len(new) - len(SILENCE) + 1):
            if new[i][1] == SILENCE[0][0] and [(a, x) for t, a, x in new[i:i + len(SILENCE)]] == SILENCE:
                del new[i:i + len(SILENCE)]
                k += 1
                break
        want = 1 if (self.prg == NEW and self.songs_dir is not None and self.sid8) else 0
        assert k == want, ('silence blocks %d, expected %d (cmd %02X)' % (k, want, v))
        self.silences += k
        self.log[n0:] = new

    def irq(self):
        self.tick += 1
        self.call(0x02E7, (0x02F3,))


def songs_spec(solo=False):
    out = {}
    for n, slug in ({**SONGS, **SOLO} if solo else SONGS).items():
        sp = json.load(open(HERE + 'specs/%s.json' % slug))
        chips = [dict(vol=ch['vol'], follow=ch['follow'], starts=sp['starts'][3 * c:3 * c + 3]) for c, ch in enumerate(sp['chips'])]
        out[n] = dict(blob=bytes.fromhex(sp['blob']), chips=chips)
    return out


def session(prg, plan, maxsec=200, songs_dir=None, skip=(), sid8=True, vid=0):   # 2026-12-06: vid
    """plan: list of (cmd, stop_after_ticks or None). None = run until the player ends it."""
    M = Machine(prg, songs_dir, skip, sid8, vid=vid)   # was: Machine(prg, songs_dir, skip, sid8)
    M.cmd(0x0A)
    for _ in range(300):
        if M.m[0x02DB] == 0:
            break
        M.irq()
    M.log = []; M.tick = 0
    marks = []
    for v, stop_at in plan:
        marks.append((M.tick, 'cmd', v))
        M.cmd(v)
        t0 = M.tick
        while True:
            if stop_at is not None and M.tick - t0 >= stop_at:
                marks.append((M.tick, 'cmd', 0x0A)); M.cmd(0x0A)
                while M.m[0x02DB] != 0:
                    M.irq()
                break
            if M.m[0x02DB] == 0 or M.tick - t0 > maxsec * 60:
                break
            M.irq()
        marks.append((M.tick, 'end', v))
    return M, marks


def ref_log(marks, sid1_writes, solo=False, pal=False):      # 2026-12-06: pal
    X = xdata.XRef(songs_spec(solo), pal=pal)   # was: xdata.XRef(songs_spec(solo))
    vol_at = {}
    for t, a, v in sid1_writes:
        if a == 0xD418:
            vol_at[t] = v
    ev = {}
    for t, k, v in marks:
        if k == 'cmd':
            ev.setdefault(t, []).append(v)
    last = max(t for t, _, _ in marks)
    X.tick = 0
    for v in ev.get(0, []):
        X.cmd(v)
    for t in range(1, last + 1):
        X.tick = t
        if t in vol_at:
            X.ovol = vol_at[t]
        X.tick_once()
        for v in ev.get(t, []):
            X.cmd(v)
    return X.log


REF2_SONGS_CHANGED = {2, 3, 5}   # 3: Spiral fill; 5: Magic Shadows fill; song numbers changed since the pre-REU build (2: Saturdays in Silezia fill, 2026-11-11)


def same_outside(log, ref, marks, changed):
    """log == ref write for write outside the windows of the songs in `changed` (same rule as check E:
    a no-op re-release of a voice a changed song left behind is the only difference allowed)."""
    win = []
    for i, (t, k, v) in enumerate(marks):
        if k == 'cmd' and v != 0x0A:
            song = ((v - 1) & 15) + 1
            end = next(tt for tt, kk, vv in marks[i + 1:] if kk == 'end')
            if song in changed:
                win.append((t, end))
    keep = lambda t: not any(a <= t <= b for a, b in win)
    state, filt = {}, []
    for t, a, v in log:
        noop = ((a & 0x1F) in (4, 11, 18) and not (v & 1) and state.get(a) == v)
        state[a] = v
        if keep(t):
            filt.append(((t, a, v), noop))
    nv = [x for x in ref if keep(x[0])]
    out, i, nnoop = [], 0, 0
    for x, noop in filt:
        if i < len(nv) and x == nv[i]:
            i += 1
        elif noop:
            nnoop += 1
        else:
            out.append(x)
    return (i == len(nv) and not out), nnoop


def check(name, plan):
    print('== %s' % name)
    Mn, marks = session(NEW, plan, songs_dir=NEW_SONGS, skip=SOLO)
    # v5: the REU size probe does 1-byte DMAs; count the song ones
    print('  loader: %r  DMA stashes %d, fetches %d' % (bytes(Mn.chrout).decode('ascii', 'replace').strip().replace('\r', ' | '),
          sum(1 for d in Mn.dma if d[0] == 'stash' and d[3] > 1), sum(1 for d in Mn.dma if d[0] == 'fetch' and d[3] > 1)))
    Mo, marks_o = session(OLD, plan)
    assert marks == marks_o, 'song timing differs: %s / %s' % (marks[:6], marks_o[:6])
    split = {}
    other = []
    for t, a, v in Mn.log:
        k = chip_of(a)
        if k is None:
            other.append((t, a, v)); continue
        split.setdefault((k[0], k[1]), []).append((t, k[2], v))
    ok = True
    old1 = [(t, a - 0xD400, v) for t, a, v in Mo.log]
    a = split.get((0, 'L'), []) == old1
    b = split.get((0, 'R'), []) == old1
    print('  A SID1 identical to unpatched player : %s (%d writes)' % ('PASS' if a else 'FAIL', len(old1)))
    print('  B SID1 right twin identical          : %s' % ('PASS' if b else 'FAIL'))
    ok &= a and b
    if other:
        print('  FAIL: writes outside configured SIDs: %s' % other[:5]); ok = False
    ref = ref_log(marks, Mo.log)
    for c in (1, 2, 3):
        L = split.get((c, 'L'), []); R = split.get((c, 'R'), [])
        rf = [(t, r, v) for t, cc, r, v in ref if cc == c]
        cl, cd = L == R, L == rf
        if not L and not rf:
            continue
        print('  chip %d: C L==R %s   D ==reference %s   (%d writes)' % (c, 'PASS' if cl else 'FAIL', 'PASS' if cd else 'FAIL', len(L)))
        if not cd:
            for i, (x, y) in enumerate(zip(L, rf)):
                if x != y:
                    print('    first diff #%d: prg %s  ref %s' % (i, x, y)); break
            else:
                print('    length prg %d ref %d' % (len(L), len(rf)))
        ok &= cl and cd
    # F. v3 REU build vs the single-PRG build the user heard: identical, every SID write
    if not os.path.exists(REF2):      # 2026-11-12 GitHub: not in the repository
        print('  F identical to pre-REU build : SKIPPED (%s not present)' % os.path.relpath(REF2, ROOT))
        SKIPPED.append('F')
    else:
        ok &= check_f(plan, Mn, marks)
    if not os.path.exists(V1):        # 2026-11-12 GitHub: not in the repository
        print('  E identical to v1 : SKIPPED (%s not present)' % os.path.relpath(V1, ROOT))
        SKIPPED.append('E')
    else:
        ok &= check_e(plan, Mn, marks)
    print('  ticks run: %d' % Mn.tick)
    return ok


# 2026-11-12 GitHub: checks F and E moved out of check() unchanged, so they can be skipped.
def check_f(plan, Mn, marks):
    Mr, marks_r = session(REF2, plan)
    assert marks == marks_r
    # was (to 2026-11-11): f = Mn.log == Mr.log  (all songs)
    # F print was: 'F identical to pre-REU build (all 8 SIDs, all songs, write for write)'
    # Now songs changed since that build (REF2_SONGS_CHANGED) are left out, the same way E does it.
    f, nnoop_f = same_outside(Mn.log, Mr.log, marks, REF2_SONGS_CHANGED)
    print('  F identical to pre-REU build (all 8 SIDs, songs not changed since: %s) : %s  (%d no-op re-release writes)'
          % (sorted(set(range(1, 10)) - REF2_SONGS_CHANGED), 'PASS' if f else 'FAIL', nnoop_f))
    return f


def check_e(plan, Mn, marks):
    # E. regression vs frozen v1: every SID write identical outside deliberately changed songs
    Mv, marks_v = session(V1, plan)
    assert marks == marks_v
    win = []
    for i, (t, k, v) in enumerate(marks):
        if k == 'cmd' and v != 0x0A:
            song = ((v - 1) & 15) + 1
            end = next(tt for tt, kk, vv in marks[i + 1:] if kk == 'end')
            if song in V1_SONGS_CHANGED:
                win.append((t, end))
    keep = lambda t: not any(a <= t <= b for a, b in win)
    # A changed song leaves voices behind that the player re-releases at later song changes
    # (it releases every voice that ever sounded). Such a write is a no-op on the chip: a
    # control register (voice offset 4) written with gate clear and the value it already has.
    # Those are the only differences allowed; everything else must match v1 write for write.
    state = {}
    filt = []
    for t, a, v in Mn.log:
        noop = ((a & 0x1F) in (4, 11, 18) and not (v & 1) and state.get(a) == v)
        state[a] = v
        if keep(t):
            filt.append(((t, a, v), noop))
    nv = [x for x in Mv.log if keep(x[0])]
    out, i, nnoop = [], 0, 0
    for x, noop in filt:
        if i < len(nv) and x == nv[i]:
            i += 1
        elif noop:
            nnoop += 1
        else:
            out.append(x)
    e = (i == len(nv) and not out)
    print('  E identical to v1 (all 8 SIDs, songs not deliberately changed: %s) : %s  (%d no-op re-release writes)'
          % (sorted(set(range(1, 10)) - V1_SONGS_CHANGED), 'PASS' if e else 'FAIL', nnoop))
    return e


def check_solo():
    """G. solo songs: Synth Sample's song never plays (chip 0 gets no gate-on), the song lasts until
    its own streams end (then the next song starts), chips 1-3 == reference, L == R, SPACE ends it,
    and the Synth Sample song after it plays exactly as on the unpatched player."""
    ok = True
    for n in SOLO:
        # v4 (was): cmdv = 0x91 if n == 1 else n / nxt = 2 if n == 1 else (0x91 if n == 9 else n + 1)
        cmdv = 0x100 | n if n >= 10 else (0x91 if n == 1 else n)
        # v5: the song after a solo song is checked as song 1 (xnext's real order is tested in L)
        # was: nxt = 0x91 if n == max(9, max(SOLO)) else (2 if n == 1 else n + 1)
        nxt = 0x91
        X = xdata.XRef(songs_spec(True)); X.cmd(cmdv); k = 0
        while any(X.act):
            k += 1; X.tick = k; X.tick_once()
        for label, plan, stop in (('to its end', [(0x91 if n != 1 else 2, 600), (cmdv, None), (nxt, None)], None),
                                  ('SPACE at 50 s', [(cmdv, 3000), (nxt, None)], 3000)):
            print('== G solo song %d (%s), %s' % (n, SOLO[n], label))
            Mn, marks = session(NEW, plan, maxsec=400, songs_dir=NEW_SONGS)  # v5: was 300 (Memories of Green is 308 s)
            t2 = next(t for t, kk, v in marks if kk == 'cmd' and v == cmdv)
            e2 = next(t for t, kk, v in marks if kk == 'end' and v == cmdv)
            t3 = next(t for t, kk, v in marks if kk == 'cmd' and v == nxt and t >= e2)
            # v5 (was: first 'end' of nxt): song 10 wraps to song 1, which also opens the plan
            e3 = next(t for t, kk, v in marks if kk == 'end' and v == nxt and t >= t3)
            want = (k + 1) if stop is None else stop
            g1 = (e2 - t2) == want if stop is None else 0 <= (e2 - t2) - stop <= 2
            print('  G1 length: %d ticks (%.1f s), expected %s%d : %s' % (e2 - t2, (e2 - t2) / 60.0, '' if stop is None else '~', want,
                                                                    'PASS' if g1 else 'FAIL'))
            split = {}
            for t, a, v in Mn.log:
                kk = chip_of(a)
                if kk:
                    split.setdefault((kk[0], kk[1]), []).append((t, kk[2], v))
            on0 = [x for side in 'LR' for x in split.get((0, side), []) if t2 <= x[0] <= e2 and x[1] in (4, 11, 18) and x[2] & 1]
            g2 = not on0
            print('  G2 no Synth Sample note during the solo song : %s%s' % ('PASS' if g2 else 'FAIL', '' if g2 else ' %s' % on0[:4]))
            ref = ref_log(marks, [(t, 0xD400 + r, v) for t, r, v in split.get((0, 'L'), [])], solo=True)
            g3 = True
            for c in (1, 2, 3):
                L = split.get((c, 'L'), []); R = split.get((c, 'R'), [])
                rf = [(t, r, v) for t, cc, r, v in ref if cc == c]
                g3 &= (L == R and L == rf)
            print('  G3 chips 1-3: L==R and ==reference : %s' % ('PASS' if g3 else 'FAIL'))
            # reference: the unpatched player given the same commands, with the solo song replaced by
            # the stop it hands Synth Sample (the player carries state such as the $D418 filter-mode
            # bits from song to song, so the history before the next song must match)
            # v5: same time cap as the run above (was: default 200 s; song 1 after the solo is longer)
            Mo, mo = session(OLD, [((0x0A, None) if v == cmdv else (v, st)) for v, st in plan], maxsec=400)  # v5: was 300 (Memories of Green is 308 s)
            # v5 (was: first cmd / end of nxt): the last ones = the song after the solo slot
            o_t3 = [t for t, kk, v in mo if kk == 'cmd' and v == nxt][-1]
            o_e3 = [t for t, kk, v in mo if kk == 'end' and v == nxt][-1]
            o3 = [(t - o_t3, a - 0xD400, v) for t, a, v in Mo.log if o_t3 <= t <= o_e3]
            # the player writes nothing on the command itself (only on ticks), so writes at tick t3 are
            # the previous song's stop finishing on that same tick: compare ticks after the command
            o3 = [x for x in o3 if x[0] > 0]
            n3 = [(t - t3, r, v) for t, r, v in split.get((0, 'L'), []) if t3 < t <= e3]
            g4 = n3 == o3 and (e3 - t3) == (o_e3 - o_t3)
            print('  G4 next song (%d) on SID1 identical to the unpatched player : %s (%d writes)' % (((nxt - 1) & 15) + 1, 'PASS' if g4 else 'FAIL', len(o3)))
            ok &= g1 and g2 and g3 and g4
    return ok


def check_v5():
    """v5 startup + song selection.
    H  jingle player: every clip, every SID write (address, value, tick, order) == xjingle.play_model
    I  no 8 SIDs: no song file is even asked for, songs = 0, play order 1..9, and SID1 plays write for
       write as the unpatched player with nothing on chips 1-3
    J  REU size probe: 128 KB, 512 KB, 16 MB detected; a 128 KB REU stops loading when full
    K  loader: SONG-01.. in order, stops at the first missing file; directory = the files
    L  xnext: play order 1..seqlen (song 1 = $91, 10+ = stop + solo file), wraps to 1
    M  keys: two digits select a song (01-10 ok, 00 / 11+ ignored), + / - step the tail, ends clamp"""
    ok = True
    L = info['labels']
    sl, sr = info['sids_l'], info['sids_r']
    print('== v5 startup and song selection')
    # H
    M = Machine(NEW, NEW_SONGS)
    h = True
    for i, clip in enumerate(xjingle.CLIPS):
        want, nt = xjingle.play_model(xjingle.encode(xjingle.clip_log(clip)), sl, sr)   # was: jumpman_log
        M.log = []
        M.cpu.a = i
        M.call(L['jplay'], ())
        # 2026-11-11: jplay first zeroes all 25 registers of all 8 SIDs (sidclr: SID 7..0, register 24..0)
        clr = [(a, v) for tt, a, v in M.log]
        want_clr = [(b + r, 0) for b in [M.m[L['sidlo'] + x] | M.m[L['sidhi'] + x] << 8 for x in range(7, -1, -1)] for r in range(24, -1, -1)]
        # 2nd (osreset): then every oscillator reset: TEST on, off, per SID 7..0 (voices 1, 2, 3)
        want_clr += [(b + r, v) for b in [M.m[L['sidlo'] + x] | M.m[L['sidhi'] + x] << 8 for x in range(7, -1, -1)]
                     for v in (8, 0) for r in (4, 11, 18)]
        if clr != want_clr:
            print('  H jplay SID clear: FAIL (%d writes)' % len(clr)); h = False
        M.log = []
        t = 0
        while M.m[L['jact']]:
            M.tick = t
            M.call(L['jtick'], ())
            t += 1
            assert t < 5000
        got = [(tt, a, v) for tt, a, v in M.log]
        hh = got == want and t == nt + 1
        print('  H jingle clip %2d: %4d writes, %3d ticks, == model : %s' % (clip, len(got), t, 'PASS' if hh else 'FAIL'))
        if not hh:
            for k, (x, y) in enumerate(zip(got, want)):
                if x != y:
                    print('    first diff #%d prg %s model %s' % (k, x, y)); break
            else:
                print('    lengths %d / %d, ticks %d / %d' % (len(got), len(want), t, nt + 1))
        h &= hh
    ok &= h
    # I
    plan = [(v, None) for v in ORDER]
    Mn, marks = session(NEW, plan, songs_dir=NEW_SONGS, sid8=False)
    Mo, marks_o = session(OLD, plan)
    on1 = [x for x in Mn.log if (chip_of(x[1]) or (9,))[0] in (1, 2, 3)]
    # 2026-12-07: TITLES is loaded on every path (was: not Mn.loads)
    i1 = (Mn.loads == ['titles'] and Mn.m[L['nsongs']] == 0 and Mn.m[L['seqlen']] == 9 and marks == marks_o
          and [(t, a - 0xD400, v) for t, a, v in Mn.log if chip_of(a) and chip_of(a)[:2] == (0, 'L')] == [(t, a - 0xD400, v) for t, a, v in Mo.log]
          and not on1)
    print('  I no 8 SIDs: no files loaded, play order 1-9, SID1 == unpatched player, chips 1-3 silent : %s' % ('PASS' if i1 else 'FAIL'))
    print('    screen: %r' % bytes(Mn.chrout).decode('ascii', 'replace').replace('\r', ' | '))
    ok &= i1
    # J + K
    nfiles = len([f for f in os.listdir(NEW_SONGS) if f.startswith('song-') and f.endswith('.prg')])
    for kb, want_banks in ((128, 2), (512, 8), (16384, 0)):
        M = Machine(NEW, NEW_SONGS, reu_kb=kb)
        nb, ns = M.m[L['nbanks']], M.m[L['nsongs']]
        txt = bytes(M.chrout).decode('ascii', 'replace').replace('\r', ' | ')
        # how many files fit: 256-byte pages, back to back, limit = banks (255 for 16 MB)
        lim = (want_banks or 255) * 256
        pos, fit = 0, 0
        for n in range(1, nfiles + 1):
            ln = len(open(NEW_SONGS + 'song-%02d.prg' % n, 'rb').read()) - 2
            pg = (ln + 255) // 256
            if pos + pg > lim:
                break
            pos += pg; fit += 1
        # 2026-12-07: TITLES first. was: exp_loads = ['song-%02d' % n for n in range(1, fit + 2)]
        exp_loads = ['titles'] + ['song-%02d' % n for n in range(1, fit + 2)]   # + the missing / too-big one
        dirok = all(M.m[L['dlenL'] + i] | M.m[L['dlenH'] + i] << 8 == len(open(NEW_SONGS + 'song-%02d.prg' % (i + 1), 'rb').read()) - 2
                    for i in range(ns))
        j = nb == want_banks and ns == fit and M.loads == exp_loads and dirok
        # 2026-12-06: the failed last LOAD is followed by one read of the drive's error channel
        j &= M.drv == [('open', (15, 8, 15), ''), ('chkin', 15), ('read', 'status'), ('clrchn',), ('close', 15)]
        print('  J/K REU %5d KB: banks %3d, songs %2d of %d, loads %s..%s, directory ok %s : %s'
              % (kb, nb, ns, nfiles, M.loads[1], M.loads[-1], dirok, 'PASS' if j else 'FAIL'))
        print('    screen: %r' % txt)
        ok &= j
    # J2 REU full: a 64 KB REU and 15 copies of song 10 (~5 KB each): loading must stop at the 13th
    import tempfile, shutil
    # 2026-11-11 closeout: system temp dir (was: a session-specific scratchpad path)
    td = tempfile.mkdtemp(prefix='sw8nth_verify_') + '/'
    src = NEW_SONGS + 'song-10.prg'
    for n in range(1, 16):
        shutil.copyfile(src, td + 'song-%02d.prg' % n)
    pg = (len(open(src, 'rb').read()) - 2 + 255) // 256
    fit = 256 // pg
    M = Machine(NEW, td, reu_kb=64)
    txt = bytes(M.chrout).decode('ascii', 'replace').replace('\r', ' | ')
    # 2026-12-07: no TITLES in this folder: that load fails first (titles empty), the rest as before
    j2 = (M.m[L['nbanks']] == 1 and M.m[L['nsongs']] == fit and M.loads == ['titles'] + ['song-%02d' % n for n in range(1, fit + 2)]
          and 'REU FULL' in txt and M.m[0x8000] == 0)
    print('  J2 REU full (64 KB, %d pages per song): %d songs loaded, stopped at %s : %s' % (pg, M.m[L['nsongs']], M.loads[-1], 'PASS' if j2 else 'FAIL'))
    print('    screen tail: %r' % txt[-80:])
    ok &= j2
    # L
    M = Machine(NEW, NEW_SONGS)
    M.cmd(0x0A)
    seq, songs = [], []
    nf = len([f for f in os.listdir(NEW_SONGS) if f.startswith('song-') and f.endswith('.prg')])
    sq = max(9, nf)                                 # v5: generic in the number of song files
    for k in range(sq + 3):
        M.m[0x02DB] = 0
        nd = len(M.dma)
        M.call(L['xnext'], (0x0EBC,))
        f = [d for d in M.dma[nd:] if d[0] == 'fetch']
        seq.append(M.m[0x02DB])
        songs.append(next((i + 1 for i in range(M.m[L['nsongs']]) if f and f[0][2] == M.m[L['dbank'] + i] << 16 | M.m[L['dhi'] + i] << 8), None))
        M.cmd(0x0A)
    # was: exp = [0x91, 2, .., 9, 0x0A, 0x91, 2, 3] / songs [1..10, 1, 2, 3] / seqlen 10
    exp_songs = [k % sq + 1 for k in range(sq + 3)]
    exp = [0x91 if n == 1 else (n if n <= 9 else 0x0A) for n in exp_songs]
    l1 = seq == exp and songs == exp_songs and M.m[L['seqlen']] == sq
    print('  L xnext order: commands %s, song files %s : %s' % (' '.join('%02X' % x for x in seq), songs, 'PASS' if l1 else 'FAIL'))
    ok &= l1
    # M
    M.m[0x0E05] = 5

    def key(ch):
        M.cpu.a = ch
        M.call(L['xkeys'], ())
        return M.cpu.c, M.cpu.a
    r = []
    M.m[0xD020] = 0
    # 2026-12-07 SONGS screen: the two-digit song numbers are gone; digits are ignored (carry set, $0E05 and
    # the border unchanged). was:
    # c1 = key(0x31); cue = M.m[0xD020]; key(0x30); r.append(M.m[0x0E05] == 10 and cue == 1 and M.m[0xD020] == 0 and c1[0] == 1)
    # key(0x30); key(0x37); r.append(M.m[0x0E05] == 7)
    # key(0x39); key(0x39); r.append(M.m[0x0E05] == 7)            # 99 > seqlen: ignored (was: 11)
    # key(0x30); key(0x30); r.append(M.m[0x0E05] == 7)            # 00: ignored
    for d in (0x31, 0x30, 0x37, 0x39):
        r.append(key(d)[0] == 1 and M.m[0x0E05] == 5 and M.m[0xD020] == 0)
    M.m[0x0DEE] = 0x1F
    r.append(key(0x2B) == (0, 4) and key(0x2D) == (0, 2))
    M.m[0x0DEE] = 9 * 8 + 7
    r.append(key(0x2B)[0] == 1)
    M.m[0x0DEE] = 7
    r.append(key(0x2D)[0] == 1)
    r.append(key(0x41)[0] == 1)                                 # other keys: skipped, as before
    m1 = all(r)
    print('  M keys (digits ignored, +/-, clamps, other key) %s : %s' % (r, 'PASS' if m1 else 'FAIL'))
    ok &= m1
    return ok


FREQ = {0: 0, 1: 0, 7: 7, 8: 7, 14: 14, 15: 14}     # 2026-12-06: frequency register -> voice offset


def ss_pal(log, marks, reset):
    """2026-12-06: what SID1 gets on a PAL machine with retune on, from the unpatched player's writes
    [(t, reg, v)]: a frequency write = the voice's shadow pair scaled, lo then hi (xplayer.s mpair).
    reset: the 8-SID edition zeroes the shadows with the registers on every command (xsilence); the
    player writes nothing on a command, so a reset applies to writes after that tick."""
    cmds = sorted(t for t, k, v in marks if k == 'cmd')
    sh, out = [0] * 16, []
    for t, a, v in log:
        while reset and cmds and cmds[0] < t:
            sh = [0] * 16; cmds.pop(0)
        if a in FREQ:
            sh[a] = v
            o = FREQ[a]
            f = xdata.pal_scale(sh[o] | sh[o + 1] << 8)
            out += [(t, o, f & 0xFF), (t, o + 1, f >> 8)]
        else:
            out.append((t, a, v))
    return out


def check_pal():
    """2026-12-06 PAL/NTSC.
    N0 fscale == xdata.pal_scale (every 13th value + ends), X preserved
    N1 PAL, 8 SIDs, retune on: SID1 L and R == ss_pal(unpatched player), chips 1-3 L == R == XRef(pal)
    N2 PAL, no 8 SIDs (plain Swinth): SID1 == ss_pal(unpatched player), no shadow resets
    N3 PAL jingles == xjingle.play_model(pal=True)
    N4 detection: NTSC / PAL / PAL-N -> vidstd, retune, screen line
    N5 T: PAL toggles retune and sets rtpend, the next tick rewrites SID1's 3 pairs (unscaled after
       the first T); NTSC / PAL-N: T does nothing"""
    ok = True
    L = info['labels']
    sl, sr = info['sids_l'], info['sids_r']
    print('== PAL / NTSC (2026-12-06)')
    # N0
    M = Machine(NEW, NEW_SONGS, vid=1)
    bad = []
    for f in list(range(0, 0x10000, 13)) + [0xFFFF, 0xFFFE, 0xF690, 0xF691, 0x0001]:
        M.cpu.a, M.cpu.y, M.cpu.x = f & 0xFF, f >> 8, 0x5A
        M.call(L['fscale'], ())
        if (M.cpu.a | M.cpu.y << 8) != xdata.pal_scale(f) or M.cpu.x != 0x5A:
            bad.append(f)
    n0 = not bad
    print('  N0 fscale == pal_scale (%d values) : %s%s' % (len(range(0, 0x10000, 13)) + 5, 'PASS' if n0 else 'FAIL', '' if n0 else ' %s' % bad[:5]))
    ok &= n0
    # N1
    for name, plan in (('chain', [(v, None) for v in ORDER]),
                       ('SPACE mid-song', [(0x91, 1500), (4, 1500), (6, 1500), (8, 1500), (0x91, 300)])):
        Mn, marks = session(NEW, plan, songs_dir=NEW_SONGS, skip=SOLO, vid=1)
        Mo, marks_o = session(OLD, plan)
        assert marks == marks_o
        split = {}
        for t, a, v in Mn.log:
            k = chip_of(a)
            if k:
                split.setdefault((k[0], k[1]), []).append((t, k[2], v))
        want = ss_pal([(t, a - 0xD400, v) for t, a, v in Mo.log], marks, True)
        a1 = split.get((0, 'L'), []) == want and split.get((0, 'R'), []) == want
        ref = ref_log(marks, Mo.log, pal=True)
        cc = True
        for c in (1, 2, 3):
            Lc = split.get((c, 'L'), []); Rc = split.get((c, 'R'), [])
            cc &= Lc == Rc and Lc == [(t, r, v) for t, ch, r, v in ref if ch == c]
        print('  N1 PAL %s: SID1 L/R == scaled unpatched player %s (%d writes), chips 1-3 == XRef(pal) %s'
              % (name, 'PASS' if a1 else 'FAIL', len(want), 'PASS' if cc else 'FAIL'))
        if not a1:
            got = split.get((0, 'L'), [])
            for i, (x, y) in enumerate(zip(got, want)):
                if x != y:
                    print('    first diff #%d prg %s want %s' % (i, x, y)); break
            else:
                print('    lengths %d / %d' % (len(got), len(want)))
        ok &= a1 and cc
    # N2
    plan = [(v, None) for v in ORDER]
    Mn, marks = session(NEW, plan, songs_dir=NEW_SONGS, sid8=False, vid=1)
    Mo, _ = session(OLD, plan)
    got = [(t, a - 0xD400, v) for t, a, v in Mn.log if chip_of(a) and chip_of(a)[:2] == (0, 'L')]
    n2 = got == ss_pal([(t, a - 0xD400, v) for t, a, v in Mo.log], marks, False) and Mn.m[L['retune']] == 0x80
    print('  N2 PAL, no 8 SIDs: SID1 == scaled unpatched player : %s' % ('PASS' if n2 else 'FAIL'))
    ok &= n2
    # N3
    M = Machine(NEW, NEW_SONGS, vid=1)
    n3 = M.m[L['retune']] == 0x80
    for i, clip in enumerate(xjingle.CLIPS):
        want, nt = xjingle.play_model(xjingle.encode(xjingle.clip_log(clip)), sl, sr, pal=True)
        M.cpu.a = i
        M.call(L['jplay'], ())
        M.log = []
        t = 0
        while M.m[L['jact']]:
            M.tick = t
            M.call(L['jtick'], ())
            t += 1
            assert t < 5000
        hh = M.log == want and t == nt + 1
        print('  N3 PAL jingle clip %2d: %4d writes == model(pal) : %s' % (clip, len(M.log), 'PASS' if hh else 'FAIL'))
        n3 &= hh
    ok &= n3
    # N4 + N5
    # 2026-12-06 screens: startup lines are printed at positions (PLOT = '\r' in the log). was:
    # ((0, 'NTSC', 'CHECKING VIDEO STANDARD... NTSC\r', 0), (1, 'PAL', 'CHECKING VIDEO STANDARD... PAL\rMUSIC RETUNED TO NTSC PITCH (KEY T)\r', 0x80),
    #  (2, 'PAL-N', 'CHECKING VIDEO STANDARD... PAL-N (DREAN)\r', 0))
    lead = 'VIDEO STANDARD ' + '.' * 21 + '\r'
    for vid, name, line, rt in ((0, 'NTSC', lead + ' NTSC\r', 0),
                                (1, 'PAL', lead + 'MUSIC RETUNED TO NTSC PITCH\r PAL\r', 0x80),
                                (2, 'PAL-N', lead + ' PAL-N (DREAN)\r', 0)):
        M = Machine(NEW, NEW_SONGS, vid=vid)
        txt = bytes(M.chrout).decode('ascii', 'replace')
        n4 = M.m[L['vidstd']] == vid and M.m[L['retune']] == rt and line in txt
        M.cmd(0x0A)
        M.cmd(0x91)
        for _ in range(400):
            M.irq()
        r = []
        for k in range(2):
            M.cpu.a = 0x54
            M.call(L['xkeys'], ())
            r.append((M.cpu.c, M.m[L['retune']], M.m[L['rtpend']]))
            M.log = []
            M.irq()
            pairs = True
            if vid == 1:
                sc = M.m[L['retune']] & 0x80
                for o in (0, 7, 14):
                    f = M.m[L['sslo'] + o] | M.m[L['sshi'] + o] << 8
                    f = xdata.pal_scale(f) if sc else f
                    pairs &= (0xD400 + o, f & 0xFF) in [(a, v) for t, a, v in M.log] and (0xD401 + o, f >> 8) in [(a, v) for t, a, v in M.log]
            r.append(pairs and M.m[L['rtpend']] == 0)
        if vid == 1:
            n5 = r[0] == (1, 0, 1) and r[1] and r[2] == (1, 0x80, 1) and r[3]
        else:
            n5 = r[0] == (1, rt, 0) and r[2] == (1, rt, 0)
        print('  N4 %-5s: vidstd %d, retune $%02X, screen line : %s   N5 T key %s : %s'
              % (name, M.m[L['vidstd']], rt, 'PASS' if n4 else 'FAIL', r, 'PASS' if n5 else 'FAIL'))
        ok &= n4 and n5
    return ok


def check_screens():
    """2026-12-06 O: every text screen as scrnew draws it (screen RAM + colour RAM, all 1000 cells) ==
    xscreens.model; the startup screen after a full 8-SID + REU start has the expected lines."""
    import xscreens
    ok = True
    L = info['labels']
    print('== screens (2026-12-06)')
    M = Machine(NEW, NEW_SONGS)
    for name, recs in xscreens.SCREENS.items():
        if name == 'st_frame':
            continue
        M.cpu.a, M.cpu.x = L[name] & 0xFF, L[name] >> 8
        M.call(L['scrnew'], ())
        codes, cols = xscreens.model(recs)
        got_c = list(M.m[0x0400:0x07E8])
        got_k = [x & 15 for x in M.m[0xD800:0xDBE8]]
        o = got_c == codes and got_k == cols and M.m[0xD020] == 6 and M.m[0xD021] == 14
        bad = next((i for i in range(1000) if got_c[i] != codes[i] or got_k[i] != cols[i]), None)
        print('  O %-8s == model : %s%s' % (name, 'PASS' if o else 'FAIL', '' if bad is None else ' (first diff row %d col %d)' % divmod(bad, 40)))
        ok &= o
    # startup with 8 SIDs + REU: the log of what was printed, line by line
    M = Machine(NEW, NEW_SONGS, vid=1)
    txt = bytes(M.chrout).decode('ascii', 'replace').split('\r')
    n = M.m[L['nsongs']]
    want = ['VIDEO STANDARD ' + '.' * 21, 'MUSIC RETUNED TO NTSC PITCH', ' PAL', '8 SIDS ' + '.' * 29, ' FOUND',
            'REU ' + '.' * 32, ' 512K', 'SONGS']
    for i in range(n):
        want += ['%02d' % (i + 1), '%02d' % (i + 1)]       # yellow while loading, white when loaded
    want += ['%02d' % (n + 1), '  ', 'SONGS LOADED ' + '.' * 23, ' %d' % n]   # the missing next file: shown, then blanked
    o2 = [t for t in txt if t] == want
    print('  O startup lines (%d songs) : %s' % (n, 'PASS' if o2 else 'FAIL'))
    if not o2:
        print('    got  %r' % [t for t in txt if t][:20])
        print('    want %r' % want[:20])
    ok &= o2
    return ok


def check_meters():
    """2026-12-07 P: a colour repaint ($10C4, what every colour event and F1-F5 run) never writes anything
    but the meter sprite pointers into $07F8-$07FF. The hires fill used to fill all of $0400-$07FF: until
    xpaint put the pointers back, the 8 meter sprites showed whatever memory the colour byte pointed at."""
    L = info['labels']
    print('== meters (2026-12-07)')
    M = Machine(NEW, NEW_SONGS)
    M.m[0x0978] = 0xFF                            # multicolour (as Swinth runs it)
    sprpt = list(M.m[L['sprpt']:L['sprpt'] + 8])
    ok = True
    for c1, c2, c3 in ((5, 7, 2), (14, 3, 9), (1, 1, 1)):
        M.m[0x0DEB], M.m[0x0DEC], M.m[0x0DED] = c1, c2, c3
        M.ptrlog = []
        M.call(0x10C4, ())
        bad = [(a, v) for a, v in M.ptrlog if v != sprpt[a - 0x07F8]]
        fill = M.m[0x096E]                        # the screen itself: all 1000 cells = the fill byte
        p = not bad and list(M.m[0x07F8:0x0800]) == sprpt and all(x == fill for x in M.m[0x0400:0x07E8])
        print('  P repaint colours %2d/%2d/%2d: pointer writes %d, wrong %d : %s'
              % (c1, c2, c3, len(M.ptrlog), len(bad), 'PASS' if p else 'FAIL'))
        ok &= p
    M.ptrlog = None
    # Q (2026-12-07): the 8-SID probe writes a volume into every SID before anything else (SIDs that sleep
    # until their volume is set would otherwise read as mirrors). The probe itself needs real SIDs, so only
    # its write order is checked (sid8detect runs with the trap off; it then reports 'not found').
    M = Machine(NEW, NEW_SONGS)
    del M.ltraps[L['sid8detect']]
    M.log = []
    M.call(L['sid8detect'], ())
    first = [(a, v) for t, a, v in M.log[:8]]
    want = [(b + 0x18, 0x0F) for b in [M.m[L['sidlo'] + x] | M.m[L['sidhi'] + x] << 8 for x in range(7, -1, -1)]]
    q = first == want and len(M.log) > 8
    print('  Q 8-SID probe: volume into all 8 SIDs first : %s' % ('PASS' if q else 'FAIL %s' % first))
    return ok and q


def check_songs():
    """2026-12-07 R: the SONGS screen.
    R1 title of every song (sbuild) == xscreens.title_of: with the TITLES file, without it, with a short one
    R2 the whole screen (screen + colour RAM) == xscreens.songs_model, from play and from the title, scrolled
    R3 cursor: moves, stops at the ends, scrolls the 16-line window
    R4 RETURN: play screen, same song = nothing; another = $0E05 = it + the stop command; title = carry set"""
    import xscreens as X
    L = info['labels']
    ok = True
    print('== SONGS screen (2026-12-07)')
    full = open(NEW_SONGS + 'titles.prg', 'rb').read()[2:]
    short = b'ONE\r\rTHREE\r\0'                    # line 2 empty -> built-in
    M = Machine(NEW, NEW_SONGS)
    assert bytes(M.m[0x8000:0x8000 + len(full)]) == full, 'TITLES not loaded at $8000'
    for name, t in (('TITLES', full), ('none', b''), ('short', short)):
        M.m[0x8000:0x8000 + 0x100] = bytes(0x100)
        M.m[0x8000:0x8000 + len(t)] = t
        bad = []
        for n in list(range(1, 20)) + [42, 99]:
            for w in (X.LINE_W, X.NOWP_W):
                M.cpu.a, M.cpu.x = n, w
                M.call(L['sbuild'], ())
                want = X.petscii_sc(('%02d %s' % (n, X.title_of(n, t)))[:w].ljust(w))
                if list(M.m[L['slbuf']:L['slbuf'] + w]) != want:
                    bad.append((n, w))
        r1 = not bad
        print('  R1 titles (%s): %s%s' % (name, 'PASS' if r1 else 'FAIL', '' if r1 else ' %s' % bad[:4]))
        ok &= r1
    M.m[0x8000:0x8000 + 0x100] = bytes(0x100)
    M.m[0x8000:0x8000 + len(full)] = full

    def state(n, cur, top, playing, play):
        M.m[L['seqlen']] = n; M.m[L['scur']] = cur; M.m[L['stp']] = top
        M.m[L['cursong']] = playing; M.m[L['splay']] = play
    for n, cur, top, playing, play in ((13, 6, 0, 4, 1), (13, 0, 0, 0, 0), (30, 20, 5, 22, 1), (30, 29, 14, 1, 1), (9, 3, 0, 9, 1)):
        st = 'st_songp' if play else 'st_songt'
        M.cpu.a, M.cpu.x = L[st] & 0xFF, L[st] >> 8
        M.call(L['scrnew'], ())
        state(n, cur, top, playing, play)
        M.call(L['sdraw'], ())
        codes, cols = X.model(X.songs_model(full, n, cur, top, playing, bool(play)))
        got_c = list(M.m[0x0400:0x07E8]); got_k = [x & 15 for x in M.m[0xD800:0xDBE8]]
        r2 = got_c == codes and got_k == cols
        badc = next((i for i in range(1000) if got_c[i] != codes[i] or got_k[i] != cols[i]), None)
        print('  R2 screen: %d songs, cursor %d, top %d, playing %d, %s : %s%s' % (n, cur + 1, top, playing, 'play' if play else 'title',
              'PASS' if r2 else 'FAIL', '' if badc is None else ' (row %d col %d)' % divmod(badc, 40)))
        ok &= r2
    # R3: moves (sdraw runs inside smove; the screen does not matter here)
    seq = []
    state(30, 0, 0, 1, 1)
    for d in [0xFF] + [1] * 16 + [1] * 13 + [1] + [0xFF] * 30:
        M.cpu.a = d
        M.call(L['smove'], ())
        seq.append((M.m[L['scur']], M.m[L['stp']]))
    want, cur, top = [], 0, 0
    for d in [-1] + [1] * 16 + [1] * 13 + [1] + [-1] * 30:
        if 0 <= cur + d < 30:
            cur += d
        top = min(top, cur)
        top = max(top, cur - 15)
        want.append((cur, top))
    r3 = seq == want
    print('  R3 cursor moves + scrolling (30 songs): %s' % ('PASS' if r3 else 'FAIL %s' % [(i, a, b) for i, (a, b) in enumerate(zip(seq, want)) if a != b][:3]))
    ok &= r3
    # R4
    M2 = Machine(NEW, NEW_SONGS)
    M2.cmd(0x0A)
    r4 = []
    for cur, playing, play in ((3, 4, 1), (6, 4, 1), (6, 0, 0)):
        M2.m[L['seqlen']] = 13; M2.m[L['scur']] = cur; M2.m[L['cursong']] = playing; M2.m[L['splay']] = play
        M2.m[0x0E05] = 0x77
        M2.m[0x02DB] = 0
        M2.call(L['spick'], ())
        r4.append((M2.cpu.c, M2.m[0x0E05]))
    # same song: nothing changes, carry clear; another: $0E05 = 7; title: $0E05 = 7, carry set
    r4ok = r4 == [(0, 0x77), (0, 7), (1, 7)]
    print('  R4 RETURN (same song / another / title) %s : %s' % (r4, 'PASS' if r4ok else 'FAIL'))
    ok &= r4ok
    return ok


if __name__ == '__main__':
    r1 = check('chain: stop, songs 1..9 in Swinth order', [(v, None) for v in ORDER])
    r2 = check('SPACE mid-song in 1, 4, 6, 7, 8, 9', [(0x91, 1500), (2, 200), (4, 1500), (5, 300), (6, 1500), (7, 3000), (8, 1500), (9, 2000), (0x91, 300)])
    r3 = check_solo()
    r4 = check_v5()
    r4 &= check_pal()       # 2026-12-06
    r4 &= check_screens()   # 2026-12-06
    r4 &= check_meters()    # 2026-12-07
    r4 &= check_songs()     # 2026-12-07
    # 2026-11-12 GitHub: was: print('ALL PASS' if (r1 and r2 and r3 and r4) else 'FAILURES')
    skip = ' (skipped: %s, reference builds not present)' % ', '.join(sorted(set(SKIPPED))) if SKIPPED else ''
    print(('ALL PASS' if (r1 and r2 and r3 and r4) else 'FAILURES') + skip)
    sys.exit(0 if (r1 and r2 and r3 and r4) else 1)
