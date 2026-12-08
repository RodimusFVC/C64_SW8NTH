; xswish.s - v4 Swish extras, .include'd by xplayer.s (same CODE segment).
; All three are toggles, OFF at start: Swinth looks exactly like the original until a key is pressed.
;   R  react:     music note-ons step the pen colour (the trail is striped in time with the music);
;                 every 8th step is a full colour event (new colour, repaint)
;   G  gradient:  per-cell colours (screen RAM = colours 1/2, colour RAM = colour 3) from a diagonal
;                 16-step ramp that drifts one row per frame; ramp = colour #1 & 3 (F1 / random colours
;                 change it)
;   M  meters:    8 sprites along the bottom = the 8 SIDs (left 4, right 4), 3 bars each = the 24 voices.
;                 Left and right twins play the same notes in this build, so each pair shares one block.
; Hooks (build.py patches, every original byte asserted):
;   $0F4D  EOR #$30 / CMP #$0A  -> JSR xkeys / NOP   (key handler, after all original keys)
;   $0E91  LDA $02DB / CMP #0..   -> JMP xnext        (v5: next song by number, 1..seqlen)
; v5 keys: 01-99 plays that song (border = DIGCUE until the 2nd digit, 3 s), + / - tail length.
;   $10DA  JMP $0968            -> JMP xpaint         (end of the colour repaint)
;   $1133  JMP $0956            -> JMP xrestart       (end of the restart: hires on + bitmap clear)
;   $0F47  JSR $0953            -> JSR xtotext        (STOP: back to text)
;   $1035  JMP $0E91            -> JMP xloop          (end of every animation step)
;   $0E1F.. title text pointer  -> xtitle             (full key list; the original stops at a stray $00)
;   2026-12-06: the title is now the KEYS screen (xscreen.s); xtitle is no longer used.
;   C (2026-12-06): credits screens, from here and from the title (xtget).
; Music side (no SID write added or changed; verify.py checks every write):
;   m04 (Synth Sample control register) and wreg with Y=4 (extra voices) report gate on/off -> gev;
;   xtickexit counts frames and decays the meter levels (xlev).

SLOT    = $0E02                 ; current pen colour slot 1..3
COL1    = $0DEB                 ; colour #1 (picks the gradient ramp)
REPAINT = $10C4                 ; colour repaint (ends in JMP xpaint)
COLEV   = $10DD                 ; colour event (bounce)
DIGCUE  = 1                     ; v5: border colour while waiting for a song number's 2nd digit
HIRESON = $0956
TOTEXT  = $0953
MAINLP  = $0E91
SPRBLK0 = $0340                 ; sprite blocks (VIC bank 0): tape buffer x3, after the bitmap x1
SPRBLK3 = $3F40

; ---------------------------------------------------------------- keys
xkeys:  cmp     #$52            ; R
        bne     @g
        lda     mreact
        eor     #1
        sta     mreact
        sec                     ; carry set -> the original BCS skips the digit code
        rts
@g:     cmp     #$47            ; G
        bne     @m
        lda     mgrad
        eor     #1
        sta     mgrad
        jsr     REPAINT         ; plain colours or gradient, now
        sec
        rts
@m:     cmp     #$4D            ; M
        bne     @t              ; 2026-12-06 (was: bne @p; v5 was: bne @d)
        lda     mmeter
        eor     #1
        sta     mmeter
        bne     @mon
        sta     $D015           ; off: sprites off
@mon:   sec
        rts
; 2026-12-06 T: PAL pitch correction on / off (PAL machines only; NTSC and PAL-N play as written).
; The tick rewrites the sounding frequencies at once (rtpend -> retouch).
@t:     cmp     #$54            ; T
        bne     @cr             ; 2026-12-06 screens (was: bne @p)
        lda     vidstd
        cmp     #1
        bne     @tx
        lda     retune
        eor     #$80
        sta     retune
        lda     #1
        sta     rtpend
@tx:    sec
        rts
