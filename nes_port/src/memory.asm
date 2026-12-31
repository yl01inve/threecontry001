; memory.asm - Memory management for MBC5 (512KB ROM, 32KB SRAM)

    INCLUDE "hardware.asm"

    EXPORT SetROMBank
    EXPORT SetROMBankHL
    EXPORT SetRAMBank
    EXPORT EnableSRAM
    EXPORT DisableSRAM
    EXPORT SaveGame
    EXPORT LoadGame
    EXPORT MemCopy
    EXPORT MemCompare
    EXPORT CalcChecksum

    SECTION "MemoryCode", ROM0

; =============================================================================
; MBC5 ROM Bank Switching
; =============================================================================
; Bank 0 ($0000-$3FFF) is fixed
; Bank 1-255 ($4000-$7FFF) are switchable
; MBC5 supports 512 banks (9 bits), so we need both $2000 and $3000

; SetROMBank - Switch ROM bank at $4000-$7FFF
; a = bank number (0-511)
; Preserves: bc, de, hl
SetROMBank:
    push af
    ; Low 8 bits to $2000
    ld [MBC5_ROM_BANK_LO], a
    ; High bit to $3000
    rra
    ld a, 0
    rla
    ld [MBC5_ROM_BANK_HI], a
    pop af
    ret

; SetROMBankHL - Switch ROM bank using hl (16-bit)
; hl = bank number
SetROMBankHL:
    ld a, l
    ld [MBC5_ROM_BANK_LO], a
    ld a, h
    and 1
    ld [MBC5_ROM_BANK_HI], a
    ret

; =============================================================================
; MBC5 RAM Bank Switching
; =============================================================================
; 32KB SRAM = 4 banks of 8KB at $A000-$BFFF

; SetRAMBank - Switch SRAM bank
; a = bank number (0-3)
SetRAMBank:
    ld [MBC5_RAM_BANK], a
    ret

; EnableSRAM - Enable SRAM access
EnableSRAM:
    ld a, $0A
    ld [MBC5_RAM_ENABLE], a
    ret

; DisableSRAM - Disable SRAM access
DisableSRAM:
    xor a
    ld [MBC5_RAM_ENABLE], a
    ret

; =============================================================================
; SRAM Save/Load
; =============================================================================
; SaveGame - Save game state to SRAM
; Returns: carry set on error
SaveGame:
    call EnableSRAM
    
    ; Save signature
    ld hl, SAVE_SIGNATURE
    ld de, $A000
    ld bc, 4
    call MemCopy
    
    ; Save game data
    ld hl, wRuler
    ld de, $A004
    ld bc, SAVE_DATA_SIZE
    call MemCopy
    
    ; Save checksum
    call CalcChecksum
    ld hl, wChecksum
    ld de, $A004 + SAVE_DATA_SIZE
    ld bc, 2
    call MemCopy
    
    call DisableSRAM
    ret

; LoadGame - Load game state from SRAM
; Returns: carry set if no valid save
LoadGame:
    call EnableSRAM
    
    ; Check signature
    ld hl, $A000
    ld de, SAVE_SIGNATURE
    ld bc, 4
    call MemCompare
    jr nz, .invalid
    
    ; Verify checksum
    ld hl, $A004
    ld bc, SAVE_DATA_SIZE
    call CalcChecksumBlock
    ld a, [$A004 + SAVE_DATA_SIZE]
    cp l
    jr nz, .invalid
    ld a, [$A004 + SAVE_DATA_SIZE + 1]
    cp h
    jr nz, .invalid
    
    ; Load game data
    ld hl, $A004
    ld de, wRuler
    ld bc, SAVE_DATA_SIZE
    call MemCopy
    
    call DisableSRAM
    and a
    ret

.invalid:
    call DisableSRAM
    scf
    ret

; =============================================================================
; Memory Utilities
; =============================================================================
; MemCompare - Compare memory blocks
; hl = src1, de = src2, bc = count
; Returns: z flag set if equal
MemCompare:
    ld a, [de]
    cp [hl]
    ret nz
    inc hl
    inc de
    dec bc
    ld a, b
    or c
    jr nz, MemCompare
    ret

; CalcChecksum - Calculate 16-bit checksum of game data
; Returns: hl = checksum
CalcChecksum:
    ld hl, wRuler
    ld bc, SAVE_DATA_SIZE
CalcChecksumBlock:
    ld d, 0
    ld e, 0
.loop:
    ld a, [hl+]
    add a, e
    ld e, a
    adc a, d
    sub e
    ld d, a
    dec bc
    ld a, b
    or c
    jr nz, .loop
    ld h, d
    ld l, e
    ret

; =============================================================================
; Save Data Layout
; =============================================================================
SAVE_SIGNATURE:  DB "TC01"  ; "Three Country 01"
DEF SAVE_DATA_SIZE = 1 + 1 + 2 + 1 + 8 + 16 + 8 + 6 + 1 + 1 + 1 + 2 + 1 + 2 + 1
; wRuler(1) + wDifficulty(1) + wYear(2) + wMonth(1) + 
; wCityOwner(8) + wCityTroops(16) + wCityDev(8) + wGold(6) +
; wSelCity(1) + wCursorCity(1) + wMenuSel(1) + wLastRemaining(2) +
; wAutoMode(1) + wRNGState(2) + wPrevKeys(1)

; wChecksum is defined in variables.inc

