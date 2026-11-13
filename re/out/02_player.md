# Phase 2 — Music player (the Synth Sample engine, run at $9000)

Source: `player.s` (da65 of `player.bin`, base $9000), full read. Labels below are runtime addresses. Everything marked VERIFIED was read from code; the song-1 poly semantics and pitch-clock result are verified by *running the real player* in `tools/emu6502.py` + `tools/run_player.py` (all 9 songs play to completion; logs in `raw/*.sidlog`).

## 1. Installation, IRQ hook, entry points (VERIFIED)
Stub at `$02DA` (copied from $1358):
```
02DA  LDX #cmd        ; operand at $02DB = COMMAND BYTE (POKE 731,v)
02DC  SEI
02DD  LDA $01 ; PHA ; AND #$FD ; STA $01   ; HIRAM off => BASIC+KERNAL ROM banked out (song data lives under BASIC ROM at $A000-$BFFF)
02E4  JMP $9000
02E7  JMP $02EA        ; <- IRQ vector target ($0314/$0315 = $02E7)
02EA  LDX #$30 ; BNE $02DD   ; IRQ tick = same path with X=$30
02EE  PLA ; STA $01 ; CLI ; RTS         ; return for command calls
02F3  PLA ; STA $01 ; JMP $EA31        ; return for IRQ ticks (continue KERNAL IRQ: keyboard scan, jiffy clock)
02F7/02F8                               ; saved original $0314/$0315
```
Player entry `$9000`: `CLD; DEX;` then
- `X-1 == $2F` (tick, X=$30) → `$9198` voice update loop.
- `X-1 == $FF` (cmd 0) → `$9161` **uninstall**: restores `$0314/5` from `$02F7/8`, clears voice state.
- otherwise **start song** `$9010` with `n = X-1`: song index `n & $0F`, flag bits as below.
**Install** happens inside the start path (`$90AF–$90DD`): writes `$FF` to `$FFFA` twice and `$40` (RTI) to `$FFFF` (RAM under KERNAL; looks like an NMI/RESTORE-key defuse that only applies while ROMs are banked out — INFERRED, irrelevant to remake), then if `$0314/5 != $02E7` saves the old vector to `$02F7/8` and sets `$0314/5 = $02E7`. So the first command (Swinth sends `$0A` at startup) installs the IRQ.
**Tick rate**: the hook rides the stock KERNAL IRQ (CIA1 timer A). Neither Swinth nor the player touches CIA timers or the raster (grep: no $DC0x/$DD0x writes) → **1 tick = 1 KERNAL jiffy IRQ (~60 Hz NTSC, 50 Hz PAL)**. Pitch measurement says the author's machine was **NTSC** (see §8), so songs are authored in 1/60 s ticks. (PAL playback would run 20 % slow — INFERRED, consistent with code.)

