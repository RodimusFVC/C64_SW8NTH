# Phase 4 — Swinth behaviour & controls

Sources: `swinth_a.s` / `swinth_b.s` (da65 of traced main code $0E06–$1140, $1301), BASIC listing via `petcat -2`. Labels = real addresses. VERIFIED = read from code.

## 1. BASIC stub, credits, startup (VERIFIED)
`petcat -2` listing (what `LIST` shows; every line is numbered 0, text hides inside open-quote strings):
```
0 X=RND(0):SYS3560:"<clr><wht>... SWISH ... Written by: Glen E. Bredon [72245,636]
0 "... Compu-Serve CBM-310-DL6 2-MAY-85
0 "... SYNTH SAMPLE ... Up-loaded by: Jim Winings [70636,535]
0 "... Compu-Serve CBM-962-DL2 24-JUL-84
Combined and Modified by: Carl A. Meahl Jr. [74765,276]
  sys3560
```
- `X=RND(0)` — BASIC's RND(0) reseeds the RND seed (`$8B–$8F`) from the CIA timers. Swinth's private RNG (`$0310` USR-vector hack, see 01_memory_map) steps that same seed, so the seed makes every run different. (VERIFIED for the use; "reseed from CIA timers" is standard BASIC ROM behaviour.)
- `SYS 3560` = `$0DE8` = `JMP $0E06`.
- After the STOP-on-title exit (`RTS`) BASIC would continue parsing the rest of line 0 (`:"…`, a bare string) → likely `?SYNTAX ERROR IN 0` on exit (INFERRED from BASIC rules, not run).

Startup `$0E06` (VERIFIED):
1. `JSR $1301` — relocator: copies stub → $02DA and player+songs → $9000.. then patches `$0E06–$0E08` to `NOP NOP NOP` so it runs once (second visit to $0E06 skips it).
2. `$02DB=$0A; JSR $02DA` — "stop tune" command (installs the IRQ music hook on the very first call, see 02_player.md; first time it also starts and ends the 3 stop voices ⇒ `$02DB` becomes 0).
3. `$0E05 = $91` — **next-song command reset to song 1 with poly flags** (`$91`).
4. `CHROUT($93)` clear screen; `$D020=$D021=0` (black); print the title text from `$1141` (zero-terminated) via KERNAL `$FFD2`.
5. Title wait loop `$0E3C`: `GETIN ($FFE4)`: `$03` (RUN/STOP) → `RTS` (exit to BASIC); `$20` (SPACE) → start; anything else ignored.

