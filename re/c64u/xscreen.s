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
        lda     #0              ; 2026-12-07: nothing plays on the title screen
        sta     cursong
        lda     #<st_keys
        ldx     #>st_keys
        jmp     scrnew

; title wait loop's GETIN ($0E3C): C = credits (music is not playing here), then the keys screen
; again; STOP = leave to BASIC with BASIC's colours and a clear screen. A = the key for the loop.
xtget:  jsr     GETIN
        cmp     #$53            ; 2026-12-07 S: the SONGS screen; RETURN there = start with that song
        bne     @c
        lda     #0
        sta     splay
        jsr     songs
        bcs     @go
        jsr     xkeyscr
        lda     #0
        rts
@go:    lda     #$20            ; = SPACE: the title loop starts playing ($0E05 = the song picked)
        rts
@c:     cmp     #$43            ; C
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

;---------------------------------------------------------------- 2026-12-07 SONGS screen
; User 2026-12-07: "one single key 'S' that brings up the interface to see the list and pick a new one (or
; if the same song is picked, just continue playing)... music should play in the background". Replaces the
; two-digit song numbers. Titles: the TITLES file (make_titles.py) loaded at TITLEBUF at startup; songs 1-9
; fall back to tbuilt (built in, so plain Swinth has a list too); other songs show "SONG nn".
; Model of every line and of the whole screen: xscreens.title_of / songs_model (verify check R).
TITLEBUF = $8000                ; TITLES: lines ending CR, then 0. $8000-$8EFF is free at run time
TITLEEND = $8EFF

; tload: LOAD "TITLES" to TITLEBUF (startup, every path). Missing: empty list (and the drive's error
; light off). Always ends with a 0.
tload:  lda     #0
        sta     TITLEBUF
        lda     #6
        ldx     #<s_tfile
        ldy     #>s_tfile
        jsr     SETNAM
        lda     $BA             ; device, as loadall
        cmp     #8
        bcs     @dv
        lda     #8
@dv:    tax
        lda     #1
        ldy     #0              ; SA 0: load to X/Y
        jsr     SETLFS
        lda     #0
        ldx     #<TITLEBUF
        ldy     #>TITLEBUF
        jsr     LOAD
        bcs     @nf
        cpy     #>(TITLEEND+1)  ; X/Y = end: a 0 there (never past TITLEEND)
        bcc     @ok
        ldx     #<TITLEEND
        ldy     #>TITLEEND
@ok:    stx     @e+1
        sty     @e+2
        lda     #0
@e:     sta     $FFFF
        rts
@nf:    lda     #0
        sta     TITLEBUF
        jmp     drvclr
s_tfile: .byte  "TITLES"

; tline: A = song number 1..99 -> tget reads its title (PETSCII, ends at CR or 0), carry clear;
; carry set = no title (the caller writes "SONG nn"). TITLES first, then tbuilt for songs 1-9.
tline:  sta     tn
        lda     #<TITLEBUF
        ldx     #>TITLEBUF
        jsr     lfind
        bcc     @x
        lda     tn
        cmp     #10
        bcs     @x              ; 10+: no title (carry set)
        lda     #<tbuilt
        ldx     #>tbuilt
        jmp     lfind
@x:     rts

; lfind: A/X = a list (lines ending CR, list ending 0), tn = line 1.. -> tget at that line; carry clear
; if it exists and is not empty
lfind:  sta     tget+1
        stx     tget+2
        ldx     tn
@ln:    dex
        beq     @at
@sk:    jsr     tget            ; skip one line
        beq     @no             ; 0: the list ends before line tn
        cmp     #$0D
        bne     @sk
        jmp     @ln
@at:    lda     tget+1          ; look at the first character without taking it
        sta     @pk+1
        lda     tget+2
        sta     @pk+2
@pk:    lda     $FFFF
        beq     @no
        cmp     #$0D
        beq     @no
        clc
        rts
@no:    sec
        rts

tget:   lda     $FFFF
        inc     tget+1
        bne     @x
        inc     tget+2
@x:     cmp     #0              ; Z set at the end of the list
        rts

