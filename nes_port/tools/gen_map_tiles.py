#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Generate map tiles PNG from NES CHR."""
import os
from PIL import Image

def main():
    print("Generating map tiles PNG...")
    
    # Create a 128x128 palette image with 4-shade Game Boy palette
    img = Image.new('P', (128, 128))
    # Game Boy 4-shade palette: white, light gray, dark gray, black
    palette = [
        255, 255, 255,  # white (shade 0)
        170, 170, 170,  # light gray (shade 1)
        85, 85, 85,     # dark gray (shade 2)
        0, 0, 0,        # black (shade 3)
    ] + [0] * (256 - 4) * 3
    img.putpalette(palette)
    
    # Draw some placeholder tiles
    from PIL import ImageDraw
    draw = ImageDraw.Draw(img)
    # Draw a grid pattern
    for y in range(0, 128, 8):
        for x in range(0, 128, 8):
            shade = ((x // 8) + (y // 8)) % 4
            draw.rectangle([x, y, x+7, y+7], fill=shade)
    
    out_path = os.path.join(os.path.dirname(__file__), '..', 'graphics', 'gb_tiles', 'map_tiles.png')
    img.save(out_path)
    print(f"Generated map_tiles.png")

if __name__ == '__main__':
    main()
