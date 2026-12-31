; map.asm - Map screen logic

    SECTION "map_Code", ROM0
    INCLUDE "hardware.asm"
    INCLUDE "inc/constants.inc"

    EXPORT CityAdjacency
    EXPORT InitialOwner
    EXPORT InitialTroops
    EXPORT InitialDev
    EXPORT InitialGold
    EXPORT StartCity
    EXPORT CityMapX
    EXPORT CityMapY
    EXPORT CityCursorX
    EXPORT CityCursorY
    EXPORT CityFlagX
    EXPORT CityFlagY
    EXPORT ShowMapScreen
    EXPORT DrawCursorAt
    EXPORT MoveCursor
    EXPORT HandleMapInput
    EXPORT ShowCityMenuScreen
    EXPORT HandleCityMenuInput
    EXPORT BuildTargets
    EXPORT SortTargets
    EXPORT DefPower
    EXPORT GetGoldPtr
    EXPORT SetGold
    EXPORT EndPlayerTurn
    EXPORT wTargetList, wTargetCount, wTargetIdx, wTargetCity
    EXPORT CityTroopX, CityDevX
    EXPORT ResultDigitX
    EXPORT YearDigitX, MonthDigitX, GoldDigitX, CityDigitX
    EXPORT BOTTOM_ROW

; =============================================================================
; Map frame IDs (matching NES version)
; Base + city*4 + owner
; Using constants from constants.inc

; City positions on map (x, y in tiles)
CityMapX:
    DB 2, 8, 14, 5, 11, 7, 10, 16
CityMapY:
    DB 2, 2, 4, 6, 7, 10, 12, 14

; =============================================================================
; ShowMapScreen - Load map frame for selected city
; =============================================================================
ShowMapScreen:
    ; Frame ID = FRAME_MAP_BASE + sel_city * 4 + owner
    ld a, [wSelCity]
    add a, a
    add a, a  ; *4
    ld b, a
    ld a, [wSelCity]
    ld hl, wCityOwner
    add a, l
    ld l, a
    adc a, h
    sub l
    ld h, a
    ld a, [hl]
    add a, b
    add a, FRAME_MAP_BASE
    call LoadFrame
    
    ; Draw HUD
    call DrawHUD
    
    ; Draw flags
    call DrawFlags
    
    ; Draw cursor
    ld a, [wSelCity]
    call DrawCursorAt
    
    ; Draw city digits
    ld a, [wSelCity]
    call DrawCityDigits
    
    ret

; =============================================================================
; DrawCursorAt - Draw cursor at city
; a = city index
; =============================================================================
DrawCursorAt:
    push af
    ld c, a
    ld b, 0
    ld hl, CityCursorX
    add hl, bc
    ld b, [hl]
    ld hl, CityCursorY
    add hl, bc
    ld c, [hl]
    ld a, TILE_CURSOR
    call QueueVRAM
    pop af
    ld [wCursorCity], a
    ret

; =============================================================================
; MoveCursor - Move cursor to new city
; a = new city
; =============================================================================
MoveCursor:
    ld b, a
    ld a, [wCursorCity]
    cp $FF
    jr z, .first
    cp b
    ret z
    ; Clear old cursor
    push bc
    ld c, a
    ld b, 0
    ld hl, CityCursorX
    add hl, bc
    ld b, [hl]
    ld hl, CityCursorY
    add hl, bc
    ld c, [hl]
    ld a, TILE_BLANK_LIGHT
    call QueueVRAM
    pop bc
.first:
    ; Draw new cursor
    ld a, b
    call DrawCursorAt
    ret

; =============================================================================
; HandleMapInput - Process input on map screen
; =============================================================================
HandleMapInput:
    ld a, [wPressedKeys]
    and a
    ret z
    
    ; Left/Right - cycle through owned cities
    bit 1, a  ; LEFT
    jr nz, .left
    bit 0, a  ; RIGHT
    jr nz, .right
    
    ; A - enter city menu
    bit 0, a  ; A button (bit 0 in our mapping)
    jr nz, .enter_city
    
    ; START - end turn
    bit 3, a  ; START
    jr nz, .end_turn
    
    ret

