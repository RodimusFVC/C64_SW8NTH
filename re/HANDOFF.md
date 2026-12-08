# Sw8nth: project handoff

**Sw8nth** ("Swinth for 8 SIDs") is a remake of the 1985 C64 program *Swinth* (Synth Sample's songs plus
Swish's graphics) for the C64 Ultimate with 8 SIDs (The Tuneful Eight's layout) and an REU.
- Synth Sample's original 3 voices play verbatim on SID pair 0.
- Up to 9 new voices play on pairs 1-3, in stereo.
- New songs 10-13, an open song-file format, a loader with jingles, and Swish display extras.

Closed out on 2026-11-11; **version 1.1 released 2026-12-07** (PAL/NTSC, new screens, drive light fix), **1.2 the same day** (SONGS screen + TITLES, steady meters, 8-SID check sets volumes first). **The release is `Final Version/`**; its README is the user-facing documentation
(credits, song list, keys, startup behaviour, and the song-file format with a tested example).
This file is the developer handoff (moved here from the root README on 2026-11-12; the root README is now
the visitors' page). All paths are relative to the repository root. Full decision history: `re/DECISIONS.md`.


## Layout

```text
Swinth/
├── README.md                  visitors' page (this handoff is re/HANDOFF.md)
├── Final Version/             the release: sw8nth.d64, swinth_fixed.prg, RunMeFirst.cfg, run_sw8nth_vice.sh/.bat, README.md
├── release/                   read-only snapshots
│   ├── v1_2026-11-07_hw_validated/   first 8-SID build, hardware-validated (verify check E)
│   ├── v1.0_2026-11-11/             release 1.0 (sw8nth.d64 md5 a244d59c..., Sw8nth.zip)
│   ├── v1.1_2026-12-07/             release 1.1 (sw8nth.d64 md5 93f77b8b..., Sw8nth.zip, README.md)
│   ├── v1.2_2026-12-07/             release 1.2 (sw8nth.d64 md5 0c1c44e4..., Sw8nth.zip, README.md)
│   └── swinth_fixed_2026-11-07/      the original Swinth with 4 damaged song bytes restored: its own
│                                     deliverable, the base build.py patches, and verify's check A reference
├── sources/                   original inputs, never edited
│   ├── swinth.prg             Swinth as distributed
│   ├── SYNTH_SAMPLE.T64       Synth Sample (1984)
│   ├── swish.d64              Swish (1985)
│   ├── Jumpman.sid            source of the loader jingles
│   ├── The Tuneful Eight/     8-SID config + demo (RunMeFirst.cfg)
│   ├── Original Songs/        recordings, MIDIs, scores used for the arrangements
│   └── C64/                   C64 schematics (reference)
└── re/                        all work
    ├── DECISIONS.md           every user decision and verdict, dated (read this first)
    ├── requirements.txt       venv packages (Python 3.14)
    ├── venv/                  Python env: librosa, basic-pitch, mido, pretty_midi, soundfile
    ├── archive/               pre-change backups (backups_*.tar.gz) and the REU diagnostic variants (reu_diag_*.tar.gz)
    ├── build/                 build output: swinth.prg, song-01..13.prg, sw8nth.d64, run_sw8nth_vice.sh
    ├── c64u/                  the C64 program: build + verify
    │   ├── build.py           patches release/swinth_fixed_*/swinth_fixed.prg, assembles xplayer.s etc., writes re/build/
    │   ├── verify.py          6502-emulator regression suite (must print ALL PASS)
    │   ├── xplayer.s          extra-voice player, SID mirror, song-change silence
    │   ├── xintro.s           startup: 8-SID check, REU probe, loader, jingle player
    │   ├── xswish.s           R / G / M display extras, song keys
    │   ├── xscreen.s          startup / keys / credits screens (2026-12-06)
    │   ├── xscreens.py        the screens as data + Python model (-> xscreens.inc)
    │   ├── titles.txt         song titles (one per line) -> make_titles.py -> TITLES on the disk (2026-12-07)
    │   ├── xdata.py           song-file format + Python reference player (previews == C64)
    │   ├── xjingle.py         Jumpman clips -> register streams (clip 16 / 23 retuned)
    │   ├── specs/*.json       one per arranged song (written by arrange.py, read by build.py)
    │   ├── ref/v2_pre_reu.prg single-PRG build the user heard (verify check F)
    │   └── README.md          version history of the C64 side (v1-v5)
    ├── mockups/, screens/     screen mockups and VICE screenshots (local only, .gitignore'd)
    ├── transcribe/            arrangements
    │   ├── tools/arrange.py   one function per song -> specs/<slug>.json + preview WAV + MIDI
    │   ├── tools/sidsynth.py  SID renderer for previews
    │   ├── tools/mog_timemap.py   Memories of Green time map (MIDI -> record)
    │   ├── NN_<song>/         analysis per song (basic-pitch CSVs, alignment data, analysis scripts)
    │   ├── renders/           preview WAVs (emptied at closeout; regenerate with arrange.py)
    │   └── README.md          arrangement notes for songs 4, 6, 8
    ├── fixed/                 Synth Sample songs decoded: songs/*.csv (notes), raw/*.sidlog (SID writes)
    ├── out/                   reverse-engineering spec of Swinth (SUMMARY.md first), disassembly
    ├── input/                 RE inputs (copies of the original PRGs)
    └── tools/                 da65 / ca65 / ld65 (cc65 2.19)
```


## Build, verify, run

From the repository root:

```bash
python3 -m venv re/venv && re/venv/bin/pip install -r re/requirements.txt   # once
P=re/venv/bin/python
$P re/transcribe/tools/arrange.py spiral   # optional: re-arrange one song (needs the sources below; no argument = 6 songs)
$P re/c64u/build.py                 # -> re/build/ (song files + sw8nth.d64)
$P re/c64u/verify.py                # must end with ALL PASS (several minutes)
cp re/build/sw8nth.d64 "Final Version/" && "Final Version/run_sw8nth_vice.sh"   # VICE: NTSC, 8 SIDs, 1 MB REU, true drive
```

**Not in the repository** (rights belong to others; `.gitignore` keeps them out):
- The original programs. Put these two files in `sources/`. `build.py` checks both by md5 and runs
  `re/c64u/prep_originals.py`, which makes `re/prep/swinth_fixed.prg` (the four restored bytes) and
  the player disassembly that the build patches:
  - `sources/swinth.prg`: Swinth as distributed, 18617 bytes, md5 `d7b46e865f15078b4a3a52134365f0d9`
  - `sources/Jumpman.sid`: from HVSC, md5 `1ff0a0b98dfeca12c96d0167628a43d3`
- The recordings, MIDIs and scores used for the arrangements. The arrangements themselves are
  committed (`re/c64u/specs/*.json`), so building does not need them, but re-running `arrange.py` does.
  It also needs `re/fixed/songs/` and `re/fixed/raw/`, which `re/fixed/tools/` regenerates from the original.
- The disassemblies of the original programs (`re/out/*.s`, `*.bin`). The write-up in `re/out/*.md` and
  the da65 info files are committed.
- The frozen reference builds behind verify checks E and F (`release/`, `re/c64u/ref/*.prg`). Without
  them verify skips E and F and says so on its last line.
- Build tools: cc65 2.19 (`ca65`, `ld65`, `da65`) and VICE's `c1541`, found on PATH (or in `re/tools/`,
  or via `$C1541`).
  A local `re/tools/ca65` also needs `re/tools/asminc/` (from the cc65 2.19 source; build.py sets `CA65_INC`).

