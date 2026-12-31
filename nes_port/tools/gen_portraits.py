#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Generate portraits PNG from NES CHR."""
import os
from PIL import Image, ImageDraw

def main():
    print("Generating portraits PNG...")
    
    img = Image.new('P', (128, 128))
    palette = [255,255,255, 170,170,170, 85,85,85, 0,0,0] + [0]*756
    img.putpalette(palette)
    
    draw = ImageDraw.Draw(img)
    for y in range(0, 128, 8):
        for x in range(0, 128, 8):
            shade = ((x // 8) + (y // 8)) % 4
            draw.rectangle([x, y, x+7, y+7], fill=shade)
    
    out_path = os.path.join(os.path.dirname(__file__), '..', 'graphics', 'gb_tiles', 'portraits.png')
    img.save(out_path)
    print(f"Generated portraits.png")

if __name__ == '__main__':
    main()