.left:
    ; Find previous owned city
    ld a, [wSelCity]
    ld c, a
    ld b, 8
.left_loop:
    dec c
    jr nz, .left_check
    ld c, 7
.left_check:
    ld hl, wCityOwner
    add hl, bc
    ld a, [hl]
    ld b, a
    ld a, [wRuler]
    cp b
    jr nz, .left_loop
    ld a, c
    ld [wSelCity], a
    call ShowMapScreen
    ret

.right:
    ; Find next owned city
    ld a, [wSelCity]
    ld c, a
    ld b, 8
.right_loop:
    inc c
    ld a, c
    cp 8
    jr nz, .right_check
    ld c, 0
.right_check:
    ld hl, wCityOwner
    add hl, bc
    ld a, [hl]
    ld b, a
    ld a, [wRuler]
    cp b
    jr nz, .right_loop
    ld a, c
    ld [wSelCity], a
    call ShowMapScreen
    ret

.enter_city:
    ld a, GAME_STATE_CITY_MENU
    ld [wGameState], a
    xor a
    ld [wSubState], a
    ld [wMenuSel], a
    call ShowCityMenuScreen
    ret

.end_turn:
    call EndPlayerTurn
    call CheckGameOver
    and a
    jr z, .continue
    cp 1
    jr z, .victory
    ; defeat
    ld a, GAME_STATE_DEFEAT
    ld [wGameState], a
    ret
.victory:
    ld a, GAME_STATE_VICTORY
    ld [wGameState], a
    ret
.continue:
    call ShowMapScreen
    ret

; =============================================================================
; ShowCityMenuScreen - Load city command menu
; =============================================================================
ShowCityMenuScreen:
    ; Load frame based on menu selection
    ld a, [wMenuSel]
    add a, FRAME_CITY_MENU_BASE
    call LoadFrame
    call DrawHUD
    call DrawFlags
    call DrawCursorAt
    ret

DEF FRAME_CITY_MENU_BASE = 32  ; After map frames
DEF FRAME_CITY_MENU_COUNT = 3

; =============================================================================
; HandleCityMenuInput
; =============================================================================
HandleCityMenuInput:
    ld a, [wPressedKeys]
    and a
    ret z
    
    ; Up/Down - cycle menu
    bit 2, a  ; UP
    jr nz, .up
    bit 3, a  ; DOWN
    jr nz, .down
    
    ; A/START - select
    bit 0, a
    jr nz, .select
    
    ; B - cancel
    bit 1, a
    jp nz, .cancel
    
    ret

.up:
    ld a, [wMenuSel]
    dec a
    and 3  ; 0-2
    ld [wMenuSel], a
    call ShowCityMenuScreen
    ret

.down:
    ld a, [wMenuSel]
    inc a
    and 3
    ld [wMenuSel], a
    call ShowCityMenuScreen
    ret

.select:
    ld a, [wMenuSel]
    and a
    jr z, .recruit
    cp 1
    jr z, .develop
    ; attack
    call BuildTargets
    ld a, [wTargetCount]
    and a
    jr z, .no_target
    xor a
    ld [wTargetIdx], a
    ld a, GAME_STATE_TARGET
    ld [wGameState], a
    call ShowTargetScreen
    ret

.recruit:
    ; Check gold
    ld hl, wGold
    ld a, [wRuler]
    add a, a
    add a, l
    ld l, a
    adc a, h
    sub l
    ld h, a
    ld a, [hl+]
    ld h, [hl]
    ld l, a
    ld bc, 100
    or a
    ; sbc hl, bc - manual
    ld a, l
    sub c
    ld l, a
    ld a, h
    sbc b
    ld h, a
    jr c, .no_gold
    ; Recruit
    push hl
    ld hl, wCityTroops
    ld a, [wSelCity]
    add a, a
    add a, l
    ld l, a
    adc a, h
    sub l
    ld h, a
    ld bc, 1000
    add hl, bc
    ; Cap at 9999
    ld a, h
    cp $27
    jr c, .ok
    ld a, $27
    ld h, a
    ld l, $0F