To release: copy `re/build/sw8nth.d64` to `Final Version/`.

## Releasing (GitHub)

The repository holds the source and the manuals; the disk and zip go up as files on a GitHub Release
(`.gitignore` keeps `Final Version/*.d64` / `*.zip` out on purpose). The user runs git; these are the steps.

1. Copy `re/build/sw8nth.d64` to `Final Version/`, update the manual's "Versions" section and
   `xscreens.VERSION`, rebuild `Final Version/Sw8nth.zip`, snapshot the files in `release/vX.Y_date/`.
2. Commit and push the source: `git add -A`, `git commit`, `git push`.
3. **One tag per version, never reused** (`v1.0`, `v1.1`, ...). Tag the commit just pushed and push the tag:
   ```
   git tag vX.Y
   git push origin vX.Y
   ```
4. On GitHub: "Draft a new release", **pick the existing tag** from the list (typing a new name makes GitHub
   create it on the latest commit), attach `Sw8nth.zip` and `sw8nth.d64`, tick "Set as the latest release".

**Fixing a tag that is on the wrong commit: move it, never delete it.** Deleting a tag turns its release
into a draft (2026-12-07: a release was lost that way). The release's "Source code" downloads are built
from the tag's commit, so moving the tag fixes them:
```
git show -s --format="%h %ad %s" --date=short vX.Y     # which commit the tag is on
git tag -f vX.Y <commit-hash>
git push -f origin vX.Y
```
Undo a commit that is not pushed yet, keeping the files: `git reset HEAD~1` (never `--hard`: it throws away
the working changes). Tags: `v1.0` = the 2026-11-12 commit, `v1.1` = the 2026-12-07 commit, `v1.2` = the commit of the 1.2 release.


**Two deliverables:** Sw8nth (the 8-SID remake) and the fixed original Swinth (`release/swinth_fixed_2026-11-07/`:
4 damaged song bytes restored from Synth Sample; table and evidence in its README). From a clean clone,
`re/c64u/prep_originals.py` makes the same file (same md5) in `re/prep/`; the table is in its header.

**Which arrange.py function makes each song** (build.py `SONGS` maps number -> spec slug):

