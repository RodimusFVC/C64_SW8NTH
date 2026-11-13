#!/usr/bin/env python3
"""Run Swinth's real main/draw loop headlessly (from $0E44, i.e. just after SPACE on the title) to measure cost per animation step
and capture the segments it draws. Stubs: GETIN ($FFE4) returns 0; BASIC normalise $B8D7 implemented in Python; $A2 constant.
Cycle counts are approximate (no page-cross penalties). usage: run_swish.py [steps]"""
import os; ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..')) + os.sep   # repo root (2026-11-12 GitHub: was an absolute path)
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from emu6502 import CPU
IN = ROOT + 're/input/'
sw = open(IN + 'swinth.bin', 'rb').read(); B = 0x801

def cyc(op, taken=False):
    cc = op & 3; bbb = (op >> 2) & 7; aaa = op >> 5
    if op in (0x20,): return 6
    if op in (0x60, 0x40): return 6
    if op == 0x4C: return 3
    if op == 0x6C: return 5
    if op in (0x48, 0x08): return 3
    if op in (0x68, 0x28): return 4
    if (op & 0x1F) == 0x10: return 3 if taken else 2          # branches
    if (op & 0x0F) in (0x08, 0x0A, 0x00) and op not in (0x00,) and cc != 1: return 2  # implied-ish
    if op in (0xA2, 0xA0, 0xC0, 0xE0): return 2
    if cc == 1:
        t = {0: 6, 1: 3, 2: 2, 3: 4, 4: 5, 5: 4, 6: 4, 7: 4}[bbb]
        if op == 0x91: return 6
        if op in (0x99, 0x9D): return 5
        return t
    if cc == 2:
        rmw = aaa in (0, 1, 2, 3, 6, 7)
        t = {0: 2, 1: 5 if rmw else 3, 2: 2, 3: 6 if rmw else 4, 5: 6 if rmw else 4, 7: 7 if rmw else 4}.get(bbb, 2)
        return t
    if cc == 0:
        return {0: 2, 1: 3, 3: 4, 5: 4, 7: 4}.get(bbb, 2)
    return 2

class M(CPU):
    pass

LIMIT = 6_000_000
TRACE = []
def main(steps):
    m = bytearray(65536)
    m[B:B + len(sw)] = sw
    m[0xFFE4:0xFFE7] = bytes([0xA9, 0x00, 0x60])     # GETIN stub: LDA #0 ; RTS
    m[0x0310] = 0x4C                                  # USR vector JMP opcode
    m[0xA2] = 0x05
    m[0x8B:0x90] = bytes([0x80, 0x4F, 0xC7, 0x52, 0x58])   # arbitrary RND seed
    # $02DA stub region for JSR $02DA (music) -> make it RTS
    m[0x02DA] = 0x60
    m[0x02DB] = 0x05                                   # pretend a song is playing so the loop doesn't restart songs
    c = M(m); c.pc = 0x0E48; c.sp = 0xFD
    c.cycles = 0
    plots = []       # logged (type) not needed; capture bitmap writes count
    bm = [0]
    def onw(a, v):
        if 0x2000 <= a < 0x4000: bm[0] += 1
    c.on_write = onw
    passes = 0; marks = []
    last = 0
    while passes < steps:
        op = m[c.pc]; pc0 = c.pc
        TRACE.append(c.pc)
        if c.steps > LIMIT:
            print(' '.join('%04X' % x for x in TRACE[-60:]))
            print('LIMIT hit pc=%04X a=%02X x=%02X y=%02X passes=%d' % (c.pc, c.a, c.x, c.y, passes)); break
        if c.pc == 0xB8D7:      # BASIC NORMALISE (FAC1 = $61 exp, $62-$65 mantissa, $70 round)
            mant = m[0x62] << 24 | m[0x63] << 16 | m[0x64] << 8 | m[0x65]
            e = m[0x61]
            if mant == 0: m[0x61] = 0
            else:
                while not (mant & 0x80000000): mant = (mant << 1) & 0xFFFFFFFF; e = (e - 1) & 0xFF
                m[0x62], m[0x63], m[0x64], m[0x65] = mant >> 24, (mant >> 16) & 255, (mant >> 8) & 255, mant & 255; m[0x61] = e
            lo = c.pull(); hi = c.pull(); c.pc = ((hi << 8 | lo) + 1) & 0xFFFF; continue
        if c.pc == 0x0F5E:     # start of a draw step
            marks.append((c.cycles, c.steps, bm[0])); passes += 1
        c.step()
        taken = (op & 0x1F) == 0x10 and c.pc != ((pc0 + 2) & 0xFFFF)
        c.cycles += cyc(op, taken)
    d = [(marks[i + 1][0] - marks[i][0], marks[i + 1][1] - marks[i][1], marks[i + 1][2] - marks[i][2]) for i in range(len(marks) - 1)]
    cy = [x[0] for x in d]
    print('steps measured', len(d), 'cycles/step min %d avg %d max %d' % (min(cy), sum(cy) / len(cy), max(cy)))
    print('avg instructions/step %d, avg bitmap byte writes/step %d' % (sum(x[1] for x in d) / len(d), sum(x[2] for x in d) / len(d)))
    # skip the warm-up (first 40 steps: ring is mostly empty/degenerate lines)
    cy2 = cy[40:]
    if cy2: print('after warm-up: avg %d cycles/step => %.1f steps/s at 1.0227 MHz (no IRQ load)' % (sum(cy2) / len(cy2), 1022727 / (sum(cy2) / len(cy2))))
    print('final ring head $0DF8=%d  vel vx1=%d vy1=%d vx2=%d vy2=%d  colours %d %d %d' % (m[0x0DF8], (m[0x0DFA] ^ 128) - 128, (m[0x0DFB] ^ 128) - 128, (m[0x0DFC] ^ 128) - 128, (m[0x0DFD] ^ 128) - 128, m[0x0DEB], m[0x0DEC], m[0x0DED]))

main(int(sys.argv[1]) if len(sys.argv) > 1 else 300)
