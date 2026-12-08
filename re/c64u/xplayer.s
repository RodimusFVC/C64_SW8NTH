; xplayer.s - extra-voice player + SID1 stereo mirror for the Swinth 8-SID test build.
; Behaviour spec + Python reference: xdata.py (XRef). verify.py checks this against it.
;
; Hooks (patched into swinth_fixed.prg by build.py):
;   stub $02E4  JMP $9000  -> JMP xentry       (every command + every tick passes here)
;   player $91CD JMP $02F3 -> JMP xtickexit    (end of Synth Sample's tick)
;   player STA $D4rr(,X)   -> JSR mirror_rr    (write SID1 and its right twin)
; Runs with BASIC+KERNAL banked out, I/O in (stub sets $01 = $35).
;
; Config symbols come from build.py (-D): R0 (SID1 right twin), and the generated include
; xconf.inc / xtabs.inc (SID config). v3: song data lives in SONGn files, loaded into the REU.

        .setcpu "6502"
        .macpack longbranch
        .include "xconf.inc"

PLAYER  = $9000
TICKRET = $02F3

        .segment "CODE"

; ---------------------------------------------------------------- hooks
xentry: cpx     #$30
        beq     @go
        stx     xcmdv
        jsr     xcmd
        ldx     xcmdv
@go:    jmp     PLAYER

xtickexit:
        inc     frames          ; v4 Swish: frame counter
        jsr     xtick
        jsr     xlev            ; v4 Swish: meter levels
        lda     rtpend          ; 2026-12-06: T pressed -> retune what is sounding now
        beq     @r
        jsr     retouch
@r:     jmp     TICKRET

; ---------------------------------------------------------------- v3 startup loader
; Patched in at $0E06 (was JSR $1301, the one-shot relocator). Runs once, before the relocator,
; with BASIC + KERNAL in. If an REU is present: LOAD "SONG1".."SONG9" (whatever exists) to STAGE,
; stash each into the REU back to back (256-byte aligned) and note it in the directory.
; No REU, or no files: Swinth plays exactly as the original. Then it runs the relocator.
BUF     = $E000                 ; song block buffer (RAM under KERNAL, read with ROMs out)
STAGE   = $A000                 ; LOAD buffer before relocation (relocator fills it later)
SETLFS  = $FFBA
SETNAM  = $FFBD
LOAD    = $FFD5
CHROUT  = $FFD2
OPEN    = $FFC0                 ; 2026-12-06: drive error channel (xintro.s drvclr)
CLOSE   = $FFC3
CHKIN   = $FFC6
CLRCHN  = $FFCC
CHRIN   = $FFCF

; v5: xinit is now in xintro.s (8-SID check, Jumpman jingles, REU size, SONG-01..SONG-99). v3 loader:
; v3 (was): xinit:  jsr     reudetect
; v3 (was):         jcs     @done
; v3 (was):         ldx     #0
; v3 (was): @msg:   lda     loadmsg,x
; v3 (was):         beq     @m2
; v3 (was):         jsr     CHROUT
; v3 (was):         inx
; v3 (was):         bne     @msg
; v3 (was): @m2:    lda     #0
; v3 (was):         sta     reuhi
; v3 (was):         sta     reubank
; v3 (was):         lda     #1
; v3 (was):         sta     sn
; v3 (was): @song:  lda     sn
; v3 (was):         clc
; v3 (was):         adc     #$30
; v3 (was):         sta     fname+4
; v3 (was):         lda     #5
; v3 (was):         ldx     #<fname
; v3 (was):         ldy     #>fname
; v3 (was):         jsr     SETNAM
; v3 (was):         lda     $BA             ; device we were loaded from (8 if unset)
; v3 (was):         cmp     #8
; v3 (was):         bcs     @dv
; v3 (was):         lda     #8
; v3 (was): @dv:    tax
; v3 (was):         lda     #1
; v3 (was):         ldy     #0              ; SA 0: load to X/Y
; v3 (was):         jsr     SETLFS
; v3 (was):         lda     #0
; v3 (was):         ldx     #<STAGE
; v3 (was):         ldy     #>STAGE
; v3 (was):         jsr     LOAD
; v3 (was):         jcs     @next
; v3 (was):         txa                     ; X/Y = end address
; v3 (was):         sec
; v3 (was):         sbc     #<STAGE
; v3 (was):         sta     lenL
; v3 (was):         tya
; v3 (was):         sbc     #>STAGE
; v3 (was):         sta     lenH
; v3 (was):         ora     lenL
; v3 (was):         beq     @next
; v3 (was):         ldx     sn
; v3 (was):         dex
; v3 (was):         lda     reuhi
; v3 (was):         sta     dhi,x
; v3 (was):         lda     reubank
; v3 (was):         sta     dbank,x
; v3 (was):         lda     lenL
; v3 (was):         sta     dlenL,x
; v3 (was):         lda     lenH
; v3 (was):         sta     dlenH,x
; v3 (was):         lda     #1
; v3 (was):         sta     dpres,x
; v3 (was):         sei                     ; stash STAGE -> REU; BASIC ROM out so DMA reads the RAM
; v3 (was):         lda     $01
; v3 (was):         pha
; v3 (was):         lda     #$35
; v3 (was):         sta     $01
; v3 (was):         lda     #<STAGE
; v3 (was):         sta     $DF02
; v3 (was):         lda     #>STAGE
; v3 (was):         sta     $DF03
; v3 (was):         lda     #0
; v3 (was):         sta     $DF04
; v3 (was):         lda     reuhi
; v3 (was):         sta     $DF05
; v3 (was):         lda     reubank
; v3 (was):         sta     $DF06
; v3 (was):         lda     lenL
; v3 (was):         sta     $DF07
; v3 (was):         lda     lenH
; v3 (was):         sta     $DF08
; v3 (was):         lda     #0
; v3 (was):         sta     $DF0A
; v3 (was):         lda     #$90            ; execute now, C64 -> REU
; v3 (was):         sta     $DF01
; v3 (was):         pla
; v3 (was):         sta     $01
; v3 (was):         cli
; v3 (was):         lda     lenL            ; next free REU page
; v3 (was):         beq     @np
; v3 (was):         inc     lenH
; v3 (was): @np:    lda     reuhi
; v3 (was):         clc
; v3 (was):         adc     lenH
; v3 (was):         sta     reuhi
; v3 (was):         bcc     @dot
; v3 (was):         inc     reubank
; v3 (was): @dot:   lda     #$2E            ; '.'
; v3 (was):         jsr     CHROUT
; v3 (was): @next:  inc     sn
; v3 (was):         lda     sn
; v3 (was):         cmp     #10
; v3 (was):         jcc     @song
; v3 (was): @done:  jmp     $1301

; carry clear = REU registers present at $DF02/$DF03
reudetect:
        lda     #$55
        sta     $DF02
        lda     #$AA
        sta     $DF03
        lda     $DF02
        cmp     #$55
        bne     @no
        lda     $DF03
        cmp     #$AA
        bne     @no
        lda     #$AA
        sta     $DF02
        lda     $DF02
        cmp     #$AA
        bne     @no
        clc
        rts
@no:    sec
        rts

; v3 (was): loadmsg: .byte  $0D, "LOADING SONGS", 0
; v3 (was): fname:  .byte   "SONG0"
        .include "xintro.s"     ; v5 startup: 8-SID check, jingles, REU size, SONG-01.. loader (xinit)

; ---------------------------------------------------------------- SID1 mirror (abs,X)
; 2026-12-06 PAL/NTSC: a frequency write (reg 0 / 1; X = voice offset 0/7/14) always updates the
; shadow pair sslo/sshi. retune off (NTSC, PAL-N, or T): the original two writes, unchanged (verify
; A/B). retune on (PAL machine): both registers from the shadow pair, scaled to NTSC pitch (fscale).
; A, X, Y and flags preserved, as the STA these replace.
; was: m00:    sta     $D400,x
; was:         sta     R0+$00,x
; was:         rts
; was: m01:    sta     $D401,x
; was:         sta     R0+$01,x
; was:         rts
m00:    php
        sta     sslo,x
        bit     retune
        bmi     mfr
        plp
        sta     $D400,x
        sta     R0+$00,x
        rts
m01:    php
        sta     sshi,x
        bit     retune
        bmi     mfr
        plp
        sta     $D401,x
        sta     R0+$01,x
        rts
mfr:    pha
        tya
        pha
        jsr     mpair
        pla
        tay
        pla
        plp
        rts
; mpair: voice X's shadow pair -> its frequency registers (lo then hi, left and right twin),
; scaled when retune is on. X preserved.
mpair:  lda     sslo,x
        ldy     sshi,x
        bit     retune
        bpl     @w
        jsr     fscale
@w:     sta     $D400,x
        sta     R0+$00,x
        tya
        sta     $D401,x
        sta     R0+$01,x
        rts

; fscale: A/Y = frequency lo/hi -> A/Y = f + (39 f + 512) >> 10, at most $FFFF. X preserved.
; 1 + 39/1024 = 1.038086 vs NTSC/PAL clock 1022727/985249 = 1.038040 (+0.08 cent).
; Model: xdata.pal_scale.
fscale: sta     fr0
        sty     fr1
        sta     fa0             ; acc = f
        sty     fa1
        sta     fs0             ; fs = f, doubled as we go
        sty     fs1
        lda     #0
        sta     fa2
        sta     fs2
        jsr     fsdbl           ; 2f
        jsr     fsadd           ; acc = 3f
        jsr     fsdbl           ; 4f
        jsr     fsadd           ; acc = 7f
        jsr     fsdbl           ; 8f
        jsr     fsdbl           ; 16f
        jsr     fsdbl           ; 32f
        jsr     fsadd           ; acc = 39f
        lda     fa1             ; + 512
        clc
        adc     #2
        sta     fa1
        bcc     @r
        inc     fa2
@r:     lsr     fa2             ; delta = acc >> 10 = (fa2:fa1) >> 2
        ror     fa1
        lsr     fa2
        ror     fa1
        lda     fr0
        clc
        adc     fa1
        sta     fa0
        lda     fr1
        adc     fa2
        tay
        bcs     @max
        lda     fa0
        rts
@max:   lda     #$FF
        tay
        rts
fsdbl:  asl     fs0
        rol     fs1
        rol     fs2
        rts
fsadd:  clc
        lda     fa0
        adc     fs0
        sta     fa0
        lda     fa1
        adc     fs1
        sta     fa1
        lda     fa2
        adc     fs2
        sta     fa2
        rts

; retouch: T pressed (rtpend set by xkeys, run from the tick): rewrite every sounding frequency in
; the new tuning now, instead of at the next note. Synth Sample's 3 voices from the shadow pairs,
; extra voices from F (a vibrato voice gets its next vibrato step on the following tick anyway).
retouch:
        lda     #0
        sta     rtpend
        ldx     #0
        jsr     mpair
        ldx     #7
        jsr     mpair
        ldx     #14
        jsr     mpair
        ldx     #0
@v:     cpx     nvoices
        bcs     @x
        lda     act,x
        beq     @n
        lda     FL,x
        ora     FH,x
        beq     @n
        jsr     setbase
        lda     FL,x
        sta     tL
        lda     FH,x
        sta     tH
        jsr     wfreq
@n:     inx
        bne     @v
@x:     rts

m02:    sta     $D402,x
        sta     R0+$02,x
        rts
m03:    sta     $D403,x
        sta     R0+$03,x
        rts
m04:    sta     $D404,x
        sta     R0+$04,x
        jmp     gss             ; v4 Swish: gate on/off -> meters / react (was: rts)
m05:    sta     $D405,x
        sta     R0+$05,x
        rts
m06:    sta     $D406,x
        sta     R0+$06,x
        rts
; (abs)
n16:    sta     $D416
        sta     R0+$16
        rts
n17:    sta     $D417
        sta     R0+$17
        rts
n18:    sta     $D418
        sta     R0+$18
        sta     ovol            ; remembered for chips with follow=1
        rts

; ---------------------------------------------------------------- helpers
; wreg: A -> register Y of the current voice/chip, left and right twin
; v4 Swish: control register (Y=4) also reports gate on/off; flags preserved (php/plp)
; was: wreg: sta $FFFF,y / sta $FFFF,y / rts ; wL = wreg+1 ; wR = wreg+4
wreg:   php
        sta     $FFFF,y
        sta     $FFFF,y
        cpy     #4
        beq     @g
        plp
        rts
@g:     jmp     wgate
wL      = wreg+2
wR      = wreg+5

; 2026-12-06 PAL/NTSC: wfreq: tL/tH -> registers 0 then 1 of the current voice (wreg), scaled to
; NTSC pitch when retune is on. retune off: the same two wreg calls as before. X preserved.
wfreq:  lda     tL
        ldy     tH
        bit     retune
        bpl     @w
        jsr     fscale
@w:     sty     fwh
        ldy     #0
        jsr     wreg
        lda     fwh
        ldy     #1
        jmp     wreg

; setbase: point wreg at voice X
setbase:
        lda     vbLlo,x
        sta     wL
        lda     vbLhi,x
        sta     wL+1
        lda     vbRlo,x
        sta     wR
        lda     vbRhi,x
        sta     wR+1
        rts

; fetch: next byte at fp -> A (N/Z set from value). X, Y preserved.
; v2: while a COPY is active (ccL/ccH != 0) count bytes; when the count reaches 0,
; continue at the return address crL/crH.
fetch:  lda     $FFFF
        inc     fp
        bne     @x
        inc     fp+1
@x:     pha
        lda     ccL
        ora     ccH
        beq     @done
        lda     ccL
        bne     @d1
        dec     ccH
@d1:    dec     ccL
        lda     ccL
        ora     ccH
        bne     @done
        lda     crL
        sta     fp
        lda     crH
        sta     fp+1
@done:  pla
        rts
fp      = fetch+1

; voice X stream state <-> fetch globals
loadptr:
        lda     ptrL,x
        sta     fp
        lda     ptrH,x
        sta     fp+1
        lda     vccL,x
        sta     ccL
        lda     vccH,x
        sta     ccH
        lda     vcrL,x
        sta     crL
        lda     vcrH,x
        sta     crH
        rts

saveptr:
        lda     fp
        sta     ptrL,x
        lda     fp+1
        sta     ptrH,x
        lda     ccL
        sta     vccL,x
        lda     ccH
        sta     vccH,x
        lda     crL
        sta     vcrL,x
        lda     crH
        sta     vcrH,x
        rts

; ---------------------------------------------------------------- command
xcmd:   ldx     #8
@rel:   lda     wave,x          ; release every voice that ever sounded
        beq     @off
        jsr     setbase
        lda     wave,x
        and     #$FE
        ldy     #4
        jsr     wreg
@off:   lda     #0
        sta     act,x
        dex
        bpl     @rel
        ; 2026-11-11, user (hardware): "force 'silence' on all the chips between tracks or when skipping -
        ; i skipped one and some note held in a weird way". The release above lets long releases ring on
        ; (and a released voice's vibrato is no longer updated). Now every command (song start, skip,
        ; stop) also zeroes all 25 registers of all 8 SIDs, SID1 included, before Synth Sample's player
        ; sees the command (= power-on state, which every Synth Sample song starts from when played first).
        ; 8-SID edition only (plain Swinth unchanged).
        lda     have8
        beq     @nosil
        jsr     xsilence
@nosil:
        lda     #0
        sta     nchips
        sta     nvoices
        sta     solo            ; v3.1
        sta     ccL             ; v2: header is read with fetch, no COPY active
        sta     ccH
        ldx     xsong           ; v5: song number from the main loop (xnext); 0 = derive it from
        lda     #0              ; the command, as v3 did
        sta     xsong
        txa
        bne     @bysong
        lda     xcmdv
        jeq     @done           ; 0 = uninstall
        sec
        sbc     #1
        and     #$0F
        cmp     #9
        jcs     @done           ; $0A stop etc.
        tax                     ; v3: song index 0..8 -> REU directory
        jmp     @have
@bysong: dex                    ; v5: index 0..98
        ; v5: song files are loaded without gaps -> index < nsongs (was: lda dpres,x / jeq @done)
@have:  cpx     nsongs
        jcs     @done           ; no song file loaded for this song
        stx     xidx
        lda     #<BUF           ; fetch the song's block REU -> BUF ($01 = $35 here: I/O in)
        sta     $DF02
        lda     #>BUF
        sta     $DF03
        lda     #0
        sta     $DF04
        lda     dhi,x
        sta     $DF05
        lda     dbank,x
        sta     $DF06
        lda     dlenL,x
        sta     $DF07
        lda     dlenH,x
        sta     $DF08
        lda     #0
        sta     $DF0A
        lda     #$91            ; execute now, REU -> C64
        sta     $DF01
        lda     #<BUF
        sta     fp
        lda     #>BUF
        sta     fp+1
        jsr     fetch
        ; v3.1 solo song: header bit 7. No Synth Sample song underneath: it is handed the stop
        ; command instead, and xtick holds $02DB until the extra voices end (song keeps its length).
        ; was: sta nchips
        cmp     #$80
        bcs     @solo           ; v5 (was: bcc @nsolo)
        ldy     xidx            ; v5: song 10+ has no Synth Sample song underneath: always solo
        cpy     #9
        bcc     @nsolo
@solo:  and     #$7F
        ldy     #1
        sty     solo
        ldy     #$0A
        sty     xcmdv           ; xentry passes this to the player: stop
@nsolo: sta     nchips
        tay                     ; v5: placeholder file (0 chips) = Synth Sample's song only
        jeq     @done
        sta     cc
        asl
        adc     cc
        sta     nvoices
        lda     #0
        sta     cc
        sta     vb
@chip:  ldx     cc
        jsr     fetch
        sta     cvol,x
        jsr     fetch
        sta     cfol,x
        beq     @nofol
        lda     fp              ; volume map lives in the data, 16 bytes
        sta     cmapL,x
        lda     fp+1
        sta     cmapH,x
        lda     fp
        clc
        adc     #16
        sta     fp
        bcc     @nofol
        inc     fp+1
@nofol: ldx     vb
        jsr     setbase
        lda     #0
        ldy     #$15
        jsr     wreg
        ldy     #$16
        jsr     wreg
        ldy     #$17
        jsr     wreg
        ldx     cc
        lda     cvol,x
        ldy     #$18
        jsr     wreg
        ldx     vb
        lda     #3
        sta     kk
@voice: jsr     fetch
        sta     ptrL,x
        jsr     fetch
        sta     ptrH,x
        ora     ptrL,x
        beq     @na
        lda     #1
@na:    sta     act,x
        lda     #0
        sta     vccL,x          ; v2: no COPY active
        sta     vccH,x
        sta     FL,x
        sta     FH,x
        sta     vs,x
        sta     gateL,x
        sta     gateH,x
        sta     waitH,x
        lda     #1
        sta     waitL,x
        inx
        dec     kk
        bne     @voice
        stx     vb
        inc     cc
        lda     cc
        cmp     nchips
        jcc     @chip
@done:  rts

; all 25 registers of all 8 SIDs = 0 (same order as xintro's sidclr: SID 7..0, register 24..0).
; No zero page: $FB/$FC are only free before the title.
xsilence:
        ldx     #7
@c:     lda     sidlo,x
        sta     @st+1
        lda     sidhi,x
        sta     @st+2
        lda     #0
        ldy     #24
@st:    sta     $D400,y         ; address patched above
        dey
        bpl     @st
        dex
        bpl     @c
        ldx     #14             ; 2026-12-06: SID1's frequency shadows follow the registers (0)
@z:     sta     sslo,x
        sta     sshi,x
        dex
        bpl     @z
        rts

; ---------------------------------------------------------------- tick
xtick:  lda     solo            ; v3.1 solo song: keep Swinth's main loop waiting ($02DB != 0)
        beq     @nsolo          ; until every extra voice has ended
        ldx     #8
@sc:    lda     act,x
        bne     @busy
        dex
        bpl     @sc
        lda     #0
        sta     solo
        sta     $02DB           ; song over: the main loop starts the next song
        beq     @nsolo
@busy:  lda     #$0A
        sta     $02DB
@nsolo: lda     nchips
        bne     @go
        rts
@go:    ldx     #0
@vloop: lda     act,x
        bne     @live
        jmp     @next
@live:  jsr     setbase
        ; (1) gate countdown
        lda     gateL,x
        ora     gateH,x
        beq     @wait
        lda     gateL,x
        bne     @g1
        dec     gateH,x
@g1:    dec     gateL,x
        lda     gateL,x
        ora     gateH,x
        bne     @wait
        lda     wave,x
        ldy     #4
        jsr     wreg
        ; (2) wait countdown
@wait:  lda     waitL,x
        bne     @w1
        dec     waitH,x
@w1:    dec     waitL,x
        lda     waitL,x
        ora     waitH,x
        beq     @fetch
        jmp     @vib
@fetch: jsr     loadptr
@ev:    jsr     fetch
        beq     @end
        cmp     #1
        beq     @inst
        cmp     #2
        jeq     @w8
        cmp     #3
        jeq     @w16
        cmp     #4
        jeq     @n8
        cmp     #5
        bne     @c6
        jmp     @n16
@c6:    cmp     #6
        bne     @end            ; unknown op: stop voice
        jmp     @copy
@end:   lda     #0
        sta     act,x
        jsr     saveptr
        jmp     @next
@inst:  jsr     fetch
        sta     wave,x
        jsr     fetch
        ldy     #5
        jsr     wreg
        jsr     fetch
        ldy     #6
        jsr     wreg
        jsr     fetch
        ldy     #2
        jsr     wreg
        jsr     fetch
        ldy     #3
        jsr     wreg
        jsr     fetch
        sta     vs,x
        jsr     fetch
        sta     vd,x
        jmp     @ev
@copy:  jsr     fetch           ; v2 COPY al ah nl nh (never nested)
        sta     tL
        jsr     fetch
        sta     tH
        jsr     fetch
        sta     tN
        jsr     fetch
        sta     ccH
        lda     tN
        sta     ccL
        lda     fp
        sta     crL
        lda     fp+1
        sta     crH
        lda     tL
        sta     fp
        lda     tH
        sta     fp+1
        jmp     @ev
@w8:    jsr     fetch
        sta     waitL,x
        lda     #0
        sta     waitH,x
        jmp     @evdone
@w16:   jsr     fetch
        sta     waitL,x
        jsr     fetch
        sta     waitH,x
        jmp     @evdone
@n8:    jsr     fetch
        sta     FL,x
        jsr     fetch
        sta     FH,x
        jsr     fetch
        sta     gateL,x
        lda     #0
        sta     gateH,x
        jsr     fetch
        sta     waitL,x
        lda     #0
        sta     waitH,x
        jmp     @note
@n16:   jsr     fetch
        sta     FL,x
        jsr     fetch
        sta     FH,x
        jsr     fetch
        sta     gateL,x
        jsr     fetch
        sta     gateH,x
        jsr     fetch
        sta     waitL,x
        jsr     fetch
        sta     waitH,x
; 2026-12-06 PAL/NTSC: frequency through wfreq. was:
; @note:  lda     FL,x
;         ldy     #0
;         jsr     wreg
;         lda     FH,x
;         ldy     #1
;         jsr     wreg
@note:  lda     FL,x
        sta     tL
        lda     FH,x
        sta     tH
        jsr     wfreq
        lda     wave,x
        ora     #1
        ldy     #4
        jsr     wreg
        lda     FL,x            ; D = F >> vs, D2 = D << 1
        sta     tL
        lda     FH,x
        sta     tH
        ldy     vs,x
        beq     @d0
@sh:    lsr     tH
        ror     tL
        dey
        bne     @sh
@d0:    lda     tL
        sta     DL,x
        lda     tH
        sta     DH,x
        asl     tL
        rol     tH
        lda     tL
        sta     D2L,x
        lda     tH
        sta     D2H,x
        lda     vd,x
        sta     vdc,x
        lda     #0
        sta     ph,x
@evdone:
        jsr     saveptr
        ; (3) vibrato
@vib:   lda     vs,x
        jeq     @next
        lda     FL,x
        ora     FH,x
        jeq     @next
        lda     vdc,x
        beq     @vw
        dec     vdc,x
        jmp     @next
@vw:    ldy     ph,x
        lda     tri,y
        beq     @c0
        cmp     #1
        beq     @c1
        cmp     #2
        beq     @c2
        cmp     #3
        beq     @c3
        ; 4: F - D2
        sec
        lda     FL,x
        sbc     D2L,x
        sta     tL
        lda     FH,x
        sbc     D2H,x
        sta     tH
        jmp     @vwr
@c3:    sec
        lda     FL,x
        sbc     DL,x
        sta     tL
        lda     FH,x
        sbc     DH,x
        sta     tH
        jmp     @vwr
@c2:    clc
        lda     FL,x
        adc     D2L,x
        sta     tL
        lda     FH,x
        adc     D2H,x
        sta     tH
        jmp     @vwr
@c1:    clc
        lda     FL,x
        adc     DL,x
        sta     tL
        lda     FH,x
        adc     DH,x
        sta     tH
        jmp     @vwr
@c0:    lda     FL,x
        sta     tL
        lda     FH,x
        sta     tH
; 2026-12-06 PAL/NTSC: frequency through wfreq. was:
; @vwr:   lda     tL
;         ldy     #0
;         jsr     wreg
;         lda     tH
;         ldy     #1
;         jsr     wreg
@vwr:   jsr     wfreq
        inc     ph,x
        lda     ph,x
        cmp     #12
        bne     @next
        lda     #0
        sta     ph,x
@next:  inx
        cpx     nvoices
        bcs     @fol
        jmp     @vloop
        ; follow Synth Sample's master volume
@fol:   ldx     #0
        stx     cc
@floop: lda     cfol,x
        beq     @fnext
        lda     cmapL,x
        sta     @map+1
        lda     cmapH,x
        sta     @map+2
        lda     vbase3,x
        tax
        jsr     setbase
        lda     ovol
        and     #$0F
        tay
@map:   lda     $FFFF,y
        ldy     #$18
        jsr     wreg
@fnext: inc     cc
        ldx     cc
        cpx     nchips
        bcc     @floop
        rts

tri:    .byte   0,1,2,2,2,1,0,3,4,4,4,3
vbase3: .byte   0,3,6
        .include "xtabs.inc"

        .include "xswish.s"     ; v4 Swish extras (R / G / M, title text)
        .include "xscreen.s"    ; 2026-12-06: startup / keys / credits screens

; ---------------------------------------------------------------- state (zero at load)
frames: .byte   0               ; v4 Swish
lastf:  .byte   0
lastr:  .byte   0
rev:    .byte   0
rcount: .byte   0
mreact: .byte   0
mgrad:  .byte   0
mmeter: .byte   0
grow:   .byte   0
phase:  .byte   0
gtmp:   .byte   0
gsx:    .byte   0
mv:     .byte   0
lev:    .res    12
gt:     .res    12
xcmdv:  .byte   0
solo:   .byte   0               ; v3.1: 1 = current song is a solo song
sn:     .byte   0
lenL:   .byte   0
lenH:   .byte   0
reuhi:  .byte   0
reubank: .byte  0
; v3 (was): dpres: .res 9 / dhi, dbank, dlenL, dlenH: .res 9   (REU directory, index = song-1)
dhi:    .res    99              ; v5 REU directory, index = song-1, songs 0..nsongs-1
dbank:  .res    99
dlenL:  .res    99
dlenH:  .res    99
nsongs: .byte   0               ; v5: song files loaded
have8:  .byte   0               ; 2026-11-11: 1 = 8 SIDs found at startup (xcmd silences them on commands)
vidstd: .byte   0               ; 2026-12-06: 0 NTSC, 1 PAL, 2 PAL-N (Drean), from paldetect
retune: .byte   0               ; 2026-12-06: bit 7 = frequencies scaled to NTSC pitch (PAL; T toggles)
rtpend: .byte   0               ; 2026-12-06: T pressed, the tick rewrites the sounding frequencies
sslo:   .res    15              ; 2026-12-06: SID1 frequency shadow, index = voice offset 0/7/14
sshi:   .res    15
fr0:    .byte   0               ; 2026-12-06 fscale / wfreq temporaries
fr1:    .byte   0
fa0:    .byte   0
fa1:    .byte   0
fa2:    .byte   0
fs0:    .byte   0
fs1:    .byte   0
fs2:    .byte   0
fwh:    .byte   0
jps:    .res    25              ; 2026-12-06: jingle frequency pairs as written (scaled on PAL)
snp:    .res    2               ; 2026-12-06 screens: scrnew's screen stream
dcol:   .byte   0               ; drawst colour
crplay: .byte   0               ; credits called from the play screen (songs keep going)
crpage: .byte   0
pvl:    .byte   0               ; pval / gridat temporary
srow:   .byte   0               ; loadall: row of the total
rfull:  .byte   0               ; loadall: REU full
nlen:   .byte   0               ; nbuf length (pdec / prsize)
pyt:    .byte   0
nbuf:   .res    8
cursong: .byte  0               ; 2026-12-07 SONGS screen: song playing now (0 = none, title screen)
splay:  .byte   0               ; SONGS opened from the play screen
scur:   .byte   0               ; cursor (song index 0..)
stp:    .byte   0               ; first song shown
tn:     .byte   0
sbw:    .byte   0
slen:   .byte   0
srev:   .byte   0
si:     .byte   0
sidx:   .byte   0
slbuf:  .res    40
seqlen: .byte   0               ; v5: songs in the play order = max(9, nsongs)
xsong:  .byte   0               ; v5: song number for the next command (xnext), 0 = from the command
xidx:   .byte   0
nbanks: .byte   0               ; v5: REU size in 64 KB banks (0 = 256)
nlim:   .byte   0
newhi:  .byte   0
newbank: .byte  0
numL:   .byte   0
numH:   .byte   0
pdz:    .byte   0
jbyte:  .byte   0
sdi:    .byte   0
sdacc:  .byte   0
sdcnt:  .byte   0
jact:   .byte   0               ; v5 jingle player
jwt:    .byte   0
jt:     .byte   0
jfs:    .res    25
dpend:  .byte   0               ; v5: first digit of a song number typed
dfirst: .byte   0
dtime:  .byte   0
dbord:  .byte   0
dtmp:   .byte   0
ovol:   .byte   0
nchips: .byte   0
nvoices: .byte  0
cc:     .byte   0
vb:     .byte   0
kk:     .byte   0
tL:     .byte   0
tH:     .byte   0
tN:     .byte   0
ccL:    .byte   0
ccH:    .byte   0
crL:    .byte   0
crH:    .byte   0
cvol:   .res    3
cfol:   .res    3
cmapL:  .res    3
cmapH:  .res    3
act:    .res    9
wave:   .res    9
ptrL:   .res    9
ptrH:   .res    9
waitL:  .res    9
waitH:  .res    9
gateL:  .res    9
gateH:  .res    9
FL:     .res    9
FH:     .res    9
DL:     .res    9
DH:     .res    9
D2L:    .res    9
D2H:    .res    9
vs:     .res    9
vd:     .res    9
vdc:    .res    9
ph:     .res    9
vccL:   .res    9
vccH:   .res    9
vcrL:   .res    9
vcrH:   .res    9

        ; v3: song data is no longer in the PRG (song files -> REU), see build.py
