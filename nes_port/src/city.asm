; city.asm - City command logic

    SECTION "city_Code", ROM0
    INCLUDE "hardware.asm"
    INCLUDE "inc/constants.inc"

    EXPORT ShowTargetScreen
    EXPORT HandleTargetInput
    EXPORT ResolveBattle
    EXPORT DefPower
    EXPORT QueueNumberBCD
    EXPORT DrawCityDigits

; =============================================================================
; City command frame IDs
; Using constants from constants.inc

; =============================================================================
; DrawCityDigits - Draw troop count and development for city
; a = city index
; =============================================================================
DrawCityDigits:
    push af
    ld c, a
    ld b, 0
    
    ; Troops (4 digits)
    ld hl, wCityTroops
    add hl, bc
    add hl, bc
    ld a, [hl+]
    ld h, [hl]
    ld l, a
    ld de, CityTroopX
    ld b, 4
    ld c, BOTTOM_ROW
    call QueueNumberBCD
    
    ; Development (3 digits)
    ld hl, wCityDev
    add hl, bc
    ld a, [hl]
    ld l, a
    ld h, 0
    ld de, CityDevX
    ld b, 3
    ld c, BOTTOM_ROW
    call QueueNumberBCD
    
    pop af
    ret

DEF BOTTOM_ROW = 16

CityTroopX:  DB 2, 3, 4, 5
CityDevX:    DB 9, 10, 11

; =============================================================================
; QueueNumberBCD - Queue a number in BCD format
; hl = value, de = x positions, b = digits, c = y
; =============================================================================
QueueNumberBCD:
    push hl
    push de
    push bc
    
    ; Convert to BCD digits (simple division)
    ; For now, just queue placeholder
    pop bc
    pop de
    pop hl
    ret

; =============================================================================
; ShowTargetScreen - Show attack target selection
; =============================================================================
ShowTargetScreen:
    ld a, [wTargetIdx]
    ld hl, wTargetList
    add a, l
    ld l, a
    adc a, h
    sub l
    ld h, a
    ld a, [hl]
    ld [wTargetCity], a
    
    ; Load target frame
    ld a, [wTargetCity]
    add a, FRAME_TARGET_BASE
    call LoadFrame
    
    call DrawHUD
    call DrawFlags
    ld a, [wTargetCity]
    call DrawCursorAt
    call DrawCityDigits
    ret

DEF FRAME_TARGET_BASE = 40  ; After city menu frames

; =============================================================================
; HandleTargetInput - Process target selection input
; =============================================================================
HandleTargetInput:
    ld a, [wPressedKeys]
    and a
    ret z
    
    ; Left/Right/Up/Down - cycle targets
    bit 1, a  ; LEFT
    jr nz, .prev_target
    bit 0, a  ; RIGHT
    jr nz, .next_target
    bit 2, a  ; UP
    jr nz, .prev_target
    bit 3, a  ; DOWN
    jr nz, .next_target
    
    ; A/START - confirm attack
    bit 0, a
    jr nz, .confirm
    
    ; B - cancel
    bit 1, a
    jr nz, .cancel
    
    ret

.prev_target:
    ld a, [wTargetIdx]
    dec a
    ld b, a
    ld a, [wTargetCount]
    cp b
    jr c, .wrap_prev
    ld a, b
    jr .update
.wrap_prev:
    ld a, [wTargetCount]
    dec a
.update:
    ld [wTargetIdx], a
    call ShowTargetScreen
    ret

.next_target:
    ld a, [wTargetIdx]
    inc a
    ld b, a
    ld a, [wTargetCount]
    cp b
    jr nc, .no_wrap
    xor a
.no_wrap:
    ld [wTargetIdx], a
    call ShowTargetScreen
    ret

.confirm:
    ; Resolve battle
    ld a, [wSelCity]
    ld [wBattleSrc], a
    ld a, [wTargetIdx]
    ld hl, wTargetList
    add a, l
    ld l, a
    adc a, h
    sub l
    ld h, a
    ld a, [hl]
    ld [wBattleDst], a
    ld a, [wRuler]
    ld [wBattleAttacker], a
    call ResolveBattle
    ld a, [wLastRemaining]
    ld hl, ResultDigitX
    ld b, 4
    ld c, BOTTOM_ROW
    call QueueNumberBCD
    
    ; Show battle result
    ld a, [wBattleWin]
    and a
    jr z, .lose
    ld a, GAME_STATE_BATTLE_WIN
    ld [wGameState], a
    ret
.lose:
    ld a, GAME_STATE_BATTLE_LOSE
    ld [wGameState], a
    ret

.cancel:
    ld a, GAME_STATE_CITY_MENU
    ld [wGameState], a
    call ShowCityMenuScreen
    ret

ResultDigitX:  DB 4, 5, 6, 7
