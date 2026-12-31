; hardware.asm - Game Boy DMG hardware definitions and initialization
; Port of NES z___game_164.nes (Mapper 19, 128KB PRG, 128KB CHR) to Game Boy DMG

DEF HARDWARE_ASM = 1

; =============================================================================
; Hardware Registers
; =============================================================================

; Joypad
DEF rP1 = $FF00

; Serial
DEF rSB = $FF01
DEF rSC = $FF02

; Timer
DEF rDIV = $FF04
DEF rTIMA = $FF05
DEF rTMA = $FF06
DEF rTAC = $FF07

; Interrupts
DEF rIF = $FF0F

; Audio
DEF rNR10 = $FF10
DEF rNR11 = $FF11
DEF rNR12 = $FF12
DEF rNR13 = $FF13
DEF rNR14 = $FF14
DEF rNR21 = $FF16
DEF rNR22 = $FF17
DEF rNR23 = $FF18
DEF rNR24 = $FF19
DEF rNR30 = $FF1A
DEF rNR31 = $FF1B
DEF rNR32 = $FF1C
DEF rNR33 = $FF1D
DEF rNR34 = $FF1E
DEF rNR41 = $FF20
DEF rNR42 = $FF21
DEF rNR43 = $FF22
DEF rNR44 = $FF23
DEF rNR50 = $FF24
DEF rNR51 = $FF25
DEF rNR52 = $FF26

; PPU (LCDC)
DEF rLCDC = $FF40
DEF rSTAT = $FF41
DEF rSCY = $FF42
DEF rSCX = $FF43
DEF rLY = $FF44
DEF rLYC = $FF45
DEF rDMA = $FF46
DEF rBGP = $FF47
DEF rOBP0 = $FF48
DEF rOBP1 = $FF49
DEF rWY = $FF4A
DEF rWX = $FF4B

; Speed (CGB only, ignored on DMG)
DEF rKEY1 = $FF4D

; VRAM DMA (CGB)
DEF rVBK = $FF4F

; SVBK (CGB WRAM bank)
DEF rSVBK = $FF70

; Interrupt Enable
DEF rIE = $FFFF

; =============================================================================
; LCDC Bit Definitions
; =============================================================================
DEF LCDCF_ON = 7
DEF LCDCF_WINON = 5
DEF LCDCF_WINMAP = 6
DEF LCDCF_WIN9C00 = 6
DEF LCDCF_WIN9800 = 0
DEF LCDCF_BGON = 0
DEF LCDCF_BGMAP = 3
DEF LCDCF_BG9C00 = 3
DEF LCDCF_BG9800 = 0
DEF LCDCF_BG8800 = 4
DEF LCDCF_BG8000 = 0
DEF LCDCF_OBJON = 1
DEF LCDCF_OBJ16 = 2
DEF LCDCF_BG8000 = 4

DEF LCDC_DEFAULT = (1<<LCDCF_ON)|(1<<LCDCF_BGON)|(1<<LCDCF_BG8000)

; =============================================================================
; STAT Bit Definitions
; =============================================================================
DEF STATF_LYC = 6
DEF STATF_MODE10 = 5
DEF STATF_MODE01 = 4
DEF STATF_MODE00 = 3
DEF STATF_LYC_INT = 6
DEF STATF_MODE2_INT = 5
DEF STATF_MODE1_INT = 4
DEF STATF_MODE0_INT = 3

; =============================================================================
; Interrupt Flags
; =============================================================================
DEF IE_VBLANK = 0
DEF IE_LCDSTAT = 1
DEF IE_TIMER = 2
DEF IE_SERIAL = 3
DEF IE_JOYPAD = 4

; =============================================================================
; Joypad Bit Definitions
; =============================================================================
DEF P1F_5 = 5
DEF P1F_4 = 4
DEF P1F_START = 3
DEF P1F_SELECT = 2
DEF P1F_B = 1
DEF P1F_A = 0
DEF P1F_DOWN = 3
DEF P1F_UP = 2
DEF P1F_LEFT = 1
DEF P1F_RIGHT = 0

