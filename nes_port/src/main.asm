; main.asm - Game Boy DMG port entry point
; Port of NES z___game_164.nes (Three Kingdoms strategy game)

    INCLUDE "hardware.asm"
    INCLUDE "variables.asm"

    EXPORT ReservedTiles
    EXPORT MemCopy
    EXPORT LoadReservedTiles
    EXPORT MemSet
    EXPORT InitHardware
    EXPORT InitGame
    EXPORT Start
    EXPORT MainLoop
    EXPORT VBlankHandler
    EXPORT ReadInput
    EXPORT UpdateGameState
    EXPORT CommitVRAMQueue
    EXPORT HandleMapInput
    EXPORT HandleCityMenuInput
    EXPORT HandleTargetInput

    SECTION "Header", ROM0[$100]
    nop
    jp Start

    ; Nintendo logo (compressed)
    DS $104 - @, 0

    ; Title: "THREECNTRY001"
    DB "THREECNTRY001"
    DS $134 - @, 0

    ; CGB flag: $80 = CGB compatible, $00 = DMG only
    DB $00

    ; Licensee code
    DW $3301

    ; SGB flag
    DB $00

    ; Cartridge type: MBC5 + RAM + BATTERY
    DB $1B

    ; ROM size: 512KB = $08 (256KB * 2)
    DB $08

    ; RAM size: 32KB
    DB $03

    ; Destination: Japan
    DB $01

    ; Old licensee
    DB $33

    ; Version
    DB $00

    ; Header checksum
    DB $00

    ; Global checksum
    DW $0000

    SECTION "Start", ROM0[$150]

Start:
    ; Disable interrupts
    di
    
    ; Initialize stack
    ld sp, $FFFE
    
    ; Wait for VBlank
    ld a, [rLY]
    cp 144
    jr nz, Start
    
    ; Turn off LCD
    xor a
    ldh [rLCDC], a
    
    ; Initialize hardware
    call InitHardware
    
    ; Initialize game systems
    call InitGame
    
    ; Enable VBlank interrupt
    ld a, IE_VBLANK
    ldh [rIE], a
    
    ; Enable interrupts
    ei
    
    ; Turn on LCD
    ld a, LCDC_DEFAULT
    ldh [rLCDC], a
    
    ; Main loop
MainLoop:
    halt
    nop
    
    ; Process VBlank
    ld a, [hVBlankFlag]
    and a
    jr z, MainLoop
    
    xor a
    ld [hVBlankFlag], a
    
    ; Update frame counter
    ld hl, wFrameCounter
    inc [hl]
    
    ; Read input
    call ReadInput
    
    ; Update game state
    call UpdateGameState
    
    ; Commit VRAM updates
    call CommitVRAMQueue
    
    jr MainLoop

; =============================================================================
; Hardware Initialization
; =============================================================================
InitHardware:
    ; Clear VRAM
    ld hl, VRAM_TILES
    ld bc, VRAM_END - VRAM_TILES + 1
    xor a
    call MemSet
    
    ; Clear WRAM
    ld hl, wRAM_BANK0
    ld bc, $2000
    xor a
    call MemSet
    
    ; Clear HRAM
    ld hl, hRAM_ADDR
    ld bc, $80
    xor a
    call MemSet
    
    ; Initialize palettes
    ld a, BGP_DEFAULT
    ldh [rBGP], a
    ld a, OBP_DEFAULT
    ldh [rOBP0], a
    ldh [rOBP1], a
    
    ; Initialize scroll
    xor a
    ldh [rSCX], a
    ldh [rSCY], a
    ldh [rWX], a
    ldh [rWY], a
    
    ; Initialize audio (disable)
    xor a
    ldh [rNR52], a
    
    ; Initialize MBC5 (enable SRAM, set ROM bank 0)
    ld a, $0A
    ld [MBC5_RAM_ENABLE], a
    xor a
    ld [MBC5_ROM_BANK_LO], a
    ld [MBC5_ROM_BANK_HI], a
    ld [MBC5_RAM_BANK], a
    
    ; Load reserved tiles (digits, flags, cursor)
    call LoadReservedTiles
    
    ret

; =============================================================================
; MemSet - Fill memory with value
; hl = dest, bc = count, a = value
; =============================================================================
MemSet:
    ld [hl+], a
    dec bc
    ld a, b
    or c
    jr nz, MemSet
    ret

; =============================================================================
; LoadReservedTiles - Load fixed tiles (digits, flags, cursor) to VRAM
; =============================================================================
LoadReservedTiles:
    ; Tiles 220-253 (34 tiles * 16 bytes = 544 bytes)
    ; Source: ReservedTiles (in graphics.asm)
    ; Dest: VRAM_TILES + 220*16
    ld hl, ReservedTiles
    ld de, VRAM_TILES + TILE_DIGIT0 * 16
    ld bc, (254 - TILE_DIGIT0) * 16
    call MemCopy
    ret

; =============================================================================
; MemCopy - Copy memory
; hl = src, de = dest, bc = count
; =============================================================================
MemCopy:
    ld a, [hl+]
    ld [de], a
    inc de
    dec bc
    ld a, b
    or c
    jr nz, MemCopy
    ret

