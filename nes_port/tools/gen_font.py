#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Generate Game Boy font PNG from BDF font file for rgbgfx."""
import os
import sys
import struct
from PIL import Image

OUT_DIR = os.path.join(os.path.dirname(__file__), '..', 'graphics', 'gb_tiles')
FONT_PATH = os.path.join(os.path.dirname(__file__), '..', '..', 'gameboy', 'font', 'fusion-pixel-12px-monospaced-zh_hant.bdf')

class BdfFont:
    def __init__(self, path):
        self.glyphs = {}
        self.ascent = 10
        self.descent = 2
        with open(path, 'r', encoding='utf-8') as f:
            lines = f.read().splitlines()
        
        enc = None
        bbx = None
        bitmap = None
        
        for line in lines:
            if line.startswith('ENCODING'):
                enc = int(line.split()[1])
            elif line.startswith('BBX'):
                bbx = [int(v) for v in line.split()[1:]]
            elif line.startswith('BITMAP'):
                bitmap = []
            elif line.startswith('ENDCHAR'):
                if enc is not None and bbx is not None and bitmap is not None:
                    self.glyphs[enc] = (bbx, bitmap)
                bitmap = None
            elif line.startswith('FONT_ASCENT'):
                self.ascent = int(line.split()[1])
            elif line.startswith('FONT_DESCENT'):
                self.descent = int(line.split()[1])
            elif bitmap is not None:
                bitmap.append(line.strip())

    def render_glyph(self, ch, cell_w=12, cell_h=12):
        """Render glyph to 12x12 bitmap (1-bit)."""
        img = [[0]*cell_w for _ in range(cell_h)]
        g = self.glyphs.get(ord(ch))
        if g is None:
            g = self.glyphs.get(ord('?'))
        if g is None:
            return img
        (w, h, xo, yo), rows = g
        for ri, hx in enumerate(rows):
            if not hx:
                continue
            v = int(hx, 16)
            nb = len(hx) * 4
            for ci in range(w):
                if (v >> (nb - 1 - ci)) & 1:
                    yy = self.ascent - (yo + h) + ri
                    xx = xo + ci
                    if 0 <= yy < cell_h and 0 <= xx < cell_w:
                        img[yy][xx] = 1
        return img

def bitmap_to_png(bitmap, w=8, h=8, path=None):
    """Convert 1-bit bitmap to PNG for rgbgfx."""
    img = Image.new('P', (w, h))
    # Palette: 0=white, 1=light gray, 2=dark gray, 3=black (for 2bpp)
    palette = []
    for i in range(256):
        if i < 4:
            palette.extend([i*85, i*85, i*85])
        else:
            palette.extend([0, 0, 0])
    img.putpalette(palette)
    
    pixels = img.load()
    for y in range(h):
        for x in range(w):
            pixels[x, y] = bitmap[y][x] if y < len(bitmap) and x < len(bitmap[0]) else 0
    
    if path:
        img.save(path)
    return img

def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    
    print("Loading BDF font...")
    font = BdfFont(FONT_PATH)
    print(f"Loaded {len(font.glyphs)} glyphs")
    
    # Generate digits 0-9 as 8x16 (two 8x8 tiles each)
    # rgbgfx expects a single PNG with all tiles arranged in a grid
    # We'll create a PNG with 20 tiles (10 digits * 2 tiles each) in a 4x5 grid
    tiles_per_row = 4
    num_tiles = 20
    rows = (num_tiles + tiles_per_row - 1) // tiles_per_row
    img_w = tiles_per_row * 8
    img_h = rows * 8
    
    combined = Image.new('P', (img_w, img_h))
    palette = []
    for i in range(256):
        if i < 4:
            palette.extend([i*85, i*85, i*85])
        else:
            palette.extend([0, 0, 0])
    combined.putpalette(palette)
    
    for d in range(10):
        ch = str(d)
        # Top half (8x8)
        bmp = font.render_glyph(ch, 8, 16)
        top = [row[:8] for row in bmp[:8]]
        bot = [row[:8] for row in bmp[8:16]]
        
        tile_idx = d * 2
        tx = (tile_idx % tiles_per_row) * 8
        ty = (tile_idx // tiles_per_row) * 8
        tile_img = Image.new('P', (8, 8))
        tile_img.putpalette(palette)
        pixels = tile_img.load()
        for y in range(8):
            for x in range(8):
                pixels[x, y] = top[y][x]
        combined.paste(tile_img, (tx, ty))
        
        tile_idx = d * 2 + 1
        tx = (tile_idx % tiles_per_row) * 8
        ty = (tile_idx // tiles_per_row) * 8
        tile_img = Image.new('P', (8, 8))
        tile_img.putpalette(palette)
        pixels = tile_img.load()
        for y in range(8):
            for x in range(8):
                pixels[x, y] = bot[y][x]
        combined.paste(tile_img, (tx, ty))
    
    out_path = os.path.join(OUT_DIR, 'font.png')
    combined.save(out_path)
    print(f"Generated font PNG -> {out_path}")

if __name__ == '__main__':
    main()
