#!/usr/bin/env python3
"""build.py - make swinth_8sid_test.prg from swinth_fixed.prg + xplayer.s + specs/*.json.

Every patched byte is asserted against the original before it is changed.
usage: python3 -I build.py            (SID addresses: SIDS_L / SIDS_R below)
"""
import json, os, re, shutil, subprocess, sys

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..')) + os.sep   # repo root
HERE = ROOT + 're/c64u/'
# 2026-11-12 GitHub: made by prep_originals.py from sources/swinth.prg (same md5).
# was: SRC_PRG = 'release/swinth_fixed_2026-11-07/swinth_fixed.prg'   # 2026-11-11 closeout: our fixed original, released on its own (was: swinth_fixed.prg)
SRC_PRG = ROOT + 're/prep/swinth_fixed.prg'
OUT_PRG = None   # 2026-11-11 closeout: the v2 single-PRG test build is kept as re/c64u/ref/v2_pre_reu.prg (was: swinth_8sid_test.prg)
# v3 REU build: main PRG + one file per song, on a disk image
OUT_DIR = ROOT + 're/build/'   # 2026-11-11 closeout (was: build_reu/)
# 2026-11-11 rename to Sw8nth (user). was: OUT_D64 = 'swinth_8sid_reu.d64'
OUT_D64 = ROOT + 're/build/sw8nth.d64'   # 2026-11-11 closeout (was: sw8nth.d64)
# 2026-11-12 GitHub: $C1541, else c1541 on PATH, else the local VICE install. was: C1541 = '/Games/Emulation/vice/bin/c1541'
C1541 = os.environ.get('C1541') or shutil.which('c1541') or '/Games/Emulation/vice/bin/c1541'
BUF = 0xE000                 # song block buffer in the player (RAM under KERNAL)
BUF_MAX = 0xFFF0 - BUF       # player writes $FFFA-$FFFF itself
# 2026-11-12 GitHub: cc65 from re/tools/ if present, else from PATH. was: TOOLS = 're/tools/'
TOOLS = ROOT + 're/tools/' if os.path.exists(ROOT + 're/tools/ca65') else ''
# 2026-12-06: the local ca65 was compiled with its asminc dir in a long-gone scratchpad, so .macpack
# longbranch failed. asminc/ from the same cc65 2.19 source now sits in re/tools/asminc/.
if TOOLS and os.path.isdir(TOOLS + 'asminc'):
    os.environ.setdefault('CA65_INC', TOOLS + 'asminc')
# 2026-11-12 GitHub: made by prep_originals.py. was: PLAYER_S = 're/out/player.s'
PLAYER_S = ROOT + 're/prep/player.s'

# Logical chip c is written to SIDS_L[c] and SIDS_R[c]. Chip 0 = Synth Sample's own SID,
# hard-wired to $D400 by the original player.
# Map = The Tuneful Eight's (RunMeFirst.cfg: UltiSID 1 @ $D400, UltiSID 2 @ $D420, range split
# 1/4 on A7,A8; mixer pans UltiSID 1 left, UltiSID 2 right). Its player writes exactly these
# 8 bases, in pairs (base, base+$20), pairs $80 apart (verified from the unpacked demo code).
SIDS_L = [0xD400, 0xD480, 0xD500, 0xD580]     # UltiSID 1 (left)
SIDS_R = [0xD420, 0xD4A0, 0xD520, 0xD5A0]     # UltiSID 2 (right)
# previous placeholder map (before the Tuneful Eight config), kept for reference:
# SIDS_L = [0xD400, 0xD420, 0xD440, 0xD460]
# SIDS_R = [0xD480, 0xD4A0, 0xD4C0, 0xD4E0]

