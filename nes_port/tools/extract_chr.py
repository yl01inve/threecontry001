#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Extract CHR graphics from NES ROM and convert to Game Boy 2bpp format."""
import os
import struct
import numpy as np
from PIL import Image

NES_ROM = "/tmp/game.nes"
OUT_DIR = os.path.join(os.path.dirname(__file__), "..", "graphics")

def load_nes_rom():
    with open(NES_ROM, 'rb') as f:
        header = f.read(16)
        prg_banks = header[4]
        chr_banks = header[5]
        flags6 = header[6]
        flags7 = header[7]
        mapper = (flags7 & 0xF0) | (flags6 >> 4)
        has_trainer = bool(flags6 & 4)
        
        if has_trainer:
            f.seek(512, 1)
        
        prg = f.read(prg_banks * 16384)
        chr_data = f.read(chr_banks * 8192)
        
    return prg, chr_data, mapper

def chr_to_2bpp(chr_data):
    """Convert NES CHR (8KB per bank, 256 tiles, 16 bytes each) to 2bpp tiles."""
    tiles = []
    for bank in range(len(chr_data) // 8192):
        bank_data = chr_data[bank*8192:(bank+1)*8192]
        for t in range(256):
            tile_data = bank_data[t*16:(t+1)*16]
            # NES: 8x8, 2bpp, planar (8 bytes plane 0, 8 bytes plane 1)
            tile = np.zeros((8, 8), dtype=np.uint8)
            for y in range(8):
                plane0 = tile_data[y]
                plane1 = tile_data[y + 8]
                for x in range(8):
                    bit = 7 - x
                    c0 = (plane0 >> bit) & 1
                    c1 = (plane1 >> bit) & 1
                    tile[y, x] = (c1 << 1) | c0
            tiles.append(tile)
    return tiles

def save_tiles_as_png(tiles, out_path, cols=16):
    """Save tiles as a grid PNG for inspection."""
    rows = (len(tiles) + cols - 1) // cols
    img = np.zeros((rows * 8, cols * 8), dtype=np.uint8)
    for i, tile in enumerate(tiles):
        r = i // cols
        c = i % cols
        img[r*8:(r+1)*8, c*8:(c+1)*8] = tile
    # Map 0-3 to DMG palette
    palette = np.array([0xFF, 0xAA, 0x55, 0x00], dtype=np.uint8)
    img = palette[img]
    Image.fromarray(img).save(out_path)

def tiles_to_gb_2bpp(tiles):
    """Convert tile array to Game Boy 2bpp format (16 bytes per tile)."""
    gb_tiles = bytearray()
    for tile in tiles:
        for y in range(8):
            plane0 = 0
            plane1 = 0
            for x in range(8):
                color = tile[y, x]
                bit = 7 - x
                if color & 1:
                    plane0 |= (1 << bit)
                if color & 2:
                    plane1 |= (1 << bit)
            gb_tiles.append(plane0)
            gb_tiles.append(plane1)
    return gb_tiles

def extract_palettes():
    """Extract palettes from NES ROM (if available)."""
    # NES palettes are not stored in ROM directly; they're in PPU RAM at runtime.
    # We'll need to extract from emulator savestate or use default.
    pass

def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    os.makedirs(os.path.join(OUT_DIR, "chr_banks"), exist_ok=True)
    os.makedirs(os.path.join(OUT_DIR, "gb_tiles"), exist_ok=True)
    
    print("Loading NES ROM...")
    prg, chr_data, mapper = load_nes_rom()
    print(f"Mapper: {mapper}")
    print(f"PRG: {len(prg)} bytes, CHR: {len(chr_data)} bytes")
    print(f"CHR Banks: {len(chr_data) // 8192}")
    
    # Convert all CHR to tiles
    tiles = chr_to_2bpp(chr_data)
    print(f"Total tiles: {len(tiles)}")
    
    # Save each CHR bank as PNG for inspection
    for bank in range(len(chr_data) // 8192):
        bank_tiles = tiles[bank*256:(bank+1)*256]
        save_tiles_as_png(bank_tiles, os.path.join(OUT_DIR, "chr_banks", f"bank_{bank:02d}.png"))
        # Save as GB 2bpp
        gb_data = tiles_to_gb_2bpp(bank_tiles)
        with open(os.path.join(OUT_DIR, "gb_tiles", f"bank_{bank:02d}.2bpp"), 'wb') as f:
            f.write(gb_data)
    
    # Save all tiles combined
    save_tiles_as_png(tiles, os.path.join(OUT_DIR, "all_tiles.png"), cols=32)
    gb_all = tiles_to_gb_2bpp(tiles)
    with open(os.path.join(OUT_DIR, "gb_tiles", "all_tiles.2bpp"), 'wb') as f:
        f.write(gb_all)
    
    # Identify unique tiles (for compression)
    unique_tiles = {}
    tile_to_id = []
    for tile in tiles:
        key = tile.tobytes()
        if key not in unique_tiles:
            unique_tiles[key] = len(unique_tiles)
        tile_to_id.append(unique_tiles[key])
    
    print(f"Unique tiles: {len(unique_tiles)} / {len(tiles)}")
    
    # Save unique tiles
    unique_list = [np.frombuffer(k, dtype=np.uint8).reshape(8,8) for k in unique_tiles.keys()]
    save_tiles_as_png(unique_list, os.path.join(OUT_DIR, "unique_tiles.png"), cols=16)
    gb_unique = tiles_to_gb_2bpp(unique_list)
    with open(os.path.join(OUT_DIR, "gb_tiles", "unique_tiles.2bpp"), 'wb') as f:
        f.write(gb_unique)
    
    # Save tile map (which unique tile each position uses)
    with open(os.path.join(OUT_DIR, "tile_map.bin"), 'wb') as f:
        for tid in tile_to_id:
            f.write(struct.pack('<H', tid))
    
    print(f"Output saved to {OUT_DIR}")

if __name__ == '__main__':
    main()
