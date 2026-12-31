; graphics.asm - Frame table only
; Reserved tiles and frame data are in graphics.inc

    INCLUDE "hardware.asm"
    INCLUDE "inc/graphics.inc"

    EXPORT FrameTable

; =============================================================================
; Frame Table
; 32-bit offsets for each frame (bank:offset)
; Stored in ROM bank 0 at FrameTable
; =============================================================================

    SECTION "FrameTable", ROM0

FrameTable:
    ; 66 frames * 4 bytes = 264 bytes
    ; Frame 0: Title 0
    DW $8000, $0008  ; Bank 8, offset 0
    ; Frame 1: Title 1
    DW $8000, $0808  ; Bank 8, offset 0x808
    ; Frame 2: Menu 0
    DW $8000, $1008
    ; Frame 3: Menu 1
    DW $8000, $1808
    ; Frame 4: Help
    DW $8000, $2008
    ; Frame 5-7: Difficulty (3)
    DW $8000, $2808
    DW $8000, $3008
    DW $8000, $3808
    ; Frame 8-13: Quiz (6)
    DW $8000, $4008
    DW $8000, $4808
    DW $8000, $5008
    DW $8000, $5808
    DW $8000, $6008
    DW $8000, $6808
    ; Frame 14-16: Result (3)
    DW $8000, $7008
    DW $8000, $7808
    DW $8000, $8008
    ; Frame 17-48: Map (8 cities * 4 owners = 32)
    REPT 32
    DW $8000, $8808
    ENDR
    ; Frame 49-51: City Menu (3)
    DW $9000, $0008
    DW $9000, $0808
    DW $9000, $1008
    ; Frame 52-59: Target (8)
    REPT 8
    DW $9000, $1808
    ENDR
    ; Frame 60-61: Battle Win/Lose
    DW $9000, $2008
    DW $9000, $2808
    ; Frame 62-63: No Gold / No Target
    DW $9000, $3008
    DW $9000, $3808
    ; Frame 64-65: Victory / Defeat
    DW $9000, $4008
    DW $9000, $4808