; 2026-12-06 C: credits screens; the music keeps playing (credits calls xnext1). Back: a fresh
; animation (restart = hires on + bitmap clear, as H / V; repaint = colours + sprite pointers).
; User 2026-12-06: "yes" (music on, animation restarts).
@cr:    cmp     #$43            ; C
        bne     @sg             ; 2026-12-07 (was: bne @p)
        jsr     dcancel
        lda     #0
        sta     $D015           ; meters off while in text mode
        jsr     TOTEXT          ; text mode, vectors restored, screen cleared (as STOP)
        lda     #1
        sta     crplay
        jsr     credits
        jsr     $1128           ; restart (ends in xrestart)
        jsr     REPAINT         ; ends in xpaint
        sec
        rts
; 2026-12-07 S: the SONGS screen (xscreen.s songs), music on; back = a fresh animation, as after C
@sg:    cmp     #$53            ; S
        bne     @p
        jsr     dcancel
        lda     #0
        sta     $D015
        jsr     TOTEXT
        lda     #1
        sta     splay
        jsr     songs
        jsr     $1128
        jsr     REPAINT
        sec
        rts
; v4 (was): @d: eor #$30 / cmp #$0A / rts   (the two instructions this hook replaced: digits = tail)
; v5: + / - change the tail length (the original digit code does it: return A = d, carry clear),
;     digits are a two-digit song number (01-99). Carry set = key done, the original code skips.
@p:     cmp     #$2B            ; '+': longer tail
        bne     @mi
        lda     $0DEE           ; tail = 8d+7 -> d = tail/8
        lsr
        lsr
        lsr
        cmp     #9
        bcs     @ign            ; already 80
        adc     #1              ; carry clear
        rts
@mi:    cmp     #$2D            ; '-': shorter tail
        bne     @dg
        lda     $0DEE
        lsr
        lsr
        lsr
        beq     @ign            ; already 8
        sec
        sbc     #1
        clc
        rts
