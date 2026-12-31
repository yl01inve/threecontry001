; variables.inc - WRAM and HRAM variable definitions
; Include ONLY in main.asm

    EXPORT wGameState, wSubState, wFrameCounter
    EXPORT wRuler, wDifficulty, wYear, wMonth
    EXPORT wCityOwner, wCityTroops, wCityDev
    EXPORT wGold
    EXPORT wSelCity, wCursorCity, wMenuSel
    EXPORT wBattleSrc, wBattleDst, wBattleAttacker, wLastRemaining, wBattleWin
    EXPORT wAutoMode
    EXPORT wRNGState
    EXPORT wPrevKeys, wCurrKeys, wPressedKeys
    EXPORT wVQueueSize, wVQueueAddr, wVQueueTile
    EXPORT wChecksum
    EXPORT wTargetList, wTargetCount, wTargetIdx, wTargetCity
    EXPORT wAICurrentRuler, wAIBestSrc, wAIBestDst, wAIBestMargin, wAIBestTroops

; =============================================================================
; WRAM Variables (Game State)
; =============================================================================
    SECTION "WRAM_Vars", WRAM0[$C000]

; Game state machine
wGameState::    DS 1
wSubState::     DS 1
wFrameCounter:: DS 1

; Player info
wRuler::        DS 1      ; 0=Liu Bei, 1=Cao Cao, 2=Sun Quan
wDifficulty::   DS 1      ; 0=Easy, 1=Normal, 2=Hard
wYear::         DS 2      ; 190-999
wMonth::        DS 1      ; 1-12

; Cities (8 cities)
; Each city: owner(1), troops(2), development(1) = 4 bytes
wCityOwner::    DS 8
wCityTroops::   DS 16     ; 8 * 2 bytes
wCityDev::      DS 8

; Gold for 3 factions
wGold::         DS 6      ; 3 * 2 bytes

; Current selection
wSelCity::      DS 1
wCursorCity::   DS 1
wMenuSel::      DS 1

; Battle
wBattleSrc::    DS 1
wBattleDst::    DS 1
wBattleAttacker:: DS 1
wLastRemaining:: DS 2
wBattleWin::    DS 1

; AI
wAutoMode::     DS 1

; RNG
wRNGState::     DS 2

; Input
wPrevKeys::     DS 1
wCurrKeys::     DS 1
wPressedKeys::  DS 1

; VRAM update queue
wVQueueSize::   DS 1
wVQueueAddr::   DS 32 * 2
wVQueueTile::   DS 32

; Save data
wChecksum::     DS 2

; AI target finding
wTargetList::   DS 8
wTargetCount::  DS 1
wTargetIdx::    DS 1
wTargetCity::   DS 1

; AI variables
wAICurrentRuler::  DS 1
wAIBestSrc::       DS 1
wAIBestDst::       DS 1
wAIBestMargin::    DS 2
wAIBestTroops::    DS 2

; =============================================================================
; HRAM Variables (Fast access)
; =============================================================================
    SECTION "HRAM_Vars", HRAM[$FF80]

hVBlankFlag::   DS 1
hFrameCount::   DS 1
hLY::           DS 1
hTemp::         DS 4
