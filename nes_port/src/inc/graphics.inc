; graphics.inc - Graphics data inclusion
; Binary graphics data included directly

    SECTION "ReservedTiles", ROMX[$4000], BANK[2]

    EXPORT ReservedTiles

ReservedTiles:
; Digits 0-9 (2 tiles each = 20 tiles = 220-239)
; Each digit is 8x16 (two 8x8 tiles stacked)
; Tile 220-221: '0', 222-223: '1', etc.

; Digit 0 (top)
    DB $3C, $3C, $42, $42, $42, $42, $42, $42
    DB $42, $42, $42, $42, $42, $42, $3C, $3C
; Digit 0 (bottom)
    DB $3C, $3C, $42, $42, $42, $42, $42, $42
    DB $42, $42, $42, $42, $42, $42, $3C, $3C

; Digit 1 (top)
    DB $08, $08, $18, $18, $28, $28, $08, $08
    DB $08, $08, $08, $08, $08, $08, $38, $38
; Digit 1 (bottom)
    DB $08, $08, $18, $18, $28, $28, $08, $08
    DB $08, $08, $08, $08, $08, $08, $38, $38

; Digit 2 (top)
    DB $3C, $3C, $42, $42, $02, $02, $0C, $0C
    DB $10, $10, $20, $20, $40, $40, $7E, $7E
; Digit 2 (bottom)
    DB $7E, $7E, $40, $40, $40, $40, $7C, $7C
    DB $02, $02, $02, $02, $7C, $7C, $00, $00

; Digit 3 (top)
    DB $3C, $3C, $42, $42, $02, $02, $1C, $1C
    DB $02, $02, $02, $02, $42, $42, $3C, $3C
; Digit 3 (bottom)
    DB $3C, $3C, $42, $42, $02, $02, $1C, $1C
    DB $02, $02, $02, $02, $42, $42, $3C, $3C

; Digit 4 (top)
    DB $0C, $0C, $1C, $1C, $2C, $2C, $4C, $4C
    DB $7E, $7E, $0C, $0C, $0C, $0C, $0C, $0C
; Digit 4 (bottom)
    DB $0C, $0C, $1C, $1C, $2C, $2C, $4C, $4C
    DB $7E, $7E, $0C, $0C, $0C, $0C, $0C, $0C

; Digit 5 (top)
    DB $7E, $7E, $40, $40, $7C, $7C, $02, $02
    DB $02, $02, $42, $42, $42, $42, $3C, $3C
; Digit 5 (bottom)
    DB $3C, $3C, $42, $42, $02, $02, $7C, $7C
    DB $40, $40, $40, $40, $7E, $7E, $00, $00

; Digit 6 (top)
    DB $1C, $1C, $20, $20, $40, $40, $7C, $7C
    DB $42, $42, $42, $42, $42, $42, $3C, $3C
; Digit 6 (bottom)
    DB $3C, $3C, $42, $42, $42, $42, $7C, $7C
    DB $40, $40, $40, $40, $00, $00, $00, $00

; Digit 7 (top)
    DB $7E, $7E, $02, $02, $04, $04, $08, $08
    DB $10, $10, $20, $20, $20, $20, $20, $20
; Digit 7 (bottom)
    DB $20, $20, $20, $20, $20, $20, $20, $20
    DB $20, $20, $20, $20, $20, $20, $20, $20

; Digit 8 (top)
    DB $3C, $3C, $42, $42, $42, $42, $3C, $3C
    DB $42, $42, $42, $42, $42, $42, $3C, $3C
; Digit 8 (bottom)
    DB $3C, $3C, $42, $42, $42, $42, $3C, $3C
    DB $42, $42, $42, $42, $42, $42, $3C, $3C

; Digit 9 (top)
    DB $3C, $3C, $42, $42, $42, $42, $3E, $3E
    DB $02, $02, $02, $02, $02, $02, $3C, $3C
; Digit 9 (bottom)
    DB $3C, $3C, $42, $42, $42, $42, $3E, $3E
    DB $02, $02, $02, $02, $02, $02, $3C, $3C

