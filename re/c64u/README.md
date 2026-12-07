# Swinth 8-SID build

> **Closeout 2026-11-11:** current state, layout and open items: `../../README.md` (project handoff).
> Paths below are historical. Moves: `build_reu/` -> `re/build/`; `swinth_8sid_reu.d64` -> `re/build/sw8nth.d64`
> (renamed Sw8nth); `swinth_fixed.prg` -> `release/swinth_fixed_2026-11-07/`; `Jumpman.sid`, `The Tuneful Eight/`,
> `Original Songs/`, `swinth.prg` -> `sources/`; `swinth_8sid_test.prg` deleted (= `re/c64u/ref/v2_pre_reu.prg`);
> backup copies (`*_pre_*`) packed into `re/archive/backups_2026-11-11.tar.gz`; preview renders deleted (regenerate with arrange.py).

- **v6 screens (2026-12-06):** startup / keys (title) / credits screens in the C64 Ultimate menu style (`xscreens.py` data +
  model, `xscreen.s`); C = credits (title and play); drive error channel read after the last LOAD (LED stops blinking).
- **v6 PAL/NTSC (2026-12-06):** video standard detected at startup (`paldetect`: NTSC / PAL / PAL-N), first line of the
  detection screen. PAL: every SID frequency x (1 + 39/1024) = NTSC pitch (Synth Sample, extra voices, jingles); **T** toggles it
  (PAL only). NTSC / PAL-N unchanged. verify check N. Details: `../DECISIONS.md` 2026-12-06.