## 2. Command byte `v` ($02DB) (VERIFIED)
`v = song + A*16 + B*64` where X = v, n = v-1 (after `DEX`). Real handling:
| Field | Code | Meaning |
|---|---|---|
| `v-1 & $0F` | $9010 | song index (0-based) → song table entry. Swinth `v=1..9` → entries 0..8. `v=10` → entry 9 = "silence" song (see §3) |
| `v==0` | $9000/9009 | uninstall IRQ (not used by Swinth main loop as far as traced; see Phase 4) |
| bits 4–5 of n (`(n>>1)&$18` = 8·A') | $904A–$9054 | **leader voice for poly group**: value 1,2,3 → leader slot x = 0, 7, 14 (`y = 8(A'-1) - (A'-1)`) |
| bit 7 of n | $906B–$9089 | clone leader's stream onto slot x=14 (or slot 7 if leader is 14) |
| bit 6 of n | $908F–$90AC | clone leader's stream onto slot x=0 (or 7 if leader is 0) |
So the brief's "polyA ×16" is the leader selector (1..3); "polyB ×64" is a 2-bit mask {bit6 → clone to voice1, bit7 → clone to voice3}. Swinth song 1 uses `$91` = 1 + 16 + 128: leader = SID voice 1, clone onto SID voice 3. All other songs: no poly.
End-of-song: when all three slots have executed `end` (mask `$9B82 == $1B`, $9977) the player writes **`$02DB := 0`** (this is how Swinth's main loop learns a song finished).

## 3. Song table (VERIFIED)
At `$A000` (= `$9B8B/$9B8C` pointer). Entry `n` is 8 bytes at `$A000 + 8n`: three little-endian words (voice slots x=0,7,14), 4th word unused junk. Voice pointer = `$A000 + word`, and **the first event is at pointer+1** (byte at pointer is skipped; start path checks `($ptr),1 == $0C` = empty voice → not started, $90F4).
| n | Swinth v | voice ptrs (SID1,SID2,SID3) |
|---|---|---|
| 0 | $91 | $A07F $A137 $A3B8 |
| 1 | 2 | $A3BA $A52C $A610 |
| 2 | 3 | $A7DE $A8D9 $A9D1 |
| 3 | 4 | $AAAB $ABB9 $AD14 |
| 4 | 5 | $AEAD $AFBC $B0CD |
| 5 | 6 | $B1A4 $B4B7 $B590 |
| 6 | 7 | $B7E0 $BB7C $BE9D |
| 7 | 8 | $C0A0 $C463 $C5BF |
| 8 | 9 | $C943 $CC8F $CCC7 |
| 9 | 10 (stop) | $CD2E $CD30 $CD32 (each stream = `0B 0C`: gate-off then end → all three voices released (ADSR release tails ring out) + `$02DB:=0`) |
| 10 | – | $CD34 $CD36 $CD38 (each `10 0C`: hard silence (test bit, freq 0) then end; unused by Swinth) |
Entries ≥ 11 would read garbage; `cmd $0F` (§4) indexes this table for "call section" and is limited to these. (Stop-song contents VERIFIED from bytes at $CD2E–$CD3A; Swinth uses `v=$0A` as its "stop tune".)

## 4. Event stream format (VERIFIED from code; static walker `decode_songs.py` parses all 27 voice streams of all 9 songs with zero undefined opcodes — strong confirmation of every length below)
Per voice: byte stream, first byte of each event = command `c`. `a` = address of the event's first byte.
| c | Name | Length | Bytes / effect |
|---|---|---|---|
| 01 | NOTE | 4 | `01 flo fhi dur` — raw SID frequency register (`$D400/01`), gate-on for `dur` ticks |
| 00 | NOTE+extra | 5 | `00 flo fhi dur ext` — as NOTE; `ext` = **extra gate-off ticks added once** to the post-note gap (one-shot, `$9B33`) |
| 01/00 with `flo=$FE fhi=$FF` | REST | 4/5 | freq `$FFFE` = rest; `dur` = ticks of silence (state 2, $9523); no gate |
| 02 | GAP | 2 | `02 g` — set post-note gap `g` ticks (`$9AA1`): after the `dur` ticks of gate-on the gate is cleared and the voice waits `g` more ticks before the next event. Note spacing = `dur + g (+ ext)`. Persistent until changed. |
| 03 | ADSR | 3 | `03 ad sr` → `$D405+x`, `$D406+x` |
| 04 | WAVE | 2 | `04 w` → control register image `$9AB2` and `$D404+x` (gate bit comes from note start: ctrl|1) |
| 05 | SLIDE-NOTE | 11 | `05 s_lo s_hi  l_lo l_hi  up_lo up_hi  dn_lo dn_hi  dur ext` — a note whose pitch ping-pongs between two frequencies. Start `s`, bound `l` (swapped so low/high bounds are kept; mode 1=sweeping up from lower bound, 2=down from upper). Per tick pitch += up step (`up`, hi bit7 set = slow: add 1 every `lo` ticks, reload `hi&$7F`) until the upper bound, then −down step (`dn`, same slow convention) until the lower bound, then repeats (triangle LFO on pitch). `dur`,`ext` as NOTE. |
| 06 | FILTER | 8 | `06 mode_bits res_route cut_start cut_limit up dn oneshot` → `$9B7C` (high-nibble mode bits OR'd into `$D418`), `$D417`, cutoff-hi ramp `$D416` start/limit (`$9B4D/$9B4C`), up/down step (bit7 = slow), `oneshot≠0` = ramp not re-armed per note. `$D415` (cutoff lo) is never written. Ramp ping-pongs like pulse. |
| 07 | PULSE | 10 | `07 pw_lo pw_hi  lim_lo lim_hi  up_lo up_hi  dn_lo dn_hi  oneshot` → `$D402/03` start width (`$9B05/06`), limit (`$9AF0/1`), up step (`$9AF2/3`), down step (`$9AF4/5`; bit7 of hi = slow, as above). All four step bytes 0 → static width. Width written every tick while ramping. |
| 08 | LOOP | 7 | `08 off_lo off_hi cnt  c0 c1 c2` — per-voice counter in `c0/c1/c2` (byte index 4+slot). Visit k (k=1..): if `k ≤ cnt` jump to `a + off + 7` (signed 16-bit `off`), else clear counter and fall through to `a+7`. **Body runs `cnt+1` times** (cnt=0 ⇒ once). The three counter bytes are **modified in the song data at runtime** (data section must be treated as RAM!). |
| 09 | VOLUME | 6 | `09 v_a v_b up dn oneshot` → master volume `$9B4A` (low nibble of `$D418`): start `v_a`, bounds `v_a..v_b` (swapped as needed), up/down step with slow flag bit7 (same scheme) — volume LFO. `$D418 = mode_bits | vol`. |
| 0A | CALL | 3 | `0A off_lo off_hi` — subroutine: push return (`a+3`), jump to `a + off + 3` (signed). Stack depth: 7 levels per voice (`$9B09`, store `$9B52+`, overflow → voice ends) |
| 0B | GATE-OFF | 1 | clear gate now (`$D404 &= $FE`) |
| 0C | END/RET | 1 | if call stack non-empty: **return**; else **voice ends** (voice slot disabled; after all three → `$02DB:=0`) |
| 0D | GLIDE | 3 | `0D rate_lo rate_hi` — portamento: if `rate_hi` bit7 set, every following note glides from the previous pitch instead of jumping: per-tick step = `|Δfreq| × rate(15-bit) / 65536`, i.e. glide duration ≈ `65536/rate` ticks independent of interval (16-bit multiply loop $9B8D–$9C4C). bit7 clear = no glide. |
| 0E | VIBRATO | 5 | `0E lim_lo lim_hi step_lo step_hi` — triangle LFO added to the frequency written to SID (`$9B0A/B` offset): amplitude ±`lim`, `step` per tick (hi bit7 = slow: +1 every `lo` ticks). `step==0` = off. Active only while `freq≠0`. |
| 0F | CALL-SECTION | 2 | `0F p` — call (with return) the song-table section `p-1` for this voice (`pointer+1`); `p=0` = first table entry after current position. **No song in Swinth uses it** (static walk: histogram has none). |
| 10 | SILENCE | 1 | `$D404=8` (test bit), freq regs 0, internal freq 0. Used as first event of every voice. |
Evidence for the table: handlers `$9554`(notes) `$957E`(2) `$958A`(3) `$959C`(4) `$95AB`(5) `$96E7`(6) `$976E`(7) `$980B`(8) `$9860`(9) `$98D8`(0A) `$9920`(0B) `$9931`(0C) `$9983`(0D) `$9995`(0E) `$99CA`(0F) `$9A43`(10).

## 5. Per-tick processing (loop $9198→$91A5 for slots x=0,7,14; VERIFIED)
For each active slot (state `$9A9E,x ≠ 0`):
1. **State machine** on `$9A9E`: 4 = fetch next event ($949F); 3 = gate-on counter `$9AA2` (on zero: clear gate `$D404 &= $FE`, go to gap); 1 = gap counter `$9AA0`; 2 = rest counter. Gap = `$9AA1 (+$9B33 one-shot)`; gap 0 skips state 1 and fetches immediately.
2. Pitch ramp (`$9AB7`≠0, $9205), pulse ramp (`$9AE1`, $92BE), volume ramp (`$9ACB`, $9C8E), vibrato (`$9ACA`, $9CFB), filter ramp (`$9ACC`, $9389).
3. SID writes ($93FA–$9447): if (pitch-ramp or vibrato active) and freq≠0: `$D400+x/$D401+x = freq + vibrato_offset`; if pulse ramp active: `$D402+x/$D403+x`; if filter ramp active: `$D416`; if volume ramp active: `$D418 = vol | mode_bits`.
Note start (`$96BC–$96DC`): writes freq regs, `$D404+x = ctrl|1` (gate on), sets state 3 with `$9AA2=dur`; wave, ADSR, PW registers were written when their commands executed. **Hard restart is NOT used**: ADSR is written at command time only (no test-bit gate tricks; first notes after a `03` use whatever envelope state SID has).
Writes seen on SID: per voice `$D400–$D406`; global `$D416,$D417,$D418` only. `$D415` never written. Filter routing/resonance only via cmd 06.

## 6. Poly (voice cloning) — semantics (code VERIFIED; behaviour from song 1 run)
Slots in the poly group (`$9B2F,x≠0`) share one stream. When any member finishes its gap (`$946E`): all members get state 4 (fetch) and the finisher becomes leader (`$9B80`). Each non-leader member fetches the *same next* event? — code ($94C1–$9520): if its fetched note equals the leader's current note (same freq and no pulse ramp), it **rewinds** its pointer (`$94F3`) i.e. does not retrigger; otherwise it takes the event itself. Net effect, observed in song 1: **successive notes of the shared stream alternate between SID voice 1 and SID voice 3** (E2 on voice 3 at tick 61, B2 on voice 1 at 82, E3 on voice 3 at 103, …), so each note rings through its release while the next sounds on the other voice. `L9A61` re-syncs pointers of other members when one executes a rest/new note. The stream shown by a static walk of SID3's own pointer is therefore not what plays on voice 3 in song 1.

## 7. SID registers & usage summary
| Reg | Written by | When |
|---|---|---|
| $D400/01,+7,+14 | note start; every tick if pitch ramp/vibrato active | freq |
| $D402/03 | cmd 05/07 etc.; every tick if pulse ramp | PW |
| $D404 | cmd 04, note start (`|1`), gate-off, cmd 10 (=8) | control |
| $D405/06 | cmd 03 | ADSR |
| $D416 | cmd 06, every tick while filter ramp | cutoff hi |
| $D417 | cmd 06 | resonance + filter routing |
| $D418 | cmd 06/09, ramps | mode bits (`$9B7C`) | volume |
Filter mode bits **leak across songs** (`$9B7C` persists): in Swinth's real chained run the first `$D418` write of songs 2,3,4,6,7,8,9 differs from a fresh start only in these bits (verified: only that one line differs between fresh and chained logs).

## 8. Pitch / frequency table
There is **no note table**: songs store raw SID frequency register values. Names assigned by `decode_songs.py` assume A4=440 and **NTSC φ2 = 1022727 Hz**: mean |deviation| over all notes is 0.2–0.8 cents per song with NTSC vs ~35 cents with the PAL clock → authored/tuned on NTSC (VERIFIED by measurement). Reference table: `out/freq_table.txt` (equal temperament, NTSC). Typical: A4=$1C31, D5=$25A2, B2=$07E9.

## 9. Not found / limits
- No arpeggio command, no hard-restart, no table-driven instruments: "instruments" = (wave, ADSR, PW ramp, vibrato) set by commands per voice.
- `cmd 0F` and `v=0` (uninstall) unused by Swinth music data.
- Player code at `$9B8D–$9D80` (portamento math + vibrato helper) is reached only through `JMP $9B8D` ($9551) and `$9CFB`.