| # | Slug | Function |
|---|---|---|
| 1 | 01_stationary_ark | `stationary()` |
| 2 | 02_saturdays_in_silezia | `saturdays()` |
| 3 | 03_spiral | `spiral()` |
| 4 | 04_tubular_bells | `tubular()` |
| 5 | 05_magic_shadows | `magic()` |
| 6 | 06_clockwork_orange | `clockwork()` |
| 7 | 07_oxygene_2 | `oxygene()` |
| 8 | 08_canon | `canon()` |
| 9 | 09_enola_gay | `enola()` |
| 10 | 10_buckaroo_banzai_cand | `buckaroo(cand=True)` (plain `buckaroo()` = the previous version) |
| 11 | 11_memories_of_green_retimed | `memories_full(retime=True)` (plain = as performed; `memories()` = the detected version) |
| 12 | 12_blade_runner | `bladerunner()` |
| 13 | 13_labyrinth | `labyrinth()` |

**Adding or changing a song:**
1. Write or edit its function in arrange.py, ending in `finish(...)`. For songs 10+, use `solo=True`.
2. Map the number to the slug in build.py `SONGS`.
3. In verify.py, add it to `SONGS` / `SOLO`. If an original song changes, add it to `V1_SONGS_CHANGED` and
   `REF2_SONGS_CHANGED`.
4. Build, then verify.

The song-file format is documented in `Final Version/README.md` and in `re/c64u/xdata.py` (docstring).


## Rules that held through the project

- **Regression gate:** verify must print ALL PASS.
  - Check E: songs 4, 6 and 8 identical to the hardware-validated v1.
  - Check F: unchanged songs identical to the v2 build the user heard.
  - E and F need the frozen builds, which are not in the repository; a clean clone skips them.
  - A deliberate change goes into the changed-song sets in verify.py; it is never waved through.
- **Synth Sample's 3 voices are never altered.** New parts follow its key, tempo and structure
  (songs 1-9). Recordings, scores and MIDIs only supply harmony, textures and fill.
- **What worked best musically** (Magic Shadows, "absolutely awesome"): keep Synth Sample's harmony and
  timing, and add textures taken from the real recording (pad, the record's repeated chord tone, the
  record's bass register). Measure the recording against the render (band energy, chroma, alignment)
  before guessing.
- **Candidates before swaps:** build a new version alongside (own slug, preview, A/B clip), and swap it
  in only after the user says so.
- No git. Comment, don't delete ("was:" comments). Assert every scripted edit.


## Status at closeout

Done and confirmed by the user:
- **v1:** songs 4, 6 and 8, validated on hardware.
- **Songs 1, 7, 9:** user verdicts in DECISIONS.md.
- **Song 2 (Saturdays in Silezia):** "just enhanced".
- **Song 5 (Magic Shadows):** "absolutely awesome".
- **Buckaroo** candidate: approved after the A/B.
- **Memories of Green:** retimed version approved ("the timing is much better").
- **Real C64U, 2026-11-11:** the final disk runs: 8-SID check, REU detection, loader and playback
  confirmed on hardware (user: "it's running upstairs now").
- **All 13 songs on the real C64U (user, 2026-11-12):** the disk ran for a few hours on hardware; every song has been played.
- **VICE launcher:** fixed so it no longer starts in warp.
- **Version 1.2 on the real C64U (user, 2026-12-07):** "It works great" (SONGS screen, meters, 8-SID check).
- **Version 1.1 on the real C64U (user, 2026-12-07):** PAL and NTSC "both work flawlessly - audio sounds good", the drive "doesn't bang anymore", "Menus also look good". T works during play (the standard is detected once at startup; switching the Ultimate's video mode mid-program is not followed, by the user's choice).

**REU on the C64U (2026-11-11):** not found at first because a fastload cartridge was selected along with
the REU (user setup). With the original check restored and `Cartridge=` in RunMeFirst.cfg, it works on hardware.
Diagnostic detection variants (DMA fallback, register dump) are in `re/archive/reu_diag_2026-11-11.tar.gz`.

**Open:**
1. **`run_sw8nth_vice.bat`:** never run on Windows.

**Known, left alone:**
- Jingle clips 23 and 5 can start a note up to 33 ms late on some SIDs (SID ADSR delay bug). Jumpman
  has the same on one SID. If it sounds inconsistent on hardware, apply the clip 16 treatment
  (`xjingle.tune16_steady`).
- Loading takes about a minute at stock 1541 speed (KERNAL LOAD of 13 files plus jingles). Faster
  options were never researched: JiffyDOS, the Ultimate's REU preload, the Ultimate Command Interface.
- Credit "Michael Boddicker" (Buckaroo Banzai) is unverified. The other credits come from the programs'
  own text, the MIDI files' text, or a web lookup.

**Ideas for later:**
- More Swinth 2 songs (the user mentioned about 10 eventually).
- A recording-based pass on Labyrinth: no recording supplied so far.
