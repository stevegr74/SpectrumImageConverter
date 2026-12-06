; Minimal standalone image memory layout. Powered by NIRVANA+.
; Assemble after building engine.bin and viewer.bin.
        org $4000
        incbin "bitmap.bin"
        org $5800
        incbin "initial_attributes.bin"
        org $8000
        incbin "viewer.bin"
        org $a000
        incbin "attributes.bin"
        org $bb80
        defs 48,0
        org 56323
        incbin "engine.bin"
        org $ffff
        defb 0
