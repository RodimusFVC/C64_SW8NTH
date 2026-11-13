# Phase 1 — Swinth memory map

**Correction to brief:** swinth.bin is `$0801–$50B7` (18615 bytes; `$0801+18615 = $50B8`). It is NOT `$52B7`. VERIFIED (arithmetic + `$2D` use in the relocator at $1301, see below).

Files: `swinth_b.info` (main image, entries traced), `player.info` + `player.bin` (relocated player, base $9000), `stub.info`/`stub.bin` (base $02DA), `songs.bin` (song data slice, base $A000). Tools: `tools/trace.py` (tracer), `tools/unpack_ss.py` (Synth Sample unpacker/compare), `tools/cmpswish.py`.

## Image layout (file addresses, as loaded at $0801)

| Range | Size | What | Evidence |
|---|---|---|---|
| $0801–$0943 | 323 | BASIC: 5 lines all numbered 0 (`0 X=RND(0):SYS3560:"…` then credit-text lines; chain $0801→$084D→$0879→$08C4→$08F1→$0942→0). BASIC end = $0944. | VERIFIED (link walk) |
| $0944–$094F | 12 | zero fill | VERIFIED |
| $0950–$096D | 30 | 10 × `JMP` jump table into Swish "hires" routines (entries $0950,$0953,$0956,$0959,$095C,$095F,$0962,$0965,$0968,$096B) | VERIFIED |
| $0950–$0DE7 | 1176 | **hires.o** (Swish's bitmap/BASIC-wedge package), relocated from $C000 → $0950 (shift $B6B0). Includes CHRGET wedge (`JSR $0073`/`JMP $0079` at $09FC–$0A29, letters E,T,C,G,H,M,X,P command table at $0A2D), plot/line/fill internals. Swinth only uses the JMP-table entries. | VERIFIED: relocation-normalised compare vs `hires.o.prg`: only 20 unexplained bytes (see below) |
| $0DE8–$0DEA | 3 | `JMP $0E06` (SYS 3560 entry) | VERIFIED |
| $0DEB–$0E05 | 27 | Variables (see Phase 4 table) | VERIFIED |
| $0E06–$1140 | 827 | Swinth main code (auto-run, key handler, spline-ish animation, symmetry draw) | VERIFIED (traced) |
| $1141–$12FF | 447 | Title/menu text (PETSCII, 0-terminated at first `00`) | VERIFIED |
| $1301–$1350 | 80 | One-shot relocator (`JSR $1301` at $0E06; it overwrites that JSR with 3×`NOP` so it runs once) | VERIFIED |
| $1351–$1357 | 7 | zero padding (not copied) | VERIFIED |
| $1358–$1377 | 32 | **IRQ/command stub** → copied to $02DA–$02F9 | VERIFIED |
| $1378–$2377 | 4096 | **Player block** → copied to $9000–$9FFF. Code $9000–$9A9B, tables $9A9C–$9B8C, code $9B8D–$9D80, zero $9D81–$9FFF | VERIFIED (tracer) |
| $2378–$50B2 | 11579 | **Song data** (`$2D3B` bytes) → lives at $A000–$CD3A (pointer at $9B8B/$9B8C = $A000) | VERIFIED |
| $50B3–$50B7 | 5 | zero padding | VERIFIED |

## Relocation (VERIFIED, relocator at $1301)
`$2D/$2E` = end of loaded program (= $50B8 after LOAD).
1. `$FB/$FC = $2D/$2E − $3D60 = $1358`, copy **32 bytes** → `$02DA..$02F9` (loop $1323). Then self-modify: `$0E06..$0E08 = $EA $EA $EA` (NOP out the `JSR $1301`).
2. `$FB/$FC = $2D/$2E − $3D40 = $1378`, `$FD/$FE = $9000`; copy **16 pages ($4000 bytes)** until `$FE == $D0` (loop $133F) → `$9000..$CFFF`. Source thus runs to $5377, i.e. $2C0 bytes past the image (reads whatever lies above program end; harmless garbage in $CD3B–$CFFF — INFERRED unused).
Net: player $9000–$9FFF, songs $A000–$CD3A.
No KERNAL/BASIC ROM banking needed at $9000–$CFFF (RAM; $A000–$BFFF is BASIC ROM region but only when read via CPU with LORAM=1 — the player/IRQ stub clears bit 1 of $01 during player execution, see Phase 2).

## Comparison with originals
### Player vs Synth Sample — **byte-identical after relocation** (VERIFIED, `tools/unpack_ss.py`)
Synth Sample stores the player as a packed stream at $3935–$49FD (RLE-ish: `nn`≠0 literal; `00 00` literal 0; `00 80+k` = base-hi-byte + k relocation marker; `00 01..7F` end) which its BASIC-called installer (CLC at $4B20) unpacks to $E000 and copies the song data ($0BFA–$3934, $2D3B bytes) to $A000. Swinth = the *already unpacked* image with base hi byte $90 instead of $E0. Emulating the unpack with base $90 reproduces Swinth's $9000 block exactly except **$9B8B/$9B8C** (Synth: `02 00`, Swinth: `00 A0`) which is just the installer's own patch of the song-data pointer to $A000 (Synth patches it at install time: header bytes `00 A0`). So the player logic is unchanged; only the run address ($E000→$9000; stub `JMP $E000`→`JMP $9000`) differs.
Unpacked length $0D81 ($9000–$9D80); rest of block zero.

### Song data vs Synth Sample — **identical except 5 bytes** (VERIFIED)
`$0BFA–$3934` (Synth) ↔ `$2378–$50B2` (Swinth), both $2D3B bytes; differing bytes (runtime address, Synth→Swinth):
| Addr | Synth | Swinth |
|---|---|---|
| $A544 | 4C | 48 |
| $C406 | 08 | 48 |
| $C8FB | 3F | FF |
| $CB72 | EF | 6D |
| $CBF2 | 4E | 4D |
Meaning unknown until the data format is decoded (Phase 3); may be Swinth edits or Synth Sample's own later fixes. **Open question** — flagged in STATUS.

### Swish code
- **hires.o**: relocated copy at $0950–$0DE7. Relocation-normalised diff leaves 20 unexplained bytes: +$01E..$029 (BASIC-wedge/work variables, runtime state bytes: orig `F0 03 00 FF …` vs Swinth `2B 04 00 55 91 00 84 20 35 FF FF AA` — i.e. stale runtime state captured at save time), +$04D/$052/$057/$05C/$061/$066 (single address bytes in the wedge text/vector area, lo/hi mismatch), +$42B..$42E (`80 40 20 10` → `C0 30 0C 03` — bit-mask table changed; likely the multicolor-vs-hires pixel mask table: Swinth uses `$C0,$30,$0C,$03` = **multicolor** masks, Swish used hires masks), +$43A (`04`→`00`). Lower-case→upper-case text conversion (copyright string) also differs. So **Swinth runs the bitmap in multicolor mode** — INFERRED from mask table; confirm in Phase 5.
- **swish.o ($1000, 1034 B)**: NOT a plain relocation. Swinth's main code at $0E06 is a rewrite built from the same skeleton (same key-handler layout, `$62 AND`-random routine, plot-both-halves symmetry routine, tail ring buffers at $1800/$1850/$18A0/$18F0), with: new vars block at $0DEB, music-command hooks (`$02DB`/`JSR $02DA`), new keys (SPACE = next song, STOP exit), $0310 random routine, text different (title SWINTH). Original swish.o: `JMP $101C` entry at $1000, `SYS 4096`. Bulk differences are address renumbering so a byte diff isn't meaningful; function-level comparison is in `05_swish.md`.

## Runtime memory map (after the relocator runs)
| Range | Use |
|---|---|
| $02DA–$02F9 | stub (cmd byte at $02DB = operand of `LDX #`) |
| $0314/$0315 | IRQ vector → $02E7 (set by player init, see Phase 2) |
| $0310–$0312 | KERNAL USR jump vector (`JMP ($0311)`). Main calls `JSR $0310; LDA $62` as its **random-number routine**. VERIFIED: hires setup `$099C` (reached via jump-table `$0956`, called from `$1128`) stores `$0311/$0312 = $0D8F`, a copy of the BASIC RND seed-advance routine (multiplies seed `$8B–$8F`, ends `JMP $B8D7`); `$62` = FAC1 mantissa MSB = the random byte. Seed comes from BASIC's `X=RND(0)` (CIA-timer based). $099C also hooks `$0300/$0301` (error vector→$09BB) and `$0308/$0309` (execute vector→$09FC wedge). Restore routine = `$09C1`/jump `$0953`. |
| $1800–$18FF | 4 tail ring buffers ($1800 x-lo,$1850,$18A0,$18F0) used by main |
| $9000–$9D80 | player; $9A9C–$9B8C player tables/state |
| $A000–$CD3A | song data |
