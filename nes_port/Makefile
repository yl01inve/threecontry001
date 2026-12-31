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
GFX_SRCS := \
	$(GFX_DIR)/map_tiles.png \
	$(GFX_DIR)/ui_tiles.png \
	$(GFX_DIR)/portraits.png \
	$(GFX_DIR)/battle.png

GFX_OBJS := $(patsubst $(GFX_DIR)/%.png,$(OBJDIR)/gfx_%.o,$(GFX_SRCS))

# All objects
ALL_OBJS := $(OBJS) $(GFX_OBJS)

# Default target
all: gfx $(BINDIR)/$(ROM)

# Generate graphics first
gfx: $(GFX_SRCS)

# Link ROM
$(BINDIR)/$(ROM): $(ALL_OBJS) | $(BINDIR)
	$(RGBLINK) -n $(BINDIR)/$(ROM).sym -m $(BINDIR)/$(ROM).map -o $@ $(ALL_OBJS)
	$(RGBFIX) -v -p 0xFF -t "THREECNTRY001" -m 0x1B -r 2 $@

# Compile assembly
$(OBJDIR)/%.o: src/%.asm | $(OBJDIR)
	$(RGBASM) -i src/ -o $@ $<

# Convert graphics
$(OBJDIR)/gfx_%.o: $(GFX_DIR)/%.png | $(OBJDIR)
	$(RGBGFX) -o $@ $<

$(OBJDIR) $(BINDIR):
	mkdir -p $@

# Generate graphics from NES CHR
gfx: $(GFX_SRCS)

$(GFX_DIR)/map_tiles.png: tools/gen_map_tiles.py
	python3 $<

$(GFX_DIR)/ui_tiles.png: tools/gen_ui_tiles.py
	python3 $<

$(GFX_DIR)/portraits.png: tools/gen_portraits.py
	python3 $<

$(GFX_DIR)/battle.png: tools/gen_battle.py
	python3 $<

# Clean
clean:
	rm -rf $(OBJDIR) $(BINDIR)

# Debug
debug: $(BINDIR)/$(ROM)
	$(RGBDS)/rgbdsm $(BINDIR)/$(ROM).sym

.PHONY: all clean debug gfx
