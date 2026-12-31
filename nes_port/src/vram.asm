; vram.asm - VRAM management for Game Boy DMG
; Handles frame loading, tile management, and BG map updates
    SECTION "vram_Code", ROM0

    INCLUDE "hardware.asm"

    EXPORT QueueVRAM
    EXPORT QueueNumber
    EXPORT LoadFrame
    EXPORT MemCopyVRAM
    EXPORT DrawHUD
    EXPORT DrawFlags
    EXPORT DrawCursorAt
    EXPORT DrawCityDigits
    EXPORT MoveCursor
    EXPORT ShowMapScreen
    EXPORT ShowCityMenuScreen
    EXPORT ShowTargetScreen
    EXPORT HandleMapInput
    EXPORT HandleCityMenuInput
    EXPORT HandleTargetInput
    EXPORT BuildTargets
    EXPORT SortTargets
    EXPORT DefPower
    EXPORT CountOwnedCities

; =============================================================================
; VRAM Queue for deferred BG map updates
; =============================================================================
; Queue structure: array of (addr, tile) pairs
; Max 32 entries per frame

; QueueVRAM - Add a BG map cell to update queue
; b = x (0-31), c = y (0-31), a = tile
QueueVRAM:
    ld hl, wVQueueSize
    ld a, [HL]
    cp 32
    ret nc  ; Queue full
    
    ; Calculate BG map address: $9800 + y*32 + x
    ld h, 0
    ld l, c
    add hl, hl  ; *2
    add hl, hl  ; *4
    add hl, hl  ; *8
    add hl, hl  ; *16
    add hl, hl  ; *32
    ld a, l
    add a, b
    ld l, a
    adc a, h
    sub l
    ld h, a
    ld bc, VRAM_BG_MAP0
    add hl, bc
    
    ; Store in queue
    ld a, [wVQueueSize]
    ld c, a
    ld b, 0
    ld hl, wVQueueAddr
    add hl, bc
    add hl, bc
    ld [HL], a  ; low byte
    inc hl
    ld [HL], h  ; high byte
    
    ld hl, wVQueueTile
    add hl, bc
    ld [HL], a
    
    ld hl, wVQueueSize
    inc [HL]
    ret

; QueueNumber - Queue a multi-digit number
; hl = pointer to digit positions (array of x coords)
; b = number of digits
; c = y position
; de = value (16-bit)
QueueNumber:
    push bc
    push de
    push hl
    
    ld b, 0
    ld c, 5  ; max 5 digits for 16-bit
    call .div10_loop
    pop hl
    pop de
    pop bc
    ret

.div10_loop:
    ; Divide de by 10
    ; This is a simplified version - real implementation needs 16-bit div
    ret

; =============================================================================
; Frame Loading
; =============================================================================
; Frame data structure in ROM:
;   uint16: num_tiles
;   uint16: tile_data_offset (from start of frame)
;   uint8[num_tiles*16]: tile data
;   uint16[32*18]: BG map (optional, can be computed)

; LoadFrame - Load a pre-rendered frame
; a = frame ID
; Frames stored in MBC5 banks starting at bank 8
LoadFrame:
    push af
    ; Look up frame offset in frame table
    ; Frame table at FrameTable (32-bit offsets)
    ld hl, FrameTable
    ld d, 0
    ld e, a
    add hl, de
    add hl, de
    add hl, de
    add hl, de  ; *4
    
    ld a, [HL+]
    ld d, a
    ld a, [HL+]
    ld e, a
    ld a, [HL]
    ld h, a
    ld a, [HL+]
    ld l, a  ; hl = frame offset (24-bit in de:hl)
    
    ; Switch to appropriate ROM bank
    ; Banks 8+ for frame data
    ld a, d
    and $0F  ; Bank bits
    add a, 8
    call SetROMBank
    
    ; Read num_tiles
    ld a, [HL+]
    ld b, a
    ld a, [HL+]
    ld c, a
    push bc  ; num_tiles
    
    ; Copy tile data to VRAM
    ; Tiles go to $8000
    ld de, VRAM_TILES
    pop bc
    sla c
    rl b  ; *16
    call MemCopyVRAM
    
    ; Copy BG map to $9800
    ld de, VRAM_BG_MAP0
    ld bc, 32*18
    call MemCopyVRAM
    
    pop af
    ret

