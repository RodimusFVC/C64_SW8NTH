# Swinth remake: transcription and 8-SID drafts (overnight, 2026-11-07)

> **Closeout 2026-11-11:** current state, layout and open items: `../../README.md` (project handoff).
> Paths below are historical. Moves: `build_reu/` -> `re/build/`; `swinth_8sid_reu.d64` -> `re/build/sw8nth.d64`
> (renamed Sw8nth); `swinth_fixed.prg` -> `release/swinth_fixed_2026-11-07/`; `Jumpman.sid`, `The Tuneful Eight/`,
> `Original Songs/`, `swinth.prg` -> `sources/`; `swinth_8sid_test.prg` deleted (= `re/c64u/ref/v2_pre_reu.prg`);
> backup copies (`*_pre_*`) packed into `re/archive/backups_2026-11-11.tar.gz`; preview renders deleted (regenerate with arrange.py).


Goal (from `../DECISIONS.md`): enhance **Synth Sample's** adaptation. Its notes, key, tempo and structure stay as they are, and the extra voices are added on top.

## Listen first

All files are in `renders/`, as stereo 44.1 kHz WAVs:

| Song | Original (3 voices) | 8-SID draft |
|---|---|---|
| 8 Canon | `08_canon_original.wav` | `08_canon_8sid_draft.wav` |
| 6 Clockwork Orange | `06_clockwork_orange_original.wav` | `06_clockwork_orange_8sid_draft.wav` |
| 4 Tubular Bells | `04_tubular_bells_original.wav` | `04_tubular_bells_8sid_draft.wav` |

**Start by comparing `*_original.wav` with VICE.** The renderer (`tools/sidsynth.py`) is my own rough SID model: oscillators, envelopes, filter, and 60 ticks/s like the original. It is not cycle-exact. If the original render sounds badly off next to VICE, judge the drafts with that in mind: the instrument sounds are only placeholders, and what matters is the notes and parts. The original render plays the **real player's register output** from the fixed data, so its notes and timing are exact.

MIDI of every part, original and new, on separate tracks, is in `midi/*_8sid_draft.mid`, for viewing in MuseScore or a DAW.

## What each draft keeps and adds

The three original voices are always **verbatim**. Every new part is derived from Synth Sample's own notes or from the score's harmony.

### 8 Canon: 9 voices (3 SIDs)

**How it maps to the score** (checked in score bars 8–14):
- Pachelbel's canon is strict: Violin II plays Violin I's line 2 bars later, and Violin III plays it 4 bars later.
- Synth Sample's melody (voice 3) is a **medley of 2-bar sections of Violin I** placed back to back (score bars 3–4, 7–8, 11–12, then later sections), over 16 bars of the ground bass.

**Added parts:**
- **Violin II and III:** Synth Sample's own melody, delayed by 2 and 4 bars, exactly as Pachelbel does it. Every 2-bar section fits the same ground, so it stays in harmony. Both resolve onto the final chord.
- **Cello:** the ground bass an octave lower.
- **Cembalo:** a soft harpsichord chord on every beat (D A Bm F#m G D G A), as in the score.

**Synth Sample's departures from the score** (read by eye from the 16th-note groups in the scan, so treat as likely, not certain), which we keep: the 16th-note bar (score bar 11) starts on F#5 where the score has D5, and ends A4 F#4 A4 B4 where the score has C#5 F#5 A5 B5. Part of the next bar is an octave lower.

### 6 Clockwork Orange: 8 voices (3 SIDs)

**How it maps to the score:**
- The score is 20 bars with first and second endings. Played through, that's bars 1–20, then 1–18, then the 2nd ending (19–20) and coda (21–24): **44 bars of 6/8**. Synth Sample's version is exactly that length.
- Its three voices are the score's three layers: melody, broken 8th-note chords and bass.

**Verified:** 69 of 71 Synth Sample bass notes are tones of the score's chord symbol at that point. The two exceptions are bar 2 and its repeat, where the arranger plays E♭ under F minor; the score has C.

**Added parts:**
- **String pad:** 3 voices following the score's chord symbols.
- **Sub-bass:** the bass an octave down.
- **Melody double:** the melody an octave up, on a soft triangle wave.

### 4 Tubular Bells: 7 voices (3 SIDs)

**How it maps to the score:**
- The whole piece is the riff (E A E B E G A E C E D E B C…).
- For the first two cycles, Synth Sample puts the alternating E's on voice 2. After that, voice 1 plays the full riff, voice 3 adds a delayed echo of the melody notes, and voice 2 becomes the bass.
- The score's left hand holds two-note chords (A+C, G+B, F+A, D+A, C+G…), which are diatonic A-minor chords on the same roots as Synth Sample's bass.

**Added parts:**
- **Organ pad:** 3 voices. The chord changes only on held bass notes, so Am/G alternate, then later Am, G, F, Em, Dm.
- **Glockenspiel:** the riff an octave up, entering with the bass.
- The master-volume ramp in the original is applied to the new parts as well.

## Decisions for you

1. **Overall approach:** are these the right kinds of additions? Or should we lean more on the real recordings' parts? For example, Tubular Bells on the record adds bass guitar, organ and eventually the bells.
2. **Canon:** keep Synth Sample's departures from Pachelbel in the melody, or correct them to the score? "True to Synth Sample" says keep them.
3. **Voice budget:** the drafts use 7–9 voices out of 24, leaving room for stereo doubling, detuned layers and per-SID filters. Do you want them fuller, or is this about right?
4. **Sounds:** waveforms and envelopes are first guesses (saw strings, narrow-pulse harpsichord, triangle glockenspiel). Real tuning happens on the C64 Ultimate's SIDs.

## Song 1 (Stationary Ark) status

- The recording is transcribed: `01_stationary_ark/`, 1242 notes from basic-pitch.
- The best key fit is **recording + 6 semitones**, which puts it into Synth Sample's C major / A minor.
- **Not done:** mapping the recording's sections onto Synth Sample's timeline. The 1984 version changed the tempo and structure, so this needs melody alignment.

I left it alone overnight to finish the three scored songs.

## Files

| Path | What |
|---|---|
| `../fixed/songs/*.csv\|txt` | **Corrected** note lists for all 9 songs, decoded from `swinth_fixed.prg` data by the real player in the emulator. Only songs 2, 8 and 9 differ from `../out/songs/`, which still has Swinth's bad bytes. `../fixed/songs/summary.json` covers only songs 2, 8 and 9. |
| `scores/` | Rendered score pages and crops. Clockwork page 2 was scanned upside down; the rotated copy is `clockwork-2r.png`. |
| `tools/sidsynth.py` | Multi-SID renderer for register streams (numba). |
| `tools/arrange.py` | Builds the drafts: `venv/bin/python tools/arrange.py canon\|clockwork\|tubular\|all`. All chord maps, instruments and levels are in here. |
| `renders/*_report.json` | Per-song part list, mapping notes and checks. |

**Not verified:** none of the renders has been heard by anyone. They were checked by numbers only: pitch (Canon melody F#5 = 740 Hz), no clipping, part levels 10–23 dB under the originals, and the bass/chord fit for Clockwork Orange.