; =============================================================================
; Game Initialization
; =============================================================================
InitGame:
    ; Initialize RNG with fixed seed (will be reseeded on new game)
    ld hl, wRNGState
    ld a, $AC
    ld [hl+], a
    ld a, $E1
    ld [hl], a
    
    ; Set initial game state
    ld a, GAME_STATE_TITLE
    ld [wGameState], a
    xor a
    ld [wSubState], a
    ld [wFrameCounter], a
    ld [wAutoMode], a
    ld [wPrevKeys], a
    
    ret

; =============================================================================
; VBlank Interrupt Handler
; =============================================================================
    SECTION "VBlank", ROM0[$40]
VBlankHandler:
    push af
    ld a, 1
    ld [hVBlankFlag], a
    pop af
    reti

; =============================================================================
; Read Input
; =============================================================================
ReadInput:
    ; Read P1 (joypad)
    ; Select button keys (P14=0, P15=1)
    ld a, $20  ; Select button keys
    ldh [rP1], a
    ldh a, [rP1]  ; Dummy read
    ldh a, [rP1]
    cpl
    and $0F
    swap a
    ld b, a
    
    ; Select direction keys (P14=1, P15=0)
    ld a, $10
    ldh [rP1], a
    ldh a, [rP1]  ; Dummy read
    ldh a, [rP1]
    cpl
    and $0F
    or b
    
    ; Reset P1
    ld a, $30
    ldh [rP1], a
    
    ; Store current keys
    ld [wCurrKeys], a
    
    ; Calculate pressed keys (current & ~prev)
    ld b, a
    ld a, [wPrevKeys]
    cpl
    and b
    ld [wPressedKeys], a
    
    ; Update prev keys
    ld a, [wCurrKeys]
    ld [wPrevKeys], a
    
    ret

; =============================================================================
; Game State Machine
; =============================================================================
DEF GAME_STATE_TITLE = 0
DEF GAME_STATE_MENU = 1
DEF GAME_STATE_HELP = 2
DEF GAME_STATE_DIFFICULTY = 3
DEF GAME_STATE_QUIZ = 4
DEF GAME_STATE_RESULT = 5
DEF GAME_STATE_MAP = 6
DEF GAME_STATE_CITY_MENU = 7
DEF GAME_STATE_TARGET = 8
DEF GAME_STATE_BATTLE_WIN = 9
DEF GAME_STATE_BATTLE_LOSE = 10
DEF GAME_STATE_NO_GOLD = 11
DEF GAME_STATE_NO_TARGET = 12
DEF GAME_STATE_VICTORY = 13
DEF GAME_STATE_DEFEAT = 14

UpdateGameState:
    ld a, [wGameState]
    cp GAME_STATE_TITLE
    jp z, UpdateTitle
    cp GAME_STATE_MENU
    jp z, UpdateMenu
    cp GAME_STATE_HELP
    jp z, UpdateHelp
    cp GAME_STATE_DIFFICULTY
    jp z, UpdateDifficulty
    cp GAME_STATE_QUIZ
    jp z, UpdateQuiz
    cp GAME_STATE_RESULT
    jp z, UpdateResult
    cp GAME_STATE_MAP
    jp z, UpdateMap
    cp GAME_STATE_CITY_MENU
    jp z, UpdateCityMenu
    cp GAME_STATE_TARGET
    jp z, UpdateTarget
    cp GAME_STATE_BATTLE_WIN
    jp z, UpdateBattleWin
    cp GAME_STATE_BATTLE_LOSE
    jp z, UpdateBattleLose
    cp GAME_STATE_NO_GOLD
    jp z, UpdateNoGold
    cp GAME_STATE_NO_TARGET
    jp z, UpdateNoTarget
    cp GAME_STATE_VICTORY
    jp z, UpdateVictory
    cp GAME_STATE_DEFEAT
    jp z, UpdateDefeat
    ret

; =============================================================================
; State Update Stubs (to be implemented)
; =============================================================================
UpdateTitle:
    ; Load title frame
    ; Handle START/A to go to menu
    ; Handle SELECT for auto demo
    ret

UpdateMenu:
    ret

UpdateHelp:
    ret

UpdateDifficulty:
    ret

UpdateQuiz:
    ret

UpdateResult:
    ret

UpdateMap:
    ret

UpdateCityMenu:
    ret

UpdateTarget:
    ret

UpdateBattleWin:
    ret

UpdateBattleLose:
    ret

UpdateNoGold:
    ret

UpdateNoTarget:
    ret

UpdateVictory:
    ret

UpdateDefeat:
    ret

; =============================================================================
; Commit VRAM Queue
; =============================================================================
CommitVRAMQueue:
    ; Wait for VBlank start (LY=144)
    ld a, [rLY]
    cp 144
    jr nc, CommitVRAMQueue
.wait_ly:
    ld a, [rLY]
    cp 144
    jr c, .wait_ly
    
    ; Process queue
    ld hl, wVQueueAddr
    ld de, wVQueueTile
    ld b, [hl]  ; wVQueueSize
    inc hl
    inc hl
    
.queue_loop:
    ld a, b
    and a
    ret z
    dec b
    
    ld a, [hli]
    ld h, [hl]
    ld l, a
    ld a, [de]
    inc de
    ld [hl], a
    jr .queue_loop

