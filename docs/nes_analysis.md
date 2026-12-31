# NES ROM Analysis: z___game_164.nes

## ROM Header (iNES)
- **Signature**: NES\x1A
- **PRG ROM**: 8 × 16KB = 128KB
- **CHR ROM**: 16 × 8KB = 128KB
- **Mapper**: 19 (Namcot 3425 / MMC3 variant)
- **Mirroring**: Vertical
- **SRAM**: Yes (battery backup)
- **Trainer**: No
- **TV System**: NTSC

## Memory Map (MMC3 / Mapper 19)
```
$0000-$07FF: Internal RAM (2KB, mirrored to $0800-$1FFF)
$2000-$2007: PPU Registers
$4000-$4017: APU/Controller Registers
$6000-$7FFF: SRAM (8KB, battery backed)
$8000-$9FFF: PRG ROM Bank 0 (swappable, 8KB)
$A000-$BFFF: PRG ROM Bank 1 (swappable, 8KB)
$C000-$DFFF: PRG ROM Bank 2 (fixed to 2nd-to-last 8KB)
$E000-$FFFF: PRG ROM Bank 3 (fixed to last 8KB)
```

## CHR ROM Layout (MMC3)
- 16 × 8KB banks
- 2 × 2KB banks for background ($0000-$0FFF, $1000-$1FFF)
- 4 × 1KB banks for sprites ($2000-$2FFF, $3000-$3FFF, etc.)

## Bank 7 (Fixed at $C000-$FFFF) - Key Routines

### Reset Vector: $12FB
Initializes game state, checks SRAM signature, sets up MMC3 banks.

### NMI Vector: $E000
Standard NES initialization:
1. SEI/CLD
2. Wait for VBlank (2 frames)
3. Clear PPU ($2000, $2001)
4. Disable DMC ($4010)
5. Set controller strobe ($4017)
6. Initialize stack ($01FF)
7. Clear RAM ($0000-$07FF)
8. State dispatch via jump table at $E063
9. MMC3 bank setup ($C000, $C800, $D000, $D800, $E000, $E800, $F000, $F800)
10. JSR to game initialization

### IRQ Vector: $7CFA
MMC3 scanline IRQ handler (located in swappable bank)

### NMI Dispatch Table (16 entries at $E063)
| Entry | Address | Purpose |
|-------|---------|---------|
| 0 | $E089 | Title/Menu |
| 1 | $E0DA | Game Init |
| 2 | $E144 | Main Game Loop |
| 3 | $E1B9 | Battle |
| 4 | $E265 | Map Screen |
| 5 | $E1B9 | (duplicate) |
| 6 | $E265 | (duplicate) |
| 7 | $E271 | City Commands |
| 8 | $E313 | Battle Resolution |
| 9 | $E31C | AI Turn |
| 10 | $E39F | Victory Check |
| 11 | $E3AB | Defeat Check |
| 12 | $E438 | Save/Load |
| 13 | $E444 | Config/Options |
| 14 | $E4B4 | Sound Test |
| 15 | $E4BA | Credits/Ending |

## Key Memory Addresses (Zero Page / RAM)
- `$00-$01`: Indirect pointer for jump table
- `$0A`: Temporary counter/state
- `$035C-$035F`: MMC3 bank registers cache
- `$39`: Game state index
- `$2C-$2D`: Jump table target address
- `$6D85-$6D8A`: Game timer/counters
- `$6D87`: Month counter (1-12)
- `$6D89`: RNG seed low
- `$6D8A`: RNG seed high
- `$DE65-$DE83`: Coordinate tables
- `$D3DF`: Subroutine (map related)
- `$D385`: Subroutine (battle related)
- `$DCFA`: Main game loop entry
- `$F849`: PPU update routine
- `$E9E6/$E9D4/$E9DA`: Battle calculation routines
- `$D430`: Battle damage table

## MMC3 Register Writes (Bank 7)
- `$8000/$8001`: Bank select / Bank data
- `$A000/$A001`: Mirroring control
- `$C000/$C001`: IRQ latch / IRQ reload
- `$E000/$E001`: IRQ disable / IRQ enable

Initial bank setup at $E0A9-$E0BF:
```
$F800: $4C (JMP opcode for vectors)
$C000: $E0 (Bank 0 -> $8000)
$C800: $E1 (Bank 1 -> $A000)
$D000: $E0 (Bank 2 -> $C000)
$D800: $E1 (Bank 3 -> $E000)
```

## Game Structure (Inferred)
Based on NMI dispatch table and code analysis:
1. **Title Screen** - Menu with Start/Options
2. **Character Selection** - Choose ruler (Liu Bei/Cao Cao/Sun Quan)
3. **Difficulty Selection** - Easy/Normal/Hard
4. **Map Screen** - 8 cities (Beiping, Yecheng, Chang'an, Luoyang, Xuzhou, Jianye, Jingzhou, Chengdu)
5. **City Commands** - Recruit/Develop/Attack
6. **Battle System** - Turn-based with terrain bonuses
7. **AI Turn** - Computer players act
8. **Monthly Update** - Income, troop maintenance
9. **Victory/Defeat** - Unify all cities or lose all

## Graphics (CHR ROM)
- 128KB CHR = 16 banks × 8KB
- Contains: fonts (Japanese/Chinese), map tiles, portraits, UI elements, battle animations
- Text appears to use custom encoding (not standard Shift-JIS)

## Sound
- Minimal APU usage detected (only $4010, $4015 writes)
- Likely uses a simple sound engine or silent

## Chinese Localization Notes
- Game appears to be a Chinese/Taiwanese version of Romance of the Three Kingdoms
- Text encoding is non-standard (custom or compressed)
- City names in Chinese: 北平, 鄴城, 長安, 洛陽, 徐州, 建業, 荊州, 成都
- Rulers: 劉備, 曹操, 孫權

## Porting Considerations (NES → Game Boy DMG)

### CPU
- NES: 6502 @ 1.79 MHz
- GB: Sharp LR35902 (Z80-like) @ 4.19 MHz
- Different instruction sets, register sets, addressing modes

### PPU → LCDC
- NES: 256×240, background + sprites, 4 BG palettes + 4 sprite palettes
- GB: 160×144, background + window + sprites, 1 BG palette (4 shades) + 2 sprite palettes
- GB has no background scrolling registers (uses SCX/SCY)
- GB VRAM: 8KB (vs NES 2KB + CHR ROM)

### Memory
- NES: 2KB RAM + 8KB SRAM + PRG/CHR ROM
- GB: 8KB WRAM + 8KB VRAM + 8KB HRAM + Cartridge ROM/RAM
- MBC5 supports up to 512KB ROM + 32KB RAM

### Audio
- NES: 5 channels (2 pulse, triangle, noise, DMC)
- GB: 4 channels (2 pulse, wave, noise)
- Different register interfaces

### Input
- NES: $4016/$4017 (serial)
- GB: $FF00 (P1 register, parallel with strobe)

### Strategy
1. Re-implement game logic in C (GBDK-2020) or Assembly (RGBDS)
2. Convert graphics to Game Boy 2bpp format
3. Adapt UI for 160×144 screen
4. Implement MBC5 banking for 512KB ROM
5. Chinese font rendering (12×12 or 16×16)
6. Preserve all game mechanics exactly