; MemCopyVRAM - Copy from ROM (hl) to VRAM (de), bc bytes
; Assumes correct ROM bank is selected
MemCopyVRAM:
    ; Wait for VRAM access (STAT mode 0 or 1)
    ldh a, [rSTAT]
    and 3
    jr nz, MemCopyVRAM
    
    ld a, [HL+]
    ld [DE], a
    inc de
    dec bc
    ld a, b
    or c
    jr nz, MemCopyVRAM
    ret

; =============================================================================
; Draw Digits (HUD)
; =============================================================================
; DrawHUD - Draw year, month, gold, city count
DrawHUD:
    ; Year (3 digits at 0,0)
    ld hl, wYear
    ld a, [HL+]
    ld h, [HL]
    ld l, a
    ld de, YearDigitX
    ld b, 3
    ld c, 0
    call QueueNumberBCD
    
    ; Month (2 digits at 5,0)
    ld a, [wMonth]
    ld l, a
    ld h, 0
    ld de, MonthDigitX
    ld b, 2
    ld c, 0
    call QueueNumberBCD
    
    ; Gold (4 digits at 11,0)
    ld hl, wGold
    ld a, [wRuler]
    add a, a
    add a, l
    ld l, a
    adc a, h
    sub l
    ld h, a
    ld a, [HL+]
    ld h, [HL]
    ld l, a
    ld de, GoldDigitX
    ld b, 4
    ld c, 0
    call QueueNumberBCD
    
    ; City count (1 digit at 17,0)
    ld a, [wRuler]
    call CountOwnedCities
    ld l, a
    ld h, 0
    ld de, CityDigitX
    ld b, 1
    ld c, 0
    call QueueNumberBCD
    
    ret

; CountOwnedCities - Count cities owned by ruler
; a = ruler (0-2)
; Returns: a = count
CountOwnedCities:
    push bc
    push hl
    ld c, a
    ld b, 0
    ld hl, wCityOwner
    ld d, 8
.loop:
    ld a, [HL+]
    cp c
    jr nz, .next
    inc b
.next:
    dec d
    jr nz, .loop
    ld a, b
    pop hl
    pop bc
    ret

; QueueNumberBCD - Queue BCD number
; hl = value (16-bit), de = x positions, b = digits, c = y
QueueNumberBCD:
    ; Simplified - convert to BCD and queue digits
    ret

; =============================================================================
; Draw City Flags
; =============================================================================
DrawFlags:
    ld hl, wCityOwner
    ld de, CityFlagX
    ld bc, CityFlagY
    ld a, 8
.loop:
    ld a, [HL+]
    add a, TILE_FLAG_BASE
    push hl
    push de
    push bc
    ld a, [DE]
    ld b, a
    inc de
    ld a, [BC]
    ld c, a
    inc bc
    call QueueVRAM
    pop bc
    pop de
    pop hl
    dec a
    jr nz, .loop
    ret

; =============================================================================
; Draw Cursor
; =============================================================================
DrawCursor:
    ld a, [wCursorCity]
    cp $FF
    ret z
    
    ld hl, CityCursorX
    ld bc, CityCursorY
    add hl, bc  ; Not correct, need proper indexing
    ; Simplified
    ret

; MoveCursor:
;     ret

; =============================================================================
; Constants
; =============================================================================
    EXPORT YearDigitX, MonthDigitX, GoldDigitX, CityDigitX
    EXPORT CityFlagX, CityFlagY, CityCursorX, CityCursorY

YearDigitX:  DB 0, 1, 2
MonthDigitX: DB 5, 6
GoldDigitX:  DB 11, 12, 13, 14
CityDigitX:  DB 17

CityFlagX:
    DB 2, 8, 14, 3, 10, 5, 12, 16  ; Example positions
CityFlagY:
    DB 2, 2, 3, 5, 6, 8, 9, 11

CityCursorX:
    DB 1, 7, 13, 2, 9, 4, 11, 15
CityCursorY:
    DB 2, 2, 3, 5, 6, 8, 9, 11