# v4 (was): SONGS = {1: '01_stationary_ark', 2: '02_buckaroo_banzai', 4: ..., 9: '09_enola_gay'}  -> files songN
# v5: files SONG-01..SONG-nn, no gaps (the loader stops at the first missing one). None = placeholder
# (header 0 chips: Synth Sample's own song, nothing added). Songs 10+ have no Synth Sample song: solo.
# was (to 2026-11-11): SONGS = {1: '01_stationary_ark', 2: None, 3: None, ...}
# 2026-11-11: 2 = Saturdays in Silezia fill, 5 = Magic Shadows fill (5 was None)
# 2026-11-11: 3 = Spiral fill (3 was None): no placeholders left
SONGS = {1: '01_stationary_ark', 2: '02_saturdays_in_silezia', 3: '03_spiral', 4: '04_tubular_bells', 5: '05_magic_shadows', 6: '06_clockwork_orange',
         7: '07_oxygene_2', 8: '08_canon', 9: '09_enola_gay', 10: '10_buckaroo_banzai_cand',
         11: '11_memories_of_green_retimed', 12: '12_blade_runner', 13: '13_labyrinth'}   # 11-13: 2026-11-08
# 2026-11-11 (user: "the timing is much better"): 11 = arrange.memories_full(retime=True). was: 11: '11_memories_of_green'
# 2026-11-11 (user, after the A/B: "SO much better. please load that into the disk version"):
# 10 = arrange.buckaroo(cand=True). was: 10: '02_buckaroo_banzai'
assert sorted(SONGS) == list(range(1, len(SONGS) + 1))
BASE = 0x0801
END = 0x50B8          # end of swinth_fixed.prg image; xplayer is appended here


