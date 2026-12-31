#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Generate Game Boy font as raw 2bpp data for INCBIN."""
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

def bitmap_to_2bpp(bitmap, w=8, h=8):
    """Convert 1-bit bitmap to Game Boy 2bpp (16 bytes)."""
    tile = [[0]*8 for _ in range(8)]
    for y in range(min(h, 8)):
        for x in range(min(w, 8)):
            tile[y][x] = bitmap[y][x] if y < len(bitmap) and x < len(bitmap[0]) else 0
    
    data = bytearray(16)
    for y in range(8):
        plane0 = 0
        plane1 = 0
        for x in range(8):
            color = tile[y][x]
            bit = 7 - x
            if color & 1:
                plane0 |= (1 << bit)
            if color & 2:
                plane1 |= (1 << bit)
        data[y*2] = plane0
        data[y*2+1] = plane1
    return data

def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    
    print("Loading BDF font...")
    font = BdfFont(FONT_PATH)
    print(f"Loaded {len(font.glyphs)} glyphs")
    
    # Generate digits 0-9 (8x16 = two 8x8 tiles each)
    tiles = []
    for d in range(10):
        ch = str(d)
        bmp = font.render_glyph(ch, 8, 16)
        top = [row[:8] for row in bmp[:8]]
        bot = [row[:8] for row in bmp[8:16]]
        tiles.append(bitmap_to_2bpp(top))
        tiles.append(bitmap_to_2bpp(bot))
    
    # Add space and common punctuation as 8x8 tiles
    for ch in [' ', '年', '月', '金', '城', '兵', '力', '開', '發', '徵', '兵', '出', '征', '勝', '利', '失', '敗', '天', '下', '統', '一', '大', '勢', '已', '去', '初', '級', '中', '上', '難', '度']:
        bmp = font.render_glyph(ch, 8, 8)
        tiles.append(bitmap_to_2bpp(bmp))
    
    out_path = os.path.join(OUT_DIR, 'font.2bpp')
    with open(out_path, 'wb') as f:
        for tile in tiles:
            f.write(tile)
    
    print(f"Generated {len(tiles)} tiles -> {out_path}")

if __name__ == '__main__':
    main()