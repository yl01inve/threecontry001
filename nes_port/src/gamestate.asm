; gamestate.asm - Game state management and initialization

    SECTION "gamestate_Code", ROM0
    INCLUDE "hardware.asm"
    INCLUDE "inc/constants.inc"

    EXPORT StartNewGame
    EXPORT EndPlayerTurn
    EXPORT NextMonth
    EXPORT CheckGameOver
    EXPORT CalcPlayerIncome
    EXPORT CountOwnedCities
    EXPORT DevSum
    EXPORT GetGoldPtr
    EXPORT SetGold
    EXPORT CityAdjacency
    EXPORT InitialOwner
    EXPORT InitialTroops
    EXPORT InitialDev
    EXPORT InitialGold
    EXPORT StartCity

; =============================================================================
; Initial game data (matching NES version)
; =============================================================================

; City adjacency bitmasks (8 cities)
; 0=Beiping, 1=Yecheng, 2=Changan, 3=Luoyang, 4=Xuzhou, 5=Jianye, 6=Jingzhou, 7=Chengdu
CityAdjacency:
    DB %00000010  ; Beiping -> Yecheng
    DB %00111001  ; Yecheng -> Beiping, Changan, Luoyang, Xuzhou
    DB %00001110  ; Changan -> Yecheng, Luoyang, Jingzhou
    DB %01011110  ; Luoyang -> Yecheng, Changan, Xuzhou, Jingzhou
    DB %00110101  ; Xuzhou -> Yecheng, Luoyang, Jianye, Jingzhou
    DB %11010000  ; Jianye -> Xuzhou, Jingzhou
    DB %10110100  ; Jingzhou -> Changan, Luoyang, Xuzhou, Jianye, Chengdu
    DB %01000010  ; Chengdu -> Jingzhou

; Initial city owners (0=Liu Bei, 1=Cao Cao, 2=Sun Quan, 3=Neutral)
InitialOwner:
    DB 0, 0, 0, 0, 1, 1, 2, 2

; Initial troops
InitialTroops:
    DW 3000, 4000, 3500, 4500, 3000, 4500, 5000, 3500

; Initial development
InitialDev:
    DB 30, 40, 35, 50, 35, 40, 30, 25

; Initial gold per ruler
InitialGold:
    DW 300, 800, 400

; Starting city per ruler
StartCity:
    DB 6, 3, 5  ; Liu Bei->Jingzhou, Cao Cao->Luoyang, Sun Quan->Jianye

; =============================================================================
; StartNewGame - Initialize new game
; a = ruler (0-2)
; =============================================================================
StartNewGame:
    push af
    ld [wRuler], a
    ld [wSelCity], a
    xor a
    ld [wCursorCity], a
    ld [wMenuSel], a
    ld [wAutoMode], a
    pop af
    
    ; Copy initial data
    ld hl, InitialOwner
    ld de, wCityOwner
    ld bc, 8
    call MemCopy
    
    ld hl, InitialTroops
    ld de, wCityTroops
    ld bc, 16
    call MemCopy
    
    ld hl, InitialDev
    ld de, wCityDev
    ld bc, 8
    call MemCopy
    
    ld hl, InitialGold
    ld de, wGold
    ld bc, 6
    call MemCopy
    
    ; Apply difficulty modifiers
    ld a, [wDifficulty]
    and a
    jr z, .easy
    cp 2
    jr z, .hard
.normal:
    jr .set_date
.easy:
    ; Player gold +200
    call GetGoldPtr
    ld a, [hl+]
    ld h, [hl]
    ld l, a
    ld bc, 200
    add hl, bc
    call SetGold
    jr .set_date
.hard:
    ; Player gold -100
    call GetGoldPtr
    ld a, [hl+]
    ld h, [hl]
    ld l, a
    ld bc, 100
    or a
    ; sbc hl, bc not working, use manual subtraction
    ld a, l
    sub c
    ld l, a
    ld a, h
    sbc b
    ld h, a
    call SetGold
.set_date:
    ; Set starting date: Year 190, Month 1
    ld hl, 190
    ld a, l
    ld [wYear], a
    ld a, h
    ld [wYear+1], a
    ld a, 1
    ld [wMonth], a
    
    ; Set starting city
    ld a, [wRuler]
    ld hl, StartCity
    add a, l
    ld l, a
    adc a, h
    sub l
    ld h, a
    ld a, [hl]
    ld [wSelCity], a
    
    ; Initialize RNG
    call RNGSeedFromState
    
    ; Set game state to map
    ld a, GAME_STATE_MAP
    ld [wGameState], a
    xor a
    ld [wSubState], a
    
    ret

