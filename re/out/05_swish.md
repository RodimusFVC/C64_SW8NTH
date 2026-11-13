### Phase 5 — Swish graphics (the visual half of Swinth)

Sources: `swinth_a.s`/`swinth_b.s` (main code $0E06–$1140; hires package $0950–$0DE7 = Swish `hires.o`), `tools/run_swish.py` (real main loop executed headlessly for timing). VERIFIED = read from code; INFERRED = deduced.

**Headline correction:** this is **not a spline**. It is the classic "Qix / worm" effect: a line segment whose two endpoints are bounded random walks; every step the segment is drawn, the oldest segment of a ring buffer is erased (the "tail"), and the whole thing is mirrored 4-fold (kaleidoscope). Lines are drawn with XOR so overlaps change colour.

## 1. Display setup (VERIFIED, hires "ON" routine `$0B0D`, entered via jump table `$0956`)
| Item | Value |
|---|---|
| VIC bank | 0 (no `$DD00` access) |
| Mode | **multicolor bitmap** (`$D011 |= $20`, `$D016 |= $10`), 160×200 logical pixels (2 bits/pixel), `$0978` bit 7 = multicolor flag (saved state `$FF`; mask table `$0D7B = C0 30 0C 03`) |
| Bitmap | `$2000–$3FFF` (`$D018 |= $08`), cleared to 0 on every (re)start |
| Screen RAM | `$0400–$07FF`, filled with `(colour1<<4) | colour2` |
| Colour RAM | `$D800–$DBFF`, filled with `colour3` |
| Background `$D021` / border `$D020` | 0 (black) / 0 (black) |
| Pixel colours | %00 = background black; %01 = colour #1 (`$0DEB`, default 2 red); %10 = colour #2 (`$0DEC`, default 11 dark grey); %11 = colour #3 (`$0DED`, default 4 purple). Whole-screen: changing a colour recolours every pixel of that value. |
| Pen patterns | `$0D83 = 00 55 AA FF` indexed by colour slot 0..3 (`JSR $096B` with X=slot sets `$0971`) |
Colour (re)paint `$10C4` → `$0968` (= `$0A74`): X=`c1<<4|c2`, A=`c3<<4|3`, Y=0 → refills screen RAM + colour RAM.
Return to text: `$0953` (`$09C1`): `$D016&=$EF`, `$D011&=$DF`, `$D018&=$F7`, restore vectors, CLR.
Screen geometry: x ∈ [0,159] (logical, drawn at 2x in 320-coordinates then halved in multicolour), y ∈ [0,199]. Aspect: 160×200 multicolour pixels are double-width.

## 2. Primitive routines (hires.o, VERIFIED)
| Entry | Effect |
|---|---|
| `$095F` (→`$0B8C`) | plot a point and make it the current pen position, **SET** mode: pixel := pattern (`$0971`) — used to **erase** with pattern 0 |
| `$0962` (→`$0B8A`) | same but **XOR** mode (pattern XOR pixel) — used to **draw** |
| `$0965` (→`$0C00`) | line from the current pen position to (X:A = x lo/hi in 320 coords, Y = y) — Bresenham, honours the SET/XOR flag stored by the preceding plot (`$0977`) |
| `$0968` | colour/palette set (above) |
| `$096B` | set pen pattern `$0971 = $0D83[X]` |
| `$0310` (USR hook) | RNG step (see below); caller then reads `$62` |
Plot call convention used by Swinth (`$1136`): `X=lo(2·x), Y=hi(2·x), A=y` → `$0962` if `$0E04` bit 7 else `$095F`; line `$1063`: `A=lo(2·x2), X=hi, Y=y2` → `$0965`.

## 3. Random numbers (VERIFIED)
`JSR $0310` → `JMP ($0311)`=`$0D8F`: BASIC-style multiplicative RND step on the seed `$8B–$8F` (seeded once by BASIC `X=RND(0)`), then `JMP $B8D7` (BASIC normalise). Swinth uses `A = $62` (FAC1 mantissa MSB after normalise) as a random byte, then masks. **Any decent PRNG is fine for a remake**; exact sequence not reproducible anyway (seed from CIA timers).
Velocity generators:
- `$110A` positive: `v = (rand & M) + m`  (M=`$0DEF`: 3 default; m=`$0DF0`: 1 default) ⇒ default v ∈ [1,4]
- `$1117` negative: `v = (rand & M) - M - m` ⇒ v ∈ [-(M+m), -m] ⇒ default [-4,-1]
- `$1108`: positive if carry clear, negative if carry set (used at bounces).

## 4. The animation (VERIFIED) — state
Four 80-entry ring buffers (indices 0..79, only 0..`$0DEE` used): `X1=$1800`, `Y1=$1850`, `X2=$18A0`, `Y2=$18F0` (segment endpoints P1=(X1,Y1), P2=(X2,Y2)); `oldest=$0DF8` (index to be overwritten), `newest=$0DF9`; velocities `vx1=$0DFA, vy1=$0DFB, vx2=$0DFC, vy2=$0DFD` (signed). Current drawing colour slot `$0E02` ∈ {1,2,3}.
Start (SPACE): clear screen/buffers; `oldest=$0DEE` (=31), `newest=0`; slot 0 := X1=10, Y1=5, X2=50, Y2=80 (from `$0DF1..$0DF4`); `vx1,vy1` = positive random, `vx2,vy2` = negative random. (Buffers 1..79 are zero ⇒ first erases hit degenerate segments at (x=1,y=0) — harmless.)

