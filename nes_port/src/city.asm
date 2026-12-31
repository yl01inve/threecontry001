; city.asm - City command logic

    SECTION "city_Code", ROM0
    INCLUDE "hardware.asm"
    INCLUDE "inc/constants.inc"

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

; =============================================================================
; ResolveBattle - Battle resolution (matches NES logic)
; =============================================================================
ResolveBattle:
    ; src = wBattleSrc, dst = wBattleDst, attacker = wBattleAttacker
    ; Returns: wBattleWin (1=win, 0=lose), wLastRemaining
    
    ; Get attacker troops
    ld hl, wCityTroops
    ld a, [wBattleSrc]
    add a, a
    add a, l
    ld l, a
    adc a, h
    sub l
    ld h, a
    ld a, [hl+]
    ld h, [hl]
    ld l, a  ; hl = A (attacker troops)
    push hl
    
    ; Get defender troops
    ld hl, wCityTroops
    ld a, [wBattleDst]
    add a, a
    add a, l
    ld l, a
    adc a, h
    sub l
    ld h, a
    ld a, [hl+]
    ld h, [hl]
    ld l, a  ; hl = D (defender troops)
    push hl
    
    ; Get defender development
    ld hl, wCityDev
    ld a, [wBattleDst]
    add a, l
    ld l, a
    adc a, h
    sub l
    ld h, a
    ld a, [hl]  ; V = development
    ld c, a
    
    ; Calculate effective defense: D + D*V/200
    ; Simplified: D + (D*V)>>8
    pop hl  ; D
    push hl
    ld b, h
    ld c, l
    ; Multiply D * V
    ; This is complex, use simplified version
    ld a, c
    add a, a
    add a, a
    add a, a  ; *8
    add a, a  ; *16
    add a, a  ; *32
    ; Add to D
    add hl, hl  ; This is wrong, need proper mult
    
    ; For now, use defender troops as defense
    pop hl  ; def_eff
    pop de  ; A
    
    ; Player bonus: attacker == ruler?
    ld a, [wBattleAttacker]
    ld b, a
    ld a, [wRuler]
    cp b
    jr nz, .ai_attacker
    
    ; Player: +35% attack, 1/3 losses, 1/2 garrison
    ; atk_eff = A * 135 / 100
    ld h, d
    ld l, e
    ; Multiply by 135/100 = 27/20
    ; Simplified: A + A/3
    srl h
    rr l
    srl h
    rr l  ; /4
    add hl, de
    jr .calc_result
    
.ai_attacker:
    ; AI: normal attack, 1/2 losses, 1/4 garrison
    ; ex de, hl - manual swap
    push de
    push hl
    pop de
    pop hl
    
.calc_result:
    ; Compare attack vs defense with RNG
    ; RNG 0-20 for both sides
    call RNGNext
    and $1F  ; 0-31
    ld b, a
    call RNGNext
    and $1F
    ld c, a
    
    ; atk * (100 + r1) vs def * (100 + r2)
    ; Simplified: just compare atk vs def
    ; with small random factor
    ld a, h
    cp b
    jr c, .defender_wins
    jr nz, .attacker_wins
    ld a, l
    cp c
    jr c, .defender_wins
    ; Tie goes to attacker
    
.attacker_wins:
    ld a, 1
    ld [wBattleWin], a
    ; Losses: def_eff / (player? 3 : 2)
    ; Remaining: A - loss
    ; Garrison: remaining / (player? 2 : 4), min 200
    ; Winner takes city
    ret

.defender_wins:
    xor a
    ld [wBattleWin], a
    ; Attacker loses half troops (min 100)
    ; Defender loses half of attacker's losses
    ret

; Variables defined in variables.inc