def gen_conf():
    assert SIDS_L[0] == 0xD400
    L = []
    L.append('R0 = $%04X' % SIDS_R[0])
    vb = lambda tab: [tab[1 + v // 3] + 7 * (v % 3) for v in range(9)]
    for name, tab in (('vbL', SIDS_L), ('vbR', SIDS_R)):
        a = vb(tab)
        L.append('%slo: .byte %s' % (name, ','.join('$%02X' % (x & 0xFF) for x in a)))
        L.append('%shi: .byte %s' % (name, ','.join('$%02X' % (x >> 8) for x in a)))
    # .include'd from inside CODE: tables are data, so jump over them is not needed (placed
    # before xentry? no) -> emit as a separate segment-free block guarded by label order.
    # v5: SID bases as symbols (jingle player) and as an 8-entry table, left 0-3 then right 0-3
    C = ['SL%d = $%04X' % (c, a) for c, a in enumerate(SIDS_L)] + ['SR%d = $%04X' % (c, a) for c, a in enumerate(SIDS_R)]
    L.append('sidlo: .byte %s' % ','.join('$%02X' % (a & 0xFF) for a in SIDS_L + SIDS_R))
    L.append('sidhi: .byte %s' % ','.join('$%02X' % (a >> 8) for a in SIDS_L + SIDS_R))
    open(HERE + 'xconf.inc', 'w').write('\n'.join(L[:1] + C) + '\n')
    open(HERE + 'xtabs.inc', 'w').write('\n'.join(L[1:]) + '\n')


# v4 Swish gradient ramps (16 steps, cyclic, no black = background). Ramp r = colour #1 & 3.
RAMPS = [[2, 2, 10, 8, 8, 7, 7, 13, 13, 5, 3, 3, 14, 14, 6, 4],      # rainbow
         [9, 2, 2, 8, 8, 10, 7, 7, 1, 7, 7, 10, 8, 8, 2, 2],         # fire
         [6, 6, 14, 14, 3, 3, 1, 1, 15, 15, 3, 3, 14, 14, 6, 6],     # ice
         [4, 4, 10, 10, 15, 15, 1, 15, 15, 10, 10, 4, 4, 6, 6, 4]]   # haze


def gen_swish():
    """xswtab.inc: gradient tables + the title text (original text with its stray $00 removed and
    the three new keys added)."""
    L = []
    L.append('rampoff: .byte %s' % ','.join(str(56 * r) for r in range(4)))
    S, C = [], []
    for r in RAMPS:
        assert len(r) == 16 and 0 not in r
        for i in range(56):
            S.append(r[i % 16] << 4 | r[(i + 5) % 16]); C.append(r[(i + 10) % 16])
    for name, t in (('gtabS', S), ('gtabC', C)):
        for k in range(0, len(t), 28):
            L.append('%s .byte %s' % ((name + ':') if k == 0 else '      ', ','.join('$%02X' % x for x in t[k:k + 28])))
    d = open(SRC_PRG, 'rb').read()
    o = lambda a: 2 + a - BASE
    blk = d[o(0x1141):o(0x1301)]
    z = [i for i, x in enumerate(blk) if x == 0]
    assert z[0] == 0x116A - 0x1141 and len(z) >= 2
    lines = blk[:z[1]].split(b'\r')
    assert lines[:3] == [b'', b'', b''] and lines[3].endswith(b'SWINTH') and lines[16].startswith(b' 0-9')
    assert lines[17].startswith(b' STOP') and lines[-1].endswith(b'MUSIC FROM SYNTH SAMPLE')
    lines[4] = lines[4].replace(b'\x00', b' ')
    # 2026-11-11 rename (user: "Sw8nth"): title SWINTH -> SW8NTH, same length and position, same underline
    assert lines[3] == b'\x9a\x8e' + b' ' * 17 + b'SWINTH'      # light blue, upper-case set
    lines[3] = b'\x9a\x8e' + b' ' * 17 + b'SW8NTH'
    new = [b' R     TOGGLES MUSIC REACTIVE COLORS', b' G     TOGGLES COLOR GRADIENTS', b' M     TOGGLES SID METERS']
    # v4 (was): lines = lines[1:17] + new + lines[17:]          # one leading blank line less: 24 lines fit
    # v5: digits pick songs now, + / - set the tail; one of the two blank lines before the credit goes
    assert lines[16] == b' 0-9   CHANGES LENGTH OF TAIL' and lines[18] == b' SPACE PLAYS THE NEXT SONG'
    assert lines[19:21] == [b'', b'']
    tail = b' + -   CHANGES LENGTH OF TAIL'
    lines = lines[1:16] + [tail] + new + lines[17:19] + [b' 01-99 PLAYS THAT SONG'] + lines[20:]
    # 2026-12-06 PAL/NTSC: T after M; the blank line before the credit goes (24 lines is the limit;
    # the credit moves to the credits screen in the next step)
    assert lines[18] == b' M     TOGGLES SID METERS' and lines[-2] == b'' and lines[-1].endswith(b'MUSIC FROM SYNTH SAMPLE')
    lines = lines[:19] + [b' T     TOGGLES PAL PITCH CORRECTION'] + lines[19:-2] + lines[-1:]
    assert all(len(l.replace(b'\x9a', b'').replace(b'\x8e', b'')) < 40 for l in lines)
    txt = b'\r'.join(lines) + b'\x00'
    assert txt.count(b'\r') <= 23
    # 2026-12-06 screens: xtitle is no longer used (the title is the KEYS screen, xscreens.py). was:
    # for k in range(0, len(txt), 24):
    #     L.append('%s .byte %s' % ('xtitle:' if k == 0 else '      ', ','.join('$%02X' % x for x in txt[k:k + 24])))
    open(HERE + 'xswtab.inc', 'w').write('\n'.join(L) + '\n')


def song_file(n, slug):
    """v3: song n -> bytes (2-byte load address BUF + header + blob), addresses absolute at BUF."""
    import sys as _s
    _s.path.insert(0, HERE)
    import xdata
    sp = json.load(open(HERE + 'specs/%s.json' % slug))
    blob = bytearray.fromhex(sp['blob']); starts = sp['starts']
    hdr_len = 1 + sum(2 + (16 if ch['follow'] else 0) + 6 for ch in sp['chips'])
    base = BUF + hdr_len
    for r in sp['relocs']:                      # COPY address words: blob offset -> absolute
        off = blob[r] | blob[r + 1] << 8
        a = base + off
        blob[r] = a & 0xFF; blob[r + 1] = a >> 8
    hdr = bytearray([len(sp['chips']) | (0x80 if sp.get('solo') else 0)])   # v3.1: bit 7 = solo song
    for c, ch in enumerate(sp['chips']):
        hdr += bytes([ch['vol'], 1 if ch['follow'] else 0])
        if ch['follow']:
            hdr += xdata.vol_map(ch['vol'])
        for k in range(3):
            st = starts[3 * c + k]
            a = base + st if st is not None else 0
            hdr += bytes([a & 0xFF, a >> 8])
    assert len(hdr) == hdr_len
    data = bytes(hdr) + bytes(blob)
    assert len(data) <= BUF_MAX, (slug, len(data))
    return bytes([BUF & 0xFF, BUF >> 8]) + data


def fname(n):
    return 'song-%02d' % n                      # v5 (was: 'song%d')


def gen_songs():
    """v3: no song data in the PRG; write song files instead. Returns total data bytes."""
    os.makedirs(OUT_DIR, exist_ok=True)
    total = 0
    for n, slug in SONGS.items():
        if slug is None:                        # v5 placeholder: header only, 0 chips
            f = bytes([BUF & 0xFF, BUF >> 8, 0])
        else:
            f = song_file(n, slug)
            if n >= 10:                         # v5: no Synth Sample song under 10+: must be solo
                assert f[2] & 0x80, (n, slug)
        open(OUT_DIR + fname(n) + '.prg', 'wb').write(f)
        total += len(f) - 2
    return total


def assemble():
    cfg = HERE + 'xplayer.cfg'
    open(cfg, 'w').write('MEMORY { RAM: start = $%04X, size = $%04X, file = %%O; }\nSEGMENTS { CODE: load = RAM, type = rw; }\n'
                         % (END, 0x8F00 - END))
    obj, binf, mapf, lst = HERE + 'xplayer.o', HERE + 'xplayer.bin', HERE + 'xplayer.map', HERE + 'xplayer.lst'
    subprocess.run([TOOLS + 'ca65', '-g', '-I', HERE, '-l', lst, '-o', obj, HERE + 'xplayer.s'], check=True)
    subprocess.run([TOOLS + 'ld65', '-C', cfg, '-m', mapf, '-Ln', HERE + 'xplayer.lbl', '-o', binf, obj], check=True)
    labels = {}
    for ln in open(HERE + 'xplayer.lbl'):
        _, addr, name = ln.split()
        labels[name.lstrip('.')] = int(addr, 16)
    return open(binf, 'rb').read(), labels


def player_sid_sites():
    """(addr, opcode, reg) for every STA $D4xx / STA $D4xx,X in the player disassembly."""
    sites = []
    for ln in open(PLAYER_S):
        m = re.search(r'sta\s+\$D4([0-9A-F]{2})(,x)?\s*;\s*([0-9A-F]{4}) ([0-9A-F]{2}) ([0-9A-F]{2}) ([0-9A-F]{2})', ln)
        if m:
            reg = int(m.group(1), 16); addr = int(m.group(3), 16)
            op = int(m.group(4), 16)
            assert op == (0x9D if m.group(2) else 0x8D)
            assert int(m.group(5), 16) == reg and m.group(6) == 'D4'
            sites.append((addr, op, reg))
    return sites


def main():
    sys.path.insert(0, HERE)
    import prep_originals          # 2026-11-12 GitHub: inputs from the original program
    prep_originals.main()
    gen_conf()
    gen_swish()
    sys.path.insert(0, HERE)
    import xjingle
    njb = xjingle.gen_inc(HERE + 'xjingle.inc')         # v5 startup jingles
    import xscreens
    xscreens.gen_inc(HERE + 'xscreens.inc')             # 2026-12-06: startup / keys / credits screens
    nbytes = gen_songs()
    xbin, lab = assemble()
    prg = bytearray(open(SRC_PRG, 'rb').read())
    assert prg[0] == 0x01 and prg[1] == 0x08 and len(prg) == 2 + END - BASE, len(prg)

    def off(addr):                       # load address -> file offset
        return 2 + addr - BASE

    def patch(addr, old, new, what):
        o = off(addr)
        assert bytes(prg[o:o + len(old)]) == bytes(old), '%s @%04X: %s' % (what, addr, prg[o:o + len(old)].hex())
        prg[o:o + len(new)] = bytes(new)

    # 1. relocator ($1301): fixed source addresses instead of "end-of-program minus const",
    #    so appending xplayer does not move them.
    patch(0x130C, [0xA5, 0x2D, 0x38, 0xE9, 0x60, 0x85, 0xFB, 0xA5, 0x2E, 0xE9, 0x3D, 0x85, 0xFC],
          [0xA9, 0x58, 0x85, 0xFB, 0xA9, 0x13, 0x85, 0xFC] + [0xEA] * 5, 'reloc stub src')
    i = bytes(prg).find(bytes([0xA5, 0x2D, 0x38, 0xE9, 0x40, 0x85, 0xFB, 0xA5, 0x2E, 0xE9, 0x3D, 0x85, 0xFC]), off(0x1318), off(0x1350))
    assert i > 0
    patch(i - 2 + BASE, [0xA5, 0x2D, 0x38, 0xE9, 0x40, 0x85, 0xFB, 0xA5, 0x2E, 0xE9, 0x3D, 0x85, 0xFC],
          [0xA9, 0x78, 0x85, 0xFB, 0xA9, 0x13, 0x85, 0xFC] + [0xEA] * 5, 'reloc player src')
    # 2. stub (image $1358 -> runtime $02DA): $02E4 JMP $9000 -> JMP xentry
    # 1b. v3: $0E06 JSR $1301 (one-shot relocator) -> JSR xinit (loads song files, then JMP $1301)
    xi = lab['xinit']
    patch(0x0E06, [0x20, 0x01, 0x13], [0x20, xi & 0xFF, xi >> 8], 'startup hook')
    xe = lab['xentry']
    patch(0x1358 + (0x02E4 - 0x02DA), [0x4C, 0x00, 0x90], [0x4C, xe & 0xFF, xe >> 8], 'stub jmp')
    # 3. player (image $1378 -> runtime $9000)
    P = lambda a: 0x1378 + a - 0x9000
    xt = lab['xtickexit']
    patch(P(0x91CD), [0x4C, 0xF3, 0x02], [0x4C, xt & 0xFF, xt >> 8], 'tick exit')
    sites = player_sid_sites()
    assert len(sites) == 28, len(sites)
    for a, op, reg in sites:
        tgt = lab['m%02X' % reg if op == 0x9D else 'n%02X' % reg]
        patch(P(a), [op, reg, 0xD4], [0x20, tgt & 0xFF, tgt >> 8], 'sid site %04X' % a)
    # 4. v4 Swish hooks (see xswish.s)
    k = lab['xkeys']
    patch(0x0F4D, [0x49, 0x30, 0xC9, 0x0A, 0xB0], [0x20, k & 0xFF, k >> 8, 0xEA], 'key hook')
    k = lab['xpaint']
    patch(0x10DA, [0x4C, 0x68, 0x09], [0x4C, k & 0xFF, k >> 8], 'repaint hook')
    k = lab['xrestart']
    patch(0x1133, [0x4C, 0x56, 0x09], [0x4C, k & 0xFF, k >> 8], 'restart hook')
    k = lab['xtotext']
    patch(0x0F47, [0x20, 0x53, 0x09, 0x4C, 0x06, 0x0E], [0x20, k & 0xFF, k >> 8], 'stop hook')
    k = lab['xloop']
    patch(0x1035, [0x4C, 0x91, 0x0E], [0x4C, k & 0xFF, k >> 8], 'main loop hook')
    k = lab['xnext']                     # v5: next song by number (1..seqlen), see xswish.s
    patch(0x0E91, [0xAD, 0xDB, 0x02, 0xC9, 0x00, 0xD0, 0x24], [0x4C, k & 0xFF, k >> 8], 'next-song hook')
    # 2026-12-06 screens: the title is the KEYS screen (xscreen.s), so the title text patch went. was:
    # k = lab['xtitle']
    # patch(0x0E23, [0xA9, 0x41, 0x85, 0xFB, 0xA9, 0x11, 0x85, 0xFC], [0xA9, k & 0xFF, 0x85, 0xFB, 0xA9, k >> 8, 0x85, 0xFC], 'title text')
    # $0E16 LDA #$93 / JSR $FFD2 / LDA (#0) -> JSR xkeyscr / JMP $0E3C (clear, black, print loop skipped)
    k = lab['xkeyscr']
    patch(0x0E16, [0xA9, 0x93, 0x20, 0xD2, 0xFF, 0xA9], [0x20, k & 0xFF, k >> 8, 0x4C, 0x3C, 0x0E], 'title = keys screen')
    # 2026-12-07 meters: hires fill loop ($0B38 LDX #4 .. BNE, 21 bytes, filled $0400-$07FF incl. the sprite
    # pointers) -> JSR xfill / JMP $0B4D (the instruction after the loop)
    k = lab['xfill']
    patch(0x0B38, [0xA2, 0x04, 0x86, 0xC4, 0xA0, 0x00, 0x84, 0xC3, 0xAD, 0x6E, 0x09, 0x91, 0xC3, 0xC8, 0xD0, 0xFB,
                   0xE6, 0xC4, 0xCA, 0xD0, 0xF6], [0x20, k & 0xFF, k >> 8, 0x4C, 0x4D, 0x0B], 'hires fill (meters)')
    k = lab['xtget']                     # title wait loop: C = credits, STOP = exit with BASIC's colours
    patch(0x0E3C, [0x20, 0xE4, 0xFF], [0x20, k & 0xFF, k >> 8], 'title key')
    out = bytes(prg) + xbin
    end = END + len(xbin)
    # 2026-12-07: TITLES lives at $8000-$8EFF at run time (was: assert end < 0x8F00)
    assert end < 0x8000, 'program reaches $%04X: TITLES is loaded at $8000' % end
    # v3: the REU main PRG only makes sense with its song files -> build_reu/ + D64 only.
    # (OUT_PRG keeps the last single-PRG build the user tested: ref/v2_pre_reu.prg)
    open(OUT_DIR + 'swinth.prg', 'wb').write(out)
    if os.path.exists(OUT_D64):
        os.remove(OUT_D64)
    # 2026-11-11 rename. was: cmd = [C1541, '-format', 'swinth 8sid,s8', 'd64', OUT_D64, '-write', OUT_DIR + 'swinth.prg', 'swinth']
    cmd = [C1541, '-format', 'sw8nth,s8', 'd64', OUT_D64, '-write', OUT_DIR + 'swinth.prg', 'sw8nth']
    for n in SONGS:
        # v4 (was): cmd += ['-write', OUT_DIR + 'song%d.prg' % n, 'song%d' % n]
        cmd += ['-write', OUT_DIR + fname(n) + '.prg', fname(n)]
    # 2026-12-07: song titles (titles.txt -> TITLES, make_titles.py), after the songs on the disk
    import make_titles
    open(OUT_DIR + 'titles.prg', 'wb').write(make_titles.build(open(HERE + 'titles.txt').readlines()))
    cmd += ['-write', OUT_DIR + 'titles.prg', 'titles']
    subprocess.run(cmd, check=True, capture_output=True)
    print('wrote %s  (%d bytes, load $0801-$%04X; xplayer+data $%04X-$%04X, song data %d bytes, %d SID sites)'
          % (OUT_DIR + 'swinth.prg', len(out), end - 1, END, end - 1, nbytes, len(sites)))
    print('xinit $%04X  xentry $%04X  xtickexit $%04X  -> %s' % (xi, xe, xt, OUT_D64))
    print('jingles %d bytes; songs: %s' % (njb, ', '.join('%s=%s' % (fname(n), slug or 'placeholder') for n, slug in SONGS.items())))
    json.dump(dict(labels=lab, sids_l=SIDS_L, sids_r=SIDS_R), open(HERE + 'build_info.json', 'w'), indent=1)


if __name__ == '__main__':
    main()