; Faction Flags (4 tiles = 240-243)
; 240: Liu Bei (Red/White)
; 241: Cao Cao (Blue/White)
; 242: Sun Quan (Red/Yellow)
; 243: Neutral (Gray)

; Liu Bei flag
    DB $00, $00, $00, $00, $3C, $3C, $42, $42
    DB $42, $42, $42, $42, $3C, $3C, $00, $00
; Cao Cao flag
    DB $00, $00, $3C, $3C, $42, $42, $42, $42
    DB $42, $42, $42, $42, $3C, $3C, $00, $00
; Sun Quan flag
    DB $00, $00, $3C, $3C, $42, $42, $42, $42
    DB $42, $42, $42, $42, $3C, $3C, $00, $00
; Neutral flag
    DB $00, $00, $3C, $3C, $42, $42, $42, $42
    DB $42, $42, $42, $42, $3C, $3C, $00, $00

; Cursor (1 tile = 244)
    DB $00, $00, $18, $18, $3C, $3C, $7E, $7E
    DB $7E, $7E, $3C, $3C, $18, $18, $00, $00

; Blank tiles (2 tiles = 252-253)
; Dark blank
    DB $FF, $FF, $FF, $FF, $FF, $FF, $FF, $FF
    DB $FF, $FF, $FF, $FF, $FF, $FF, $FF, $FF
; Light blank
    DB $00, $00, $00, $00, $00, $00, $00, $00
    DB $00, $00, $00, $00, $00, $00, $00, $00

ReservedTilesEnd::

    SECTION "FontTiles", ROMX[$4000], BANK[3]
FontTiles::
    INCBIN "graphics/gb_tiles/font.2bpp"
FontTilesEnd::

    SECTION "MapTiles", ROMX[$4000], BANK[4]
MapTiles::
    INCBIN "graphics/gb_tiles/map_tiles.2bpp"
MapTilesEnd::

    SECTION "UITiles", ROMX[$4000], BANK[5]
UITiles::
    INCBIN "graphics/gb_tiles/ui_tiles.2bpp"
UITilesEnd::

    SECTION "PortraitTiles", ROMX[$4000], BANK[6]
PortraitTiles::
    INCBIN "graphics/gb_tiles/portraits.2bpp"
PortraitTilesEnd::

    SECTION "BattleTiles", ROMX[$4000], BANK[7]
BattleTiles::
    INCBIN "graphics/gb_tiles/battle.2bpp"
BattleTilesEnd::

    SECTION "FrameDataBank8", ROMX[$4000], BANK[9]
FrameDataBank8::
    DS 16384

    SECTION "FrameDataBank9", ROMX[$4000], BANK[10]
FrameDataBank9::
    DS 16384

    SECTION "FrameDataBank10", ROMX[$4000], BANK[11]
FrameDataBank10::
    DS 16384

    SECTION "FrameDataBank11", ROMX[$4000], BANK[12]
FrameDataBank11::
    DS 16384

    SECTION "FrameDataBank12", ROMX[$4000], BANK[13]
FrameDataBank12::
    DS 16384

    SECTION "FrameDataBank13", ROMX[$4000], BANK[14]
FrameDataBank13::
    DS 16384

    SECTION "FrameDataBank14", ROMX[$4000], BANK[15]
FrameDataBank14::
    DS 16384

    SECTION "FrameDataBank15", ROMX[$4000], BANK[16]
FrameDataBank15::
    DS 16384

    SECTION "FrameDataBank16", ROMX[$4000], BANK[17]
FrameDataBank16::
    DS 16384

    SECTION "FrameDataBank17", ROMX[$4000], BANK[18]
FrameDataBank17::
    DS 16384

    SECTION "FrameDataBank18", ROMX[$4000], BANK[19]
FrameDataBank18::
    DS 16384

    SECTION "FrameDataBank19", ROMX[$4000], BANK[20]
FrameDataBank19::
    DS 16384

    SECTION "FrameDataBank20", ROMX[$4000], BANK[21]
FrameDataBank20::
    DS 16384
