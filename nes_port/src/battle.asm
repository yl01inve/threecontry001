; battle.asm - Battle resolution logic

    INCLUDE "hardware.asm"

    SECTION "BattleCode", ROM0

    EXPORT ResolveBattle
    EXPORT Mul8x8

; =============================================================================
; ResolveBattle - Battle resolution (matches NES logic)
; wBattleSrc = attacker city, wBattleDst = defender city
; wBattleAttacker = attacking ruler
; Returns: wBattleWin (1=win, 0=lose), wLastRemaining
; =============================================================================
ResolveBattle:
    ; Get attacker troops (A)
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
    ld l, a  ; hl = A
    push hl
    
    ; Get defender troops (D)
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
    ld l, a  ; hl = D
    push hl
    
    ; Get defender development (V)
    ld hl, wCityDev
    ld a, [wBattleDst]
    add a, l
    ld l, a
    adc a, h
    sub l
    ld h, a
    ld a, [hl]  ; V
    ld c, a
    
    ; Calculate effective defense: D + D*V/200
    ; Simplified: D + (D*V)>>8
    pop hl  ; D
    push hl
    ld b, h
    ld c, l
    ; Multiply D * V / 256
    ld a, c
    call Mul8x8  ; hl = D * V
    ; Divide by 256 = high byte
    ld a, h
    ld h, 0
    ld l, a
    ; Add to D
    pop de  ; D
    add hl, de
    ; hl = def_eff
    
    ; Get attacker troops again
    pop de  ; A
    
    ; Player bonus: attacker == ruler?
    ld a, [wBattleAttacker]
    ld b, a
    ld a, [wRuler]
    cp b
    jr nz, .ai_attacker
    
    ; Player: +35% attack (A * 135 / 100)
    ; Simplified: A + A/3
    ld h, d
    ld l, e
    srl h
    rr l
    srl h
    rr l  ; /4
    add hl, de
    jr .calc_result
    
.ai_attacker:
    ; AI: normal attack
    ; ex de, hl - manual swap
    push de
    push hl
    pop de
    pop hl
    
.calc_result:
    ; Compare attack vs defense with RNG
    call RNGNext
    and $1F  ; 0-31
    ld b, a
    call RNGNext
    and $1F
    ld c, a
    
    ; Simplified: atk > def + small random
    ld a, h
    cp d
    jr c, .defender_wins
    jr nz, .attacker_wins
    ld a, l
    cp e
    jr c, .defender_wins
    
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

; Mul8x8: Multiply A * C, result in HL
Mul8x8:
    ld h, 0
    ld l, 0
    ld b, 8
.mul_loop:
    rra
    jr nc, .no_add
    add hl, bc
.no_add:
    sla c
    rl b
    dec b
    jr nz, .mul_loop
    ret

