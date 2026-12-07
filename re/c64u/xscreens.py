"""xscreens.py - 2026-12-06: the text screens (C64 Ultimate menu style, user-approved mockups
re/mockups/), as data for xscreen.s plus a Python model of what xscreen.s draws.

Screen = cleared 40x25 (space, white) + frame sides (code) + FRAME stream + the screen's stream.
Stream: records  row col colour  bytes... $FF  ...  then $FF in place of a row = end.
A byte $FE n c inside a record = screen code c, n times. Other bytes = screen codes (bit 7 = reverse).
build.py writes xscreens.inc (st_frame, st_start, st_keys, st_cr1..3, startup strings); verify.py
compares the 6502's screen RAM / colour RAM with model().
"""

BLUE, RED, WHITE, YELLOW, LGREY, LGREEN, BG = 6, 2, 1, 7, 15, 13, 14
BALL, HL, VL, TL, TR, BL, BR, TRI_L, TRI_R, RSP = 0x51, 0x40, 0x5D, 0x55, 0x49, 0x4A, 0x4B, 0x69, 0x5F, 0xA0
REP, END = 0xFE, 0xFF
VERSION = 'V1.1'      # 2026-12-06 user: "a version number" (the 2026-11-11 release = 1.0)
SIDE_ROWS = range(3, 23)


def sc(ch):
    """ASCII -> C64 screen code (upper-case set)."""
    o = ord(ch)
    if 'A' <= ch <= 'Z':
        return o - 64
    if 32 <= o <= 63:
        return o
    raise ValueError(repr(ch))


def text(s, rev=False):
    return [(c if isinstance(c, int) else sc(c)) | (0x80 if rev else 0) for c in s]


def rep(n, c):
    return [REP, n, c]


FRAME = [(0, 0, BLUE, rep(11, RSP) + [TRI_L]),
         (0, 28, BLUE, [TRI_R] + rep(11, RSP)),
         (0, 15, WHITE, text('S W 8 N T H')),
         (1, 0, RED, rep(10, RSP) + [TRI_L]),
         (1, 29, RED, [TRI_R] + rep(10, RSP)),
         (2, 0, LGREY, [TL] + rep(38, HL) + [TR]),
         (23, 0, LGREY, [BL] + rep(38, HL) + [BR])]


