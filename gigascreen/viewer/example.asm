; Minimal independent loader example. Load this binary at $4000, CALL $9000.
; Requires unlocked 128K normal paging; clobbers RAM and ROM selection as documented.
        org $4000
        defs $6000-$,0
        incbin "frame_a.scr"
        defs $8000-$,0
        incbin "viewer.bin"
        defs $9000-$,0
loader_entry:
        di
        ld sp,$BDF0
        ld bc,$7FFD
        ld a,$10
        out (c),a
        ld hl,$6000
        ld de,$4000
        ld bc,6912
        ldir
        ld bc,$7FFD
        ld a,$17
        out (c),a
        ld hl,$A000
        ld de,$C000
        ld bc,6912
        ldir
        ld bc,$7FFD
        ld a,$10
        out (c),a
        jp $8000
        defs $A000-$,0
        incbin "frame_b.scr"
