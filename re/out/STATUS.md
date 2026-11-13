# STATUS — all phases done

## Phases
- [x] Phase 1 — `01_memory_map.md` (+ `swinth_b.info`, `swinth_a.info`, `player.info`, `stub.info`, `ss_a.info`; `player.bin`, `songs.bin`, `stub.bin`, `ss.bin`)
- [x] Phase 2 — `02_player.md` (+ tools/emu6502.py, run_player.py, run_all.py, unpack_ss.py; `freq_table.txt`; `raw/*.sidlog`)
- [x] Phase 3 — `03_songs.md`, `songs/NN_*.txt|csv`, `songs/summary.json` (+ tools/decode_songs.py, gen_songs_md.py, diffbytes.py, variant_check.py)
- [x] Phase 4 — `04_behaviour.md`
- [x] Phase 5 — `05_swish.md` (+ tools/run_swish.py for step-rate)
- [x] `SUMMARY.md`

## Key corrections to brief
- Image is $0801–$50B7 (not $52B7). `SYS 3560`=`JMP $0E06`; first instruction at $0E06 is `JSR $1301` (relocator), NOT `LDA #$0A`.
- Player at $9000 = Synth Sample's $E000 player; song data $A000–$CD3A; stub $02DA.
- "Swish spline" is a Qix-style bouncing-segment ribbon, not a spline.

## Open questions
1. Title text: `$00` at $116A truncates the title to "SWINTH" by the code (menu never printed). Needs VICE/hardware look (I did not run an emulator). Literal vs intended = user decision.
2. Five song-data differences vs Synth Sample (03_songs.md): two look like errors in Swinth (song 8 tick 3725 B7 vs B5; song 9 A3+40c vs A#3). Which to use needs score/ear check.
3. Poly semantics proven only for song 1; cmd $0F and uninstall unused.
4. Step rate ~25–30/s estimated with approximate cycle model; no frame sync in original.
5. swish.o original algorithm not diffed function-by-function.
6. BASIC syntax-error-on-exit consequence is inferred, not run.

## Notes on method
- Time-box rule: no question exceeded ~6 tool calls except the harness start-address slip in run_swish.py (fixed).
- Everything marked VERIFIED was read from disassembly or measured by running the original code in tools/emu6502.py; INFERRED items are labelled in-text.