## 5. Pseudocode (one step = one pass of `$0F5E..$1035`)
```
draw_segment(i, mode):            # $1038, mode: SET with pattern 0 (erase) or XOR with pattern[slot] (draw)
    x1=X1[i] or 1;  y1=Y1[i];  x2=X2[i] or 1;  y2=Y2[i]          # x==0 is replaced by 1
    vflag = V_SYM                                                # $0DF6 bit7
    loop:                                                        # $1063
        move_to(2*x1, y1);  line_to(2*x2, y2)
        if H_SYM:                                                # $0DF5 bit7
            move_to(2*(160-x1), y1);  line_to(2*(160-x2), y2)
        if vflag: y1 = 199-y1; y2 = 199-y2; vflag = 0; repeat loop
        else: break
step():
    pattern = 0;  draw_segment(oldest, SET)        # erase the segment that is `tail` steps old
    for each coordinate c in (Y1, Y2, X1, X2), in the order Y1,Y2,X1,X2:  # code order $0F6F..$1018
        n = c[newest] + v_c                         # 8-bit add
        limit = 200 for Y, 160 for X
        if v_c >= 0 and n >= limit  or  v_c < 0 and underflow:     # hit an edge
            v_c = new random velocity of opposite sign                # $1108
            colour_event()                                            # $10DD
            n = c[newest]                                             # stay where it was
        c[oldest] = n
    newest = oldest
    pattern = pen[slot];  draw_segment(oldest, XOR)                   # draw new segment
    oldest = oldest-1;  if oldest < 0: oldest = tail_last             # tail_last = $0DEE
colour_event():                                                       # $10DD
    if random_colours (F7, default ON):                               # $0E03 bit7
        slot = slot%3 + 1                                             # 1->2->3->1
        colour[slot] = (jiffy_clock_low & 15), retry until nonzero   # $A2
        repaint whole screen with colour1..3                          # $10C4
    else:
        slot = random in {1,2,3}                                      # rand&3, retry on 0
```
Notes:
- The four coordinates bounce **independently**; every bounce is a colour event and the coordinate does not move on that step (`n = previous`).
- Velocities only change at bounces (piecewise-linear motion, straight runs between edges), speed per step 1–4 pixels by default (max-increment key I: up to 32; E: min 1/2).
- `y` range < 200, `x` range < 160 (compare constants `$C8`, `$A0`).
- H-mirror uses `160-x` (so x=0 is bumped to 1); V-mirror uses `199-y`.
- Erase is SET-to-0 along the old line, so it also punches holes in newer lines that cross it; draw is XOR, so crossing lines toggle (%01^%10=%11, same pattern twice → erased).
- Tail length = `$0DEE+1` segments on screen at once (default 32; digit key d ⇒ 8d+8, 8…80).
- Symmetry flags/tail changes/H/V restart (clear + reset ring); I/E/F-keys do not.
- Four fold symmetry default ⇒ up to 4 segment copies per step (orig, H-mirror, V-mirror, HV-mirror), ×2 (erase + draw).

## 6. Frame pacing and speed (INFERRED from executing the real loop)
There is **no frame synchronisation** (no raster/vblank/jiffy wait; the main loop spins). Running the real main loop in `tools/run_swish.py` (approximate cycle table, GETIN stubbed, 4-fold symmetry, default speeds): **≈ 31,000 cycles per step on average** (min 16k at start, max 57k) ⇒ **≈ 31 steps/s with no interrupts**; the music tick (~0.6–0.9k cycles per 60 Hz tick, ~5 %) plus the KERNAL IRQ keyboard scan reduce this to roughly **25–30 steps/s** on an NTSC machine (PAL ≈ 4% slower CPU). Step time varies with line lengths (longer diagonals ⇒ slower), so speed is not constant. ~360 bitmap bytes written per step. For a faithful remake use ~25–30 steps/s as the nominal rate (user to confirm by eye on real hardware/VICE).

## 7. Colour behaviour summary
- Power-up palette red/dark-grey/purple on black.
- Default (random colours ON): at every edge bounce (~ several per second at default speed) the next colour slot (cycling 1,2,3) gets a new random colour 1–15 (jiffy clock low nibble) and the **entire screen is recoloured** at once; the new segments are drawn in that slot's pixel value.
- Random colours OFF (F7): palette fixed (F1/F3/F5 change entries), each bounce picks a random slot 1–3 for the next segments.
- F1/F3/F5 step a colour down 15→1 cyclically.

## 8. Differences from original Swish (INFERRED, partly from byte diff in 01_memory_map.md)
- Hires package: relocated $C000→$0950, bit-masks set to **multicolour** (`C0 30 0C 03`); original Swish stored hires masks (`80 40 20 10`) ⇒ original Swish was hires; Swinth is multicolour.
- Main program re-written: new variables block, music hooks, SPACE=next song, STOP semantic (returns to title), title text SWINTH (Swish originally "SWISH / BY GLEN BREDON / HIT SPACE BAR TO START"); algorithm skeleton (ring buffers, symmetry, bounce) is the same family. (`swish.o` was not traced function-by-function; a complete diff of swish.o's original algorithm vs Swinth is **not done** — open question, low priority for the remake.)
