#!/usr/bin/env python3
"""prep_originals.py - make the build inputs that come from the original 1985 program.

The original programs are not in this repository. Put these in <repo>/sources/:
  swinth.prg    Swinth as distributed (18617 bytes, md5 d7b46e865f15078b4a3a52134365f0d9)
  Jumpman.sid   source of the loader jingles (HVSC, md5 1ff0a0b98dfeca12c96d0167628a43d3)

This writes to <repo>/re/prep/ (not in the repository either):
  swinth_fixed.prg  Swinth with the four damaged song bytes restored from Synth Sample (1984).
                    build.py patches it, and verify.py check A runs it as the reference.
  player.bin        Swinth's music player (file offset 2937, $1000 bytes; runs at $9000)
  player.s          da65 disassembly of player.bin with re/out/player.info. build.py reads the
                    player's SID store sites from it.
build.py runs this itself, so it does not need to be run on its own. Every input and output is
checked by md5 (player.s by its SID store sites only, so the da65 version does not matter).
usage: python3 -I prep_originals.py
"""
import hashlib, os, re, shutil, subprocess, sys

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..')) + os.sep
SRC = ROOT + 'sources/swinth.prg'
SID = ROOT + 'sources/Jumpman.sid'
OUT = ROOT + 're/prep/'
INFO = ROOT + 're/out/player.info'
SRC_MD5 = 'd7b46e865f15078b4a3a52134365f0d9'
SID_MD5 = '1ff0a0b98dfeca12c96d0167628a43d3'
FIXED_MD5 = '31c162202ed20b6e2fc92bd7c54e3ccf'
SITES_MD5 = '969b232300d0c84bc03cf57d92ed1243'   # the 28 SID store sites build.py reads from player.s
PLAYER_OFS, PLAYER_LEN = 2937, 0x1000
# The four restored bytes: (C64 load address, Swinth's damaged value, Synth Sample's value).
# Details: re/out/03_songs.md and re/DECISIONS.md.
RESTORE = [(0x28BC, 0x48, 0x4C),   # song 2 Saturdays in Silezia, SID 2: wrong CALL offset
           (0x4C73, 0xFF, 0x3F),   # song 8 Canon, SID 3: B7 -> B5
           (0x4EEA, 0x6D, 0xEF),   # song 9 Enola Gay, SID 1: A3 +40 cents -> A#3
           (0x4F6A, 0x4D, 0x4E)]   # song 9 Enola Gay, SID 1: note one tick short
BASE = 0x0801


def md5(b):
    return hashlib.md5(b).hexdigest()


def need(path, want):
    if not os.path.exists(path):
        sys.exit('missing %s: the original programs are not in the repository (see %s)'
                 % (path, os.path.relpath(__file__, ROOT)))
    b = open(path, 'rb').read()
    if md5(b) != want:
        sys.exit('%s: md5 %s, expected %s (a different copy or version)' % (path, md5(b), want))
    return b


def da65():
    local = ROOT + 're/tools/da65'
    if os.path.exists(local):
        return local
    found = shutil.which('da65')
    if not found:
        sys.exit('da65 not found: install cc65 2.19 (or put da65/ca65/ld65 in re/tools/)')
    return found


def player_sites(path):
    """Every sta $D4xx line with its '; addr bytes' comment, matched as build.py matches it."""
    s = []
    for ln in open(path):
        m = re.search(r'sta\s+\$D4([0-9A-F]{2})(,x)?\s*;\s*([0-9A-F]{4}) ([0-9A-F]{2}) ([0-9A-F]{2}) ([0-9A-F]{2})', ln)
        if m:
            s.append(m.groups())
    return s


def main():
    src = need(SRC, SRC_MD5)
    need(SID, SID_MD5)
    os.makedirs(OUT, exist_ok=True)
    fixed = bytearray(src)
    for addr, old, new in RESTORE:
        i = addr - BASE + 2
        assert fixed[i] == old, 'swinth.prg $%04X: $%02X, expected $%02X' % (addr, fixed[i], old)
        fixed[i] = new
    assert md5(fixed) == FIXED_MD5
    open(OUT + 'swinth_fixed.prg', 'wb').write(fixed)
    pb = src[PLAYER_OFS:PLAYER_OFS + PLAYER_LEN]
    open(OUT + 'player.bin', 'wb').write(pb)
    subprocess.run([da65(), '-i', INFO, '-o', OUT + 'player.s', OUT + 'player.bin'], check=True)
    assert md5(repr(player_sites(OUT + 'player.s')).encode()) == SITES_MD5, 'player.s: SID store sites differ (da65 output format?)'
    print('prep_originals: %s -> re/prep/ (swinth_fixed.prg, player.bin, player.s)' % os.path.relpath(SRC, ROOT))


if __name__ == '__main__':
    main()
