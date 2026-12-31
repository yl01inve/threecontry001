# Game Boy (DMG) Port of NES z___game_164.nes
# Build with RGBDS (rgbasm, rgblink, rgbfix)

RGBASM  = rgbasm
RGBLINK = rgblink
RGBFIX  = rgbfix
RGBGFX  = rgbgfx

ROM := threecontry001.gb
OBJDIR := build/obj
BINDIR := build

# Source files
SRCS := \
	src/main.asm \
	src/hardware.asm \
	src/memory.asm \
	src/vram.asm \
	src/rng.asm \
	src/gamestate.asm \
	src/map.asm \
	src/city.asm \
	src/battle.asm \
	src/ai.asm \
	src/text.asm \
	src/graphics.asm

OBJS := $(patsubst src/%.asm,$(OBJDIR)/%.o,$(SRCS))

# Graphics assets (generated from NES CHR)
GFX_DIR := graphics/gb_tiles
GFX_2BPP := \
	$(GFX_DIR)/font.2bpp \
	$(GFX_DIR)/map_tiles.2bpp \
	$(GFX_DIR)/ui_tiles.2bpp \
	$(GFX_DIR)/portraits.2bpp \
	$(GFX_DIR)/battle.2bpp

# All objects (no graphics objects needed - using INCBIN)
ALL_OBJS := $(OBJS)

# Default target
all: gfx $(BINDIR)/$(ROM)

# Generate graphics first
gfx: $(GFX_2BPP)

# Link ROM
$(BINDIR)/$(ROM): $(ALL_OBJS) | $(BINDIR)
	$(RGBLINK) -n $(BINDIR)/$(ROM).sym -m $(BINDIR)/$(ROM).map -o $@ $(ALL_OBJS)
	$(RGBFIX) -v -p 0xFF -t "THREECNTRY001" -m 0x1B -r 2 $@

# Compile assembly
$(OBJDIR)/%.o: src/%.asm | $(OBJDIR)
	$(RGBASM) -i src/ -o $@ $<

$(OBJDIR) $(BINDIR):
	mkdir -p $@

# Generate graphics from NES CHR (2bpp format for INCBIN)
$(GFX_DIR)/font.2bpp: tools/gen_font_2bpp.py
	python3 $<

$(GFX_DIR)/map_tiles.2bpp: tools/gen_map_tiles_2bpp.py
	python3 $<

$(GFX_DIR)/ui_tiles.2bpp: tools/gen_ui_tiles_2bpp.py
	python3 $<

$(GFX_DIR)/portraits.2bpp: tools/gen_portraits_2bpp.py
	python3 $<

$(GFX_DIR)/battle.2bpp: tools/gen_battle_2bpp.py
	python3 $<

# Clean
clean:
	rm -rf $(OBJDIR) $(BINDIR)

# Debug
debug: $(BINDIR)/$(ROM)
	$(RGBDS)/rgbdsm $(BINDIR)/$(ROM).sym

.PHONY: all clean debug gfx