; 2026-12-07 SONGS screen: the two-digit song numbers are gone (user: S "could replace the entire song
; pick logic (00, 01, 02, etc)"); digits and every other key: ignored. was:
; @dg:    eor     #$30
;         cmp     #$0A
;         bcs     @ign            ; not a digit: ignored, as before
;         ldx     dpend
;         bne     @two
;         sta     dfirst          ; first digit: border shows it is waiting (3 s, see xloop)
;         inc     dpend
;         lda     frames
;         sta     dtime
;         lda     $D020
;         sta     dbord
;         lda     #DIGCUE
;         sta     $D020
; @ign:   sec
;         rts
; @two:   pha
;         jsr     dcancel
;         lda     dfirst          ; N = 10 * first + second
;         asl
;         sta     dtmp
;         asl
;         asl
;         adc     dtmp            ; carry clear (<= 90)
;         sta     dtmp
;         pla
;         clc
;         adc     dtmp
;         beq     @ign            ; 00: nothing
;         cmp     seqlen
;         beq     @ok
;         bcs     @ign            ; no such song
; @ok:    sta     $0E05           ; next song = N: xnext starts it
;         lda     #$0A            ; stop the current song, as SPACE does
;         sta     $02DB
;         jsr     $02DA
;         sec
;         rts
@dg:
@ign:   sec
        rts

; v5: half-typed song number cancelled: border back
dcancel:
        lda     dpend
        beq     @x
        lda     #0
        sta     dpend
        lda     dbord
        sta     $D020
@x:     rts

; v5: patched over the original $0E91 (start the next song when the player is idle). $0E05 now holds
; the next song NUMBER 1..99 ($91 = 1: the title code still resets it to that). Order 1..seqlen.
; 2026-12-06 screens: body moved to xnext1 (a subroutine), so the credits screen can keep the songs
; going while the music plays. was: xnext: lda $02DB / ... / @k: jmp $0EBC
xnext:  jsr     xnext1
        jmp     $0EBC
xnext1: lda     $02DB
        bne     @k
        lda     $0E05
        cmp     #$91
        bne     @n
        lda     #1
@n:     sta     xsong
        sta     cursong         ; 2026-12-07: the song playing now (SONGS screen)
        ldx     #$91            ; command: song 1 = $91 (poly, as the original), 2..9 = n,
        cmp     #1              ; 10+ = stop (no Synth Sample song; xcmd plays the file solo)
        beq     @c
        tax
        cmp     #10
        bcc     @c
        ldx     #$0A
@c:     stx     $02DB
        clc
        adc     #1
        cmp     seqlen
        beq     @s
        bcc     @s
        lda     #1
@s:     sta     $0E05
        jsr     $02DA
@k:     rts                     ; 2026-12-06 (was: @k: jmp $0EBC)

; ---------------------------------------------------------------- repaint / restart / exit
xpaint: jsr     $0968           ; original fill (uniform colours; also overwrites the sprite pointers)
xgfix:  lda     mgrad
        beq     sprptr
        lda     #0
@r:     pha
        jsr     drawrow
        pla
        clc
        adc     #1
        cmp     #25
        bne     @r
sprptr: ldx     #7
@p:     lda     sprpt,x
        sta     $07F8,x
        dex
        bpl     @p
        rts

; 2026-12-07 user: "Our VU meter blinks like crazy ... once they're turned on, they need to STAY ON".
; Cause: hires.o's fill loop ($0B38, run by every colour repaint = every colour event / F1-F5) filled
; $0400-$07FF, the sprite pointers $07F8-$07FF included; until xpaint put them back, the 8 meter sprites
; showed whatever memory the colour byte pointed at (verify check P: 8 wrong pointer writes per repaint).
; Patched: $0B38 -> JSR xfill / JMP $0B4D. Same fill, the 1000 screen cells only; the original loop's
; end state (X = Y = 0, $C3/$C4 = $0800, A = the fill byte).
xfill:  lda     $096E           ; the fill byte the original loop used
        ldx     #0
@f:     sta     $0400,x
        sta     $0500,x
        sta     $0600,x
        sta     $06E8,x         ; to $07E7: the sprite pointers above stay
        inx
        bne     @f
        ldy     #0
        sty     $C3
        ldy     #8
        sty     $C4
        ldy     #0
        rts

xrestart:
        lda     #0              ; 2026-12-06 screens: play colours (the text screens set blue / light blue)
        sta     $D020
        sta     $D021
        jsr     HIRESON
        jmp     xgfix

xtotext:
        jsr     dcancel         ; v5
        lda     #0
        sta     $D015
        jmp     TOTEXT

; ---------------------------------------------------------------- once per animation step
xloop:  lda     frames
        cmp     lastf
        jeq     @done           ; v5 (was: beq @done; out of range now)
        sta     lastf
        lda     dpend           ; v5: a half-typed song number times out after 3 s
        beq     @np
        lda     frames
        sec
        sbc     dtime
        cmp     #180
        bcc     @np
        jsr     dcancel
@np:    lda     mreact
        beq     @nr
        lda     rev
        beq     @nr
        lda     #0
        sta     rev
        lda     frames          ; at most one pen step per 4 frames
        sec
        sbc     lastr
        cmp     #4
        bcc     @nr
        lda     frames
        sta     lastr
        ldx     SLOT
        inx
        cpx     #4
        bne     @s
        ldx     #1
@s:     stx     SLOT
        inc     rcount
        lda     rcount
        and     #7
        bne     @nr
        jsr     COLEV           ; every 8th step: full colour event
@nr:    lda     mgrad
        beq     @ng
        lda     grow            ; one gradient row per frame; a full sweep moves the ramp one step
        jsr     drawrow
        inc     grow
        lda     grow
        cmp     #25
        bne     @ng
        lda     #0
        sta     grow
        lda     phase
        clc
        adc     #1
        and     #15
        sta     phase
@ng:    lda     mmeter
        beq     @done
        lda     frames
        and     #1
        bne     @done
        jsr     meters
@done:  jmp     MAINLP

; drawrow: A = row 0..24. Cell (x,row) gets ramp index (x + 2*row + phase) & 15.
drawrow:
        tax
        lda     rowlo,x
        sta     @s1+1
        sta     @c1+1
        lda     rowhi,x
        sta     @s1+2
        clc
        adc     #$D4            ; $04xx -> $D8xx
        sta     @c1+2
        txa
        asl
        clc
        adc     phase
        and     #15
        sta     gtmp
        lda     COL1
        and     #3
        tax
        lda     rampoff,x
        clc
        adc     gtmp
        tax
        ldy     #0
@l:     lda     gtabS,x
@s1:    sta     $0400,y
        lda     gtabC,x
@c1:    sta     $D800,y
        inx
        iny
        cpy     #40
        bne     @l
        rts

; ---------------------------------------------------------------- meters
meters: ldx     #15
@p:     lda     sprpos,x
        sta     $D000,x
        dex
        bpl     @p
        lda     #$C0            ; x MSB: sprites 6, 7
        sta     $D010
        ldx     #7
@c:     lda     sprcol,x
        sta     $D027,x
        lda     sprpt,x
        sta     $07F8,x
        dex
        bpl     @c
        lda     #0
        sta     $D017
        sta     $D01D
        sta     $D01C
        sta     $D01B
        lda     #$FF
        sta     $D015
        lda     #0
        sta     mv
@vl:    ldx     mv
        ldy     v2chip,x
        lda     blklo,y
        clc
        adc     v2k,x
        sta     @w+1
        lda     blkhi,y
        adc     #0
        sta     @w+2
        lda     #21
        sec
        sbc     lev,x
        sta     gtmp            ; first lit row
        ldy     #0
        ldx     #0
@rl:    lda     #0
        cpx     gtmp
        bcc     @w
        lda     #$7E
@w:     sta     $FFFF,y
        iny
        iny
        iny
        inx
        cpx     #21
        bne     @rl
        inc     mv
        lda     mv
        cmp     #12
        bne     @vl
        rts

; ---------------------------------------------------------------- music side
; gev: A bit 0 = gate, X = level index 0..11 (0-2 Synth Sample, 3-11 extra voices)
gev:    and     #1
        beq     @off
        lda     gt,x
        bne     @x              ; gate already on (wave change): not a new note
        lda     #1
        sta     gt,x
        lda     #21
        sta     lev,x
        inc     rev
@x:     rts
@off:   sta     gt,x
        rts

; Synth Sample control register write (from m04; X = 0/7/14). A, X, Y, flags preserved.
gss:    php
        pha
        stx     gsx
        lda     x7v,x
        tax
        pla
        pha
        jsr     gev
        ldx     gsx
        pla
        plp
        rts

; extra voice control register write (from wreg; X = voice 0..8). A, X, Y, flags preserved.
wgate:  pha
        stx     gsx
        txa
        clc
        adc     #3
        tax
        pla
        pha
        jsr     gev
        ldx     gsx
        pla
        plp                     ; pushed by wreg
        rts

; IRQ, every tick: meter levels fall (held notes slowly down to 12, released notes 1 row per tick)
xlev:   ldx     #11
@l:     lda     lev,x
        beq     @n
        lda     gt,x
        beq     @dec
        lda     lev,x
        cmp     #13
        bcc     @n
        lda     frames
        and     #3
        bne     @n
@dec:   dec     lev,x
@n:     dex
        bpl     @l
        rts

; ---------------------------------------------------------------- tables
x7v:    .byte   0,0,0,0,0,0,0,1,0,0,0,0,0,0,2
rowlo:  .repeat 25, I
        .byte   <($0400 + 40 * I)
        .endrepeat
rowhi:  .repeat 25, I
        .byte   >($0400 + 40 * I)
        .endrepeat
v2chip: .byte   0,0,0,1,1,1,2,2,2,3,3,3
v2k:    .byte   0,1,2,0,1,2,0,1,2,0,1,2
blklo:  .byte   <SPRBLK0, <(SPRBLK0+64), <(SPRBLK0+128), <SPRBLK3
blkhi:  .byte   >SPRBLK0, >(SPRBLK0+64), >(SPRBLK0+128), >SPRBLK3
; sprite i: SIDs left 0-3 then right 0-3; pointer = block of its logical chip
sprpt:  .byte   SPRBLK0/64, SPRBLK0/64+1, SPRBLK0/64+2, SPRBLK3/64
        .byte   SPRBLK0/64, SPRBLK0/64+1, SPRBLK0/64+2, SPRBLK3/64
; x = 28 + 40 i (low byte; $D010 holds bit 8 for 6, 7), y = 229 (bottom rows)
sprpos: .repeat 8, I
        .byte   <(28 + 40 * I), 229
        .endrepeat
sprcol: .byte   7, 13, 13, 13, 7, 14, 14, 14   ; yellow = Synth Sample's chip, green left, blue right
        .include "xswtab.inc"   ; rampoff, gtabS, gtabC, xtitle (generated by build.py)
