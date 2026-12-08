; xintro.s - v5 startup, .include'd by xplayer.s (same CODE segment). Replaces the v3 loader (xinit).
; Runs once at $0E06 (patched JSR), before the relocator, with BASIC + KERNAL in and the KERNAL IRQ on.
;   1. check for 8 SIDs (voice 3 oscillator readback, every base distinct) and say so
;      not found: plain Swinth (no song files, Synth Sample only)
;   2. Jumpman clip 23, widened to 8 SIDs (jingle player below, on the KERNAL IRQ)
;   3. check for an REU and measure its size, say so (none: plain Swinth)
;   4. Jumpman clip 5
;   5. LOAD "SONG-01", "SONG-02", ... to STAGE, stash each into the REU back to back; one line per
;      song, Jumpman clip 16 as each one lands. Stops at the first missing file (no gaps), when the
;      REU is full, or at 99 songs.
; Then: SIDs silenced (all 25 registers of all 8, = power-on state for Synth Sample), IRQ vector
; restored, seqlen = max(9, songs loaded), JMP $1301 (the original relocator).
; Jingle data (xjingle.inc) and the reference model of the widening: xjingle.py.

JIFFY   = $A2                   ; KERNAL jiffy clock, low byte
SP      = $FB                   ; zp pointer: SID base (detect / clear); free before the title
STR     = $FD                   ; zp pointer: string
TICKEND = $C8

