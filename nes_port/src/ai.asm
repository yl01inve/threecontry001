; ai.asm - AI logic for computer players (minimal)

    INCLUDE "hardware.asm"
    INCLUDE "inc/constants.inc"

    SECTION "ai_Code", ROM0

; =============================================================================
; AIPhase - Process AI turns for all non-player rulers
; =============================================================================
AIPhase:
    ret

; =============================================================================
; CalcAIIncome - Calculate AI income for ruler
; =============================================================================
CalcAIIncome:
    ret

; =============================================================================
; AIFindBestAttack - Find best attack for AI
; =============================================================================
AIFindBestAttack:
    ld a, $FF
    ld [wAIBestSrc], a
    ld [wAIBestDst], a
    ret

; =============================================================================
; AIFindWeakestCity - Find weakest owned city for recruiting
; =============================================================================
AIFindWeakestCity:
    ld a, $FF
    ld [wAIBestSrc], a
    ret

wAICurrentRuler::  DS 1
wAIBestSrc::       DS 1
wAIBestDst::       DS 1
wAIBestMargin::    DS 2
wAIBestTroops::    DS 2
