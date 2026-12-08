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
# 2026-12-07: V1.2 (meters, 8-SID probe, SONGS screen). was: VERSION = 'V1.1'
VERSION = 'V1.2'      # 2026-12-06 user: "a version number" (the 2026-11-11 release = 1.0)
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


# 2026-12-07 SONGS screen: S replaces the two-digit song numbers. was: ('01-99', 'PLAYS THAT SONG')
KEYS = [('SPACE', 'PLAYS THE NEXT SONG'), ('S', 'SONG LIST: PICK A SONG'),
        ('I', 'MAX INCREMENT 32>16>8>4'), ('E', 'MIN INCREMENT 1<->2'),
        ('H', 'HORIZONTAL SYMMETRY'), ('V', 'VERTICAL SYMMETRY'),
        ('F1', 'COLOR #1'), ('F3', 'COLOR #2'), ('F5', 'COLOR #3'), ('F7', 'RANDOM COLORS'),
        ('+ -', 'LENGTH OF TAIL'), ('R', 'MUSIC REACTIVE COLORS'), ('G', 'COLOR GRADIENTS'),
        ('M', 'SID METERS'), ('T', 'PAL PITCH CORRECTION'), ('C', 'CREDITS'), ('STOP', 'BACK TO THIS SCREEN')]


def keys_screen():
    # 2026-12-07 was: bottom('SPACE=START  C=CREDITS  STOP=EXIT', version=True)
    r = [banner('KEYS'), bottom('SPACE=START S=SONGS C=CREDITS', version=True)]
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


# ---------------------------------------------------------------- 2026-12-07 SONGS screen
# Titles: the TITLES file (make_titles.py, loaded at $8000) wins; songs 1-9 fall back to the names built
# in here (so plain Swinth has a list too); anything else is "SONG nn". A list line: column 2 = the
# now-playing ball, columns 3-36 = "NN TITLE" padded to 34 (reverse = the cursor). 16 lines, rows 6-21.
BUILTIN = ['THE STATIONARY ARK', 'SATURDAYS IN SILEZIA', 'SPIRAL', 'TUBULAR BELLS', 'MAGIC SHADOWS',
           'A CLOCKWORK ORANGE', 'OXYGENE PART 2', 'CANON', 'ENOLA GAY']
LIST_ROW, LIST_N, LINE_W, NOWP_W = 6, 16, 34, 24
SONG_STRINGS = {'s_nowp': 'NOW PLAYING', 's_above': 'MORE ABOVE', 's_below': 'MORE BELOW', 's_song': 'SONG '}


def songs_screen(from_play):
    k = 'CRSR=MOVE RETURN=PLAY STOP=BACK' if from_play else 'CRSR=MOVE RETURN=START STOP=BACK'
    return [banner('SONGS'), bottom(k, version=True)]


def title_of(n, titles):
    """Song n (1..99): title text. titles = the TITLES file's bytes after the load address (b'' = none)."""
    lines = titles.split(b'\0')[0].split(b'\r') if titles else []
    if n <= len(lines) and lines[n - 1]:
        return lines[n - 1].decode('ascii')
    if n <= len(BUILTIN):
        return BUILTIN[n - 1]
    return 'SONG %02d' % n


def petscii_sc(t):
    return [ord(c) - 64 if 'A' <= c <= 'Z' else (ord(c) if 32 <= ord(c) <= 63 else 63) for c in t]


def songs_model(titles, nsongs, cur, top, playing, from_play):
    """Records of the whole SONGS screen in this state (cur, top: 0-based; playing: song number, 0 = none)."""
    r = songs_screen(from_play)
    if from_play and playing:
        r.append((4, 2, YELLOW, text(SONG_STRINGS['s_nowp'])))
        r.append((4, 14, WHITE, petscii_sc(('%02d %s' % (playing, title_of(playing, titles)))[:NOWP_W])))
    if top > 0:
        r.append((5, 38 - len(SONG_STRINGS['s_above']), YELLOW, text(SONG_STRINGS['s_above'])))
    if top + LIST_N < nsongs:
        r.append((22, 38 - len(SONG_STRINGS['s_below']), YELLOW, text(SONG_STRINGS['s_below'])))
    for i in range(LIST_N):
        idx = top + i
        if idx >= nsongs:
            break
        row = LIST_ROW + i
        line = ('%02d %s' % (idx + 1, title_of(idx + 1, titles)))[:LINE_W].ljust(LINE_W)
        r.append((row, 3, WHITE, [x | (0x80 if idx == cur else 0) for x in petscii_sc(line)]))
        if idx + 1 == playing:
            r.append((row, 2, YELLOW, [BALL]))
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
           'st_cr1': credits_screen(0), 'st_cr2': credits_screen(1), 'st_cr3': credits_screen(2),
           'st_songp': songs_screen(True), 'st_songt': songs_screen(False)}      # 2026-12-07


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
    for name, t in SONG_STRINGS.items():                 # 2026-12-07: screen codes, 0-terminated
        L.append('%s .byte %s,0' % (name + ':', ','.join('$%02X' % x for x in text(t))))
    b = b''.join(t.encode('ascii') + b'\r' for t in BUILTIN) + b'\0'
    L.append('tbuilt: .byte %s' % ','.join('$%02X' % x for x in b))   # songs 1-9 (TITLES format)
    L.append('NCRPAGES = %d' % len(CREDITS))
    L.append('LISTROW = %d' % LIST_ROW)
    L.append('LISTN = %d' % LIST_N)
    L.append('LINEW = %d' % LINE_W)
    L.append('NOWPW = %d' % NOWP_W)
    open(path, 'w').write('\n'.join(L) + '\n')
    return n
