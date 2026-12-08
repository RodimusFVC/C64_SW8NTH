# SW8NTH

**Swinth for 8 SIDs.** A remake of **Swinth**, the 1985 Commodore 64 music-and-graphics toy, for machines
with **8 SIDs and an REU** (the C64 Ultimate / Ultimate 64 with The Tuneful Eight's SID setup, or VICE).

Swinth plays the nine songs of *Synth Sample* while drawing *Swish*'s mirrored ribbon patterns. Sw8nth
keeps all of that: the original three voices of every song play note for note, unchanged, on
the first pair of SIDs. It adds up to nine more voices on the other three pairs, all in stereo. It also
adds four new songs, a few new display options, and an open song format, so you can add your own music.

On a normal C64, or without an REU, it plays the original Swinth (see "What happens at startup").

**Version 1.2** (December 2026): a SONGS screen to pick songs (S), steady SID meters. See "Versions".


## Files

| File | What it is |
|---|---|
| `sw8nth.d64` | The program, all songs and their titles (`SW8NTH`, `SONG-01` .. `SONG-13`, `TITLES`). |
| `RunMeFirst.cfg` | C64 Ultimate settings: 8 SIDs at the right addresses, stereo mixer, REU on at 1 MB, no cartridge. |
| `run_sw8nth_vice.bat` | Starts the disk in VICE on Windows. |
| `run_sw8nth_vice.sh` | Starts the disk in VICE on Linux / macOS. |
| `swinth_fixed.prg` | The original one-SID Swinth with its damaged song bytes repaired (see "Fixed original"). Runs on any C64. |


## How to run it

### C64 Ultimate / Ultimate 64
1. Load `RunMeFirst.cfg` (from the Ultimate menu: select the file, then load it as the configuration).
   It is The Tuneful Eight's configuration with the REU switched on at 1 MB and any cartridge switched
   off (a cartridge using the same I/O area hides the REU).
2. Mount `sw8nth.d64` and run it (Run Disk), or type `LOAD"SW8NTH",8` and `RUN`.
3. **PAL or NTSC, both work.** The music was written on an NTSC C64. On PAL, Sw8nth retunes it to the
   NTSC pitch it was written at (without that, everything plays about 2/3 of a semitone flat). If you
   grew up with that flat European Swinth, press **T** while it plays to switch the correction off and
   on. Choose the video standard before you start: Sw8nth checks it once, at startup.

### VICE (3.x)
- **Windows:** double-click `run_sw8nth_vice.bat`. It finds `x64sc.exe` in the same folder or on
  your PATH. If VICE is somewhere else, open the .bat in Notepad and set `VICE_EXE` to the full path of
  `x64sc.exe`.
- **Linux / macOS:** `./run_sw8nth_vice.sh`. It uses `x64sc` from your PATH. If VICE is somewhere else,
  run it as `X64SC=/path/to/x64sc ./run_sw8nth_vice.sh`.

Both scripts set up NTSC, 8 SIDs at The Tuneful Eight's addresses, a 1 MB REU and true drive emulation.
To try PAL, add `-pal` after the script name.
They also switch off VICE's "autostart warp", which would otherwise race through the loader. Your saved
VICE settings are not changed. Any extra VICE options you add after the script name are passed on.

### REU size
**1 MB is recommended.** The loader takes at most 99 songs, and a song file is at most 8 KB, so 1 MB
always holds everything. The 13 songs on the disk take about 40 KB, so any REU from 128 KB up works for
them.


## Fixed original

`swinth_fixed.prg` is the original 1985 Swinth, byte for byte, except for four song-data bytes that were
damaged in Swinth's copy. They are restored from Synth Sample:

- **Saturdays in Silezia:** a wrong jump in the song data put the second voice on the wrong section
  from about 20 s in.
- **Canon:** one note played two octaves too high (B7 instead of B5).
- **Enola Gay:** one note was 40 cents off pitch (twice), and one note was a tick short.

Canon's longer final note is kept from Swinth on purpose. Sw8nth is built on this program, and when it
doesn't find 8 SIDs and an REU, its music plays exactly like this one. It's a BASIC program: `LOAD` it and `RUN`.


## What happens at startup

The STARTUP screen (styled after the C64 Ultimate's menus) shows each check as it happens:

1. **VIDEO STANDARD:** NTSC, PAL or PAL-N (Drean). On PAL, "MUSIC RETUNED TO NTSC PITCH" below it.
   PAL-N machines run at the NTSC clock, so they play as written.
2. **8 SIDS:** the program checks that all eight SIDs are really there (not mirrors of each other).
   - **Not found:** "PLAYING ORIGINAL SWINTH". You get the original program: Synth Sample's nine songs
     on one SID (retuned on PAL, too). No song files are loaded.
3. A Jumpman jingle plays, spread across all eight SIDs.
4. **REU:** its size is measured and shown.
   - **None:** "PLAYING ORIGINAL SWINTH", as above. On a C64 Ultimate, make sure no cartridge is
     selected along with the REU: a cartridge using the same I/O area hides the REU.
5. Another jingle, then **SONGS:** the song numbers appear one by one as they load (yellow while
   loading, white when in), with a short jingle as each one lands. Loading stops at the first missing
   song number, when the REU is full, or after 99 songs. Then the drive's error channel is read, so its
   light doesn't keep flashing after looking for the song that isn't there.
6. The KEYS screen (the title): press SPACE to start, S to pick a song first, C for the credits.

Songs play one after another: 1, 2, 3 ... up to the last song loaded (at least 9), then back to 1.
Every time the song changes, all eight SIDs are silenced first, so no notes hang over.


## Keys

| Key | Action |
|---|---|
| SPACE | Next song |
| S | **New:** the SONGS screen: all songs with their titles. Cursor up / down to choose, RETURN to play it (the song already playing just carries on), RUN/STOP or S to go back. The music keeps playing; back from the list, the pattern starts fresh. On the title screen, RETURN starts playing with the song chosen. |
| + / - | Longer / shorter tail |
| I | Max step 32 > 16 > 8 > 4 |
| E | Min step 1 <-> 2 |
| H / V | Horizontal / vertical mirror on or off |
| F1 / F3 / F5 | Change colour 1 / 2 / 3 |
| F7 | Random colours on or off |
| R | **New:** colours react to the music |
| G | **New:** colour gradients |
| M | **New:** SID meters (8 sprites = 8 SIDs, 3 bars each = all 24 voices) |
| T | **New:** PAL pitch correction on or off (PAL machines only) |
| C | **New:** credits (3 pages: SPACE next page, RUN/STOP back). While playing, the music goes on; back from the credits, the pattern starts fresh. Also on the title screen. |
| RUN/STOP | Back to the title screen. On the title screen: quit to BASIC. |

In the original Swinth the digit keys changed the tail length. Here + and - do that. (Up to version 1.1
the digits picked songs; the SONGS screen does that now.)


## Song list

Songs 1-9 are Synth Sample's arrangements. Synth Sample's own three voices play unchanged on the first
pair of SIDs, and the new parts play on the other three pairs. Songs 10-13 are new, and use nine voices of
their own.

| # | Song | Original by | Length | What Sw8nth adds |
|---|---|---|---|---|
| 1 | Theme from *The Stationary Ark* | John Mills-Cockell | 5:03 | String pad; a repeated chord tone in 8ths, as on the record; the melody doubled in the record's register. Follows Synth Sample's fade in and out. |
| 2 | Saturdays in Silezia (*Saturdays in Silesia*) | Rational Youth (Tracy Howe, Bill Vorn) | 3:26 | The bass notes Synth Sample leaves out, on its own bass sound, and a drum kit (kick, toms, snare, cymbals). Both taken from Benzo the Great's MIDI re-creation. |
| 3 | *Spiral* (excerpt) | Vangelis | 1:07 | Pad on the chords; the melody re-struck in 16ths; a low F under the drone. |
| 4 | *Tubular Bells* | Mike Oldfield | 2:32 | Organ pad on the score's chords; glockenspiel playing the riff an octave up. |
| 5 | Closing theme from *Magic Shadows* (TVOntario) | Harry Forbes | 0:29 | Pad, the record's repeated chord tone in 8ths, and bass an octave lower where the record has it. |
| 6 | Theme from *A Clockwork Orange* | Wendy Carlos (credited as "Carlos" in Synth Sample) | 1:29 | String pad on the score's chords; sub-bass; the melody an octave up on a soft triangle. |
| 7 | *Oxygène* Part 2 | Jean-Michel Jarre | 3:19 | The score's 3-bar sequence looping underneath; a fifth under every two-note chord; the second synth's countermelody; bass at the score's octave. |
| 8 | *Canon* | Johann Pachelbel | 1:12 | The canon itself: Synth Sample's melody repeated 2 and 4 bars later, as Pachelbel wrote it; cello an octave down; harpsichord chords. |
| 9 | *Enola Gay* | Orchestral Manoeuvres in the Dark | 2:16 | Pad on the chords; the melody doubled an octave up; Synth Sample's intro riff carried on quietly under the verses. |
| 10 | *The Adventures of Buckaroo Banzai* (end credits) | Michael Boddicker | 3:48 | New. Notes from a fan MIDI (sequenced by "relayer"). Tempo, sounds, bass register, drums and the middle section's harmony and figure checked against the soundtrack recording. |
| 11 | *Memories of Green* | Vangelis | 5:03 | New. A piano performance MIDI, re-timed phrase by phrase to Vangelis's recording. Sustain pedal included. |
| 12 | *Blade Runner* (End Titles) | Vangelis | 4:34 | New. From a MIDI, checked against the recording: tempo, the extra instrumental pass before the theme, and the balance. Pitch bends played as tied notes. |
| 13 | End theme from *Labyrinth* (on "Underground") | Trevor Jones, as credited in the MIDI ("Underground" by David Bowie) | 1:15 | New. From Glenn Reynolds's MIDI sequence. |

Lengths are at 60 ticks per second (the same on NTSC and PAL).


## Credits

**The originals this is built on:**
- **Swinth** (1985): combined and modified by **Carl A. Meahl Jr.** [CompuServe 74765,276]
- **Swish** (2-May-85): written by **Glen E. Bredon** [72245,636]. The ribbon graphics.
- **Synth Sample** (24-Jul-84): uploaded to CompuServe by **Jim Winings** [70636,535]. The music
  player and the nine song arrangements; the arranger is not named in the file.
- **Jumpman** (1983, Epyx): music by **Randy Glover**. The loader jingles are short clips of the
  Jumpman tune.
- **The Tuneful Eight** (Evoke 2019): code by **Sokrates of The Tuneful Eight**, with help from andi6510,
  Gideon and markusC64 of The Tuneful Eight. Sw8nth uses their 8-SID layout and their
  `RunMeFirst.cfg`.

**The composers and recordings** are in the song list above.

**MIDI sequences used as note sources:** Benzo the Great (Saturdays in Silezia), relayer (Buckaroo
Banzai), Glenn Reynolds (Labyrinth), and the uncredited sequencers of the Memories of Green and Blade
Runner MIDIs.

**Sw8nth** (2026): RodimusFVC.


## What Sw8nth changes

- **8 SIDs in stereo:** four pairs of SIDs (left and right), at the addresses The Tuneful Eight's
  configuration sets up: left $D400 $D480 $D500 $D580, right $D420 $D4A0 $D520 $D5A0. Synth Sample's own
  three voices play on the first pair. Up to nine new voices play on the other three pairs.
- **Songs in the REU:** the new parts are separate files on the disk, one per song, loaded into the REU
  at startup. The main program is the original Swinth with Synth Sample's player unchanged; a small
  extra player runs the new voices alongside it.
- **Fixes to the original:**
  - Four song bytes that were damaged in Swinth's copy (songs 2, 8 and 9) are restored from Synth
    Sample. Canon keeps Swinth's longer final note.
  - The title screen shows the full key list. In the original, a stray zero byte cut it off after
    "SWINTH".
- **The name:** SW8NTH: Swinth (itself Swish + Synth) with an 8 for the SIDs.
- **New:** songs 10-13, the R / G / M display options, the loader with its jingles, and silencing all
  SIDs between songs.
- **New in 1.1:** PAL / NTSC detection with the PAL pitch correction (T), the STARTUP, KEYS and CREDITS
  screens in the C64 Ultimate's style, and the drive light fix.
- **New in 1.2:** the SONGS screen (S) with song titles from the `TITLES` file, steady SID meters, and a
  wider 8-SID check.


## Versions

- **1.2** (December 2026): S opens the SONGS screen to see all songs and pick one while the music plays
  (it replaces typing two-digit song numbers); titles come from the `TITLES` file on the disk (see
  "Song titles"), and songs 1-9 have their names built in, so plain Swinth has a list too. The SID
  meters no longer flicker (each colour change briefly pointed their sprites at the wrong memory). The
  8-SID check now sets every SID's volume before testing, so setups that keep extra SIDs asleep until
  they are used are detected too.
- **1.1** (December 2026): video standard detected at startup; on PAL every SID frequency is scaled to
  the NTSC pitch (Synth Sample's voices, the new voices and the jingles), T switches it off and on.
  New STARTUP, KEYS (title) and CREDITS screens, drawn in PETSCII in the C64 Ultimate's menu style; C
  shows the credits. The drive's error light no longer keeps flashing after loading. The version number
  is on the screens.
- **1.0** (November 2026): first release.


## Adding your own songs

A song is one file on the disk: a C64 PRG file named `SONG-nn` (`nn` = 01 to 99), loaded into the REU at
startup. To add one:

1. Write the file in the format below.
2. Put it on the disk with the next free number. Songs must be numbered **without gaps**, because the
   loader stops at the first missing number. The disk has `SONG-01` .. `SONG-13`, so the next is
   `SONG-14`.
3. Run the disk. Your song plays in turn after song 13, or pick it on the SONGS screen (S). Give it a
   title in `TITLES` (see "Song titles"); without one it is listed as `SONG 14`.

With VICE's `c1541` tool (any D64 editor works too):

```
c1541 -attach sw8nth.d64 -write song-14.prg song-14
```

(c1541 writes lower-case names, which the C64 sees as the upper-case `SONG-14`.)

**Which number:**
- **14 - 99:** a new song of your own, using nine voices on SIDs 2-4. It has to be a "solo" song (see
  below), because Synth Sample has no song there to play along with.
- **01 - 09:** replaces the new parts of that Synth Sample song. Either your voices play along with
  Synth Sample's original song n, or, if you mark the file solo, your song replaces it.

### File format

All times are in **ticks of 1/60 s**. The file loads at **$E000**, its data must not exceed **8176 bytes**
($1FF0), and every address inside it is an absolute C64 address ($E000 and up).

```
file:    $00 $E0                  load address $E000 (normal PRG header)
$E000:   nchips                   1-3 = how many extra SID pairs you use; + $80 = solo song
         per chip (chip 1, 2, 3 in order):
           vol                    0-15, written to that SID pair's $D418 (master volume)
           follow                 0 = fixed volume; 1 = follow Synth Sample's volume (fades)
           [16-byte volume map]   only if follow = 1 (see below)
           voice 1 pointer        lo, hi; address of that voice's stream, 0 = voice unused
           voice 2 pointer
           voice 3 pointer
         streams                  one byte stream per used voice
```

- **Solo ($80):** Synth Sample stays silent, and the song lasts until **all** of its voices have reached
  END; then the next song starts. Without solo (songs 1-9 only), Synth Sample's original song plays
  too, and the song lasts as long as Synth Sample's does.
- **Follow:** every tick, the chip's volume is set to `map[Synth Sample's current volume]`, so your parts
  fade in and out with Synth Sample's. Only useful without solo.
- **Placeholder:** a file with `nchips` = 0 just plays Synth Sample's song n unchanged (songs 1-9).
- The chip's left and right SIDs always play the same thing. Each SID pair has one volume control, so
  set the balance between voices with the chip volume and each instrument's sustain level.

### Voice streams

Each voice reads its stream from its pointer. The voice's first event happens at tick 1 of the song.

| Bytes | Name | Meaning |
|---|---|---|
| `00` | END | The voice stops. |
| `01 wave ad sr pwl pwh vs vd` | INST | Instrument. Writes Attack/Decay (`ad`), Sustain/Release (`sr`) and pulse width (`pwh:pwl`, 12 bits) right away. Remembers `wave`, the waveform: $10 triangle, $20 sawtooth, $40 pulse, $80 noise, without the gate bit. Vibrato: `vs` = depth, `vd` = delay (see below). Takes no time; the next event follows at once. |
| `02 n` | WAIT | Next event `n` ticks later (1-255). |
| `03 lo hi` | WAIT16 | The same with a 16-bit count. |
| `04 fl fh g w` | NOTE | Play the SID frequency `fh:fl`. The gate goes on now (`wave` + 1) and off after `g` ticks, starting the release. The next event comes `w` ticks later. If the gate is still on when the next NOTE comes (`g` > `w`), that note does not restart the envelope: only the pitch changes (legato / slides). |
| `05 fl fh gl gh wl wh` | NOTE16 | The same with 16-bit `g` and `w`. |
| `06 al ah nl nh` | COPY | Play the `n` bytes of events at address `a` (usually an earlier part of the same file), then continue after this event. This is for repeats: copy a bar instead of writing it out again. A copied block must not contain a COPY itself. |

INST can appear anywhere in a stream, so one voice can change instruments between notes.

**Frequency:** SID register value = Hz × 16777216 / 1022727 (the NTSC clock), rounded. For example
A4 (440 Hz) = $1C32, C4 = $10C4, E4 = $151F, G4 = $191E. Synth Sample's songs use the same values.
Always write NTSC values: on PAL machines Sw8nth scales them itself.

**Vibrato:** `vs` = 0 is off. Otherwise, `vd` ticks after each note starts, the pitch swings
±2 × (F >> `vs`) in a triangle shape that repeats every 12 ticks (5 Hz). `vs` = 8 is about ±14 cents,
`vs` = 9 about ±7 cents.

### Example: a three-note solo song

C4, E4 and G4, one every half second (30 ticks), each held for 20 ticks, on a pulse wave, on one voice of
SID pair 1:

```
00 E0                    load address $E000
81                       1 chip, solo
0F 00                    chip 1: volume 15, no follow
09 E0 00 00 00 00        voice 1 stream at $E009; voices 2 and 3 unused
01 40 09 00 00 08 00 00  $E009: INST pulse, AD $09, SR $00, PW $800, no vibrato
04 C4 10 14 1E           NOTE C4 ($10C4), gate 20, next in 30
04 1F 15 14 1E           NOTE E4 ($151F), gate 20, next in 30
04 1E 19 14 3C           NOTE G4 ($191E), gate 20, then 60 ticks to ring out
00                       END: the song ends, and the next one starts
```

Save those 35 bytes as `song-14.prg` and write it to the disk as `song-14`. Tested: the loader reports
"14 SONGS LOADED", and song 14 plays the three notes and ends.

### Song titles

The SONGS screen takes its titles from the file `TITLES` on the disk: one title per line, in song order
(line 1 = `SONG-01`, up to 99 lines), at most 31 characters each, upper-case letters, digits, space and
the punctuation `! " # $ % & ' ( ) * + , - . / : ; < = > ?`. An empty line means no title: songs 1-9
then use the names built into the program, any other song shows as `SONG nn`. `TITLES` wins over the
built-in names, so you can rename songs 1-9 too.

The repository has the tool: write the titles into a text file and convert it.

```
python3 re/c64u/make_titles.py titles.txt titles.prg
c1541 -attach sw8nth.d64 -delete titles -write titles.prg titles
```

`TITLES` is a PRG file (load address $8000): the titles in PETSCII, each ending in a carriage return
($0D), then a zero byte. Sw8nth loads it to $8000-$8EFF at startup, so it must stay under 3840 bytes.

### Tips
- Use the whole range: three chips × three voices. Put loud parts (bass, drums) on a chip with a high
  volume and quieter parts (pads, echoes) on a quieter chip.
- Noise ($80) with a short envelope makes drums: a low pitch for a kick or tom, a high one for
  snares and hi-hats.
- The last NOTE before END can have a long `w` so its release rings out before the song ends.
- Keep each file under 8 KB; COPY repeated bars to save space.