; sbuild: A = song number, X = width -> slbuf[0 .. width-1] = "NN TITLE" in screen codes, cut to the
; width, padded with spaces
sbuild: stx     sbw
        sta     tn
        ldy     #0
        jsr     dig2
        lda     #$20
        sta     slbuf,y
        iny
        tya
        pha
        lda     tn
        jsr     tline           ; (tn kept)
        pla
        tay
        bcs     @song
@c:     cpy     sbw
        bcs     @x
        jsr     tget
        beq     @pad
        cmp     #$0D
        beq     @pad
        jsr     p2sc
        sta     slbuf,y
        iny
        bne     @c
@song:  ldx     #0              ; "SONG nn"
@s:     lda     s_song,x
        beq     @sd
        sta     slbuf,y
        iny
        inx
        bne     @s
@sd:    jsr     dig2
@pad:   lda     #$20
@p:     cpy     sbw
        bcs     @x
        sta     slbuf,y
        iny
        bne     @p
@x:     rts

; dig2: tn (1..99) as two digits (screen codes) into slbuf at Y, Y += 2
dig2:   lda     tn
        ldx     #$30
@t:     cmp     #10
        bcc     @o
        sbc     #10             ; carry set
        inx
        bne     @t
@o:     pha
        txa
        sta     slbuf,y
        iny
        pla
        ora     #$30
        sta     slbuf,y
        iny
        rts

; p2sc: PETSCII (upper case) -> screen code; anything else -> '?'
p2sc:   cmp     #$41
        bcc     @lo
        cmp     #$5B
        bcs     @q
        sbc     #$3F            ; carry clear here: A - $40
        rts
@lo:    cmp     #$20
        bcc     @q
        rts                     ; $20-$3F: the same
@q:     lda     #$3F
        rts

; sat: X = row, A = column -> sput / sputc write there (Y = 0 at the column)
sat:    clc
        adc     rowlo,x
        sta     sput+1
        sta     sputc+1
        lda     rowhi,x
        adc     #0
        sta     sput+2
        clc
        adc     #$D4
        sta     sputc+2
        rts

; sputs: slbuf[0 .. slen-1] | srev, colour dcol, at the sat position
sputs:  ldy     #0
@l:     lda     slbuf,y
        ora     srev
        jsr     sput            ; Y + 1
        cpy     slen
        bcc     @l
        rts

; sputz: A/X = 0-terminated screen-code string at the sat position, colour dcol; Y = its length
sputz:  sta     @r+1
        stx     @r+2
        ldy     #0
@r:     lda     $FFFF,y
        beq     @x
        jsr     sput
        jmp     @r
@x:     rts

; sspc: A = count -> that many spaces (white) at the sat position
sspc:   sta     slen
        lda     #1
        sta     dcol
        ldy     #0
@l:     lda     #$20
        jsr     sput
        cpy     slen
        bcc     @l
        rts

; songs: the SONGS screen. splay = 1 from the play screen (music on, songs keep following each other).
; Returns carry set when a song was picked on the title screen ($0E05 = it; the caller starts playing).
songs:  lda     #<st_songt
        ldx     #>st_songt
        ldy     splay
        beq     @d
        lda     #<st_songp
        ldx     #>st_songp
@d:     jsr     scrnew
        lda     splay           ; cursor: the playing song; on the title, the song SPACE would start
        beq     @c1
        lda     cursong
        bne     @c2
@c1:    lda     $0E05
        cmp     #$91
        bne     @c2
        lda     #1
@c2:    sec
        sbc     #1
        cmp     seqlen
        bcc     @c3
        lda     #0
@c3:    sta     scur
        lda     #0
        sta     stp
        jsr     sscroll
        jsr     sdraw
@w:     lda     splay
        beq     @k
        lda     cursong         ; the music goes on: next song when one ends (redraw when it changes)
        pha
        jsr     xnext1
        pla
        cmp     cursong
        beq     @k
        jsr     sdraw
@k:     jsr     GETIN
        beq     @w
        cmp     #$11            ; cursor down
        bne     @u
        lda     #1
        jsr     smove
        jmp     @w
@u:     cmp     #$91            ; cursor up
        bne     @r
        lda     #$FF
        jsr     smove
        jmp     @w
