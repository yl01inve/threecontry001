; rng.asm - Random number generator (16-bit xorshift)
; Matches NES version: x ^= x << 7; x ^= x >> 9; x ^= x << 8
    SECTION "rng_Code", ROM0

    INCLUDE "hardware.asm"

    EXPORT RNGNext
    EXPORT RNGRange
    EXPORT RNGInit
    EXPORT RNGSeedFromState

; =============================================================================
; RNGNext - Generate next random byte
; Returns: a = random byte (0-255)
; =============================================================================
RNGNext:
    ld hl, wRNGState
    ld a, [hl+]
    ld h, [hl]
    ld l, a  ; hl = state
    
    ; x ^= x << 7
    ld a, l
    rla
    rla
    rla
    rla
    rla
    rla
    rla
    xor l
    ld l, a
    ld a, h
    rlca
    rlca
    rlca
    rlca
    rlca
    rlca
    rlca
    xor h
    ld h, a
    
    ; x ^= x >> 9
    ld a, h
    rra
    rra
    xor l
    ld l, a
    ld a, l
    rra
    xor h
    ld h, a
    
    ; x ^= x << 8
    ld a, l
    xor h
    ld h, a
    ld a, h
    xor l
    ld l, a
    
    ; Save state
    ld a, l
    ld [wRNGState], a
    ld a, h
    ld [wRNGState+1], a
    
    ld a, l
    ret

; =============================================================================
; RNGRange - Generate random number in range 0-n-1
; a = n (1-255)
; Returns: a = random value
; =============================================================================
RNGRange:
    push bc
    push de
    ld c, a  ; save n
    call RNGNext
    ; Multiply a * c / 256
    ld b, a
    ld a, c
    ; Simple modulo for power of 2, otherwise use multiplication
    ; For now, just use modulo
    ld c, a
    ld a, b
.mod_loop:
    sub c
    jr nc, .mod_loop
    add a, c
    pop de
    pop bc
    ret

; =============================================================================
; RNGInit - Initialize RNG with seed
; hl = 16-bit seed
; =============================================================================
RNGInit:
    ld a, l
    ld [wRNGState], a
    ld a, h
    ld [wRNGState+1], a
    ret

; =============================================================================
; RNGSeedFromState - Seed from ruler, difficulty, frame
; =============================================================================
RNGSeedFromState:
    ld a, [wRuler]
    add a, a
    add a, a
    add a, a
    add a, a
    add a, a  ; *32 (<<5)
    ld b, a
    ld a, [wDifficulty]
    xor b
    ld l, a
    ld a, $AC
    xor l
    ld l, a
    ld a, $E1
    ld h, a
    call RNGInit
    ret

