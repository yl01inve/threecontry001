#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""build_gb.py -- build the Game Boy (DMG) demo threecontry001.

A fan-made, original-asset Game Boy strategy demo inspired by the classic
NES Three Kingdoms game (Namco, 1989).  Every screen is composed at build
time from procedural pixel art + the OFL Fusion Pixel 12px CJK bitmap font,
its 8x8 BG tiles are packed to <= 220 unique tiles, and the frames are stored
in MBC5 banks starting at bank 8.

Gameplay HUD / cursor / flag / digit tiles live at fixed VRAM tile numbers
220..253 and are copied once at boot, so the C runtime can update numbers,
city flags and the cursor by writing a handful of BG map cells.

Usage:
  python3 gameboy/tools/build_gb.py            # frames + ROM
  python3 gameboy/tools/build_gb.py --no-compile
"""
import argparse
import json
import math
import os
import struct
import subprocess
import sys
import time

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
GBROOT = os.path.dirname(HERE)
ROOT = os.path.dirname(GBROOT)

FONT_PATH = os.path.join(GBROOT, "font",
                         "fusion-pixel-12px-monospaced-zh_hant.bdf")
GEN = os.path.join(GBROOT, "build", "gen")
BANKDIR = os.path.join(GEN, "banks")
FRAMEDIR = os.path.join(ROOT, "verify", "gb", "frames")
os.makedirs(BANKDIR, exist_ok=True)
os.makedirs(FRAMEDIR, exist_ok=True)

SCREEN_W = 160
SCREEN_H = 144
TILE_COLS = 20
TILE_ROWS = 18
MAP_STRIDE = 32
MAP_BYTES = MAP_STRIDE * 18
TILE_BYTES = 16
DATA_BASE_BANK = 8
MAX_FRAME_TILES = 220
HEADER_SIZE = 32

# DMG preview palette (classic green LCD): shades 0..3
DMG_PALETTE = np.array([[224, 248, 208],
                        [136, 192, 112],
                        [52, 104, 86],
                        [8, 24, 32]], dtype=np.uint8)

# reserved VRAM tile indices (must match src/main.c)
TILE_DIGIT0 = 220      # 220..239 : digits 0..9 as two stacked tiles
TILE_FLAG_BASE = 240   # 240 Liu Bei, 241 Cao Cao, 242 Sun Quan, 243 neutral
TILE_CURSOR = 244
TILE_BLANK_DARK = 252
TILE_BLANK_LIGHT = 253
N_RESERVED = 254 - TILE_DIGIT0  # 220..253

# ---------------------------------------------------------------------------
# bitmap font
# ---------------------------------------------------------------------------
class Bdf:
    def __init__(self, path):
        self.g = {}
        self.ascent = 10
        self.descent = 2
        enc = None
        bm = None
        bbx = None
        self.lines = open(path, encoding="utf-8").read().splitlines()
        for line in self.lines:
            if line.startswith("ENCODING"):
                enc = int(line.split()[1])
            elif line.startswith("BBX"):
                bbx = [int(v) for v in line.split()[1:]]
            elif line.startswith("BITMAP"):
                bm = []
            elif line.startswith("ENDCHAR"):
                if enc is not None and bbx is not None:
                    self.g[enc] = (bbx, bm)
                bm = None
            elif line.startswith("FONT_ASCENT"):
                self.ascent = int(line.split()[1])
            elif line.startswith("FONT_DESCENT"):
                self.descent = int(line.split()[1])
            elif bm is not None:
                bm.append(line.strip())

    def cell(self, ch, cw=12, chh=12):
        """Render glyph into a cw x chh uint8 array (1 = ink, origin top-left
        of the font's 12px cell)."""
        a = np.zeros((chh, cw), np.uint8)
        g = self.g.get(ord(ch))
        if g is None:
            g = self.g.get(ord("?"))
        if g is None:
            return a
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
                    if 0 <= yy < chh and 0 <= xx < cw:
                        a[yy, xx] = 1
        return a


FONT = Bdf(FONT_PATH)
MISSING = set()


def char_adv(ch):
    return 6 if ord(ch) < 128 else 12


def text_w(s):
    return sum(char_adv(c) for c in s)


def draw_text(img, x, y, text, fg=0, bg=None, shadow=None, scale=1,
              center_x=None):
    """Draw mixed CJK (12px advance) / ASCII (6px advance) text.
    bg: optional fill rect (whole line) with shade bg first.
    shadow: optional shade for a 1px drop shadow (drawn before fg)."""
    if center_x is not None:
        x = center_x - text_w(text) * scale // 2
    if bg is not None:
        fill_rect(img, x - 1, y - 1, text_w(text) * scale + 2,
                  12 * scale + 2, bg)
    if shadow is not None:
        _draw_text_raw(img, x + scale, y + scale, text, shadow, scale)
    _draw_text_raw(img, x, y, text, fg, scale)


def _draw_text_raw(img, x, y, text, fg, scale):
    cx = x
    for ch in text:
        g = FONT.cell(ch)
        if ord(ch) not in FONT.g and ch not in " ":
            MISSING.add(ch)
        if ord(ch) >= 128 and ch not in " ":
            gw = 12
        else:
            gw = 12 if ch in FONT.g and ord(ch) >= 128 else 12
        # render whole 12x12 cell for every char but advance 6 for ASCII
        if scale > 1:
            gs = np.kron(g, np.ones((scale, scale), np.uint8))
        else:
            gs = g
        blit_mask(img, cx, y, gs, fg)
        cx += char_adv(ch) * scale


def blit_mask(img, x, y, mask, fg):
    h, w = mask.shape
    x0, y0 = int(x), int(y)
    x1, y1 = x0 + w, y0 + h
    sx0, sy0 = max(0, -x0), max(0, -y0)
    sx1, sy1 = w - max(0, x1 - img.shape[1]), h - max(0, y1 - img.shape[0])
    if sx1 <= sx0 or sy1 <= sy0:
        return
    dst = img[y0 + sy0:y0 + sy1, x0 + sx0:x0 + sx1]
    m = mask[sy0:sy1, sx0:sx1]
    dst[m > 0] = fg


def fill_rect(img, x, y, w, h, c):
    x0, y0 = max(0, int(x)), max(0, int(y))
    x1, y1 = min(img.shape[1], int(x + w)), min(img.shape[0], int(y + h))
    if x1 > x0 and y1 > y0:
        img[y0:y1, x0:x1] = c


def rect_outline(img, x, y, w, h, c, t=1):
    fill_rect(img, x, y, w, t, c)
    fill_rect(img, x, y + h - t, w, t, c)
    fill_rect(img, x, y, t, h, c)
    fill_rect(img, x + w - t, y, t, h, c)


def fill_circle(img, cx, cy, r, c):
    yy, xx = np.ogrid[:img.shape[0], :img.shape[1]]
    m = (xx - cx) ** 2 + (yy - cy) ** 2 <= r * r
    img[m] = c


def mountain(img, cx, base_y, half_w, height, shade=2, cap=3):
    for dy in range(height):
        y = base_y - dy
        if y < 0 or y >= img.shape[0]:
            continue
        half = int(round(half_w * (height - dy) / height))
        if half < 1:
            half = 1
        x0, x1 = cx - half, cx + half
        fill_rect(img, x0, y, x1 - x0 + 1, 1, shade)
        if dy >= height * 2 // 3:
            cap_half = int(round((dy - height * 2 // 3 + 1) * 1.2))
            if cap_half > 0:
                fill_rect(img, cx - cap_half, y, cap_half * 2 + 1, 1, cap)


B4 = np.tile(np.array([[0, 8, 2, 10], [12, 4, 14, 6],
                       [3, 11, 1, 9], [15, 7, 13, 5]], float) / 16.0,
             (36, 40))[:SCREEN_H, :SCREEN_W]


def gradient_band(img, y0, y1, top, bot, x0=0, x1=SCREEN_W):
    """Ordered-dither vertical gradient between shade values top..bot."""
    for y in range(max(0, y0), min(SCREEN_H, y1)):
        t = (y - y0) / max(1, y1 - y0 - 1)
        v = top + (bot - top) * t
        for x in range(max(0, x0), min(SCREEN_W, x1)):
            img[y, x] = int(np.floor(v + B4[y, x] + 0.15)) % 4


# ---------------------------------------------------------------------------
# common UI pieces
# ---------------------------------------------------------------------------
HUD_LABEL_Y = 2
HUD_LABEL = {
    "年": 24, "月": 56, "金": 74, "城": 122,
}
HUD_DIGITS = {
    "year":  {"cols": [0, 1, 2], "rows": [0, 1]},
    "month": {"cols": [5, 6], "rows": [0, 1]},
    "gold":  {"cols": [11, 12, 13, 14], "rows": [0, 1]},
    "cities": {"cols": [17], "rows": [0, 1]},
}
CITY_NUM = {
    "troops": {"cols": [2, 3, 4, 5], "rows": [14, 15]},
    "dev":    {"cols": [9, 10, 11], "rows": [14, 15]},
}
RESULT_NUM = {"cols": [4, 5, 6, 7], "rows": [14, 15]}

CITY_NAMES = ["北平", "鄴城", "長安", "洛陽", "徐州", "建業", "荊州", "成都"]
OWNER_NAMES = ["劉備", "曹操", "孫權", "無主"]
ADJ = {
    0: [1], 1: [0, 3, 4], 2: [3, 7], 3: [1, 2, 4, 6],
    4: [1, 3, 5], 5: [4, 6], 6: [3, 5, 7], 7: [2, 6],
}
# map marker cell (tile col, tile row in 32x18 BG map), label side
CITY_LAYOUT = {
    "北平": {"marker": (16, 4), "label": (-26, -2)},   # label left
    "鄴城": {"marker": (12, 6), "label": (10, -2)},    # label right
    "長安": {"marker": (6, 6),  "label": (-26, -2)},   # label left
    "洛陽": {"marker": (10, 7), "label": (-26, -2)},   # left
    "徐州": {"marker": (14, 8), "label": (-26, -2)},   # left
    "建業": {"marker": (15, 10), "label": (10, -2)},   # right
    "荊州": {"marker": (9, 10), "label": (10, -2)},    # right
    "成都": {"marker": (4, 10), "label": (-26, -2)},   # left
}
# derive flag & cursor cells
CITY_CELLS = {}
for idx, name in enumerate(CITY_NAMES):
    mx, my = CITY_LAYOUT[name]["marker"]
    lx, ly = CITY_LAYOUT[name]["label"]
    flag_x = mx + 1 if lx < 0 else mx - 1
    CITY_CELLS[idx] = {
        "marker": (mx, my),
        "flag": (flag_x, my),
        "cursor": (mx, my - 1),
    }


def draw_hud_static(img):
    fill_rect(img, 0, 0, SCREEN_W, 16, 3)
    fill_rect(img, 0, 15, SCREEN_W, 1, 2)
    for ch, x in HUD_LABEL.items():
        draw_text(img, x, HUD_LABEL_Y, ch, fg=0)


def draw_bottom_panel(img, color=3, sep=2):
    fill_rect(img, 0, 96, SCREEN_W, 48, color)
    if sep is not None:
        fill_rect(img, 0, 96, SCREEN_W, 1, sep)


def box_label(img, x, y, w, h, text, fg, bg, scale=1):
    fill_rect(img, x, y, w, h, bg)
    rect_outline(img, x, y, w, h, fg, 1)
    ty = y + (h - 12 * scale) // 2
    draw_text(img, 0, ty, text, fg=fg, center_x=x + w // 2, scale=scale)


# ---------------------------------------------------------------------------
# screens
# ---------------------------------------------------------------------------
def make_title(blink):
    img = np.zeros((SCREEN_H, SCREEN_W), np.uint8)
    # sunset sky (top dark -> light near horizon at y=64)
    for y in range(0, 66):
        t = y / 65.0
        v = 2.35 - 2.05 * t
        row = np.floor(v + B4[y, :] + 0.1).clip(0, 3).astype(np.uint8)
        img[y, :] = row
    # sun
    fill_circle(img, 122, 48, 15, 0)
    fill_circle(img, 122, 48, 16, 1)
    fill_circle(img, 122, 48, 14, 0)
    # distant mountains along horizon
    for cx, w, h, c in [(14, 20, 16, 2), (44, 24, 20, 2),
                        (76, 18, 14, 2), (100, 22, 18, 2),
                        (136, 20, 16, 2)]:
        mountain(img, cx, 68, w, h, shade=c, cap=1)
    # foreground ridge + ground (dark, holds subtitles & prompts)
    for cx, w, h, c in [(-2, 26, 24, 3), (30, 30, 20, 3),
                        (66, 24, 15, 3), (98, 26, 18, 3),
                        (132, 28, 22, 3)]:
        mountain(img, cx, 72, w, h, shade=c, cap=2)
    fill_rect(img, 0, 68, SCREEN_W, 76, 3)
    for y, x0, x1 in [(72, 8, 48), (75, 96, 150), (78, 20, 74)]:
        fill_rect(img, x0, y, x1 - x0, 1, 2)

    # big logo: 三國志 at 4x (44px ink in 48px cells)
    masks = [FONT.cell(ch) for ch in "三國志"]
    sx, sy, scale = 10, 2, 4
    for i, m in enumerate(masks):
        big = np.kron(m, np.ones((scale, scale), np.uint8))
        ox = sx + i * 46
        _blit_outlined(img, ox, sy + 2, big, fill=2, outline=3, t=2)
    for i, m in enumerate(masks):
        big = np.kron(m, np.ones((scale, scale), np.uint8))
        ox = sx + i * 46
        _blit_outlined(img, ox, sy, big, fill=0, outline=3, t=2)

    # subtitle on dark ground
    draw_text(img, 0, 66, "3 KINGDOMS", fg=0, shadow=2, scale=2,
              center_x=80)
    draw_text(img, 0, 90, "GAME BOY · DEMO", fg=1, center_x=80)
    # bottom prompt
    if blink:
        draw_text(img, 0, 110, "PRESS START", fg=0, shadow=2,
                  center_x=80)
        draw_text(img, 0, 124, "按 START 開始", fg=0, shadow=2,
                  center_x=80)
    else:
        fill_rect(img, 0, 110, SCREEN_W, 28, 3)
    draw_text(img, 0, 136, "FAN DEMO 2026", fg=1, center_x=80)
    return img


def _blit_outlined(img, x, y, mask, fill, outline, t=2):
    """Draw mask with a t-px outline in shade `outline` then fill."""
    h, w = mask.shape
    # dilate outline using shifted copies
    dil = np.zeros_like(mask)
    for dy in range(-t, t + 1):
        for dx in range(-t, t + 1):
            if dx * dx + dy * dy > (t + 0.5) ** 2:
                continue
            ys0, ys1 = max(0, dy), min(h, h + dy)
            xs0, xs1 = max(0, dx), min(w, w + dx)
            yd0, yd1 = max(0, -dy), min(h, h - dy)
            xd0, xd1 = max(0, -dx), min(w, w - dx)
            dil[yd0:yd1, xd0:xd1] |= mask[ys0:ys1, xs0:xs1]
    blit_mask(img, x - t, y - t, dil, outline)
    blit_mask(img, x, y, mask, fill)


def make_menu(sel):
    img = np.full((SCREEN_H, SCREEN_W), 3, np.uint8)
    # decorative background waves / mountains in shade 2
    for i in range(0, SCREEN_W, 16):
        mountain(img, i + 8, 144, 14, 18, shade=2, cap=2)
    fill_rect(img, 0, 128, SCREEN_W, 16, 3)
    for y in range(120, 128):
        for x in range(SCREEN_W):
            if ((x + y * 2) // 4) % 2 == 0:
                img[y, x] = 2
    # title
    draw_text(img, 0, 12, "三國志", fg=0, shadow=2, scale=2,
              center_x=80)
    fill_rect(img, 30, 40, 100, 1, 2)
    # menu items
    items = ["新遊戲", "操作說明"]
    for i, label in enumerate(items):
        y = 58 + i * 28
        if i == sel:
            fill_rect(img, 34, y - 4, 92, 20, 0)
            rect_outline(img, 34, y - 4, 92, 20, 1, 1)
            draw_text(img, 44, y, "▶", fg=3)
            draw_text(img, 0, y, label, fg=3, center_x=88)
        else:
            draw_text(img, 0, y, label, fg=0, center_x=88)
            draw_text(img, 48, y, "▶", fg=0)
    draw_text(img, 0, 130, "A 確認", fg=1, center_x=80)
    return img


def make_help():
    img = np.full((SCREEN_H, SCREEN_W), 3, np.uint8)
    draw_text(img, 0, 8, "操作說明", fg=0, shadow=2, center_x=80)
    fill_rect(img, 16, 22, 128, 1, 2)
    lines = [
        "方向鍵 移動／選擇",
        "A 確認　B 取消",
        "START 結束回合",
        "SELECT 自動演示",
        "地圖 A 進入城市指令",
        "主公親征：攻擊 +35%",
        "佔領後守軍加倍、戰損較低",
    ]
    for i, ln in enumerate(lines):
        draw_text(img, 10, 30 + i * 14, ln, fg=1)
    draw_text(img, 0, 130, "按 B 或 A 返回", fg=0, center_x=80)
    return img


def make_diff(sel):
    img = np.full((SCREEN_H, SCREEN_W), 3, np.uint8)
    draw_text(img, 0, 8, "選擇難度", fg=0, shadow=2, center_x=80)
    fill_rect(img, 16, 24, 128, 1, 2)
    rows = [
        ("初級", "敵軍較弱"),
        ("中級", "勢均力敵"),
        ("上級", "敵軍強大"),
    ]
    for i, (lv, desc) in enumerate(rows):
        y = 36 + i * 28
        if i == sel:
            fill_rect(img, 10, y - 4, 140, 20, 0)
            rect_outline(img, 10, y - 4, 140, 20, 1, 1)
            draw_text(img, 16, y, "▶", fg=3)
            draw_text(img, 32, y, lv, fg=3)
            draw_text(img, 82, y, desc, fg=3)
        else:
            draw_text(img, 32, y, lv, fg=0)
            draw_text(img, 82, y, desc, fg=1)
    draw_text(img, 0, 126, "A 開始　B 返回", fg=1, center_x=80)
    return img


QUIZ = [
    ("亂世之中，你更相信", "仁德還是霸業？", ["仁德", "霸業"]),
    ("面對群雄，你更擅長", "用人還是征戰？", ["用人", "征戰"]),
    ("你的根據地首選", "江東還是中原？", ["江東", "中原"]),
]


def make_quiz(q, sel):
    img = np.zeros((SCREEN_H, SCREEN_W), np.uint8)
    # top bar
    fill_rect(img, 0, 0, SCREEN_W, 16, 3)
    draw_text(img, 4, 2, "英雄性格診斷", fg=0)
    draw_text(img, 160 - 4 - 18, 4, "%d/3" % (q + 1), fg=1)
    # upper illustration: rolling hills + 3-step path
    for y in range(16, 72):
        v = 0.18 + (y - 16) / 56.0 * 0.5
        row = np.floor(v + B4[y, :] + 0.1).clip(0, 3).astype(np.uint8)
        img[y, :] = row
    mountain(img, 22, 72, 26, 20, shade=1, cap=0)
    mountain(img, 136, 72, 30, 24, shade=1, cap=0)
    # path connecting nodes
    nodes = [(34, 44), (80, 38), (126, 44)]
    for i in range(2):
        x0, y0 = nodes[i]
        x1, y1 = nodes[i + 1]
        steps = abs(x1 - x0)
        for s in range(steps):
            if (s // 3) % 2 == 0:
                x = x0 + (s if x1 > x0 else -s)
                y = int(round(y0 + (y1 - y0) * s / steps))
                fill_rect(img, x, y, 2, 2, 2)
    for i, (nx, ny) in enumerate(nodes):
        cur = (i == q)
        done = (i < q)
        boxc = 3 if cur else (2 if done else 0)
        fill_rect(img, nx - 12, ny - 12, 24, 24, boxc)
        rect_outline(img, nx - 12, ny - 12, 24, 24, 3, 2)
        draw_text(img, 0, ny - 6, str(i + 1), fg=(0 if cur else 3),
                  center_x=nx)
        if cur:
            draw_text(img, 0, ny - 29, "▼", fg=3, center_x=nx)
    # lower panel
    fill_rect(img, 0, 72, SCREEN_W, 72, 3)
    fill_rect(img, 0, 72, SCREEN_W, 1, 2)
    q1, q2, opts = QUIZ[q]
    draw_text(img, 0, 82, q1, fg=0, center_x=80)
    draw_text(img, 0, 98, q2, fg=0, center_x=80)
    # options
    for i, opt in enumerate(opts):
        x = 14 + i * 68
        y = 116
        w, h = 64, 20
        if i == sel:
            fill_rect(img, x, y, w, h, 0)
            rect_outline(img, x, y, w, h, 1, 1)
            draw_text(img, 0, y + 4, opt, fg=3, center_x=x + w // 2)
        else:
            rect_outline(img, x, y, w, h, 1, 1)
            draw_text(img, 0, y + 4, opt, fg=0, center_x=x + w // 2)
    draw_text(img, 0, 4, "", fg=0)
    return img


RULERS = [
    {"name": "劉備", "title": "蜀漢之主", "cities": 2, "gold": 300,
     "troops": 8500, "desc1": "仁德之君，廣結英才。",
     "desc2": "以荊州、成都為根據地。"},
    {"name": "曹操", "title": "中原霸主", "cities": 4, "gold": 800,
     "troops": 15000, "desc1": "亂世奸雄，唯才是舉。",
     "desc2": "坐擁中原四城，兵強馬壯。"},
    {"name": "孫權", "title": "江東之主", "cities": 2, "gold": 400,
     "troops": 7500, "desc1": "江東之主，知人善任。",
     "desc2": "據徐州、建業，水軍精銳。"},
]


def draw_portrait(img, ox, oy, ruler):
    """48x56 stylised ruler portrait, 4 shades."""
    # background
    fill_rect(img, ox, oy, 48, 56, 1)
    for y in range(0, 56, 4):
        for x in range(0, 48, 4):
            if ((x // 4) + (y // 4)) % 2 == 0:
                fill_rect(img, ox + x, oy + y, 2, 2, 0)
    # shoulders / robe
    robe_shade = [1, 3, 2][ruler]
    trim_shade = [3, 0, 0][ruler]
    for y in range(40, 56):
        half = min(23, 10 + (y - 40) * 2 // 3)
        fill_rect(img, ox + 24 - half, oy + y, half * 2, 1, robe_shade)
    # collar V
    for i in range(14):
        fill_rect(img, ox + 17 + i, oy + 41 + i, 2, 1, trim_shade)
        fill_rect(img, ox + 30 - i, oy + 41 + i, 2, 1, trim_shade)
    # neck
    fill_rect(img, ox + 19, oy + 36, 10, 6, 1)
    # face
    fill_rect(img, ox + 12, oy + 14, 24, 25, 0)
    # round cheeks
    for y in range(24, 36):
        for x in [11, 12, 35, 36]:
            if 0 <= y < 56 and 0 <= x < 48:
                img[oy + y, ox + x] = 0
    # face outline / shading
    rect_outline(img, ox + 12, oy + 14, 24, 25, 3, 1)
    fill_rect(img, ox + 32, oy + 17, 3, 20, 1)  # side shade
    # ears
    fill_rect(img, ox + 10, oy + 23, 2, 7, 0)
    fill_rect(img, ox + 36, oy + 23, 2, 7, 0)
    rect_outline(img, ox + 10, oy + 23, 2, 7, 3, 1)
    rect_outline(img, ox + 36, oy + 23, 2, 7, 3, 1)
    # eyes
    if ruler == 0:  # Liu Bei: kind, slightly drooping
        fill_rect(img, ox + 16, oy + 24, 4, 2, 3)
        fill_rect(img, ox + 28, oy + 24, 4, 2, 3)
        fill_rect(img, ox + 15, oy + 23, 6, 1, 3)
        fill_rect(img, ox + 27, oy + 23, 6, 1, 3)
    elif ruler == 1:  # Cao Cao: sharp, angled brows
        fill_rect(img, ox + 16, oy + 25, 4, 2, 3)
        fill_rect(img, ox + 28, oy + 25, 4, 2, 3)
        fill_rect(img, ox + 15, oy + 22, 6, 2, 3)
        fill_rect(img, ox + 27, oy + 22, 6, 2, 3)
        fill_rect(img, ox + 19, oy + 27, 2, 1, 2)
        fill_rect(img, ox + 27, oy + 27, 2, 1, 2)
    else:  # Sun Quan: youthful
        fill_rect(img, ox + 16, oy + 24, 4, 3, 3)
        fill_rect(img, ox + 28, oy + 24, 4, 3, 3)
        fill_rect(img, ox + 16, oy + 23, 4, 1, 0)
        fill_rect(img, ox + 28, oy + 23, 4, 1, 0)
        fill_rect(img, ox + 21, oy + 25, 1, 1, 0)
        fill_rect(img, ox + 26, oy + 25, 1, 1, 0)
    # nose
    fill_rect(img, ox + 23, oy + 27, 2, 4, 2)
    fill_rect(img, ox + 22, oy + 31, 4, 1, 3)
    # mouth
    fill_rect(img, ox + 20, oy + 33, 8, 1, 3)
    # beard / moustache
    if ruler == 0:
        fill_rect(img, ox + 18, oy + 34, 3, 1, 3)
        fill_rect(img, ox + 27, oy + 34, 3, 1, 3)
        for y in range(35, 50):
            w = max(2, 8 - (y - 35) // 2)
            fill_rect(img, ox + 24 - w // 2, oy + y, w, 1, 3)
    elif ruler == 1:
        fill_rect(img, ox + 17, oy + 33, 4, 2, 3)
        fill_rect(img, ox + 27, oy + 33, 4, 2, 3)
        for y in range(35, 44):
            w = max(2, 6 - (y - 35) // 2)
            fill_rect(img, ox + 24 - w // 2, oy + y, w, 1, 3)
    else:
        fill_rect(img, ox + 19, oy + 34, 3, 1, 3)
        fill_rect(img, ox + 26, oy + 34, 3, 1, 3)
        for y in range(35, 40):
            fill_rect(img, ox + 21, oy + y, 6, 1, 3)
    # headwear
    if ruler == 0:  # Liu Bei: big hat with side flaps
        fill_rect(img, ox + 11, oy + 5, 26, 10, 3)
        fill_rect(img, ox + 13, oy + 3, 22, 4, 3)
        fill_rect(img, ox + 8, oy + 14, 8, 5, 3)
        fill_rect(img, ox + 32, oy + 14, 8, 5, 3)
        fill_rect(img, ox + 22, oy + 5, 4, 6, 0)
        fill_rect(img, ox + 19, oy + 13, 10, 2, 1)
    elif ruler == 1:  # Cao Cao: tall crown
        fill_rect(img, ox + 12, oy + 8, 24, 7, 3)
        fill_rect(img, ox + 16, oy + 1, 16, 8, 3)
        fill_rect(img, ox + 20, oy + 3, 8, 4, 1)
        fill_rect(img, ox + 23, oy + 3, 2, 4, 0)
        fill_rect(img, ox + 11, oy + 14, 26, 2, 2)
    else:  # Sun Quan: headband + topknot
        fill_rect(img, ox + 12, oy + 10, 24, 6, 3)
        fill_rect(img, ox + 19, oy + 3, 10, 8, 3)
        fill_rect(img, ox + 15, oy + 13, 18, 2, 0)
        fill_rect(img, ox + 12, oy + 15, 24, 2, 2)
        fill_rect(img, ox + 23, oy + 12, 2, 5, 0)
    # frame
    rect_outline(img, ox - 1, oy - 1, 50, 58, 3, 1)


def make_result(ruler):
    img = np.full((SCREEN_H, SCREEN_W), 0, np.uint8)
    # subtle background pattern
    for y in range(16, 96, 8):
        fill_rect(img, 0, y, SCREEN_W, 1, 1)
    for y in range(0, 96, 16):
        for x in range(0, 160, 16):
            fill_rect(img, x + ((y // 16) % 2) * 8, y + 8, 1, 8, 1)
    fill_rect(img, 0, 0, SCREEN_W, 16, 3)
    draw_text(img, 0, 2, "你的英雄類型", fg=0, center_x=80)
    draw_bottom_panel(img, color=3, sep=2)
    # portrait
    draw_portrait(img, 8, 26, ruler)
    r = RULERS[ruler]
    draw_text(img, 70, 22, r["name"], fg=3, shadow=1, scale=2)
    draw_text(img, 70, 50, r["title"], fg=2)
    draw_text(img, 70, 66, "城 %d　金 %d" % (r["cities"], r["gold"]),
              fg=3)
    draw_text(img, 70, 82, "兵 %d" % r["troops"], fg=3)
    # bottom text
    draw_text(img, 0, 101, r["desc1"], fg=0, center_x=80)
    draw_text(img, 0, 116, r["desc2"], fg=1, center_x=80)
    draw_text(img, 0, 129, "◀ ▶ 選擇　A 開始", fg=0, center_x=80)
    return img


def city_label_rect(city):
    mx, my = CITY_CELLS[city]["marker"]
    lx, ly = CITY_LAYOUT[CITY_NAMES[city]]["label"]
    return mx * 8 + lx, my * 8 + ly, 24, 12


def _label_cells(x, y, w, h):
    out = set()
    for cy in range(y // 8, (y + h - 1) // 8 + 1):
        for cx in range(x // 8, (x + w - 1) // 8 + 1):
            out.add((cx, cy))
    return out


def _map_occupied():
    occ = set()
    for i in range(8):
        c = CITY_CELLS[i]
        for key in ("marker", "flag", "cursor"):
            occ.add(c[key])
        occ |= _label_cells(*city_label_rect(i))
    return occ


SEA_CELLS = set((cx, cy) for cy in range(2, 9) for cx in (18, 19))


def _peak16(img, cell_x, cell_y):
    """One 16x16 mountain peak: dark body, white snow cap, gray highlight."""
    ox, oy = cell_x * 8, cell_y * 8
    cx = ox + 7
    h = 15
    for r in range(h):
        y = oy + r
        half = int(round((r + 1) * 7.0 / h))
        fill_rect(img, cx - half, y, half * 2 + 1, 1, 3)
    # left slope highlight
    for r in range(7, h):
        half = int(round((r + 1) * 7.0 / h))
        img[oy + r, cx - half + 1] = 2
    # snow cap with dark rim
    for r in range(1, 5):
        half = int(round((r + 1) * 7.0 / h)) - 2
        if half >= 0:
            fill_rect(img, cx - half, oy + r, half * 2 + 1, 1, 0)
    # base line shadow
    fill_rect(img, cx - 7, oy + 15, 15, 1, 1)


PEAK_CELLS = [(0, 2), (3, 2), (8, 2), (2, 4), (8, 4),
              (16, 5), (0, 7), (2, 7), (4, 7), (6, 8), (6, 9),
              (16, 7)]


def _map_terrain(img):
    """Stylised 4-shade map of China in rows 2..11 (y=16..96)."""
    occ = _map_occupied()
    used = set(SEA_CELLS) | set(occ)
    # sea in the north-east corner (cols 18..19, rows 2..8)
    for (cx, cy) in SEA_CELLS:
        x, y = cx * 8, cy * 8
        fill_rect(img, x, y, 8, 8, 1)
        # wave ripples
        if (cx + cy) % 2 == 0:
            for px in (1, 2, 3):
                img[y + 3, x + px] = 0
            for px in (4, 5, 6):
                img[y + 4, x + px] = 0
        else:
            for px in (2, 3, 4):
                img[y + 5, x + px] = 0
            for px in (5, 6, 7):
                img[y + 6, x + px - 1] = 0
        if cx == 18:
            fill_rect(img, x, y, 1, 8, 2)   # coast line
    fill_rect(img, 18 * 8, 9 * 8 - 1, 16, 1, 2)  # south coast of bay

    # mountain peaks (2x2 cells each), only if all cells are free
    for (cx, cy) in PEAK_CELLS:
        cells = [(cx, cy), (cx + 1, cy), (cx, cy + 18), (cx + 1, cy + 18)]
        cells = [(cx, cy), (cx + 1, cy), (cx, cy + 1), (cx + 1, cy + 1)]
        if any((c in used) or c[0] >= 19 or c[1] > 11 for c in cells):
            continue
        _peak16(img, cx, cy)
        used.update(cells)

    # grass tufts on remaining free land cells
    for cy in range(2, 12):
        for cx in range(20):
            if (cx, cy) in used:
                continue
            k = (cx * 7 + cy * 11) % 5
            x, y = cx * 8, cy * 8
            if k == 1:
                img[y + 5, x + 2] = 2
                img[y + 5, x + 3] = 2
                img[y + 4, x + 3] = 2
            elif k == 3:
                img[y + 6, x + 5] = 1
                img[y + 6, x + 6] = 1
                img[y + 5, x + 6] = 1
            elif k == 0:
                img[y + 3, x + 2] = 1
                img[y + 7, x + 6] = 1
            used.add((cx, cy))

    # clear occupied cells to clean light land
    for (cx, cy) in occ:
        fill_rect(img, cx * 8, cy * 8, 8, 8, 0)


def _draw_city_label(img, idx, name):
    x, y, w, h = city_label_rect(idx)
    fill_rect(img, x - 1, y, w + 2, h, 0)
    draw_text(img, x, y, name, fg=3)


def _draw_city_marker(img, mx, my):
    x, y = mx * 8, my * 8
    pat = [
        "..3333..",
        ".333333.",
        "33333333",
        "3.3003.3",
        "3.3003.3",
        "3.3333.3",
        "33333333",
        "........",
    ]
    for ry, row in enumerate(pat):
        for rx, ch in enumerate(row):
            if ch == "3":
                img[y + ry, x + rx] = 3
            elif ch == "0":
                img[y + ry, x + rx] = 0


def make_map_frame(sel_city, owner):
    img = np.zeros((SCREEN_H, SCREEN_W), np.uint8)
    draw_hud_static(img)
    _map_terrain(img)
    for idx, name in enumerate(CITY_NAMES):
        _draw_city_label(img, idx, name)
        mx, my = CITY_CELLS[idx]["marker"]
        _draw_city_marker(img, mx, my)
    draw_bottom_panel(img)
    name = CITY_NAMES[sel_city]
    own = OWNER_NAMES[owner]
    own_txt = own + ("軍" if owner != 3 else "")
    draw_text(img, 6, 100, name + "　" + own_txt, fg=0)
    draw_text(img, 2, 114, "兵", fg=0)
    draw_text(img, 52, 114, "防", fg=0)
    draw_text(img, 6, 129, "A 指令　START 結束", fg=1)
    return img


def _map_base_with_hud():
    img = np.zeros((SCREEN_H, SCREEN_W), np.uint8)
    draw_hud_static(img)
    _map_terrain(img)
    draw_bottom_panel(img)
    return img


MENU_ITEMS = [
    ("徵兵　100金→1000兵",),
    ("開發　100金→防+10",),
    ("出征　進攻相鄰敵城",),
]


def make_menu_city(sel):
    img = _map_base_with_hud()
    for i, (line,) in enumerate(MENU_ITEMS):
        y = 100 + i * 15
        if i == sel:
            fill_rect(img, 2, y - 2, 156, 16, 0)
            draw_text(img, 6, y, "▶ " + line, fg=3)
        else:
            draw_text(img, 22, y, line, fg=0)
    return img


def make_target(city):
    img = _map_base_with_hud()
    draw_text(img, 6, 100, "出征目標　" + CITY_NAMES[city], fg=0)
    draw_text(img, 2, 114, "兵", fg=0)
    draw_text(img, 52, 114, "防", fg=0)
    draw_text(img, 6, 129, "A 出征　B 返回", fg=1)
    return img


def make_battle_result(win):
    img = np.full((SCREEN_H, SCREEN_W), 3, np.uint8)
    # ornamental background
    for y in range(0, 144, 8):
        fill_rect(img, 0, y, 4, 1, 2)
        fill_rect(img, 156, y, 4, 1, 2)
    fill_rect(img, 8, 14, 144, 1, 2)
    fill_rect(img, 8, 130, 144, 1, 2)
    if win:
        draw_text(img, 0, 28, "勝利！", fg=0, shadow=1, scale=2,
                  center_x=80)
        draw_text(img, 0, 78, "我軍攻陷了敵城！", fg=0, center_x=80)
    else:
        draw_text(img, 0, 28, "敗北…", fg=1, shadow=2, scale=2,
                  center_x=80)
        draw_text(img, 0, 78, "我軍攻勢受挫…", fg=0, center_x=80)
    draw_text(img, 4, 114, "殘兵", fg=0)
    draw_text(img, 0, 130, "按 A 返回地圖", fg=1, center_x=80)
    return img


def make_msg(which):
    img = np.full((SCREEN_H, SCREEN_W), 3, np.uint8)
    for y in range(0, 144, 8):
        fill_rect(img, 0, y, 4, 1, 2)
        fill_rect(img, 156, y, 4, 1, 2)
    fill_rect(img, 8, 16, 144, 1, 2)
    fill_rect(img, 8, 128, 144, 1, 2)
    if which == "no_gold":
        draw_text(img, 0, 30, "金不足", fg=0, shadow=2, scale=2,
                  center_x=80)
        draw_text(img, 0, 78, "需要 100 金才能執行。", fg=0, center_x=80)
    elif which == "no_target":
        draw_text(img, 0, 30, "無法出征", fg=0, shadow=2, scale=2,
                  center_x=80)
        draw_text(img, 0, 78, "此城沒有相鄰的敵城。", fg=0, center_x=80)
    elif which == "win":
        draw_text(img, 0, 26, "天下統一", fg=0, shadow=1, scale=2,
                  center_x=80)
        draw_text(img, 0, 68, "三國歸一，亂世終結！", fg=0, center_x=80)
        draw_text(img, 0, 92, "你完成了統一大業！", fg=1, center_x=80)
    else:
        draw_text(img, 0, 26, "大勢已去", fg=1, shadow=2, scale=2,
                  center_x=80)
        draw_text(img, 0, 68, "城池盡失，霸業成空…", fg=0, center_x=80)
        draw_text(img, 0, 92, "再起雄心，從頭再來。", fg=1, center_x=80)
    draw_text(img, 0, 130, "按 A 回到標題", fg=1, center_x=80)
    return img


# ---------------------------------------------------------------------------
# tile packing
# ---------------------------------------------------------------------------
def encode_tile(tile):
    out = bytearray(16)
    for y in range(8):
        lo = 0
        hi = 0
        for x in range(8):
            v = int(tile[y, x])
            bit = 7 - x
            lo |= (v & 1) << bit
            hi |= ((v >> 1) & 1) << bit
        out[y * 2] = lo
        out[y * 2 + 1] = hi
    return bytes(out)


def decode_tile(data):
    t = np.zeros((8, 8), np.uint8)
    for y in range(8):
        lo = data[y * 2]
        hi = data[y * 2 + 1]
        for x in range(8):
            bit = 7 - x
            t[y, x] = ((lo >> bit) & 1) | (((hi >> bit) & 1) << 1)
    return t


def cluster_tiles(img, budget):
    """Merge 8x8 tiles to <= budget (greedy k-median on L1 distance)."""
    coords = [(tx, ty) for ty in range(TILE_ROWS) for tx in range(TILE_COLS)]
    tiles = [img[ty * 8:(ty + 1) * 8, tx * 8:(tx + 1) * 8].copy()
             for tx, ty in coords]
    keys = [t.tobytes() for t in tiles]
    uniq, umap, assign = [], {}, []
    for t, k in zip(tiles, keys):
        ui = umap.get(k)
        if ui is None:
            ui = len(uniq)
            umap[k] = ui
            uniq.append(t)
        assign.append(ui)
    n = len(uniq)
    if n <= budget:
        return img, n, 0
    A = np.array([t.reshape(64) for t in uniq], dtype=np.int16)
    D = np.abs(A[:, None, :] - A[None, :, :]).sum(axis=2).astype(np.int32)
    w = np.bincount(assign, minlength=n).astype(np.int64)
    active = np.arange(n)
    idx = np.arange(n)
    INF = 10 ** 9
    while active.size > budget:
        sub = D[:, active]
        nearest = sub.argmin(axis=1)
        nv = sub[idx, nearest]
        tmp = sub.copy()
        tmp[idx, nearest] = INF
        second = tmp.argmin(axis=1)
        sv = tmp[idx, second]
        losses = np.bincount(nearest, weights=w * (sv - nv),
                             minlength=active.size)
        active = np.delete(active, int(np.argmin(losses)))
    sub = D[:, active]
    chosen = active[sub.argmin(axis=1)]
    out = img.copy()
    for (tx, ty), ui in zip(coords, assign):
        out[ty * 8:(ty + 1) * 8, tx * 8:(tx + 1) * 8] = uniq[chosen[ui]]
    changed = int((img != out).sum())
    return out, n, changed


def pack_frame(img, name):
    before = len(set(img[ty * 8:(ty + 1) * 8, tx * 8:(tx + 1) * 8].tobytes()
                     for ty in range(TILE_ROWS) for tx in range(TILE_COLS)))
    changed = 0
    if before > MAX_FRAME_TILES:
        img, _, changed = cluster_tiles(img, MAX_FRAME_TILES)
    tiles = []
    seen = {}
    map_arr = bytearray(MAP_BYTES)
    for ty in range(TILE_ROWS):
        for tx in range(TILE_COLS):
            tile = img[ty * 8:(ty + 1) * 8, tx * 8:(tx + 1) * 8]
            key = tile.tobytes()
            idx = seen.get(key)
            if idx is None:
                idx = len(tiles)
                if idx >= MAX_FRAME_TILES:
                    raise RuntimeError("tile overflow in %s" % name)
                seen[key] = idx
                tiles.append(encode_tile(tile))
            map_arr[ty * MAP_STRIDE + tx] = idx
    rec = struct.pack("<H", len(tiles)) + bytes(map_arr) + b"".join(tiles)
    return img, rec, len(tiles), before, changed


def save_preview(img, name):
    rgb = DMG_PALETTE[img]
    im = Image.fromarray(rgb, "RGB").resize((320, 288), Image.NEAREST)
    im.save(os.path.join(FRAMEDIR, name + ".png"))


# ---------------------------------------------------------------------------
# reserved runtime tiles
# ---------------------------------------------------------------------------
def make_reserved_tiles():
    out = []
    # digits 0..9 : 16x8 tile pair, dark bg (3), white glyph (0), y offset 4
    for d in range(10):
        g = FONT.cell(str(d))
        # 5x8 ASCII bitmap sits at rows 2..9 of the 12x12 cell
        bm = g[2:10, 0:8]
        pair = np.full((16, 8), 3, np.uint8)
        for yy in range(8):
            for xx in range(8):
                if bm[yy, xx]:
                    pair[4 + yy, xx] = 0
        # top tile (rows 0..7) and bottom tile (rows 8..15)
        out.append(encode_tile(pair[0:8, :]))
        out.append(encode_tile(pair[8:16, :]))
    # flags 240..243 (8x8 each, bg shade 0)
    def flag(kind):
        t = np.zeros((8, 8), np.uint8)
        t[0:8, 0] = 3  # pole
        if kind == 0:      # Liu Bei: white banner, dark border, dark seal
            t[1, 2:7] = 3; t[5, 2:7] = 3
            t[1:6, 2] = 3; t[1:6, 6] = 3
            t[3, 4] = 3
        elif kind == 1:    # Cao Cao: solid dark banner with white stripe
            t[1:6, 2:7] = 3
            t[3, 3:6] = 0
        elif kind == 2:    # Sun Quan: gray banner, dark border, white wave
            t[1, 2:7] = 3; t[5, 2:7] = 3
            t[1:6, 2] = 3; t[1:6, 6] = 3
            t[1:6, 3:6] = 2
            t[2, 5] = 0; t[3, 4] = 0; t[4, 3] = 0
        else:              # neutral: gray pennant
            t[1, 2:7] = 2; t[2, 2:7] = 2; t[3, 3:6] = 2; t[4, 4:5] = 2
        return t
    for k in range(4):
        out.append(encode_tile(flag(k)))
    # cursor 244: downward arrow pointing at city marker below
    cur = np.zeros((8, 8), np.uint8)
    pat = [
        "........",
        "........",
        "........",
        "33333333",
        ".333333.",
        "..3333..",
        "...33...",
        "........",
    ]
    for y, row in enumerate(pat):
        for x, ch in enumerate(row):
            if ch == "3":
                cur[y, x] = 3
    out.append(encode_tile(cur))
    # 245..251 spare (7 tiles) filled dark blank
    for _ in range(7):
        out.append(encode_tile(np.full((8, 8), 3, np.uint8)))
    out.append(encode_tile(np.full((8, 8), 3, np.uint8)))  # 252 dark blank
    out.append(encode_tile(np.full((8, 8), 0, np.uint8)))  # 253 light blank
    assert len(out) == N_RESERVED, (len(out), N_RESERVED)
    return out


# ---------------------------------------------------------------------------
# frame construction order
# ---------------------------------------------------------------------------
def build_all_frames():
    frames = []  # (name, img, category)

    def add(name, img):
        frames.append((name, img))
        return len(frames) - 1

    add("title_0", make_title(True))
    add("title_1", make_title(False))
    add("menu_0", make_menu(0))
    add("menu_1", make_menu(1))
    add("help", make_help())
    for i in range(3):
        add("diff_%d" % i, make_diff(i))
    for q in range(3):
        for sel in range(2):
            add("quiz_%d_%d" % (q, sel), make_quiz(q, sel))
    for r in range(3):
        add("result_%d" % r, make_result(r))
    for city in range(8):
        for owner in range(4):
            add("map_%d_%d" % (city, owner), make_map_frame(city, owner))
    for i in range(3):
        add("menucity_%d" % i, make_menu_city(i))
    for city in range(8):
        add("target_%d" % city, make_target(city))
    add("battle_win", make_battle_result(True))
    add("battle_lose", make_battle_result(False))
    add("msg_no_gold", make_msg("no_gold"))
    add("msg_no_target", make_msg("no_target"))
    add("msg_win", make_msg("win"))
    add("msg_lose", make_msg("lose"))
    return frames


def frame_index():
    """Compute frame ID constants (must mirror build_all_frames order)."""
    idx = {}
    n = 0
    idx["TITLE_0"] = n; n += 1
    idx["TITLE_1"] = n; n += 1
    idx["MENU_0"] = n; n += 1
    idx["MENU_1"] = n; n += 1
    idx["HELP"] = n; n += 1
    idx["DIFF_BASE"] = n; n += 3
    idx["QUIZ_BASE"] = n; n += 6
    idx["RESULT_BASE"] = n; n += 3
    idx["MAP_BASE"] = n; n += 32
    idx["MENU_CITY_BASE"] = n; n += 3
    idx["TARGET_BASE"] = n; n += 8
    idx["BATTLE_WIN"] = n; n += 1
    idx["BATTLE_LOSE"] = n; n += 1
    idx["MSG_NO_GOLD"] = n; n += 1
    idx["MSG_NO_TARGET"] = n; n += 1
    idx["MSG_WIN"] = n; n += 1
    idx["MSG_LOSE"] = n; n += 1
    idx["N_FRAMES"] = n
    return idx


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-compile", action="store_true")
    args = ap.parse_args()
    t0 = time.time()

    idx = frame_index()
    frames = build_all_frames()
    assert len(frames) == idx["N_FRAMES"], (len(frames), idx["N_FRAMES"])

    blob = bytearray(HEADER_SIZE)
    offsets = []
    meta_frames = []
    max_tiles = 0
    max_before = 0
    total_changed = 0
    for i, (name, img) in enumerate(frames):
        packed, rec, nt, before, changed = pack_frame(img, name)
        max_tiles = max(max_tiles, nt)
        max_before = max(max_before, before)
        total_changed += changed
        if len(blob) % 2:
            blob.append(0)
        off = len(blob)
        blob.extend(rec)
        offsets.append(off)
        save_preview(packed, "%02d_%s" % (i, name))
        meta_frames.append({"id": i, "name": name, "tiles": nt,
                            "unique_before": before,
                            "pixels_changed": changed,
                            "offset": off})
    table_off = len(blob)
    for o in offsets:
        blob.extend(struct.pack("<I", o))
    # header
    blob[0:4] = b"GB3K"
    struct.pack_into("<H", blob, 4, len(frames))
    struct.pack_into("<I", blob, 8, table_off)
    # pad to 16 KiB chunks
    CHUNK = 16384
    n_chunks = (len(blob) + CHUNK - 1) // CHUNK
    blob.extend(b"\x00" * (n_chunks * CHUNK - len(blob)))
    assert DATA_BASE_BANK + n_chunks <= 256

    for c in range(n_chunks):
        path = os.path.join(BANKDIR, "bank_%03d.bin" % c)
        with open(path, "wb") as fh:
            fh.write(blob[c * CHUNK:(c + 1) * CHUNK])
        with open(os.path.join(GEN, "bank_%03d.c" % c), "w") as fh:
            fh.write("#pragma bank %d\n" % (DATA_BASE_BANK + c))
            fh.write("#include <gbdk/platform.h>\n")
            fh.write("#include <gbdk/incbin.h>\n")
            fh.write('INCBIN(gbdata_%03d, "%s")\n'
                     % (c, path.replace("\\", "/").replace('"', '\\"')))

    # reserved tile graphics into generated C source (bank 0, small)
    res = make_reserved_tiles()
    with open(os.path.join(GEN, "reserved.c"), "w") as fh:
        fh.write("/* generated by build_gb.py */\n")
        fh.write('#include "gb_assets.h"\n')
        fh.write("const uint8_t reserved_tiles[%d] = {\n" % (len(res) * 16))
        flat = b"".join(res)
        for i in range(0, len(flat), 16):
            fh.write("  " + ",".join("0x%02X" % b for b in flat[i:i + 16]) + ",\n")
        fh.write("};\n")

    # generated header with frame IDs + geometry constants
    with open(os.path.join(GEN, "gb_assets.h"), "w") as fh:
        fh.write("/* generated by gameboy/tools/build_gb.py */\n")
        fh.write("#ifndef GB_ASSETS_H\n#define GB_ASSETS_H\n")
        fh.write("#include <stdint.h>\n")
        fh.write("#define DATA_BASE_BANK %d\n" % DATA_BASE_BANK)
        fh.write("#define DATA_NUM_CHUNKS %d\n" % n_chunks)
        fh.write("#define DATA_BLOB_BYTES %dUL\n" % len(blob))
        fh.write("#define N_FRAMES %d\n" % idx["N_FRAMES"])
        for k in ("TITLE_0", "TITLE_1", "MENU_0", "MENU_1", "HELP",
                  "DIFF_BASE", "QUIZ_BASE", "RESULT_BASE", "MAP_BASE",
                  "MENU_CITY_BASE", "TARGET_BASE", "BATTLE_WIN",
                  "BATTLE_LOSE", "MSG_NO_GOLD", "MSG_NO_TARGET",
                  "MSG_WIN", "MSG_LOSE"):
            fh.write("#define FRAME_%s %d\n" % (k, idx[k]))
        fh.write("""
#define TILE_DIGIT0 220
#define TILE_FLAG_BASE 240
#define TILE_CURSOR 244
#define TILE_BLANK_DARK 252
#define TILE_BLANK_LIGHT 253
#define N_RESERVED_TILES 34
#define HUD_ROW 0
#define BOTTOM_ROW 14

extern const uint8_t reserved_tiles[N_RESERVED_TILES * 16];
""")
        # city geometry tables
        for i, name in enumerate(CITY_NAMES):
            c = CITY_CELLS[i]
            fh.write("#define CITY%d_FLAG_X %d\n#define CITY%d_FLAG_Y %d\n"
                     % (i, c["flag"][0], i, c["flag"][1]))
            fh.write("#define CITY%d_CUR_X %d\n#define CITY%d_CUR_Y %d\n"
                     % (i, c["cursor"][0], i, c["cursor"][1]))
            fh.write("#define CITY%d_MARK_X %d\n#define CITY%d_MARK_Y %d\n"
                     % (i, c["marker"][0], i, c["marker"][1]))
        fh.write("#endif\n")

    meta = {
        "frames": meta_frames,
        "n_frames": len(frames),
        "max_tiles": max_tiles,
        "max_unique_before": max_before,
        "total_pixels_changed": total_changed,
        "blob_bytes": len(blob),
        "n_chunks": n_chunks,
        "base_bank": DATA_BASE_BANK,
        "cities": CITY_NAMES,
        "adj": ADJ,
        "city_cells": CITY_CELLS,
        "city_layout": CITY_LAYOUT,
        "hud_digits": HUD_DIGITS,
        "city_num": CITY_NUM,
        "result_num": RESULT_NUM,
        "index": idx,
    }
    with open(os.path.join(GBROOT, "build", "assets_meta.json"), "w") as fh:
        json.dump(meta, fh, ensure_ascii=False, indent=1)

    print("frames=%d blob=%d bytes (%d banks %d..%d)" %
          (len(frames), len(blob), n_chunks, DATA_BASE_BANK,
           DATA_BASE_BANK + n_chunks - 1))
    print("tiles/frame max=%d (before packing max=%d) pixels changed=%d" %
          (max_tiles, max_before, total_changed))
    if MISSING:
        print("WARNING missing font glyphs:", "".join(sorted(MISSING)))
    bad = [m for m in meta_frames if m["pixels_changed"] > 0]
    if bad:
        print("frames requiring tile merge:")
        for m in bad:
            print("  %02d %-14s %d -> %d tiles, %d px" %
                  (m["id"], m["name"], m["unique_before"], m["tiles"],
                   m["pixels_changed"]))

    if not args.no_compile:
        gbdk = os.environ.get("GBDK_HOME", "/opt/gbdk")
        lcc = os.path.join(gbdk, "bin", "lcc")
        if not os.path.exists(lcc):
            raise SystemExit("GBDK lcc not found at " + lcc)
        rom = os.path.join(GBROOT, "build", "threecontry001.gb")
        srcs = [os.path.join(GBROOT, "src", "main.c"),
                os.path.join(GEN, "reserved.c")]
        srcs += [os.path.join(GEN, "bank_%03d.c" % c)
                 for c in range(n_chunks)]
        cmd = [lcc, "-Wl-yt0x19", "-Wm-yoA", "-Wm-ynTHREECNTRY001",
               "-I" + GEN, "-o", rom] + srcs
        print("compiling with GBDK lcc ...")
        subprocess.run(cmd, check=True)
        # GBDK's makebin does not refresh the header/global checksums after the
        # title is patched.  A real DMG boot ROM checks the header checksum, so
        # compute both here (header 0x134..0x14C, global over the whole ROM).
        with open(rom, "rb") as fh:
            data = bytearray(fh.read())
        hchk = 0
        for b in data[0x134:0x14D]:
            hchk = (hchk - b - 1) & 0xFF
        data[0x14D] = hchk
        data[0x14E] = 0
        data[0x14F] = 0
        gchk = sum(data) & 0xFFFF
        data[0x14E] = (gchk >> 8) & 0xFF
        data[0x14F] = gchk & 0xFF
        with open(rom, "wb") as fh:
            fh.write(data)
        root_rom = os.path.join(ROOT, "threecontry001.gb")
        with open(root_rom, "wb") as fdst:
            fdst.write(data)
        print("ROM: %s (%d bytes)" % (rom, os.path.getsize(rom)))
    print("done in %.1fs" % (time.time() - t0))


if __name__ == "__main__":
    main()
