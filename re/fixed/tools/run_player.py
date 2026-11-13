#!/usr/bin/env python3
"""Run Swinth's (relocated) music player headlessly and log every SID register write.
usage: run_player.py OUTDIR single N [maxsec]     fresh state: stop cmd ($0A) then song cmd N (Swinth's own cmd values)
       run_player.py OUTDIR chain  [maxsec]       Swinth's real order: stop, $91,2,3,...,9 (state carries over)
Log lines: 'tick reg val' (reg = $D400 offset, tick = 1/jiffy-IRQ index since song start). Ticks = KERNAL IRQ (60Hz NTSC / ~50Hz PAL).
First line of each log: '# cmd=$xx'. Last line: '# end tick=N finished=1/0'."""
import os; ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..')) + os.sep   # repo root (2026-11-12 GitHub: was an absolute path)
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from emu6502 import CPU
IN = ROOT + 're/fixed/input/'
sw = open(IN + 'swinth.bin', 'rb').read(); B = 0x801
SONG_CMD = {1: 0x91, 2: 2, 3: 3, 4: 4, 5: 5, 6: 6, 7: 7, 8: 8, 9: 9}

def make():
    m = bytearray(65536)
    m[0x02DA:0x02DA + 32] = sw[0x1358 - B:0x1378 - B]
    # relocator copies $4000 bytes from $1378 to $9000 (reads past end of image: unknown/zero here)
    blk = sw[0x1378 - B:0x1378 - B + 0x4000]
    m[0x9000:0x9000 + len(blk)] = blk
    return m

class Sess:
    def __init__(s):
        s.m = make(); s.cpu = CPU(s.m); s.tick = 0; s.log = []
        s.cpu.on_write = s.onw
    def onw(s, a, v):
        if 0xD400 <= a <= 0xD418: s.log.append((s.tick, a - 0xD400, v))
    def run(s, x, maxsteps=3_000_000):
        c = s.cpu; c.x = x; c.pc = 0x9000; c.sp = 0xFF; n = 0
        while c.pc not in (0x02EE, 0x02F3):
            c.step(); n += 1
            if n > maxsteps: raise Exception('runaway at %04X' % c.pc)
    def cmd(s, v):
        s.m[0x02DB] = v; s.run(v)
    def irq(s):
        s.tick += 1; s.run(0x30)
    def play(s, maxsec):
        # run until player zeroes $02DB (all voices ended) or timeout
        while s.m[0x02DB] != 0 and s.tick < int(maxsec * 60):
            s.irq()
        return s.m[0x02DB] == 0

def do_single(out, n, maxsec):
    S = Sess()
    S.cmd(0x0A); S.play(5)           # Swinth's startup "stop"
    S.log = []; S.tick = 0
    S.cmd(SONG_CMD[n]); fin = S.play(maxsec)
    write(out, 'song%02d' % n, SONG_CMD[n], S, fin)

def write(out, name, cmd, S, fin):
    with open(os.path.join(out, name + '.sidlog'), 'w') as f:
        f.write('# cmd=$%02X\n' % cmd)
        for t, r, v in S.log: f.write('%d %d %d\n' % (t, r, v))
        f.write('# end tick=%d finished=%d\n' % (S.tick, 1 if fin else 0))

def do_chain(out, maxsec):
    S = Sess(); S.cmd(0x0A); S.play(5)
    for n in range(1, 10):
        S.log = []; S.tick = 0
        S.cmd(SONG_CMD[n]); fin = S.play(maxsec)
        write(out, 'chain%02d' % n, SONG_CMD[n], S, fin)
        # Swinth main loop would now issue next cmd immediately (the same iteration)

if __name__ == '__main__':
    out = sys.argv[1]; os.makedirs(out, exist_ok=True)
    if sys.argv[2] == 'single': do_single(out, int(sys.argv[3]), float(sys.argv[4]) if len(sys.argv) > 4 else 900)
    else: do_chain(out, float(sys.argv[3]) if len(sys.argv) > 3 else 900)
