#!/usr/bin/env python3
"""make_titles.py - 2026-12-07: titles.txt -> TITLES (a C64 PRG file for the disk).

titles.txt: one song title per line, in song order (line 1 = SONG-01 ... up to 99 lines). An empty
line = no title (songs 1-9 then fall back to the names built into the program, others show "SONG nn").
Upper-case letters, digits, space and  ! " # $ % & ' ( ) * + , - . / : ; < = > ?  only; at most 31
characters per title (the width of a line on the SONGS screen).

TITLES = load address $8000, then the titles in PETSCII, each ended by CR ($0D), then $00. Sw8nth loads
it at startup into $8000-$8EFF, so the whole file must stay under 3840 bytes.

usage: python3 make_titles.py [titles.txt] [TITLES.prg]
"""
import sys

LOAD = 0x8000
MAXLEN, MAXSONGS, MAXBYTES = 31, 99, 0x0F00
OK = set(' !"#$%&\'()*+,-./0123456789:;<=>?ABCDEFGHIJKLMNOPQRSTUVWXYZ')


def build(lines):
    lines = [l.rstrip('\r\n') for l in lines]
    while lines and not lines[-1].strip():
        lines.pop()
    assert len(lines) <= MAXSONGS, 'at most %d titles' % MAXSONGS
    out = bytearray()
    for n, t in enumerate(lines, 1):
        t = t.strip().upper()
        bad = set(t) - OK
        assert not bad, 'line %d: characters not allowed: %s' % (n, ''.join(sorted(bad)))
        assert len(t) <= MAXLEN, 'line %d: %d characters, at most %d' % (n, len(t), MAXLEN)
        out += t.encode('ascii') + b'\r'
    out += b'\0'
    assert len(out) < MAXBYTES, 'TITLES is %d bytes, at most %d' % (len(out), MAXBYTES - 1)
    return bytes([LOAD & 0xFF, LOAD >> 8]) + bytes(out)


if __name__ == '__main__':
    src = sys.argv[1] if len(sys.argv) > 1 else 'titles.txt'
    dst = sys.argv[2] if len(sys.argv) > 2 else 'TITLES.prg'
    d = build(open(src).readlines())
    open(dst, 'wb').write(d)
    print('%s: %d titles, %d bytes' % (dst, d.count(b'\r'), len(d) - 2))