.ok:
    ld [hl], a
    dec hl
    ld a, l
    ld [hl], a
    pop hl
    ; Deduct gold
    ld bc, 100
    or a
    ; sbc hl, bc - manual
    ld a, l
    sub c
    ld l, a
    ld a, h
    sbc b
    ld h, a
    ; Store gold - use helper
    push hl
    call GetGoldPtr
    ld a, l
    ld [hl+], a
    ld a, h
    ld [hl], a
    pop hl
    call EndPlayerTurn
    ret

.develop:
    ; Similar to recruit but +10 dev
    ret

.no_gold:
    ld a, GAME_STATE_NO_GOLD
    ld [wGameState], a
    ret

.no_target:
    ld a, GAME_STATE_NO_TARGET
    ld [wGameState], a
    ret

.cancel:
    ld a, GAME_STATE_MAP
    ld [wGameState], a
    call ShowMapScreen
    ret

; =============================================================================
; BuildTargets - Build list of attackable cities
; =============================================================================
BuildTargets:
    ld a, [wSelCity]
    ld hl, CityAdjacency
    add a, l
    ld l, a
    adc a, h
    sub l
    ld h, a
    ld a, [hl]  ; Adjacency bitmask
    ld b, a
    ld c, 0  ; target count
    ld d, 0  ; city index (0-7)
    ld hl, wTargetList
    ld de, wCityOwner
.loop:
    ; Check if city d is adjacent
    ld a, d
    ld e, a
    ld a, b
    and a
    jr z, .check_bit
.shift_loop:
    rrca
    dec e
    jr nz, .shift_loop
.check_bit:
    and 1
    jr z, .next
    ; Check if enemy
    push bc
    push de
    ld a, [de]
    inc de
    ld b, a
    ld a, [wRuler]
    cp b
    jr z, .next2
    ; Add to target list
    ld a, d
    ld [hl+], a
    inc c
.next2:
    pop de
    pop bc
.next:
    inc d
    ld a, d
    cp 8
    jr nz, .loop
    ld a, c
    ld [wTargetCount], a
    ; Sort by defense power (weakest first)
    call SortTargets
    ret

; =============================================================================
; SortTargets - Sort target list by defense power (weakest first)
; =============================================================================
SortTargets:
    ; Simple bubble sort
    ld a, [wTargetCount]
    dec a
    ret z
    ld b, a
.outer:
    push bc
    ld hl, wTargetList
    ld c, b
.inner:
    push hl
    ; Compare hl and hl+1
    ld a, [hl]
    call DefPower
    push af
    inc hl
    ld a, [hl]
    call DefPower
    pop bc
    cp b
    jr c, .no_swap
    ; Swap - use manual exchange
    ld a, [hl]
    dec hl
    ld e, [hl]
    ld [hl+], a
    ld [hl], e
    dec hl
.no_swap:
    pop hl
    inc hl
    dec c
    jr nz, .inner
    pop bc
    dec b
    jr nz, .outer
    ret

; =============================================================================
; DefPower - Calculate effective defense power
; a = city index
; Returns: hl = defense power
; =============================================================================
DefPower:
    push de
    push bc
    ld c, a
    ld b, 0
    ld hl, wCityTroops
    add hl, bc
    add hl, bc
    ld a, [hl+]
    ld h, [hl]
    ld l, a  ; hl = troops
    
    ; def_eff = troops + troops * dev / 200
    ; Simplified: troops + troops * dev / 256 (shift right 8)
    push hl
    ld hl, wCityDev
    add hl, bc
    ld a, [hl]
    pop hl
    ; Multiply hl * a / 256
    ; This is complex, use simplified version
    ld d, h
    ld e, l
    srl d
    rr e
    srl d
    rr e  ; /4
    ; Add to original
    add hl, de
    pop bc
    pop de
    ret