def banner(name):
    b = [BALL] + list('  ' + name + '  ') + [BALL]
    return (1, 20 - len(b) // 2, WHITE, text(b, rev=True))


def bottom(s, version=False):
    """Key line under the frame; version=True: VERSION right-aligned to column 38."""
    if version:
        s = s + ' ' * (38 - len(s) - len(VERSION)) + VERSION
    assert len(s) <= 38, s
    return (24, 1, WHITE, text(s))


KEYS = [('SPACE', 'PLAYS THE NEXT SONG'), ('01-99', 'PLAYS THAT SONG'),
        ('I', 'MAX INCREMENT 32>16>8>4'), ('E', 'MIN INCREMENT 1<->2'),
        ('H', 'HORIZONTAL SYMMETRY'), ('V', 'VERTICAL SYMMETRY'),
        ('F1', 'COLOR #1'), ('F3', 'COLOR #2'), ('F5', 'COLOR #3'), ('F7', 'RANDOM COLORS'),
        ('+ -', 'LENGTH OF TAIL'), ('R', 'MUSIC REACTIVE COLORS'), ('G', 'COLOR GRADIENTS'),
        ('M', 'SID METERS'), ('T', 'PAL PITCH CORRECTION'), ('C', 'CREDITS'), ('STOP', 'BACK TO THIS SCREEN')]


def keys_screen():
    r = [banner('KEYS'), bottom('SPACE=START  C=CREDITS  STOP=EXIT', version=True)]
    t = 'HIT SPACE BAR TO START'
    r.append((4, 2 + (36 - len(t)) // 2, YELLOW, text(t)))
    for i, (k, d) in enumerate(KEYS):
        r.append((6 + i, 3, YELLOW, text(k)))
        r.append((6 + i, 10, WHITE, text(d)))
    return r


CREDITS = [
    [('SW8NTH %s (2026)' % VERSION, YELLOW), ('  RODIMUSFVC', WHITE), ('', 0),
     ('BUILT ON', YELLOW),
     ('SWINTH (1985)', WHITE), ('  CARL A. MEAHL JR.', LGREEN),
     ('SWISH (1985)', WHITE), ('  GLEN E. BREDON', LGREEN),
     ('SYNTH SAMPLE (1984)', WHITE), ('  UPLOADED BY JIM WININGS', LGREEN),
     ('JUMPMAN (1983): LOADER JINGLES', WHITE), ('  MUSIC BY RANDY GLOVER', LGREEN),
     ('THE TUNEFUL EIGHT (2019): 8 SIDS', WHITE), ('  SOKRATES WITH ANDI6510,', LGREEN),
     ('  GIDEON AND MARKUSC64', LGREEN)],
    [('SONGS 1-9: SYNTH SAMPLE', YELLOW), ('', 0),
     ('01 THE STATIONARY ARK', WHITE), ('   JOHN MILLS-COCKELL', LGREEN),
     ('02 SATURDAYS IN SILEZIA', WHITE), ('   RATIONAL YOUTH', LGREEN),
     ('03 SPIRAL', WHITE), ('   VANGELIS', LGREEN),
     ('04 TUBULAR BELLS', WHITE), ('   MIKE OLDFIELD', LGREEN),
     ('05 MAGIC SHADOWS', WHITE), ('   HARRY FORBES', LGREEN),
     ('06 A CLOCKWORK ORANGE', WHITE), ('   WENDY CARLOS', LGREEN),
     ('07 OXYGENE PART 2', WHITE), ('   JEAN-MICHEL JARRE', LGREEN),
     ('08 CANON', WHITE), ('   JOHANN PACHELBEL', LGREEN)],
    [('09 ENOLA GAY', WHITE), ('   ORCH. MANOEUVRES IN THE DARK', LGREEN), ('', 0),
     ('SONGS 10-13: NEW', YELLOW), ('', 0),
     ('10 BUCKAROO BANZAI', WHITE), ('   MICHAEL BODDICKER', LGREEN),
     ('11 MEMORIES OF GREEN', WHITE), ('   VANGELIS', LGREEN),
     ('12 BLADE RUNNER', WHITE), ('   VANGELIS', LGREEN),
     ('13 LABYRINTH', WHITE), ('   TREVOR JONES', LGREEN), ('', 0),
     ('MIDI SEQUENCES', YELLOW),
     ('  BENZO THE GREAT, RELAYER,', LGREEN), ('  GLENN REYNOLDS AND OTHERS', LGREEN)]]


def credits_screen(page):
    r = [banner('CREDITS'), bottom('SPACE=NEXT PAGE  STOP=BACK      %d/%d' % (page + 1, len(CREDITS)))]
    L = CREDITS[page]
    assert len(L) <= 19, (page, len(L))
    for i, (t, k) in enumerate(L):
        assert len(t) <= 36, t
        if t.strip():
            n = len(t) - len(t.lstrip())
            r.append((4 + i, 2 + n, k, text(t.lstrip())))
    return r


def start_screen():
    return [banner('STARTUP'), bottom('PLEASE WAIT ...', version=True)]


# startup lines (xintro.s prints these with CHROUT, PETSCII = ASCII upper case here)
def leader(label, width=36):
    return label + ' ' + '.' * (width - len(label) - 1)


START_STRINGS = {'l_vid': leader('VIDEO STANDARD'), 'l_sid': leader('8 SIDS'), 'l_reu': leader('REU'),
                 'l_done': leader('SONGS LOADED')}


def encode(records):
    out = []
    for row, col, colour, b in records:
        assert 0 <= row < 25 and 0 <= col < 40 and 0 <= colour < 16
        assert all(x not in (REP, END) for x in b if isinstance(x, int)) or REP in b, (row, col)
        out += [row, col, colour] + list(b) + [END]
    return out + [END]


def model(records, frame=True):
    """What xscreen.s scrnew draws: (codes[1000], colours[1000])."""
    codes, cols = [0x20] * 1000, [WHITE] * 1000
    if frame:
        for r in SIDE_ROWS:
            for c in (0, 39):
                codes[r * 40 + c] = VL; cols[r * 40 + c] = LGREY
    for row, col, colour, b in (FRAME if frame else []) + list(records):
        p, i = row * 40 + col, 0
        while i < len(b):
            if b[i] == REP:
                seq = [b[i + 2]] * b[i + 1]; i += 3
            else:
                assert b[i] != END
                seq = [b[i]]; i += 1
            for x in seq:
                codes[p] = x; cols[p] = colour; p += 1
        assert p <= (row + 1) * 40, (row, col)
    return codes, cols


SCREENS = {'st_frame': FRAME, 'st_start': start_screen(), 'st_keys': keys_screen(),
           'st_cr1': credits_screen(0), 'st_cr2': credits_screen(1), 'st_cr3': credits_screen(2)}


def gen_inc(path):
    L, n = [], 0
    for name, recs in SCREENS.items():
        b = encode(recs)
        n += len(b)
        for k in range(0, len(b), 24):
            L.append('%s .byte %s' % ((name + ':') if k == 0 else '        ', ','.join('$%02X' % x for x in b[k:k + 24])))
    for name, s in START_STRINGS.items():
        assert len(s) == 36
        L.append('%s .byte "%s", 0' % (name + ':', s))
        n += 37
    L.append('NCRPAGES = %d' % len(CREDITS))
    open(path, 'w').write('\n'.join(L) + '\n')
    return n
