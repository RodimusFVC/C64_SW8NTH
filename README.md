# SW8NTH

**Swinth for 8 SIDs.** Eight chips, twenty-four voices, one very happy Commodore 64.

In 1985 *Swinth* put the nine songs of *Synth Sample* behind the mirrored ribbon patterns of *Swish*.
Sw8nth brings it back for the **C64 Ultimate** with **8 SIDs and an REU**:

- 🎹 **The originals, untouched.** Synth Sample's three voices play note for note on the first pair of SIDs.
- 🔊 **Nine new voices in stereo** on the other three pairs: pads, bass, drums, counter-melodies.
- 🎵 **Four new songs:** Buckaroo Banzai, Memories of Green, Blade Runner and Labyrinth.
- 🌈 **New display tricks:** colours that react to the music, gradients, and live meters for all 24 voices.
- 📼 **An open song format.** Bring your own music (up to 99 songs).
- 📺 **PAL and NTSC (v1.1):** detected at startup, music at the right pitch on both, with screens in the C64 Ultimate's style.
- 🎶 **Song list (v1.2):** S shows every song by title; pick one while the music plays.

No 8 SIDs or no REU? It quietly plays the original Swinth instead, with four damaged song bytes repaired.

## Play it

1. Grab `sw8nth.d64` from the [Releases](../../releases) page.
2. **C64 Ultimate:** load [`RunMeFirst.cfg`](Final%20Version/RunMeFirst.cfg), mount the disk and run it.
   **VICE:** use [`run_sw8nth_vice.sh`](Final%20Version/run_sw8nth_vice.sh) or [`.bat`](Final%20Version/run_sw8nth_vice.bat).
3. Press SPACE for the next song, or S for the song list to pick one. PAL and NTSC both play at the
   right pitch (on PAL, T switches back to the original flat pitch). C shows the credits.

Keys, the song list, startup behaviour and the song-file format are in the
**[full manual](Final%20Version/README.md)**.

## The songs

Theme from *The Stationary Ark* · *Saturdays in Silesia* · *Spiral* · *Tubular Bells* · *Magic Shadows* ·
*A Clockwork Orange* · *Oxygène* Part 2 · Pachelbel's *Canon* · *Enola Gay* · *Buckaroo Banzai* ·
*Memories of Green* · *Blade Runner* · *Labyrinth*

## Under the hood

This repository has the 6502 code, the build and a 6502-emulator regression suite, the arrangement tools,
and a reverse-engineering write-up of the original program. The original 1985 programs and the
source recordings are **not** included. To build, you need your own copy of `swinth.prg`.
See [`re/HANDOFF.md`](re/HANDOFF.md).

## Credits

Built on **Swinth** by Carl A. Meahl Jr., **Swish** by Glen E. Bredon, **Synth Sample** (uploaded by
Jim Winings), **Jumpman**'s music by Randy Glover (the loader jingles), and the 8-SID layout of
**The Tuneful Eight**. The songs belong to their composers, listed in the
[manual](Final%20Version/README.md#song-list).

Sw8nth (2026) by **RodimusFVC**.
