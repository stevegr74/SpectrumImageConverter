; Original Spectrum Image Converter Gigascreen player. MIT; see LICENSE.md.
; Fixed RAM bank 2. No ROM routines or ROM image needed.
        org $8000
entry:  di
        ld sp,$BDF0
        ld a,$10
        call viewer_start
idle:   halt
        jp idle

; A = host's unlocked 7FFD shadow. Preserve ROM and paged-RAM bits.
; Clobbers AF, BC, DE, HL, I, IM. Uses $BE00..$BF00 for IM2.
viewer_start:
        di
        and $17
        ld (paging_shadow),a
        ld bc,$7FFD
        out (c),a
        xor a
        out ($FE),a
        ld hl,$BE00
        ld de,$BE01
        ld bc,256
        ld (hl),$81
        ldir
        ld a,$BE
        ld i,a
        im 2
        ei
        ret

; Leave DI, bank 5 displayed, IM1 and I=$3F. Host restores its own IRQ state.
viewer_stop:
        di
        ld a,(paging_shadow)
        and $F7
        ld (paging_shadow),a
        ld bc,$7FFD
        out (c),a
        ld a,$3F
        ld i,a
        im 1
        ret
paging_shadow: db $10

        org $8100
interrupt_handler:
        push af
        push bc
        ld a,(paging_shadow)
        xor 8
        ld (paging_shadow),a
        ld bc,$7FFD
        out (c),a
        pop bc
        pop af
        ei
        reti

        org $8181
        jp interrupt_handler