- **Renamed Sw8nth (2026-11-11):** disk `../../sw8nth.d64`, launcher `../../run_sw8nth_vice.sh`; release copy in `../../Final Version/`.
- **REU size (2026-11-11):** 1 MB recommended. The loader takes at most 99 songs and a song file is at most $1FF0 bytes, so 99 × 8 KB = 792 KB always fits. The 13 songs on the disk now total ~40 KB, so 128 KB is enough for them. VICE: `../../run_8sid_reu_vice.sh` (NTSC, 8 SIDs at The Tuneful Eight's addresses, 1 MB REU, true drive; extra VICE options pass through).

## v5: startup and song numbering (2026-11-08). Current build: `../../swinth_8sid_reu.d64`
- **Disk:** `SWINTH` plus `SONG-01`..`SONG-10`, with no gaps. 02, 03 and 05 are 1-block placeholders (Synth Sample's own song); 10 is Buckaroo (always solo).
- **Startup** (`xintro.s`):
  - 8-SID check (voice 3 OSC3 readback, all bases distinct). Not found: plain Swinth.
  - Jumpman clip 23, then the REU check and size probe (none: plain Swinth), then clip 5.
  - Loads SONG-01.. one line each, with clip 16 per song. Stops at the first missing file, when the REU is full, or at 99.
- **Jingles:** register streams recorded from Jumpman.sid at build time (`xjingle.py`), widened on the fly: chip 1 an octave up, chip 2 an octave down, chip 3 a stereo chorus.
- **Keys:** 01–99 pick a song (border white while waiting for the second digit, 3 s); + / - set the tail length. Play order 1..max(9, songs).
- **Verified:**
  - `verify.py` ALL PASS: A–G as before, plus H jingle == model, I no-8-SID fallback, J/K REU probe + loader, L order, M keys.
  - VICE 3.10, all three paths: 8 SIDs + REU (FOUND / 512K / 10 SONGS LOADED); 8 SIDs, no REU; 1 SID.
  - VICE SID readback needs a real sound device: with `-sounddev dummy` the SIDs aren't emulated and the probe reads nothing.
- Backups of the files before v5: `*_v4_pre_intro.*`. Old song file names: `../../build_reu/v4_old_names/`.


## v3: REU layout (2026-11-07). Current build: `../../swinth_8sid_reu.d64`
- **Disk:** `SWINTH` (main program) plus `SONG1`, `SONG4`, `SONG6`, `SONG7`, `SONG8`, `SONG9`, one file per song that has new parts. Build output: `../../build_reu/`.
- **Startup** (`xinit`, hooked in at $0E06 before the relocator):
  - If an REU is present, load `SONG1`–`SONG9`, whichever exist, to $A000.
  - Stash each one into the REU back to back and record it in a directory.
  - No REU, or no files: plays exactly like the original Swinth.
- **Song change:** fetch that song's block from the REU to $E000 (RAM under the KERNAL) with DMA, then play as before. Song files are built for $E000.
- **Main program** now ends at $580F, freeing about 14 KB of main memory.
- **Verified:**
  - `verify.py` (emulator with REU DMA and KERNAL LOAD traps): ALL PASS. New check F: identical, write for write on all 8 SIDs, to the single-PRG build the user heard (`ref/v2_pre_reu.prg`).
  - VICE 3.10 with an REU, booting from the D64 with true drive emulation: loads and plays, and Canon's new parts are present.
- **Load time:** about 40 s for the 14 KB of song files at stock 1541 speed (KERNAL LOAD). Options: compress the song files; JiffyDOS; the Ultimate's REU preload; or the Ultimate Command Interface for fast file reads (to research).
- `../../swinth_8sid_test.prg` is still the last single-PRG build (= `ref/v2_pre_reu.prg`).


**v1** (songs 4, 6, 8) was validated on real hardware and is frozen in `../../release/v1_2026-11-07_hw_validated/`. This folder is **v2, in progress**:
- **Songs 1, 7 and 9** are added: Stationary Ark, Oxygène 2, Enola Gay.
- **INST may also appear mid-stream**, emitted when a note carries its own instrument. Existing songs encode exactly as before.
- **Memory:** the build ends at $8E16, about 490 bytes below the player at $9000. See "Memory plan" below.
- **COPY op (06):** data compression. Songs 4, 6 and 8 went from 8,757 to 4,320 bytes with identical output.
- **Check E in `verify.py`:** every SID write must match v1 outside deliberately changed songs.
  - The only allowed differences are no-op re-releases: when a later song starts, the player sends gate-off again to song 1's already-silent voices, writing the value the register already holds.
  - It's counted in the output: 24 in the chain run.

`../../swinth_8sid_test.prg`, built from `../../swinth_fixed.prg` by `build.py`. Launch in VICE with `../../run_8sid_vice.sh`.

## What it does
- **Songs 1, 4, 6, 7, 8 and 9** get the new parts from `../transcribe/tools/arrange.py`. All other songs are unchanged.
- **Synth Sample's own player and song data are untouched.** Its SID writes go to SID 1 ($D400) and, through 28 one-instruction patches (`STA $D4xx` → `JSR` mirror), to SID 1's right twin.
- **A second player** (`xplayer.s`) plays the new parts on extra chips. It hooks into the same 60 Hz tick after Synth Sample's player. Each extra chip also has a left and right twin.
- **Levels:** real SIDs have no per-voice volume, so each extra chip's master volume sets its level:
  - Canon: strings 7, cembalo 4
  - Clockwork: pad 5, sub-bass 10, melody double 5
  - Tubular: pad and glock 5, both following Synth Sample's volume ramp
- **Song changes:** SPACE, STOP and the end of a song release every extra voice.

## SID map
This is The Tuneful Eight's layout. On the C64 Ultimate, load `../../The Tuneful Eight/RunMeFirst.cfg` first. It maps UltiSID 1 to $D400 and UltiSID 2 to $D420, uses range split 1/4 on A7 and A8 (4 SIDs per UltiSID), and pans UltiSID 1 left ("Left 2") and UltiSID 2 right ("Right 2"). The SID sockets are unmapped.

The demo's own player writes exactly these 8 bases. It runs four 6-voice copies, each with voices 0–2 at the base and voices 3–5 at base + $20, and the copies are $80 apart. I checked this in the unpacked code.

| Logical chip | Left (UltiSID 1) | Right (UltiSID 2) |
|---|---|---|
| 0 Synth Sample | $D400 | $D420 |
| 1 | $D480 | $D4A0 |
| 2 | $D500 | $D520 |
| 3 (Clockwork only) | $D580 | $D5A0 |

The map is set in `build.py` (`SIDS_L` / `SIDS_R`). The earlier placeholder map is kept there, commented out.

## Memory and patches
- **New code and data:** $50B8–$784E, appended to the PRG. This is free RAM at runtime.
- **Relocator:** patched to use fixed source addresses ($1358 and $1378) instead of "end of program minus constant", so appending data doesn't move them.
- **Hooks:** stub $02E4 → `xentry`; player $91CD (tick exit) → `xtickexit`.
- `build.py` asserts every original byte before patching it.

## Verification (2026-11-07)
- **`verify.py` (6502 emulator):** ALL PASS. Two sessions: the full chain, plus SPACE pressed mid-song in 4, 6 and 8.
  - SID 1's writes are identical to `swinth_fixed.prg` (337,159 writes, same order) and so are its right twin's.
  - Every extra chip's left twin matches its right twin.
  - Every extra chip matches `xdata.XRef` exactly. The `*_prg_preview.wav` renders come from `XRef`, so the previews are what the PRG plays.
- **VICE 3.10:** 8 SIDs, NTSC, headless, with the Tuneful Eight map.
  - The program runs and the graphics draw.
  - In Canon, the extra parts are audible: about 12% of the signal energy, at the cello and cembalo pitches. My renderer gives 7%.
- **Not yet:** a human listen, and real C64 Ultimate hardware.

## Changes to the drafts in this build
- **Vibrato** is now the player's own: a 5 Hz triangle, depth `F>>shift` (about 7–14 cents). The old drafts used a per-tick sine.
- **Levels** are chip volumes rather than per-part mix gains.
- **Canon:** the final cembalo chord was doubled at the last downbeat; fixed.
- **Files:** the old `*_8sid_draft.wav` files are kept. `arrange_v1_overnight.py` is the overnight version of the script.

## Memory plan for songs 2, 3 and 5 (not done)
- **The constraint:** the PRG can't grow past about $9F00. BASIC's `X=RND(0)` needs the end of the program to stay below the top of BASIC memory ($A000). The relocator also overwrites $9000–$CFFF at startup.
- **Plan:**
  - Append the next data up to about $9F00 (about 4 KB more).
  - Hook the relocator call (`$0E06 JSR $1301`) so a small init first copies that block to the RAM under the KERNAL at $E000. Writes go to RAM even with the ROM switched in. Then it runs the relocator.
  - The player reads song data only on the music interrupt and command paths, and the stub already switches the ROMs out there ($01 = $35).
  - Stay below $FFFA, which the player writes itself.
- **Estimate:** songs 2, 3 and 5 are about 5 minutes of music, roughly 4 KB compressed. It fits, but only just. The REU remains the fallback, and would also give Swish room.