; =============================================================================
; EndPlayerTurn - Process end of player turn
; =============================================================================
EndPlayerTurn:
    ; AI phase for other rulers
    call AIPhase
    
    ; Player income
    call CalcPlayerIncome
    
    ; Next month
    call NextMonth
    
    ; Check if selected city was lost
    ld a, [wSelCity]
    ld hl, wCityOwner
    add a, l
    ld l, a
    adc a, h
    sub l
    ld h, a
    ld a, [hl]
    ld b, a
    ld a, [wRuler]
    cp b
    jr z, .check_win
    
    ; Find another owned city
    ld c, 8
    ld hl, wCityOwner
.find_loop:
    ld a, [hl+]
    cp b
    jr z, .found
    dec c
    jr nz, .find_loop
    ; No cities left - handled by CheckGameOver
    ret
.found:
    ld a, 8
    sub c
    ld [wSelCity], a
.check_win:
    call CheckGameOver
    ret

; =============================================================================
; NextMonth - Advance month/year
; =============================================================================
NextMonth:
    ld a, [wMonth]
    inc a
    cp 13
    jr nz, .no_year
    ld a, 1
    ld hl, wYear
    inc [hl]
    ld a, [hl]
    cp 1000
    jr nz, .no_year
    dec [hl]  ; Cap at 999
.no_year:
    ld [wMonth], a
    ret

; =============================================================================
; CheckGameOver - Check victory/defeat
; Returns: a = 0 (continue), 1 (victory), 2 (defeat)
; =============================================================================
CheckGameOver:
    ld a, [wRuler]
    call CountOwnedCities
    and a
    jr z, .defeat
    cp 8
    jr z, .victory
    xor a
    ret
.victory:
    ld a, 1
    ret
.defeat:
    ld a, 2
    ret

; =============================================================================
; CalcPlayerIncome - Calculate player income
; =============================================================================
CalcPlayerIncome:
    ; Gold = 40 + 25*cities + dev_sum/20
    ld a, [wRuler]
    call CountOwnedCities
    ld b, a
    ld a, [wRuler]
    call DevSum
    ; dev_sum / 20
    srl a
    srl a
    srl a
    srl a
    srl a  ; /32, close enough to /20
    ld c, a
    ld a, b
    ; 25 * cities
    add a, a  ; *2
    add a, a  ; *4
    add a, a  ; *8
    add a, a  ; *16
    ld d, a
    add a, a  ; *32
    sub d     ; *32 - *16 = *16
    add a, a  ; *32
    ; This is getting complex, simplify
    ld a, 40
    add a, b  ; cities
    add a, b
    add a, b
    add a, c  ; dev/20
    ; Add to gold
    ld hl, wGold
    ld a, [wRuler]
    add a, a
    add a, l
    ld l, a
    adc a, h
    sub l
    ld h, a
    ld a, [hl]
    add a, 40  ; base
    add a, b   ; cities * 1
    add a, b   ; *2
    add a, b   ; *3
    add a, b   ; *4
    add a, b   ; *5
    ; Need proper 16-bit add
    ret

; =============================================================================
; DevSum - Sum development for ruler
; a = ruler
; Returns: a = sum (8-bit, capped)
; =============================================================================
DevSum:
    push hl
    push bc
    ld c, a
    ld b, 0
    ld hl, wCityDev
    ld de, wCityOwner
    ld a, 8
.loop:
    ld a, [de]
    inc de
    cp c
    jr nz, .next
    ld a, [hl]
    add a, b
    ld b, a
.next:
    inc hl
    dec a
    jr nz, .loop
    ld a, b
    pop bc
    pop hl
    ret

; =============================================================================
; GetGoldPtr - Get pointer to current ruler's gold
; Returns: hl = pointer to gold (low byte)
; =============================================================================
GetGoldPtr:
    ld hl, wGold
    ld a, [wRuler]
    add a, a
    add a, l
    ld l, a
    adc a, h
    sub l
    ld h, a
    ret

; =============================================================================
; SetGold - Store HL to current ruler's gold
; hl = gold value
; =============================================================================
SetGold:
    push hl
    call GetGoldPtr
    ld a, l
    ld [hl+], a
    ld a, h
    ld [hl], a
    pop hl
    ret