@r:     cmp     #$0D
        beq     spick
        cmp     #$03            ; STOP or S: back, nothing changed
        beq     @b
        cmp     #$53
        bne     @w
@b:     clc
        rts

; RETURN: song N = scur + 1. Play screen: the playing song = just go back; another = stop this one,
; $0E05 = N (the main loop's xnext starts it). Title: $0E05 = N, carry set (start playing).
spick:  ldx     scur
        inx
        txa
        ldy     splay
        beq     @t
        cmp     cursong
        beq     @s
        sta     $0E05
        lda     #$0A            ; stop the current song, as SPACE does
        sta     $02DB
        jsr     $02DA
@s:     clc
        rts
@t:     sta     $0E05
        sec
        rts

; smove: A = +1 / -1: cursor one song down / up (stops at the ends), scroll, redraw
smove:  clc
        adc     scur
        bmi     @x
        cmp     seqlen
        bcs     @x
        sta     scur
        jsr     sscroll
        jsr     sdraw
@x:     rts

; sscroll: keep the cursor inside the 16 lines shown
sscroll:
        lda     scur
        cmp     stp
        bcs     @1
        sta     stp             ; above the window
        rts
@1:     sec
        sbc     #LISTN-1
        bcc     @x
        cmp     stp
        bcc     @x
        beq     @x
        sta     stp             ; below the window
@x:     rts

; sdraw: "NOW PLAYING", the MORE ABOVE / BELOW marks and the 16 list lines (each written in full, so no
; clearing is needed)
sdraw:  lda     #0
        sta     srev
        lda     splay
        beq     @np
        lda     cursong
        beq     @np
        ldx     #4
        lda     #2
        jsr     sat
        lda     #7
        sta     dcol
        lda     #<s_nowp
        ldx     #>s_nowp
        jsr     sputz
        lda     cursong
        ldx     #NOWPW
        jsr     sbuild
        ldx     #4
        lda     #14
        jsr     sat
        lda     #1
        sta     dcol
        lda     #NOWPW
        sta     slen
        jsr     sputs
@np:    ldx     #5              ; MORE ABOVE (row 5) / MORE BELOW (row 22), right-aligned
        lda     #28
        jsr     sat
        lda     stp
        beq     @na
        lda     #7
        sta     dcol
        lda     #<s_above
        ldx     #>s_above
        jsr     sputz
        jmp     @nb
@na:    lda     #10
        jsr     sspc
@nb:    ldx     #22
        lda     #28
        jsr     sat
        lda     stp
        clc
        adc     #LISTN
        cmp     seqlen
        bcs     @nc
        lda     #7
        sta     dcol
        lda     #<s_below
        ldx     #>s_below
        jsr     sputz
        jmp     @nd
@nc:    lda     #10
        jsr     sspc
@nd:    lda     #0
        sta     si
@row:   lda     stp
        clc
        adc     si
        sta     sidx
        cmp     seqlen
        bcs     @next           ; past the last song: stays blank
        lda     si
        clc
        adc     #LISTROW
        sta     srow
        tax                     ; column 2: the playing song's ball
        lda     #2
        jsr     sat
        ldx     sidx
        inx
        cpx     cursong
        bne     @nm
        lda     splay
        beq     @nm
        lda     #7
        sta     dcol
        lda     #$51            ; ball
        ldy     #0
        jsr     sput
        jmp     @ln
@nm:    lda     #1
        jsr     sspc
@ln:    lda     sidx
        clc
        adc     #1
        ldx     #LINEW
        jsr     sbuild
        ldx     srow
        lda     #3
        jsr     sat
        lda     #1
        sta     dcol
        lda     #0
        ldx     sidx
        cpx     scur
        bne     @nr
        lda     #$80            ; the cursor: reverse
@nr:    sta     srev
        lda     #LINEW
        sta     slen
        jsr     sputs
        lda     #0
        sta     srev
@next:  inc     si
        lda     si
        cmp     #LISTN
        bcc     @row
        rts

        .include "xscreens.inc" ; st_frame, st_start, st_keys, st_cr1..3, st_songp/t, l_vid .. l_done, s_nowp .., tbuilt
