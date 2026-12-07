; xscreen.s - 2026-12-06 text screens in the C64 Ultimate menu style (startup, keys, credits),
; .include'd by xplayer.s (same CODE segment). Screen data and its Python model: xscreens.py
; (-> xscreens.inc). verify.py check O compares what scrnew draws with the model.
; Hooks (build.py, original bytes asserted):
;   $0E16  LDA #$93 / JSR $FFD2 / LDA ..  -> JSR xkeyscr / JMP $0E3C   (title = the keys screen)
;   $0E3C  JSR $FFE4                      -> JSR xtget                  (title: C = credits, STOP = exit)
; xkeys (xswish.s): C during play = credits, music keeps playing; back = fresh animation.

GETIN   = $FFE4
PLOT    = $FFF0
COLOR   = $0286                 ; KERNAL text colour for CHROUT

; ---------------------------------------------------------------- draw a whole screen
; scrnew: A/X = the screen's stream. Colours (border blue, background light blue), upper-case set,
; screen cleared (space, white), frame sides, frame stream, then the screen's stream.
scrnew: sta     snp
        stx     snp+1
        lda     #6
        sta     $D020
        lda     #14
        sta     $D021
        lda     #$15            ; screen $0400, upper-case ROM set
        sta     $D018
        ldx     #0
@c:     lda     #$20
        sta     $0400,x
        sta     $0500,x
        sta     $0600,x
        sta     $06E8,x         ; to $07E7: the sprite pointers above stay
        lda     #1
        sta     $D800,x
        sta     $D900,x
        sta     $DA00,x
        sta     $DAE8,x
        inx
        bne     @c
        ldx     #22             ; frame sides, rows 22..3, columns 0 and 39
@s:     lda     rowlo,x
        sta     @v+1
        sta     @k+1
        lda     rowhi,x
        sta     @v+2
        clc
        adc     #$D4
        sta     @k+2
        ldy     #0
        jsr     @pv
        ldy     #39
        jsr     @pv
        dex
        cpx     #3
        bcs     @s
        lda     #<st_frame
        ldx     #>st_frame
        jsr     drawst
        lda     snp
        ldx     snp+1
        jmp     drawst
@pv:    lda     #$5D
@v:     sta     $0400,y
        lda     #15
@k:     sta     $D800,y
        rts

; drawst: A/X = stream (see xscreens.py). No zero page (also used while the animation runs).
drawst: sta     sget+1
        stx     sget+2
@rec:   jsr     sget            ; row, $FF = end
        cmp     #$FF
        beq     @x
        tay
        lda     rowhi,y
        sta     sput+2
        clc
        adc     #$D4
        sta     sputc+2
        jsr     sget            ; column
        clc
        adc     rowlo,y
        sta     sput+1
        sta     sputc+1
        bcc     @nc
        inc     sput+2
        inc     sputc+2
@nc:    jsr     sget            ; colour
        sta     dcol
        ldy     #0
@ch:    jsr     sget
        cmp     #$FF
        beq     @rec
        cmp     #$FE
        bne     @lit
        jsr     sget            ; $FE n c: c, n times
        tax
        jsr     sget
@rp:    jsr     sput
        dex
        bne     @rp
        beq     @ch
@lit:   jsr     sput
        jmp     @ch
@x:     rts

sget:   lda     $FFFF
        inc     sget+1
        bne     @x
        inc     sget+2
@x:     rts

; A -> screen + colour (dcol) at offset Y, Y+1. A preserved.
sput:   sta     $0400,y
        pha
        lda     dcol
sputc:  sta     $D800,y
        pla
        iny
        rts

; ---------------------------------------------------------------- keys (title) screen
xkeyscr:
        lda     #<st_keys
        ldx     #>st_keys
        jmp     scrnew

; title wait loop's GETIN ($0E3C): C = credits (music is not playing here), then the keys screen
; again; STOP = leave to BASIC with BASIC's colours and a clear screen. A = the key for the loop.
xtget:  jsr     GETIN
        cmp     #$43            ; C
        bne     @s
        lda     #0
        sta     crplay
        jsr     credits
        jsr     xkeyscr
        lda     #0
        rts
@s:     cmp     #$03
        bne     @x
        lda     #14             ; BASIC's start-up colours
        sta     $D020
        sta     COLOR
        lda     #6
        sta     $D021
        lda     #$93
        jsr     CHROUT
        lda     #$03
@x:     rts

; ---------------------------------------------------------------- credits
; Pages 1..NCRPAGES: SPACE or C = next page (after the last: back), STOP = back.
; crplay = 1: called from the play screen, the music goes on and songs keep following each other.
credits:
        lda     #0
        sta     crpage
@pg:    ldx     crpage
        lda     crpL,x
        pha
        lda     crpH,x
        tax
        pla
        jsr     scrnew
@w:     lda     crplay
        beq     @k
        jsr     xnext1
@k:     jsr     GETIN
        beq     @w
        cmp     #$03
        beq     @x
        cmp     #$20
        beq     @nx
        cmp     #$43
        bne     @w
@nx:    inc     crpage
        lda     crpage
        cmp     #NCRPAGES
        bcc     @pg
@x:     rts

crpL:   .byte   <st_cr1, <st_cr2, <st_cr3
crpH:   .byte   >st_cr1, >st_cr2, >st_cr3

; ---------------------------------------------------------------- startup lines (CHROUT at a position)
; at: X = row, Y = column -> KERNAL cursor
at:     clc
        jmp     PLOT

; plead: X = row, A/Y = 36-character leader string -> (row, 2), white
plead:  sta     STR
        sty     STR+1
        ldy     #2
        jsr     at
        lda     #1
        sta     COLOR
        jmp     prstr

; pval: X = row, A/Y = value string -> right-aligned to column 37, a space in front, white
pval:   sta     STR
        sty     STR+1
        ldy     #0
@n:     lda     (STR),y
        beq     @e
        iny
        bne     @n
@e:     sty     pvl
        lda     #37
        sec
        sbc     pvl
        tay
        jsr     at
        lda     #1
        sta     COLOR
        lda     #$20
        jsr     CHROUT
        jmp     prstr

; pyel: X = row, A/Y = string -> (row, 2), yellow
pyel:   sta     STR
        sty     STR+1
        ldy     #2
        jsr     at
        lda     #7
        sta     COLOR
        ; fall through
prstr:  ldy     #0
@l:     lda     (STR),y
        beq     @x
        jsr     CHROUT
        iny
        bne     @l
@x:     rts

; gridat: A = song index 0..98 -> cursor at its cell: row 10 + A/10, column 3 + 3 (A mod 10)
gridat: ldx     #10
@d:     cmp     #10
        bcc     @r
        sbc     #10             ; carry set
        inx
        bne     @d
@r:     sta     pvl
        asl                     ; < 20: carry clear
        adc     pvl
        adc     #3
        tay
        jmp     at

        .include "xscreens.inc" ; st_frame, st_start, st_keys, st_cr1..3, l_vid .. l_done, NCRPAGES