DEF J_START = (1<<P1F_START)
DEF J_SELECT = (1<<P1F_SELECT)
DEF J_B = (1<<P1F_B)
DEF J_A = (1<<P1F_A)
DEF J_DOWN = (1<<P1F_DOWN)
DEF J_UP = (1<<P1F_UP)
DEF J_LEFT = (1<<P1F_LEFT)
DEF J_RIGHT = (1<<P1F_RIGHT)

; =============================================================================
; Memory Map
; =============================================================================
; ROM: $0000-$7FFF (32KB fixed + banked)
; VRAM: $8000-$9FFF (8KB)
; SRAM: $A000-$BFFF (8KB, MBC5)
; WRAM: $C000-$DFFF (8KB)
; Echo: $E000-$FDFF (mirror of WRAM)
; OAM:  $FE00-$FE9F (160 bytes)
; Unused: $FEA0-$FEFF
; I/O:  $FF00-$FF7F
; HRAM: $FF80-$FFFE (127 bytes)
; IE:   $FFFF

; WRAM Sections
DEF wRAM_BANK0 = $C000
DEF wRAM_BANK1 = $D000

; HRAM (High RAM)
DEF hRAM_ADDR = $FF80

; =============================================================================
; MBC5 Registers (for 512KB ROM + 32KB RAM)
; =============================================================================
DEF MBC5_ROM_BANK_LO = $2000  ; Low 8 bits of ROM bank
DEF MBC5_ROM_BANK_HI = $3000  ; High bit of ROM bank (bit 8)
DEF MBC5_RAM_BANK = $4000  ; RAM bank (0-3 for 32KB)
DEF MBC5_RAM_ENABLE = $0000  ; Enable SRAM (0x0A)

; =============================================================================
; Game Constants
; =============================================================================
DEF SCREEN_W = 160
DEF SCREEN_H = 144
DEF TILE_W = 8
DEF TILE_H = 8
DEF TILE_COLS = 20
DEF TILE_ROWS = 18
DEF BG_MAP_W = 32
DEF BG_MAP_H = 32

; Game Boy DMG Palette (4 shades)
; BGP/OBP format: %11_10_01_00 (3=darkest, 0=lightest)
DEF DMG_PAL_0 = %00  ; White
DEF DMG_PAL_1 = %01  ; Light gray
DEF DMG_PAL_2 = %10  ; Dark gray
DEF DMG_PAL_3 = %11  ; Black

DEF BGP_DEFAULT = (DMG_PAL_3<<6)|(DMG_PAL_2<<4)|(DMG_PAL_1<<2)|DMG_PAL_0  ; $E4
DEF OBP_DEFAULT = (DMG_PAL_3<<6)|(DMG_PAL_2<<4)|(DMG_PAL_1<<2)|DMG_PAL_0

; =============================================================================
; VRAM Layout
; =============================================================================
; Tiles (8KB): $8000-$97FF (384 tiles)
;   $8000-$87FF: Bank 0 (128 tiles) - Background/Window
;   $8800-$8FFF: Bank 1 (128 tiles) - Background/Window (alternate)
;   $9000-$97FF: Sprites (128 tiles)
; Tile Maps (2KB each): $9800-$9BFF, $9C00-$9FFF
;   $9800-$9BFF: BG Map 0 (32x32)
;   $9C00-$9FFF: BG Map 1 / Window Map (32x32)

DEF VRAM_TILES = $8000
DEF VRAM_TILES_END = $97FF
DEF VRAM_BG_MAP0 = $9800
DEF VRAM_BG_MAP1 = $9C00
DEF VRAM_END = $9FFF

; Reserved tile indices (matching C version)
DEF TILE_DIGIT0 = 220  ; 220-239: digits 0-9 (2 tiles each)
DEF TILE_FLAG_BASE = 240  ; 240-243: faction flags
DEF TILE_CURSOR = 244
DEF TILE_BLANK_DARK = 252
DEF TILE_BLANK_LIGHT = 253

; =============================================================================
; WRAM Variables (Game State)
; =============================================================================
