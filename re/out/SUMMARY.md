# Swinth — remake spec headlines (details in 01–05)

**What it is:** `Swinth` = Carl A. Meahl Jr.'s 1985-ish combination of Glen Bredon's *Swish* (graphics) and Jim Winings' upload of *Synth Sample* (music). BASIC stub `X=RND(0):SYS3560`; image $0801–$50B7 (not $52B7).

**Music (Phase 2/3, high confidence):** player = Synth Sample's engine byte-for-byte (relocated $E000→$9000), IRQ-driven at the KERNAL jiffy rate (1 tick = 1/60 s; pitch measurement proves NTSC tuning, mean error 0.2–0.8 cents vs 35 with PAL clock). Songs = event streams of raw SID register values: notes (freq/dur/gap), ADSR, waveform, pulse-width ramps, filter cutoff ramps, volume ramps, vibrato, glide, loops, calls, rests; no arpeggio/hard-restart/tables. Ground truth obtained by running the real code in a Python 6502 interpreter: exact per-write SID logs (`raw/*.sidlog`) and per-voice note lists with pitch names and tick times (`songs/*.txt|csv`). Lengths @60 Hz: 1 Stationary Ark 5:03 · 2 Saturdays in Silezia 3:26 · 3 Spiral 1:07 · 4 Tubular Bells 2:32 · 5 Magic Shadows 0:29 · 6 Clockwork Orange 1:29 · 7 Oxygene 2 3:19 · 8 Canon 1:12 · 9 Enola Gay 2:16. Song 1 uses "poly" (bass notes alternate between SID1 and SID3).

**Behaviour (Phase 4):** title screen → SPACE starts visuals + music. Songs play in fixed order 1,2,…,9,1,… (auto-advance when a song ends; no gap). SPACE = skip to next song; STOP = back to title (STOP on title exits). Keys I, E, H, V, F1/F3/F5/F7, 0–9 as tabulated in 04_behaviour.md. Keyboard (GETIN) only, no joystick. No frame sync.

**Visuals (Phase 5):** not splines — a Qix-style ribbon: one line segment whose endpoints do bounded random walks (speed 1–4 px/step by default), ring-buffer tail (default 32 segments, 8–80), 4-fold mirror symmetry (H and V toggles), XOR drawing in a 160×200 multicolour bitmap (3 colours + black, recoloured at every edge bounce by default). ≈25–30 steps/s on real hardware (estimated by executing the real loop).

**Open questions / risks**
1. **Title text bug (literal behaviour):** a `$00` at $116A cuts the title text after "SWINTH"; the menu text in the file is never printed by the code. Decide literal vs intended (needs a look on VICE/hardware; I did not run an emulator).
2. **Five data differences vs Synth Sample** (03_songs.md): song 8 tick 3725 plays B7 where Synth Sample plays B5 (almost certainly an error); song 9 A3+40c twice vs A#3 (likely error); song 8 final note 64 ticks longer (likely deliberate); song 2 call-target change; song 9 1-tick length. Needs score/ear check to pick the "intended" version.
3. Poly-voice semantics fully verified only for song 1 (the only user); `cmd $0F` and player uninstall are unused.
4. Animation speed and PAL/NTSC: ~25–30 steps/s estimated with an approximate cycle model; songs authored for NTSC 60 Hz ticks.
5. swish.o's original algorithm not diffed function-by-function (the Swinth main loop is fully documented independently).

**Confidence:** memory map / relocation / player format / song data: high (cross-validated: byte-identical to Synth Sample after relocation; static parse of all 27 streams has zero undefined opcodes; real-code execution finishes all 9 songs; pitches on-grid). Controls and graphics algorithm: high from code; step rate: medium.