### Title text (VERIFIED bytes; behaviour flagged)
Bytes at `$1141`: `0D 0D 0D 9A(light blue) 8E(upper-case charset)` + 18 spaces + `SWINTH` `0D` + 12 spaces + **`00`** at `$116A` + `    ££££££ 0D 0D ...menu...`.
The print loop stops at the first `$00` (`$0E2D: LDA ($FB),Y / BEQ`). **By the code, the title screen prints only "SWINTH" (centred, light blue) and then waits for SPACE; the remainder of the text block (underline, "HIT SPACE BAR TO START", key list, "MUSIC FROM SYNTH SAMPLE") is never printed.** This looks like an editing slip in the distributed file (the original Swish text had no such `00`; Swinth lengthened SWISH→SWINTH and changed the second line). Needs a real-hardware/VICE look (I may not run an emulator); remake owner should decide: show only "SWINTH" (literal) or the full intended text below.
Intended full text (everything after `$116A`, `$00` replaced by a space; PETSCII `£` = `$A3`):
```
                  SWINTH
                  ££££££

         HIT SPACE BAR TO START

 I     CHANGES MAX INCREMENT 32>16>8>4
 E     TOGGLES MIN INCREMENT 1<->2
 H     TOGGLES HORIZONTAL SYMMETRY
 V     TOGGLES VERTICAL SYMMETRY
 F1    CHANGES COLOR #1
 F3    CHANGES COLOR #2
 F5    CHANGES COLOR #3
 F7    TOGGLES RANDOM COLORS
 0-9   CHANGES LENGTH OF TAIL
 STOP  TERMINATES PROGRAM
 SPACE PLAYS THE NEXT SONG


         MUSIC FROM SYNTH SAMPLE
```
(Menu wording matches the code's key behaviour in §3 exactly; "STOP terminates program" is only true on the title screen — during animation STOP returns to the title.)

## 2. Main loop and music sequencing (VERIFIED)
SPACE on title (`$0E44`): `JSR $1128` (reset ring indices: `$0DF9=0`, `$0DF8=$0DEE`, then `JMP $0956` = hires ON + clear bitmap), `JSR $10C4` (apply the 3 colours), clear the four 80-byte ring buffers `$1800/$1850/$18A0/$18F0`, set the first line's endpoints and random initial velocities (see 05_swish.md), then fall into the loop `$0E91`:
```
L0E91: if $02DB == 0:                       ; player says "nothing playing / song finished"
           $02DB = $0E05                    ; command = next song
           if $0E05 == $91: $0E05 = 2       ; after song 1 -> 2
           elif $0E05 == 9: $0E05 = $91     ; after song 9 -> 1 (poly version)
           else $0E05++
           JSR $02DA                        ; start it
       A = GETIN                            ; $0EBC
       if A == 0: goto draw_step ($0F5E)
       else: key handler (§3) then draw_step
draw_step ($0F5E..$1035): erase oldest line, advance 4 coordinates, draw new line, ring index--, JMP $0E91
```
- **Order of songs:** 1 (cmd $91, poly), 2, 3, 4, 5, 6, 7, 8, 9, then back to 1, forever. Not random, not timer-based. A new song starts the iteration after the player zeroes `$02DB` (when all three voices have ended): **no pause between songs** beyond ≤1 tick.
- **First song:** SPACE on title ⇒ because the stop at startup already left `$02DB=0` and `$0E05=$91`, **song 1 starts on the first loop pass** together with the graphics.
- **SPACE during animation** (`$0EEF`): `$02DB=$0A; JSR $02DA` (stop voices: gate-off stream, `$02DB:=0` within one tick) → next pass of `$0E91` starts the next song in the order above. So SPACE = skip to next song (release tails of the previous song ring out while the new one starts). Does **not** clear/restart the graphics.
- **STOP during animation** (`$0F3B`): `$02DB=$0A; JSR $02DA` (stop music), `JSR $0953` (= `$09C1`: restore BASIC vectors `$0300/$0308/$0310..`, MCM/BMM/bitmap bits off, clear screen = back to text mode), `JMP $0E06` → title again; `$0E05` is reset to `$91`, so the next SPACE restarts the song list at song 1.
- **Interleave:** music is 100 % IRQ driven (stock KERNAL jiffy IRQ → `$02E7`, one player tick per IRQ). The main loop is a free-running, CPU-bound loop with **no raster/frame synchronisation** (no `$D012`/`$D019` access anywhere, grep-verified). Animation speed is therefore whatever the 6502 achieves while the IRQ steals time; visuals and music are not synchronised to each other in any way (song changes do not alter the visuals).

## 3. Controls — complete table (VERIFIED, handler `$0EBC–$0F5B`)
Input: **KERNAL GETIN (`$FFE4`) only.** No joystick (`$DC00/$DC01` never read), no keyboard-matrix/`$C5`/`$CB`/`$028D` reads, no fire button. Key value `A`; handler first does `A &= $7F` (so SHIFT/case variants of letters behave the same). One key per loop pass; unknown keys ignored.
| Key | Where | Action | Code |
|---|---|---|---|
| SPACE | title | start animation + music (song 1) | $0E44 |
| RUN/STOP | title | exit: `RTS` to BASIC | $0E3C |
| SPACE | animation | stop current tune → next song in list starts | $0EEF |
| RUN/STOP | animation | stop music, back to text mode + title screen | $0F3B |
| I | animation | max-velocity mask `$0DEF` cycles 3→31→15→7→3… i.e. "MAX INCREMENT" 4→32→16→8→4; random velocity magnitude = rand&mask + min; no restart | $0F0C |
| E | animation | min increment `$0DF0` ^= 3 (1↔2); no restart | $0EFE |
| H | animation | toggle **horizontal symmetry** (bit 7 of `$0DF5`, default ON) then restart (`JSR $1128`: clears screen & ring) | $0F1F |
| V | animation | toggle **vertical symmetry** (bit 7 of `$0DF6`, default ON) then restart | $0F2D |
| F1 / F3 / F5 | animation | decrement colour #1 / #2 / #3 (`$0DEB/$0DEC/$0DED`), wrap 0→15 (so cycles 15…1), repaint whole screen (`JSR $10C4`); no restart | $0EC5–$0EDC |
| F7 | animation | toggle random-colours mode (`$0E03` bit 7, default ON), no restart | $0EE2 |
| 0–9 | animation | tail length: `$0DEE = 8·d + 7` → ring of `8d+8` line segments (d=0: 8 … d=9: 80), default `$1F` = 32 lines; then restart (clear) | $0F4D |
Defaults at power-up: colours #1,#2,#3 = 2 (red), 11 (dark grey), 4 (purple); max-increment mask 3 (⇒ speeds 1–4), min increment 1; tail 32; H and V symmetry ON; random colours ON.
Settings persist across STOP→title→SPACE (variables are not re-initialised; the saved image values apply only on first run).

## 4. What the `$0DEB–$0E05` variables are (VERIFIED by use)
| Addr | Init | Use |
|---|---|---|
| $0DEB/$0DEC/$0DED | $02/$0B/$04 | colour #1 (screen-RAM hi nibble = pixel %01), #2 (lo nibble = %10), #3 (colour RAM = %11) |
| $0DEE | $1F | ring last index (tail length − 1) |
| $0DEF | $03 | max-increment mask (31/15/7/3) |
| $0DF0 | $01 | min increment (1 or 2) |
| $0DF1..$0DF4 | $0A,$05,$32,$50 | start values: x1=10, y1=5, x2=50, y2=80 (copied to ring slot 0 at SPACE) |
| $0DF5/$0DF6 | $80/$AB | H-symmetry / V-symmetry flags (bit 7) |
| $0DF7 | – | scratch (V-pass counter) |
| $0DF8/$0DF9 | $18/$19 | ring index of oldest slot / previous newest slot |
| $0DFA..$0DFD | – | velocities vx1, vy1, vx2, vy2 (signed 8-bit) |
| $0DFE..$0E01 | – | scratch copy of current segment x1,y1,x2,y2 |
| $0E02 | $01 | current line colour slot 1..3 |
| $0E03 | $80 | bit 7 = random-colours mode |
| $0E04 | $80 | bit 7 = XOR-draw (set) vs SET (erase) mode flag passed to plot |
| $0E05 | $91 | next song command |
The `$0FB..FC` pair is the title-text pointer ($1141).

## 5. Exit / cleanup (VERIFIED)
Only exit = STOP on the title screen (`RTS` from the `SYS`). It does not uninstall the music IRQ hook (`$0314/5` stay `$02E7`; the player idles after the stop command) and does not call the player's `v=0` uninstall.
