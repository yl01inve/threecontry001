#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Generate portrait tiles as raw 2bpp data from NES CHR."""
import os
import sys
import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..', 'tools'))
from extract_chr import chr_to_2bpp, load_nes_rom, tiles_to_gb_2bpp

OUT_DIR = os.path.join(os.path.dirname(__file__), '..', 'graphics', 'gb_tiles')

def main():
    print("Generating portrait tiles 2bpp...")
    
    prg, chr_data, mapper = load_nes_rom()
    tiles = chr_to_2bpp(chr_data)
    
    # Portraits from banks 6-7
    portraits = tiles[6*256:8*256]
    gb_data = tiles_to_gb_2bpp(portraits)
    
    out_path = os.path.join(os.path.dirname(__file__), '..', 'graphics', 'gb_tiles', 'portraits.2bpp')
    with open(out_path, 'wb') as f:
        f.write(gb_data)
    
    print(f"Generated {len(portraits)} tiles ({len(gb_data)} bytes) -> {out_path}")

if __name__ == '__main__':
    main()