; 2026-12-06 screens: xinit draws the STARTUP screen (xscreen.s) and prints at fixed positions. was:
; was: xinit:  lda     #0
; was:         sta     $D020
; was:         sta     $D021
; was:         ldx     #<s_head
; was:         ldy     #>s_head
; was:         jsr     prs
; was:         ; 2026-12-06 PAL/NTSC: video standard first (every path, plain Swinth included). PAL: music
; was:         ; retuned to NTSC pitch (retune bit 7; T toggles it while playing). NTSC / PAL-N: as written.
; was:         ldx     #<s_vid
; was:         ldy     #>s_vid
; was:         jsr     prs
; was:         jsr     paldetect
; was:         sta     vidstd
; was:         cmp     #1
; was:         bne     @nopal
; was:         lda     #$80
; was:         sta     retune
; was: @nopal: ldx     vidstd
; was:         lda     s_vidL,x
; was:         ldy     s_vidH,x
; was:         tax
; was:         jsr     prs
; was:         ldx     #<s_sid
; was:         ldy     #>s_sid
; was:         jsr     prs
; was:         jsr     sid8detect
; was:         bcc     @sid8
; was:         ldx     #<s_nosid
; was:         ldy     #>s_nosid
; was:         jsr     prs
; was:         lda     #150            ; 2.5 s to read it
; was:         jsr     delay
; was:         jmp     @fin
; was: @sid8:  lda     #1              ; 2026-11-11: xcmd silences all 8 SIDs on every command
; was:         sta     have8
; was:         ldx     #<s_found
; was:         ldy     #>s_found
; was:         jsr     prs
; was:         jsr     jinstall
; was:         lda     #0              ; clip 23
; was:         jsr     jplay
; was:         jsr     jwait
; was:         ldx     #<s_reu
; was:         ldy     #>s_reu
; was:         jsr     prs
; was:         jsr     reudetect
; was:         bcc     @reu
; was:         ldx     #<s_noreu
; was:         ldy     #>s_noreu
; was:         jsr     prs
; was:         lda     #150
; was:         jsr     delay
; was:         jmp     @fin8
; was: @reu:   jsr     reusize
; was:         jsr     prsize
; was:         lda     #1              ; clip 5
; was:         jsr     jplay
; was:         jsr     jwait
; was:         jsr     loadall
; was:         jsr     jwait           ; last clip 16 out
; was:         lda     #60
; was:         jsr     delay
; was: @fin8:  jsr     juninstall
; was:         jsr     sidclr
; was: @fin:   lda     nsongs          ; songs 1-9 always exist (Synth Sample's); files may add 10+
; was:         cmp     #9
; was:         bcs     @sl
; was:         lda     #9
; was: @sl:    sta     seqlen
; was:         jmp     $1301
xinit:  lda     #<st_start      ; 2026-12-06: frame, STARTUP banner, "PLEASE WAIT ..."
        ldx     #>st_start
        jsr     scrnew
        ; 2026-12-06 PAL/NTSC: video standard first (every path, plain Swinth included). PAL: music
        ; retuned to NTSC pitch (retune bit 7; T toggles it while playing). NTSC / PAL-N: as written.
        ldx     #4
        lda     #<l_vid
        ldy     #>l_vid
        jsr     plead
        jsr     paldetect
        sta     vidstd
        cmp     #1
        bne     @nopal
        lda     #$80
        sta     retune
        ldx     #5
        lda     #<s_retn
        ldy     #>s_retn
        jsr     pyel
@nopal: ldx     vidstd
        lda     s_vidL,x
        ldy     s_vidH,x
        ldx     #4
        jsr     pval
        jsr     tload           ; 2026-12-07: song titles for the SONGS screen (every path)
        ldx     #6
        lda     #<l_sid
        ldy     #>l_sid
        jsr     plead
        jsr     sid8detect
        bcc     @sid8
        ldx     #6
        lda     #<s_notf
        ldy     #>s_notf
        jsr     pval
        ldx     #8
        lda     #<s_orig
        ldy     #>s_orig
        jsr     pyel
        lda     #150            ; 2.5 s to read it
        jsr     delay
        jmp     @fin
@sid8:  lda     #1              ; 2026-11-11: xcmd silences all 8 SIDs on every command
        sta     have8
        ldx     #6
        lda     #<s_fnd
        ldy     #>s_fnd
        jsr     pval
        jsr     jinstall
        lda     #0              ; clip 23
        jsr     jplay
        jsr     jwait
        ldx     #7
        lda     #<l_reu
        ldy     #>l_reu
        jsr     plead
        jsr     reudetect
        bcc     @reu
        ldx     #7
        lda     #<s_none
        ldy     #>s_none
        jsr     pval
        ldx     #9
        lda     #<s_orig
        ldy     #>s_orig
        jsr     pyel
        lda     #150
        jsr     delay
        jmp     @fin8
@reu:   jsr     reusize
        jsr     prsize          ; -> nbuf
        ldx     #7
        lda     #<nbuf
        ldy     #>nbuf
        jsr     pval
        lda     #1              ; clip 5
        jsr     jplay
        jsr     jwait
        jsr     loadall
        jsr     jwait           ; last clip 16 out
        lda     #60
        jsr     delay
@fin8:  jsr     juninstall
        jsr     sidclr
@fin:   lda     nsongs          ; songs 1-9 always exist (Synth Sample's); files may add 10+
        cmp     #9
        bcs     @sl
        lda     #9
@sl:    sta     seqlen
        jmp     $1301

; ---------------------------------------------------------------- PAL / NTSC (2026-12-06)
; A = 0 NTSC, 1 PAL, 2 PAL-N (Drean). One frame timed in CPU cycles with CIA 2 timer A, from the
; start of raster line $040 to the start of the next line $040 (IRQs off):
;   NTSC 263 x 65 = 17095 (old NTSC 262 x 64 = 16768)   PAL 312 x 63 = 19656   PAL-N 312 x 65 = 20280
; Elapsed high byte: < $48 NTSC, < $4E PAL, else PAL-N. PAL-N runs at the NTSC clock (no retune).
; CIA 2 timer A is otherwise unused here (RS-232 only); left stopped, one-shot ($08) as IOINIT sets it.
paldetect:
        sei
        lda     #$08
        sta     $DD0E           ; stopped
        lda     #$FF
        sta     $DD04
        sta     $DD05
        jsr     rline
        lda     #$19            ; force load, start, one-shot
        sta     $DD0E
@lv:    lda     $D012           ; off line $040 first
        cmp     #$40
        beq     @lv
        jsr     rline
        lda     #$08            ; stop
        sta     $DD0E
        lda     $DD05
        eor     #$FF            ; elapsed high byte ($FFFF - count)
        ldx     #0
        cmp     #$48
        bcc     @x
        inx
        cmp     #$4E
        bcc     @x
        inx
@x:     cli
        txa
        rts
; wait for the start of raster line $040 (bit 8 clear: PAL also has a line $140)
rline:  lda     $D012
        cmp     #$40
        bne     rline
        bit     $D011
        bmi     rline
        rts

; ---------------------------------------------------------------- 8 SIDs?
; carry clear = 8 SIDs, every one distinct. Voice 3 of every base: sawtooth, frequency $FFFF, TEST
; on (oscillator held at 0, OSC3 reads 0). Then one at a time: TEST off -> its OSC3 ($1B) must
; change and every other base must still read 0. A missing SID (open bus) or a mirror (stock C64:
; one SID repeated through $D400-$D7FF) fails.
sid8detect:
        ; 2026-12-07 user: "your detector reads voice 3 before writing any volume ($D418 etc.). Cores that keep
        ; the extra SIDs asleep until they're used see mirrors and drop to 1 SID. Writing each SID's volume
        ; first would make it work everywhere". Volume $0F into every base first (sidclr below zeroes it).
        ldx     #7
@v:     jsr     spset
        lda     #$0F
        ldy     #$18
        sta     (SP),y
        dex
        bpl     @v
        ldx     #7
@i:     jsr     spset
        lda     #$FF
        ldy     #$0E
        sta     (SP),y
        iny
        sta     (SP),y
        lda     #$28
        ldy     #$12
        sta     (SP),y
        dex
        bpl     @i
        ldx     #7
@t:     stx     sdi
        jsr     spset
        lda     #$20            ; TEST off: this one runs
        ldy     #$12
        sta     (SP),y
        ldx     #7
@o:     cpx     sdi
        beq     @on
        jsr     osc3or
        bne     @fail
@on:    dex
        bpl     @o
        ldx     sdi
        jsr     osc3or
        beq     @fail
        jsr     spset
        lda     #$28            ; held again
        ldy     #$12
        sta     (SP),y
        ldx     sdi
        dex
        bpl     @t
        jsr     sidclr
        clc
        rts
@fail:  jsr     sidclr
        sec
        rts

; A = OR of 16 reads of SID X's OSC3 (Z set if all 0). X preserved.
osc3or: jsr     spset
        lda     #16
        sta     sdcnt
        lda     #0
        sta     sdacc
        ldy     #$1B
@r:     lda     (SP),y
        ora     sdacc
        sta     sdacc
        dec     sdcnt
        bne     @r
        lda     sdacc
        rts

spset:  lda     sidlo,x
        sta     SP
        lda     sidhi,x
        sta     SP+1
        rts

; every oscillator of all 8 SIDs to 0: TEST ($08) on, then off (frequency is 0 after sidclr, so it stays 0)
osreset:
        ldx     #7
@s:     jsr     spset
        lda     #$08
        ldy     #4
        sta     (SP),y
        ldy     #11
        sta     (SP),y
        ldy     #18
        sta     (SP),y
        lda     #0
        ldy     #4
        sta     (SP),y
        ldy     #11
        sta     (SP),y
        ldy     #18
        sta     (SP),y
        dex
        bpl     @s
        rts

; all 25 registers of all 8 SIDs = 0
sidclr: ldx     #7
@c:     jsr     spset
        lda     #0
        ldy     #24
@r:     sta     (SP),y
        dey
        bpl     @r
        dex
        bpl     @c
        rts

; ---------------------------------------------------------------- REU size
; bank number written to offset 0 of banks 255..0, then read back from 0 up: the first bank that
; does not hold its own number is a mirror of a lower one = the size. nbanks 0 = all 256 (16 MB).
reusize:
        ldx     #255
@w:     stx     jbyte
        lda     #$90            ; stash
        jsr     reu1
        dex
        cpx     #255
        bne     @w
        ldx     #0
@r:     lda     #$91            ; fetch
        jsr     reu1
        cpx     jbyte
        bne     @x
        inx
        bne     @r
@x:     stx     nbanks
        txa
        bne     @l
        lda     #255            ; 16 MB: use 255 banks (simpler compare; 64 KB unused)
@l:     sta     nlim
        rts

; one byte jbyte <-> REU bank X offset 0, A = command. X preserved.
reu1:   pha
        lda     #<jbyte
        sta     $DF02
        lda     #>jbyte
        sta     $DF03
        lda     #0
        sta     $DF04
        sta     $DF05
        stx     $DF06
        sta     $DF08
        sta     $DF0A
        lda     #1
        sta     $DF07
        pla
        sta     $DF01
        rts

; "512K" / "16M" + CR
; 2026-12-06: into nbuf (pval prints it right-aligned), no CR. was: printed with CHROUT + CR
prsize: lda     #0
        sta     nlen
        lda     nbanks
        beq     @m16
        cmp     #16
        bcs     @mb
        sta     numL            ; KB = banks * 64
        lda     #0
        sta     numH
        ldx     #6
@k:     asl     numL
        rol     numH
        dex
        bne     @k
        jsr     pdec
        lda     #$4B            ; K
        bne     @u
@m16:   lda     #16
        bne     @m
@mb:    lsr
        lsr
        lsr
        lsr
@m:     sta     numL
        lda     #0
        sta     numH
        jsr     pdec
        lda     #$4D            ; M
; was: @u:     jsr     CHROUT
; was:         lda     #$0D
; was:         jmp     CHROUT
@u:     jmp     pput

; ---------------------------------------------------------------- song files
loadall:
        lda     #$30
        sta     fname+5
        lda     #$31
        sta     fname+6
        lda     #0
        sta     reuhi
        sta     reubank
        sta     nsongs
        sta     rfull           ; 2026-12-06
        ldx     #9              ; 2026-12-06: "SONGS" heading, then a grid of song numbers
        lda     #<s_songs
        ldy     #>s_songs
        jsr     pyel
; 2026-12-06 was: @song:  ldx #<s_load / ldy #>s_load / jsr prs / then fname printed (7 x CHROUT)
@song:  lda     nsongs          ; this song's number in its grid cell, yellow while it loads
        jsr     gridat
        lda     #7
        sta     COLOR
        lda     fname+5
        jsr     CHROUT
        lda     fname+6
        jsr     CHROUT
        lda     #7
        ldx     #<fname
        ldy     #>fname
        jsr     SETNAM
        lda     $BA             ; device we were loaded from (8 if unset)
        cmp     #8
        bcs     @dv
        lda     #8
@dv:    tax
        lda     #1
        ldy     #0              ; SA 0: load to X/Y
        jsr     SETLFS
        lda     #0
        ldx     #<STAGE
        ldy     #>STAGE
        jsr     LOAD
        jcs     @nf             ; no such file: that was the last song
        txa                     ; X/Y = end address
        sec
        sbc     #<STAGE
        sta     lenL
        tya
        sbc     #>STAGE
        sta     lenH
        ora     lenL
        jeq     @nf
        lda     lenH            ; pages = length rounded up to 256
        ldx     lenL
        beq     @pg
        clc
        adc     #1
@pg:    clc                     ; new end = reubank:reuhi + pages, must be <= nlim:00
        adc     reuhi
        sta     newhi
        lda     reubank
        adc     #0
        sta     newbank
        cmp     nlim
        bcc     @fits
        jne     @full
        lda     newhi
        jne     @full
@fits:  ldx     nsongs
        lda     reuhi
        sta     dhi,x
        lda     reubank
        sta     dbank,x
        lda     lenL
        sta     dlenL,x
        lda     lenH
        sta     dlenH,x
        sei                     ; stash STAGE -> REU; BASIC ROM out so DMA reads the RAM
        lda     $01
        pha
        lda     #$35
        sta     $01
        lda     #<STAGE
        sta     $DF02
        lda     #>STAGE
        sta     $DF03
        lda     #0
        sta     $DF04
        lda     reuhi
        sta     $DF05
        lda     reubank
        sta     $DF06
        lda     lenL
        sta     $DF07
        lda     lenH
        sta     $DF08
        lda     #0
        sta     $DF0A
        lda     #$90            ; execute now, C64 -> REU
        sta     $DF01
        pla
        sta     $01
        cli
        lda     newhi
        sta     reuhi
        lda     newbank
        sta     reubank
        inc     nsongs
; 2026-12-06 was: ldx #<s_ok / ldy #>s_ok / jsr prs
        ldx     nsongs          ; loaded: the number turns white
        dex
        txa
        jsr     gridat
        lda     #1
        sta     COLOR
        lda     fname+5
        jsr     CHROUT
        lda     fname+6
        jsr     CHROUT
        lda     #2              ; clip 16
        jsr     jplay
        ; was: (no wait) - user 2026-11-11 (hardware): the clip after each load was "often WRONG" and
        ; "stretched out ... while the disc is loading": the next LOAD started while clip 16 was still
        ; playing (serial transfer holds off the IRQ = stretched; a fast load restarted the clip mid-note).
        jsr     jwait           ; clip 16 (and its release tail) fully out before the next LOAD
        inc     fname+6         ; next name
        lda     fname+6
        cmp     #$3A
        bne     @nn
        lda     #$30
        sta     fname+6
        inc     fname+5
@nn:    lda     nsongs
        cmp     #99
        jcc     @song
        bcs     @sum
; 2026-12-06 was:
; @full:  ldx     #<s_full
;         ldy     #>s_full
;         jsr     prs
;         jmp     @sum
; @nf:    ldx     #15             ; erase "LOADING SONG-nn"
; @del:   lda     #$14
;         jsr     CHROUT
;         dex
;         bne     @del
; @sum:   lda     nsongs
;         sta     numL
;         lda     #0
;         sta     numH
;         jsr     pdec
;         ldx     #<s_done
;         ldy     #>s_done
;         jmp     prs
@full:  jsr     gerase          ; the song that did not fit: number off, "REU FULL" below the total
        lda     #1
        sta     rfull
        jmp     @sum
@nf:    jsr     gerase          ; no such file: number off
        jsr     drvclr          ; 2026-12-06: and the drive's error LED off
@sum:   lda     nsongs          ; total on the row after the grid + one blank: 11 + (n + 9) / 10
        clc
        adc     #9
        ldx     #11
@q:     cmp     #10
        bcc     @r
        sbc     #10             ; carry set
        inx
        bne     @q
@r:     stx     srow
        lda     #<l_done
        ldy     #>l_done
        jsr     plead
        lda     #0
        sta     nlen
        sta     numH
        lda     nsongs
        sta     numL
        jsr     pdec
        ldx     srow
        lda     #<nbuf
        ldy     #>nbuf
        jsr     pval
        lda     rfull
        beq     @x
        ldx     srow
        inx
        lda     #<s_full
        ldy     #>s_full
        jmp     pyel
@x:     rts

; 2026-12-06 user: "when we do the final file read that fails, it leaves the drive in an error state -
; we should reset the drive so it doesn't keep flashing". Reading the drive's error channel (15) clears
; the error (and the blinking LED): OPEN 15,dev,15 / read the status line up to CR / CLOSE 15.
drvclr: lda     #0
        jsr     SETNAM          ; no name (no command)
        lda     $BA             ; device, as loadall
        cmp     #8
        bcs     @dv
        lda     #8
@dv:    tax
        lda     #15
        ldy     #15
        jsr     SETLFS
        jsr     OPEN
        bcs     @cl
        ldx     #15
        jsr     CHKIN
        bcs     @cc
        ldy     #60             ; at most 60 characters (a status line is ~30)
@rd:    jsr     CHRIN
        cmp     #$0D
        beq     @cc
        lda     $90             ; ST: EOF / timeout ends it too
        bne     @cc
        dey
        bne     @rd
@cc:    jsr     CLRCHN
@cl:    lda     #15
        jmp     CLOSE

; 2026-12-06: blank the grid cell of song nsongs (the one being loaded)
gerase: lda     nsongs
        jsr     gridat
        lda     #$20
        jsr     CHROUT
        jmp     CHROUT

; ---------------------------------------------------------------- text
prs:    stx     STR             ; print zero-terminated string at X/Y
        sty     STR+1
        ldy     #0
@l:     lda     (STR),y
        beq     @x
        jsr     CHROUT
        iny
        bne     @l
@x:     rts

; print numL/numH in decimal, no leading zeros
pdec:   lda     #0
        sta     pdz
        ldx     #0
@p:     ldy     #0
@s:     lda     numL
        sec
        sbc     p10L,x
        pha
        lda     numH
        sbc     p10H,x
        bcc     @d
        sta     numH
        pla
        sta     numL
        iny
        bne     @s
@d:     pla
        tya
        bne     @pr
        lda     pdz
        bne     @pr
        cpx     #4
        bne     @n              ; leading zero: skip (the last digit always prints)
@pr:    tya
        ora     #$30
        jsr     pput            ; 2026-12-06: into nbuf (was: jsr CHROUT)
        inc     pdz
@n:     inx
        cpx     #5
        bne     @p
        rts
p10L:   .byte   <10000, <1000, <100, <10, <1
p10H:   .byte   >10000, >1000, >100, >10, >1

; 2026-12-06: A -> nbuf[nlen++], zero-terminated. X, Y preserved.
pput:   sty     pyt
        ldy     nlen
        sta     nbuf,y
        iny
        sty     nlen
        lda     #0
        sta     nbuf,y
        ldy     pyt
        rts

delay:  clc                     ; wait A jiffies (1/60 s)
        adc     JIFFY
@w:     cmp     JIFFY
        bne     @w
        rts

; 2026-11-11 rename (user: "Sw8nth"). was: s_head: .byte   $93, $8E, $9A, "SWINTH - 8 SID EDITION", $0D, $0D, 0
; 2026-12-06 screens: the startup strings below were replaced (labels: xscreens.inc l_*, and the
; values after this block). was:
; s_head: .byte   $93, $8E, $9A, "SW8NTH - SWINTH FOR 8 SIDS", $0D, $0D, 0
; s_sid:  .byte   "CHECKING FOR 8 SIDS... ", 0
; s_found: .byte  "FOUND", $0D, 0
; s_nosid: .byte  "NOT FOUND", $0D, $0D, "PLAYING ORIGINAL SWINTH", $0D, 0
; s_reu:  .byte   "CHECKING FOR REU... ", 0
; s_noreu: .byte  "NONE", $0D, $0D, "PLAYING ORIGINAL SWINTH", $0D, 0
; s_load: .byte   "LOADING ", 0
; s_ok:   .byte   "  OK", $0D, 0
; s_full: .byte   "  REU FULL", $0D, 0
; s_done: .byte   " SONGS LOADED", $0D, 0
fname:  .byte   "SONG-01"
; 2026-12-06 PAL/NTSC (first version, was):
; s_vid:  .byte   "CHECKING VIDEO STANDARD... ", 0
; s_ntsc: .byte   "NTSC", $0D, 0
; s_pal:  .byte   "PAL", $0D, "MUSIC RETUNED TO NTSC PITCH (KEY T)", $0D, 0
; s_paln: .byte   "PAL-N (DREAN)", $0D, 0
; 2026-12-06 screens: values (pval, right-aligned) and yellow lines (pyel)
s_ntsc: .byte   "NTSC", 0
s_pal:  .byte   "PAL", 0
s_paln: .byte   "PAL-N (DREAN)", 0
s_vidL: .byte   <s_ntsc, <s_pal, <s_paln
s_vidH: .byte   >s_ntsc, >s_pal, >s_paln
s_retn: .byte   "MUSIC RETUNED TO NTSC PITCH", 0
s_fnd:  .byte   "FOUND", 0
s_notf: .byte   "NOT FOUND", 0
s_none: .byte   "NONE", 0
s_orig: .byte   "PLAYING ORIGINAL SWINTH", 0
s_songs: .byte  "SONGS", 0
s_full: .byte   "REU FULL", 0

; ---------------------------------------------------------------- jingle player (KERNAL IRQ)
jinstall:
        sei
        lda     $0314
        sta     jold+1
        lda     $0315
        sta     jold+2
        lda     #<jirq
        sta     $0314
        lda     #>jirq
        sta     $0315
        cli
        rts

juninstall:
        sei
        lda     jold+1
        sta     $0314
        lda     jold+2
        sta     $0315
        lda     #0
        sta     jact
        cli
        rts

jirq:   jsr     jtick
jold:   jmp     $EA31           ; patched by jinstall: the vector it replaced

; A = clip index (0 = 23, 1 = 5, 2 = 16)
jplay:  pha
        lda     #0
        sta     jact            ; IRQ ignores the player while it is set up
        ; 2026-11-11: every clip starts from cleared SIDs (= the model's and the preview's start state;
        ; clip 16 never sets voice 1's frequency low byte at its start, so it inherited the last clip's)
        jsr     sidclr
        ; 2026-11-11 (2nd): user: still "the wrong clip a lot of the time". Measured in VICE: the 13 clip-16
        ; plays differ (correlation 0.16-0.96). Zeroing registers stops the oscillators but does not reset
        ; them: chip 0 and the chorus chip (F +- F/256) start at random relative phase, and clip 16's
        ; 133 ms octave steps are far shorter than their beat (0.5-4 Hz), so a random set of steps cancels.
        ; Fix: TEST on/off on every voice of all 8 SIDs = every oscillator at 0, held there (frequency 0)
        ; until the clip's first frequency write -> the same phases on every play.
        jsr     osreset
        ; 3rd: VICE after osreset: correlation 0.65-0.92 and level 2x apart. The envelope rate counter
        ; free-runs and is not reset by any write (ADSR delay bug: an attack can wait up to 32768 cycles).
        ; Clip 16 gates on with sustain 4 and raises it to 8 one frame later: whether the attack is done
        ; by then decides the level, per SID. With AD/SR = 0 (rate period 9) for > 33 ms every counter
        ; has wrapped and runs 0..9: the attack then starts at once, on all 8 SIDs, every time.
        lda     #3              ; 50 ms
        jsr     delay
        pla
        tax                     ; was: jplay: tax / lda #0 / sta jact
        lda     jclipL,x
        sta     jget+1
        lda     jclipH,x
        sta     jget+2
        lda     #0
        sta     jwt
        ldx     #24
@c:     sta     jfs,x
        dex
        bpl     @c
        lda     #1
        sta     jact
        rts

jwait:  lda     jact
        bne     jwait
        rts

jtick:  lda     jact
        beq     @x
        lda     jwt
        beq     @rd
        dec     jwt
@x:     rts
@rd:    jsr     jget
        cmp     #$FF
        beq     @end
        cmp     #TICKEND
        bcs     @tk
        tax                     ; reg
        jsr     jget            ; value
        jsr     jwrite
        jmp     @rd
@tk:    sbc     #TICKEND        ; carry set
        sta     jwt
        rts
@end:   lda     #0
        sta     jact
        rts

jget:   lda     $FFFF
        inc     jget+1
        bne     @x
        inc     jget+2
@x:     rts

; A = value -> Jumpman register X, widened (model: xjingle.widen, same write order)
; 2026-12-06 PAL/NTSC: retune on + frequency register -> jwpal (chip 0 gets the scaled pair, chips
; 1-3 are widened from it). Otherwise unchanged; the widening reads jps (= jfs, copied below).
; was: jwrite: sta     SL0,x
jwrite: bit     retune
        bpl     @nt
        ldy     jkind,x
        bpl     jwpal
@nt:    sta     SL0,x
        sta     SR0,x
        cpx     #24
        jeq     @vol
        ldy     jkind,x
        bpl     @freq
        sta     SL1,x
        sta     SR1,x
        sta     SL2,x
        sta     SR2,x
        sta     SL3,x
        sta     SR3,x
        rts
@freq:  sta     jfs,x
        tya
        tax                     ; X = voice offset 0/7/14; F = jfs,x / jfs+1,x
        lda     jfs,x           ; 2026-12-06: widening reads the pair as written to chip 0
        sta     jps,x
        lda     jfs+1,x
        sta     jps+1,x
        jmp     jwide
@vol:   pha
        and     #$F0
        sta     jt
        pla
        and     #$0F
        tay
        lda     jv1,y
        ora     jt
        sta     SL1+24
        sta     SR1+24
        lda     jv2,y
        ora     jt
        sta     SL2+24
        sta     SR2+24
        lda     jv3,y
        ora     jt
        sta     SL3+24
        sta     SR3+24
        rts

; 2026-12-06 PAL: frequency register X = A, voice offset Y. Chip 0 (left, right) gets the shadow pair
; scaled to NTSC pitch, lo then hi; chips 1-3 are widened from the scaled pair.
jwpal:  sta     jfs,x
        tya
        tax
        lda     jfs,x
        ldy     jfs+1,x
        jsr     fscale
        sta     jps,x
        sta     SL0,x
        sta     SR0,x
        tya
        sta     jps+1,x
        sta     SL0+1,x
        sta     SR0+1,x
; 2026-12-06: widening of the pair jps,x / jps+1,x (X = voice offset). Same code as before, which
; read jfs (all 'jfs' below were 'jfs').
jwide:  lda     jps+1,x         ; chip 1: octave up (unless it would overflow)
        bmi     @up0
        lda     jps,x
        asl
        sta     SL1,x
        sta     SR1,x
        lda     jps+1,x
        rol
        sta     SL1+1,x
        sta     SR1+1,x
        jmp     @dn
@up0:   lda     jps,x
        sta     SL1,x
        sta     SR1,x
        lda     jps+1,x
        sta     SL1+1,x
        sta     SR1+1,x
@dn:    lda     jps+1,x         ; chip 2: octave down
        lsr
        sta     jt
        lda     jps,x
        ror
        sta     SL2,x
        sta     SR2,x
        lda     jt
        sta     SL2+1,x
        sta     SR2+1,x
        clc                     ; chip 3: left F + F/256, right F - F/256
        lda     jps,x
        adc     jps+1,x
        sta     SL3,x
        lda     jps+1,x
        adc     #0
        sta     SL3+1,x
        sec
        lda     jps,x
        sbc     jps+1,x
        sta     SR3,x
        lda     jps+1,x
        sbc     #0
        sta     SR3+1,x
        rts
; 2026-12-06: @vol moved up (before jwpal, so jwrite's local labels stay in reach). was here:
; @vol:   pha
;         and     #$F0
;         sta     jt
;         pla
;         and     #$0F
;         tay
;         lda     jv1,y
;         ora     jt
;         sta     SL1+24
;         sta     SR1+24
;         lda     jv2,y
;         ora     jt
;         sta     SL2+24
;         sta     SR2+24
;         lda     jv3,y
;         ora     jt
;         sta     SL3+24
;         sta     SR3+24
;         rts

; register -> voice offset for frequency registers, $FF for the rest
jkind:  .byte   0, 0, $FF, $FF, $FF, $FF, $FF, 7, 7, $FF, $FF, $FF, $FF, $FF, 14, 14
        .byte   $FF, $FF, $FF, $FF, $FF, $FF, $FF, $FF, $FF
        .include "xjingle.inc"  ; jclipL/H, jv1-3, clip streams (generated by build.py / xjingle.py)
