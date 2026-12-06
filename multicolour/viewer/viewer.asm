; Standalone picture viewer. Powered by NIRVANA+ by Einar Saukas.
; Rebuild with PASMO; TARGET_128 is 0 for 48K PAL, 1 for 128K PAL.
        include "engine_symbols.inc"
        include "target.inc"
        org $8000
entry:
        di
        ld sp,$bff0
        xor a
        out ($fe),a
        call viewer_start
idle:
        halt
        jp idle
; Install the exported 92x32 attributes and enable raster interrupts.
viewer_start:
        di
        ld hl,$a000
        call viewer_load_attributes
        jp viewer_enable
; HL = 2944-byte row-major 8x2 attribute data. Interrupts MUST be disabled.
; Clobbers AF, B, DE, HL, IX. The engine is self-modifying RAM code.
viewer_load_attributes:
        ld ix,RACE_RASTER
        ld de,82
        ld b,92
attribute_row:
        ld a,(hl)
        inc hl
        ld (ix+25),a
        ld a,(hl)
        inc hl
        ld (ix+26),a
        ld a,(hl)
        inc hl
        ld (ix+32),a
        ld a,(hl)
        inc hl
        ld (ix+33),a
        ld a,(hl)
        inc hl
        ld (ix+38),a
        ld a,(hl)
        inc hl
        ld (ix+39),a
        ld a,(hl)
        inc hl
        ld (ix+58),a
        ld a,(hl)
        inc hl
        ld (ix+59),a
        ld a,(hl)
        inc hl
        ld (ix+9),a
        ld a,(hl)
        inc hl
        ld (ix+10),a
        ld a,(hl)
        inc hl
        ld (ix+12),a
        ld a,(hl)
        inc hl
        ld (ix+13),a
        ld a,(hl)
        inc hl
        ld (ix+15),a
        ld a,(hl)
        inc hl
        ld (ix+16),a
        ld a,(hl)
        inc hl
        ld (ix+2),a
        ld a,(hl)
        inc hl
        ld (ix+3),a
        ld a,(hl)
        inc hl
        ld (ix+19),a
        ld a,(hl)
        inc hl
        ld (ix+20),a
        ld a,(hl)
        inc hl
        ld (ix+22),a
        ld a,(hl)
        inc hl
        ld (ix+23),a
        ld a,(hl)
        inc hl
        ld (ix+44),a
        ld a,(hl)
        inc hl
        ld (ix+45),a
        ld a,(hl)
        inc hl
        ld (ix+6),a
        ld a,(hl)
        inc hl
        ld (ix+7),a
        ld a,(hl)
        inc hl
        ld (ix+65),a
        ld a,(hl)
        inc hl
        ld (ix+66),a
        ld a,(hl)
        inc hl
        ld (ix+68),a
        ld a,(hl)
        inc hl
        ld (ix+69),a
        ld a,(hl)
        inc hl
        ld (ix+71),a
        ld a,(hl)
        inc hl
        ld (ix+72),a
        ld a,(hl)
        inc hl
        ld (ix+77),a
        ld a,(hl)
        inc hl
        ld (ix+78),a
        add ix,de
        dec b
        jp nz,attribute_row
        ret
; Enable with this build's timing. Clobbers AF/I; uses IM2 and enables interrupts.
viewer_enable:
        di
        ld a,2*(1-TARGET_128)
        ld (TIMING_PATCH),a
        ld a,$fe
        ld i,a
        im 2
        ei
        ret
; Stop safely; caller must install its own IRQ state before enabling interrupts.
; The remaining static attributes cannot reproduce an 8x2 picture: draw fallback.scr.
viewer_stop:
        di
        ld a,$3f
        ld i,a
        im 1
        ret
