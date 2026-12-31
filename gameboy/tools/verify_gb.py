#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Headless verification of the Game Boy ROM (PyBoy).

Checks the displayed screen and the gameplay RAM against an independent
Python model of the C rules in gameboy/src/main.c:

  * boot / title blink / menu / help / difficulty / quiz / ruler select
  * map navigation, city command menu, recruit, develop, target select,
    attack resolution, battle win/lose result and month rollover
  * edge messages (no gold, no target), game-over screens and title return
  * a fully passive hard campaign that must end in defeat (msg_lose)
  * the SELECT auto demo from the title to "天下統一" (Sun Quan, normal),
    comparing every screen and the RAM state at every step

A screen is compared exactly: the visible 20x18 BG map plus the 2bpp tile
data of every tile referenced by the map (including the runtime digits,
flags and cursor tiles 220..253) must equal the bytes packed by
build_gb.py plus the overlays the C runtime is expected to draw.

Usage:
  python3 gameboy/tools/verify_gb.py
  python3 gameboy/tools/verify_gb.py --shots-dir verify/gb
"""
import argparse
import importlib.util
import json
import os
import struct
import sys
import time
import warnings

warnings.filterwarnings("ignore", message="Using SDL2 binaries")

import numpy as np  # noqa: E402
from PIL import Image, ImageDraw  # noqa: E402
from pyboy import PyBoy  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
GBROOT = os.path.dirname(HERE)
ROOT = os.path.dirname(GBROOT)
DEFAULT_ROM = os.path.join(ROOT, "threecontry001.gb")
GEN = os.path.join(GBROOT, "build", "gen")
BANKDIR = os.path.join(GEN, "banks")
META_PATH = os.path.join(GBROOT, "build", "assets_meta.json")

MAP_BYTES = 32 * 18
RULER_NAMES = ["劉備", "曹操", "孫權"]
DIFF_NAMES = ["簡單", "普通", "困難"]

# C runtime constants (must mirror gameboy/src/main.c)
ADJ = [0x02, 0x19, 0x88, 0x56, 0x2A, 0x50, 0xA8, 0x44]
INIT_OWNER = [1, 1, 1, 1, 2, 2, 0, 0]
INIT_TROOPS = [3000, 4000, 3500, 4500, 3000, 4500, 5000, 3500]
INIT_DEV = [30, 40, 35, 50, 35, 40, 30, 25]
INIT_GOLD = [300, 800, 400]
START_CITY = [6, 3, 5]
AI_THRESH = [135, 120, 105]
AI_CAP = [4500, 5500, 6500]

TILE_DIGIT0 = 220
TILE_FLAG_BASE = 240
TILE_CURSOR = 244
TILE_BLANK_DARK = 252
N_RESERVED = 34
TILE_LIMIT = 254

HUD_YEAR = [0, 1, 2]
HUD_MONTH = [5, 6]
HUD_GOLD = [11, 12, 13, 14]
HUD_CITIES = [17]
CITY_TROOP = [2, 3, 4, 5]
CITY_DEV = [9, 10, 11]
RESULT_COLS = [4, 5, 6, 7]
BOTTOM_ROW = 14

# SDCC/sdld puts the runtime statics in WRAM in declaration order:
#   owner[8] troops[8]u16 dev[8] gold[3]u16 ruler diff
#   year u16 month sel_city menu_city_sel target_list[8] target_count
#   target_idx target_city cursor_city quiz_q quiz_sel quiz_ans[3]
#   last_remaining u16 rng_state u16 auto_mode prev_keys
WRAM_BASE = 0xC000
WRAM_END = 0xE000
OFF_RULER = 38
OFF_YEAR = 40
OFF_MONTH = 42
OFF_SEL_CITY = 43
OFF_MENU_CITY_SEL = 44
OFF_TARGET_LIST = 45
OFF_TARGET_COUNT = 53
OFF_TARGET_IDX = 54
OFF_TARGET_CITY = 55
OFF_LAST_REM = 62
OFF_RNG = 64


# ---------------------------------------------------------------------------
# assets: packed frames + reserved tiles
# ---------------------------------------------------------------------------
def _load_builder():
    spec = importlib.util.spec_from_file_location(
        "threecontry_build_gb", os.path.join(HERE, "build_gb.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class Assets:
    def __init__(self):
        with open(META_PATH, encoding="utf-8") as fh:
            self.meta = json.load(fh)
        blob = bytearray()
        i = 0
        while True:
            path = os.path.join(BANKDIR, "bank_%03d.bin" % i)
            if not os.path.exists(path):
                break
            with open(path, "rb") as fh:
                blob += fh.read()
            i += 1
        if not blob:
            raise SystemExit("data banks not found in %s; run build_gb.py first"
                             % BANKDIR)
        if blob[:4] != b"GB3K":
            raise SystemExit("bad blob magic")
        n_frames = struct.unpack_from("<H", blob, 4)[0]
        table_off = struct.unpack_from("<I", blob, 8)[0]
        assert n_frames == len(self.meta["frames"])
        self.frames = {}
        for fm in self.meta["frames"]:
            off = struct.unpack_from("<I", blob, table_off + 4 * fm["id"])[0]
            nt = struct.unpack_from("<H", blob, off)[0]
            assert nt <= 220, (fm["name"], nt)
            mp = bytes(blob[off + 2: off + 2 + MAP_BYTES])
            base = off + 2 + MAP_BYTES
            tiles = [bytes(blob[base + j * 16: base + (j + 1) * 16])
                     for j in range(nt)]
            self.frames[fm["name"]] = {"map": mp, "tiles": tiles, "nt": nt}
        mod = _load_builder()
        res = mod.make_reserved_tiles()
        assert len(res) == N_RESERVED
        self.reserved = {TILE_DIGIT0 + j: bytes(res[j])
                         for j in range(N_RESERVED)}
        self.palette = mod.DMG_PALETTE
        self.cells = self.meta["city_cells"]


# ---------------------------------------------------------------------------
# expected screen composition
# ---------------------------------------------------------------------------
class Exp:
    """Expected VRAM content of one screen: BG map + tile bytes."""

    def __init__(self, assets, frame_name):
        f = assets.frames[frame_name]
        self.name = frame_name
        self.map = bytearray(f["map"])
        self.tiles = {i: t for i, t in enumerate(f["tiles"])}
        self.tiles.update(assets.reserved)
        self._sig = None
        self.cells = assets.cells

    # -- overlay primitives (mirror the C queue helpers) --------------------
    def digit(self, col, row, d):
        base = TILE_DIGIT0 + d * 2
        self.map[row * 32 + col] = base
        self.map[(row + 1) * 32 + col] = base + 1

    def blank(self, col, row):
        self.map[row * 32 + col] = TILE_BLANK_DARK
        self.map[(row + 1) * 32 + col] = TILE_BLANK_DARK

    def number(self, value, cols, row):
        v = value
        for i, col in enumerate(reversed(cols)):
            d = v % 10
            v //= 10
            if i > 0 and v == 0 and d == 0:
                self.blank(col, row)
            else:
                self.digit(col, row, d)

    def flags(self, owner):
        for i in range(8):
            fx, fy = self.cells[str(i)]["flag"]
            self.map[fy * 32 + fx] = TILE_FLAG_BASE + owner[i]

    def cursor(self, city):
        cx, cy = self.cells[str(city)]["cursor"]
        self.map[cy * 32 + cx] = TILE_CURSOR

    def visible(self):
        m = self.map
        return b"".join(bytes(m[r * 32:r * 32 + 20]) for r in range(18))

    def sig(self):
        if self._sig is None:
            vis = self.visible()
            tiles = self.tiles
            self._sig = vis + b"".join(tiles[i] for i in sorted(set(vis)))
        return self._sig


# ---------------------------------------------------------------------------
# independent model of the gameplay rules
# ---------------------------------------------------------------------------
class Model:
    def __init__(self):
        self.owner = [0] * 8
        self.troops = [0] * 8
        self.dev = [0] * 8
        self.gold = [0, 0, 0]
        self.ruler = 0
        self.diff = 1
        self.year = 190
        self.month = 1
        self.sel_city = 0
        self.target_list = []
        self.target_count = 0
        self.target_idx = 0
        self.target_city = 0
        self.last_remaining = 0
        self.rng = 0

    # -- setup --------------------------------------------------------------
    def start_new_game(self, ruler, diff):
        self.ruler = ruler
        self.diff = diff
        self.owner = list(INIT_OWNER)
        self.troops = list(INIT_TROOPS)
        self.dev = list(INIT_DEV)
        self.gold = list(INIT_GOLD)
        if diff == 0:
            self.gold[ruler] += 200
        if diff == 2:
            self.gold[ruler] -= 100
        self.year = 190
        self.month = 1
        self.sel_city = START_CITY[ruler]
        self.target_list = []
        self.target_count = 0
        self.target_idx = 0
        self.rng = 0xACE1 ^ (ruler << 5) ^ diff

    # -- RNG (xorshift16 from main.c) ---------------------------------------
    def rng_byte(self):
        x = self.rng
        x ^= (x << 7) & 0xFFFF
        x ^= x >> 9
        x ^= (x << 8) & 0xFFFF
        x &= 0xFFFF
        self.rng = x
        return x & 0xFF

    def rng_range(self, n):
        return self.rng_byte() % n

    # -- helpers ------------------------------------------------------------
    def count_owned(self, f):
        return sum(1 for i in range(8) if self.owner[i] == f)

    def dev_sum(self, f):
        return sum(self.dev[i] for i in range(8) if self.owner[i] == f)

    def def_power(self, city):
        d = self.troops[city]
        return d + (d * self.dev[city]) // 200

    def player_attack_power(self, a):
        return (a * 135) // 100

    def build_targets(self, city):
        lst = [i for i in range(8)
               if ((ADJ[city] >> i) & 1) and self.owner[i] != self.ruler]
        # stable insertion sort by ascending def_power (mirrors main.c)
        for i in range(1, len(lst)):
            tmp = lst[i]
            dt = self.def_power(tmp)
            j = i
            while j > 0 and self.def_power(lst[j - 1]) > dt:
                lst[j] = lst[j - 1]
                j -= 1
            lst[j] = tmp
        self.target_list = lst
        self.target_count = len(lst)
        return lst

    def check_over(self):
        pc = self.count_owned(self.ruler)
        if pc == 0:
            return 2
        if pc == 8:
            return 1
        return 0

    # -- battle -------------------------------------------------------------
    def resolve(self, src, dst, attacker):
        A = self.troops[src]
        D = self.troops[dst]
        V = self.dev[dst]
        de = D + (D * V) // 200
        r1 = self.rng_range(21)
        r2 = self.rng_range(21)
        is_player = attacker == self.ruler
        am = self.player_attack_power(A) if is_player else A
        win = (am * (100 + r1)) > (de * (100 + r2))
        if win:
            loss = de // (3 if is_player else 2)
            if loss >= A:
                loss = A - 100 if A > 100 else 0
            rem = A - loss
            garrison = rem // (2 if is_player else 4)
            if garrison < 200:
                garrison = 200
            self.troops[src] = rem
            self.troops[dst] = garrison
            self.dev[dst] = max(10, self.dev[dst] // 2)
            self.owner[dst] = attacker
        else:
            loss = A // 2
            rem = A - loss
            if rem < 100:
                rem = 100
            self.troops[src] = rem
            inf = loss // 2
            if inf >= self.troops[dst]:
                self.troops[dst] = 100
            else:
                self.troops[dst] = max(100, self.troops[dst] - inf)
        return win

    # -- monthly AI phase + income (end_player_turn) ------------------------
    def ai_phase(self):
        th = AI_THRESH[self.diff]
        cap = AI_CAP[self.diff]
        for f in range(3):
            if f == self.ruler:
                continue
            inc = (30 + 20 * self.count_owned(f) + self.dev_sum(f) // 25 +
                   (20 if self.diff == 2 else 0))
            self.gold[f] = min(9999, self.gold[f] + inc)
            best = None
            best_margin = 0
            for c in range(8):
                if self.owner[c] != f:
                    continue
                for t in range(8):
                    if not ((ADJ[c] >> t) & 1):
                        continue
                    if self.owner[t] == f:
                        continue
                    atk = self.troops[c] * 100
                    df = self.def_power(t) * th
                    if atk > df:
                        margin = atk - df
                        if best is None or margin > best_margin:
                            best = (c, t)
                            best_margin = margin
            if best is not None:
                self.resolve(best[0], best[1], f)
            elif self.gold[f] >= 100:
                weak = None
                weak_t = 0xFFFF
                for c in range(8):
                    if self.owner[c] != f:
                        continue
                    if self.troops[c] >= cap:
                        continue
                    if self.troops[c] < weak_t:
                        weak_t = self.troops[c]
                        weak = c
                if weak is not None:
                    self.troops[weak] = min(cap, self.troops[weak] + 1000)
                    self.gold[f] -= 100

    def end_turn(self):
        self.ai_phase()
        inc = (40 + 25 * self.count_owned(self.ruler) +
               self.dev_sum(self.ruler) // 20)
        self.gold[self.ruler] = min(9999, self.gold[self.ruler] + inc)
        self.month += 1
        if self.month > 12:
            self.month = 1
            self.year = min(999, self.year + 1)
        if self.owner[self.sel_city] != self.ruler:
            for i in range(8):
                idx = (self.sel_city + i) & 7
                if self.owner[idx] == self.ruler:
                    self.sel_city = idx
                    break
        return self.check_over()

    # -- city actions -------------------------------------------------------
    def recruit(self):
        self.gold[self.ruler] -= 100
        self.troops[self.sel_city] = min(
            9999, self.troops[self.sel_city] + 1000)

    def develop(self):
        self.gold[self.ruler] -= 100
        self.dev[self.sel_city] = min(100, self.dev[self.sel_city] + 10)

    # -- auto demo policy ---------------------------------------------------
    def enemy_neighbors(self, city):
        return sum(1 for i in range(8)
                   if ((ADJ[city] >> i) & 1) and self.owner[i] != self.ruler)

    def auto_pick_city(self):
        best = None
        best_t = 0
        for i in range(8):
            if self.owner[i] != self.ruler:
                continue
            if self.enemy_neighbors(i) == 0:
                continue
            if best is None or self.troops[i] > best_t:
                best = i
                best_t = self.troops[i]
        if best is None:
            for i in range(8):
                if self.owner[i] == self.ruler:
                    best = i
                    break
        return best

    def auto_choose_menu(self):
        self.build_targets(self.sel_city)
        if self.target_count > 0:
            atk = self.player_attack_power(self.troops[self.sel_city])
            for t in self.target_list:
                need = self.def_power(t)
                need = need + need // 4
                if atk >= need:
                    return 2
        if self.gold[self.ruler] >= 100:
            return 0
        if self.target_count > 0:
            return 2
        return 1


# ---------------------------------------------------------------------------
# verifier
# ---------------------------------------------------------------------------
class Verifier:
    def __init__(self, rom, shots_dir=None):
        self.rom = rom
        self.shots_dir = shots_dir
        if shots_dir:
            os.makedirs(shots_dir, exist_ok=True)
        self.assets = Assets()
        self.p = None
        self.failures = []
        self.checks = 0
        self.frames_checked = 0
        self.ticks_run = 0
        self.shots = []

    # -- low level ----------------------------------------------------------
    def boot(self):
        if self.p is not None:
            self.p.stop()
        self.p = PyBoy(self.rom, window="null")

    def tick(self, n=1):
        for _ in range(n):
            self.p.tick()
            self.ticks_run += 1

    def tap(self, key, hold=3):
        self.p.button_press(key)
        self.tick(hold)
        self.p.button_release(key)
        # let the release take effect so the next press is a fresh edge
        self.tick(2)

    def actual_sig(self):
        mem = self.p.memory
        m = bytes(mem[0x9800:0x9800 + MAP_BYTES])
        vis = b"".join(m[r * 32:r * 32 + 20] for r in range(18))
        tiles = bytes(mem[0x8000:0x8000 + TILE_LIMIT * 16])
        return vis + b"".join(tiles[i * 16:i * 16 + 16]
                              for i in sorted(set(vis)))

    def _diag(self, exp, actual):
        ev = exp.visible()
        if actual is None or actual[:len(ev)] != ev:
            a = actual[:len(ev)] if actual else b""
            cells = []
            for r in range(18):
                for c in range(20):
                    e = ev[r * 20 + c]
                    g = a[r * 20 + c] if len(a) > r * 20 + c else -1
                    if e != g:
                        cells.append("(%d,%d) exp %s got %s" %
                                     (c, r, self._t(e), self._t(g)))
                        if len(cells) >= 5:
                            break
                if len(cells) >= 5:
                    break
            return "map cells differ: " + ", ".join(cells)
        # map equal -> tile bytes differ
        off = len(ev)
        for i in sorted(set(ev)):
            e = exp.tiles[i]
            g = actual[off:off + 16]
            if e != g:
                return "tile %s data differs" % self._t(i)
            off += 16
        return "length differs"

    @staticmethod
    def _t(t):
        if t is None or t < 0:
            return "?"
        if TILE_DIGIT0 <= t < TILE_FLAG_BASE:
            return "digit%d%s" % ((t - TILE_DIGIT0) // 2,
                                  "top" if (t - TILE_DIGIT0) % 2 == 0 else "bot")
        if TILE_FLAG_BASE <= t <= TILE_FLAG_BASE + 3:
            return "flag%d" % (t - TILE_FLAG_BASE)
        if t == TILE_CURSOR:
            return "cursor"
        if t == TILE_BLANK_DARK:
            return "blankD"
        return str(t)

    # -- expectations -------------------------------------------------------
    def plain(self, name):
        return Exp(self.assets, name)

    def decorate_hud(self, e, m):
        e.number(m.year, HUD_YEAR, 0)
        e.number(m.month, HUD_MONTH, 0)
        e.number(m.gold[m.ruler], HUD_GOLD, 0)
        e.number(m.count_owned(m.ruler), HUD_CITIES, 0)

    def map_exp(self, m):
        c = m.sel_city
        e = Exp(self.assets, "map_%d_%d" % (c, m.owner[c]))
        self.decorate_hud(e, m)
        e.flags(m.owner)
        e.cursor(c)
        e.number(m.troops[c], CITY_TROOP, BOTTOM_ROW)
        e.number(m.dev[c], CITY_DEV, BOTTOM_ROW)
        return e

    def menu_exp(self, m, sel):
        e = Exp(self.assets, "menucity_%d" % sel)
        self.decorate_hud(e, m)
        e.flags(m.owner)
        e.cursor(m.sel_city)
        return e

    def target_exp(self, m, city):
        e = Exp(self.assets, "target_%d" % city)
        self.decorate_hud(e, m)
        e.flags(m.owner)
        e.cursor(city)
        e.number(m.troops[city], CITY_TROOP, BOTTOM_ROW)
        e.number(m.dev[city], CITY_DEV, BOTTOM_ROW)
        return e

    def battle_exp(self, win):
        e = Exp(self.assets, "battle_win" if win else "battle_lose")
        e.number(self.pending_remaining, RESULT_COLS, BOTTOM_ROW)
        return e

    # -- snapshots / RAM checks --------------------------------------------
    @staticmethod
    def make_snap(m, **kw):
        s = dict(owner=list(m.owner), troops=list(m.troops),
                 dev=list(m.dev), gold=list(m.gold), ruler=m.ruler,
                 diff=m.diff, year=m.year, month=m.month,
                 sel_city=m.sel_city, rng=m.rng, menu_sel=None)
        s.update(kw)
        return s

    def state_addr(self, s):
        pat = (bytes(s["owner"]) + struct.pack("<8H", *s["troops"]) +
               bytes(s["dev"]) + struct.pack("<3H", *s["gold"]))
        mem = bytes(self.p.memory[WRAM_BASE:WRAM_END])
        pos = mem.find(pat)
        return None if pos < 0 else WRAM_BASE + pos

    def check_ram(self, label, s):
        base = self.state_addr(s)
        if base is None:
            msg = "FAIL %s: gameplay RAM state not found" % label
            print("    " + msg)
            self.failures.append(msg)
            return False
        rest = bytes(self.p.memory[base + OFF_RULER:base + OFF_RNG + 2])
        want = {
            "ruler": s["ruler"],
            "diff": s["diff"],
            "year": s["year"],
            "month": s["month"],
            "sel_city": s["sel_city"],
            "rng": s["rng"],
        }
        got = {
            "ruler": rest[0],
            "diff": rest[1],
            "year": struct.unpack_from("<H", rest, OFF_YEAR - OFF_RULER)[0],
            "month": rest[OFF_MONTH - OFF_RULER],
            "sel_city": rest[OFF_SEL_CITY - OFF_RULER],
            "rng": struct.unpack_from("<H", rest, OFF_RNG - OFF_RULER)[0],
        }
        if s.get("menu_sel") is not None:
            want["menu_sel"] = s["menu_sel"]
            got["menu_sel"] = rest[OFF_MENU_CITY_SEL - OFF_RULER]
        for key in ("target_count", "target_idx", "target_city",
                    "last_remaining"):
            if key in s:
                want[key] = s[key]
                if key == "last_remaining":
                    got[key] = struct.unpack_from(
                        "<H", rest, OFF_LAST_REM - OFF_RULER)[0]
                else:
                    got[key] = rest[{"target_count": OFF_TARGET_COUNT,
                                     "target_idx": OFF_TARGET_IDX,
                                     "target_city": OFF_TARGET_CITY}[key]
                                    - OFF_RULER]
        if "target_list" in s:
            tc = s.get("target_count", len(s["target_list"]))
            want["target_list"] = list(s["target_list"][:tc])
            o = OFF_TARGET_LIST - OFF_RULER
            got["target_list"] = list(rest[o:o + tc])
        bad = [k for k in want if want[k] != got[k]]
        if bad:
            msg = "FAIL %s: RAM mismatch: %s" % (
                label, ", ".join("%s want %r got %r" %
                                 (k, want[k], got[k]) for k in bad))
            print("    " + msg)
            self.failures.append(msg)
            return False
        return True

    def wait_screen(self, exp, label, max_frames=150, snap=None, settle=4):
        target = exp.sig()
        for _ in range(max_frames):
            self.p.tick()
            self.ticks_run += 1
            if self.actual_sig() == target:
                self.checks += 1
                self.frames_checked += 1
                if snap is not None:
                    self.check_ram(label, snap)
                # Let the game finish the frame load and enter its input loop
                # with the keys released, so the next tap is a fresh edge.
                self.tick(settle)
                return True
        msg = "FAIL %s: screen mismatch after %d frames (%s)" % (
            label, max_frames, self._diag(exp, self.actual_sig()))
        print("    " + msg)
        self.failures.append(msg)
        # keep one debugging screenshot of the unexpected screen
        if self.shots_dir:
            self._write_png(os.path.join(self.shots_dir,
                                         "_FAIL_%s.png" % label.replace(" ", "_").replace("/", "_")),
                            self._grab_rgb())
        return False

    def wait_either(self, names, label, max_frames=150):
        targets = [(n, self.plain(n).sig()) for n in names]
        for _ in range(max_frames):
            self.p.tick()
            self.ticks_run += 1
            sig = self.actual_sig()
            for n, t in targets:
                if sig == t:
                    self.checks += 1
                    self.frames_checked += 1
                    return n
        msg = "FAIL %s: none of %s shown after %d frames" % (
            label, names, max_frames)
        print("    " + msg)
        self.failures.append(msg)
        return None

    # -- screenshots --------------------------------------------------------
    def _grab_rgb(self):
        a = self.p.screen.ndarray
        v = a[:, :, 0].astype(np.uint16)
        idx = ((v * 3 + 127) // 255).astype(np.uint8)
        return self.assets.palette[idx]

    @staticmethod
    def _write_png(path, rgb):
        Image.fromarray(rgb, "RGB").resize((480, 432), Image.NEAREST).save(path)

    def save_shot(self, name):
        # PyBoy needs a couple of rendered frames after LCD-on before the
        # framebuffer contains the palette shades, so settle before grabbing.
        self.tick(4)
        rgb = self._grab_rgb()
        self.shots.append((name, rgb))
        if self.shots_dir:
            self._write_png(os.path.join(self.shots_dir,
                                         "%02d_%s.png" % (len(self.shots), name)),
                            rgb)

    # ------------------------------------------------------------------
    # common flows
    # ------------------------------------------------------------------
    def start_quiz(self, diff):
        """title_0 -> START -> menu_0 -> A -> diff -> A -> quiz_0_0."""
        if not self.wait_screen(self.plain("title_0"), "title_0", 120):
            return False
        self.tap("start")
        if not self.wait_screen(self.plain("menu_0"), "menu_0", 90):
            return False
        self.tap("a")
        if not self.wait_screen(self.plain("diff_1"), "diff_1", 90):
            return False
        cur = 1
        while cur != diff:
            if cur < diff:
                key = "down"
                cur += 1
            else:
                key = "up"
                cur -= 1
            self.tap(key)
            if not self.wait_screen(self.plain("diff_%d" % cur),
                                    "diff_%d" % cur, 90):
                return False
        self.tap("a")
        if not self.wait_screen(self.plain("quiz_0_0"), "quiz_0_0", 90):
            return False
        return True

    @staticmethod
    def quiz_result(answers):
        sc = [0, 0, 0]
        if answers[0] == 0:
            sc[0] += 2
            sc[2] += 1
        else:
            sc[1] += 2
            sc[2] += 1
        if answers[1] == 0:
            sc[0] += 2
            sc[2] += 1
        else:
            sc[1] += 3
            sc[2] += 1
        if answers[2] == 0:
            sc[2] += 3
        else:
            sc[0] += 1
            sc[1] += 1
        rec = 0
        if sc[1] > sc[rec]:
            rec = 1
        if sc[2] > sc[rec]:
            rec = 2
        return rec

    def answer_quiz(self, answers):
        """From quiz_0_0, answer three questions; returns ruler index."""
        for q, ans in enumerate(answers):
            if ans == 1:
                self.tap("right")
                if not self.wait_screen(self.plain("quiz_%d_1" % q),
                                        "quiz_%d_1" % q, 60):
                    return None
            else:
                if not self.wait_screen(self.plain("quiz_%d_0" % q),
                                        "quiz_%d_0" % q, 10):
                    return None
            self.tap("a")
            if q < 2:
                if not self.wait_screen(self.plain("quiz_%d_0" % (q + 1)),
                                        "quiz_%d_0" % (q + 1), 90):
                    return None
        rec = self.quiz_result(answers)
        if not self.wait_screen(self.plain("result_%d" % rec),
                                "result_%d" % rec, 90):
            return None
        return rec

    def enter_game(self, m, diff, answers):
        if not self.start_quiz(diff):
            return False
        rec = self.answer_quiz(answers)
        if rec is None:
            return False
        self.tap("a")
        m.start_new_game(rec, diff)
        return self.wait_screen(self.map_exp(m),
                                "map (%s, %s)" % (RULER_NAMES[rec],
                                                  DIFF_NAMES[diff]),
                                150, snap=self.make_snap(m))

    # ------------------------------------------------------------------
    # 1. UI widget walk-through (title blink, menu, help, difficulty,
    #    quiz cursor, result cursor and back navigation)
    # ------------------------------------------------------------------
    def test_ui(self):
        print("  title / menu / help / difficulty / quiz / result widgets ...")
        self.boot()
        if not self.wait_screen(self.plain("title_0"), "boot title_0", 120):
            return False
        self.save_shot("title")
        if not self.wait_screen(self.plain("title_1"), "title blink 1", 120):
            return False
        if not self.wait_screen(self.plain("title_0"), "title blink 0", 120):
            return False

        self.tap("start")
        if not self.wait_screen(self.plain("menu_0"), "start -> menu_0", 90):
            return False
        self.tap("down")
        if not self.wait_screen(self.plain("menu_1"), "menu down -> menu_1", 60):
            return False
        self.save_shot("menu")
        for key, frame in (("up", "menu_0"), ("down", "menu_1"),
                           ("right", "menu_0"), ("left", "menu_1")):
            self.tap(key)
            if not self.wait_screen(self.plain(frame),
                                    "menu %s -> %s" % (key, frame), 60):
                return False
        # help
        self.tap("a")
        if not self.wait_screen(self.plain("help"), "menu_1 A -> help", 90):
            return False
        self.save_shot("help")
        self.tap("b")
        if not self.wait_screen(self.plain("menu_1"), "help B -> menu_1", 90):
            return False
        self.tap("up")
        if not self.wait_screen(self.plain("menu_0"), "menu up -> menu_0", 60):
            return False
        if not self.wait_screen(self.plain("menu_0"), "menu_0 stays", 5):
            return False

        # difficulty
        self.tap("a")
        if not self.wait_screen(self.plain("diff_1"), "menu A -> diff_1", 90):
            return False
        self.save_shot("difficulty")
        for key, frame in (("up", "diff_0"), ("up", "diff_0"),
                           ("down", "diff_1"), ("right", "diff_2"),
                           ("left", "diff_1"), ("down", "diff_2"),
                           ("up", "diff_1")):
            self.tap(key)
            if not self.wait_screen(self.plain(frame),
                                    "diff %s -> %s" % (key, frame), 60):
                return False
        self.tap("b")
        if not self.wait_screen(self.plain("menu_0"), "diff B -> menu_0", 90):
            return False
        self.tap("a")
        if not self.wait_screen(self.plain("diff_1"), "menu A -> diff_1", 90):
            return False
        self.tap("a")
        if not self.wait_screen(self.plain("quiz_0_0"), "diff A -> quiz_0_0", 90):
            return False
        self.save_shot("quiz")
        self.tap("right")
        if not self.wait_screen(self.plain("quiz_0_1"), "quiz right", 60):
            return False
        self.tap("left")
        if not self.wait_screen(self.plain("quiz_0_0"), "quiz left", 60):
            return False
        self.tap("a")
        if not self.wait_screen(self.plain("quiz_1_0"), "quiz Q1 answered", 90):
            return False
        self.tap("b")
        if not self.wait_screen(self.plain("quiz_0_0"), "quiz B back", 90):
            return False
        self.tap("b")
        if not self.wait_screen(self.plain("diff_1"), "quiz B at Q1 -> diff_1", 90):
            return False
        self.tap("a")
        if not self.wait_screen(self.plain("quiz_0_0"), "diff A -> quiz_0_0", 90):
            return False
        rec = self.answer_quiz((1, 0, 1))
        if rec != 0:
            self.fail("quiz (1,0,1) should recommend Liu Bei, got %r" % rec)
            return False
        if not self.wait_screen(self.plain("result_0"), "result_0 shown", 10):
            return False
        self.save_shot("result")
        # result cursor: right +1, left -1 (mod 3), wraps
        for key, frame in (("right", "result_1"), ("right", "result_2"),
                           ("right", "result_0"), ("left", "result_2"),
                           ("down", "result_0"), ("up", "result_2"),
                           ("left", "result_1"), ("left", "result_0")):
            self.tap(key)
            if not self.wait_screen(self.plain(frame),
                                    "result %s -> %s" % (key, frame), 60):
                return False
        self.tap("b")
        if not self.wait_screen(self.plain("menu_0"), "result B -> menu_0", 90):
            return False
        return True

    # ------------------------------------------------------------------
    # 2. manual play: Liu Bei / normal, navigation, menu, recruit,
    #    develop, target select, battle and month rollover
    # ------------------------------------------------------------------
    def test_manual(self):
        print("  manual play (Liu Bei / normal): city actions + battle ...")
        m = Model()
        self.boot()
        if not self.enter_game(m, 1, (1, 0, 1)):
            return False
        if not self.wait_screen(self.map_exp(m), "initial map stable", 10,
                                snap=self.make_snap(m)):
            return False
        self.save_shot("map")

        # map navigation: LEFT from 6 wraps to the other owned city (7),
        # RIGHT goes back to 6
        m.sel_city = 7
        self.tap("left")
        if not self.wait_screen(self.map_exp(m), "map left -> 成都",
                                90, snap=self.make_snap(m)):
            return False
        self.save_shot("map_nav")
        m.sel_city = 6
        self.tap("right")
        if not self.wait_screen(self.map_exp(m), "map right -> 荊州",
                                90, snap=self.make_snap(m)):
            return False

        # city command menu: cursor cycling 0 -> 1 -> 2 -> 0 -> 2 -> 0
        self.tap("a")
        if not self.wait_screen(self.menu_exp(m, 0), "map A -> menucity_0",
                                90, snap=self.make_snap(m, menu_sel=0)):
            return False
        for key, sel in (("down", 1), ("down", 2), ("down", 0),
                         ("up", 2), ("down", 0)):
            self.tap(key)
            if not self.wait_screen(self.menu_exp(m, sel),
                                    "city menu %s -> %d" % (key, sel), 60,
                                    snap=self.make_snap(m, menu_sel=sel)):
                return False

        # recruit at menu 0 -> month ends
        self.tap("a")
        m.recruit()
        if m.end_turn() != 0:
            self.fail("model: recruit ended the game unexpectedly")
            return False
        if not self.wait_screen(self.map_exp(m),
                                "recruit -> month %d map" % m.month, 200,
                                snap=self.make_snap(m)):
            return False

        # develop at menu 1 -> month ends
        self.tap("a")
        if not self.wait_screen(self.menu_exp(m, 0), "map A -> menucity_0",
                                90, snap=self.make_snap(m, menu_sel=0)):
            return False
        self.tap("down")
        if not self.wait_screen(self.menu_exp(m, 1), "city menu down -> 1",
                                60, snap=self.make_snap(m, menu_sel=1)):
            return False
        self.save_shot("menucity")
        self.tap("a")
        m.develop()
        if m.end_turn() != 0:
            self.fail("model: develop ended the game unexpectedly")
            return False
        if not self.wait_screen(self.map_exp(m),
                                "develop -> month %d map" % m.month, 200,
                                snap=self.make_snap(m)):
            return False

        # attack: menu 0 -> 1 -> 2 -> target list (weakest first)
        self.tap("a")
        if not self.wait_screen(self.menu_exp(m, 0), "map A -> menucity_0",
                                90, snap=self.make_snap(m, menu_sel=0)):
            return False
        self.tap("down")
        if not self.wait_screen(self.menu_exp(m, 1), "city menu down -> 1",
                                60, snap=self.make_snap(m, menu_sel=1)):
            return False
        self.tap("down")
        if not self.wait_screen(self.menu_exp(m, 2), "city menu down -> 2",
                                60, snap=self.make_snap(m, menu_sel=2)):
            return False
        self.tap("a")
        m.build_targets(m.sel_city)
        if m.target_count != 2:
            self.fail("model: expected 2 attack targets from 荊州, got %r"
                      % m.target_list)
            return False
        m.target_idx = 0
        m.target_city = m.target_list[0]
        snap_t = self.make_snap(m, menu_sel=2, target_count=m.target_count,
                                target_idx=0, target_city=m.target_city,
                                target_list=list(m.target_list))
        if not self.wait_screen(self.target_exp(m, m.target_city),
                                "target 0 (%d)" % m.target_city, 90,
                                snap=snap_t):
            return False
        self.save_shot("target")
        for key in ("down", "left", "up"):
            m.target_idx = (m.target_idx + 1) % m.target_count
            m.target_city = m.target_list[m.target_idx]
            self.tap(key)
            snap_t = self.make_snap(m, menu_sel=2,
                                    target_count=m.target_count,
                                    target_idx=m.target_idx,
                                    target_city=m.target_city,
                                    target_list=list(m.target_list))
            if not self.wait_screen(self.target_exp(m, m.target_city),
                                    "target %s -> idx %d" % (key, m.target_idx),
                                    60, snap=snap_t):
                return False
        # back to the weakest target and attack
        while m.target_idx != 0:
            m.target_idx = (m.target_idx + 1) % m.target_count
            m.target_city = m.target_list[m.target_idx]
            self.tap("right")
            snap_t = self.make_snap(m, menu_sel=2,
                                    target_count=m.target_count,
                                    target_idx=m.target_idx,
                                    target_city=m.target_city,
                                    target_list=list(m.target_list))
            if not self.wait_screen(self.target_exp(m, m.target_city),
                                    "target -> idx %d" % m.target_idx, 60,
                                    snap=snap_t):
                return False

        self.tap("a")
        src = m.sel_city
        dst = m.target_list[0]
        win = m.resolve(src, dst, m.ruler)
        m.last_remaining = m.troops[src]
        self.pending_remaining = m.last_remaining
        battle_label = "battle_%s (remaining %d)" % (
            "win" if win else "lose", m.last_remaining)
        if not self.wait_screen(self.battle_exp(win), battle_label, 90,
                                snap=self.make_snap(m, menu_sel=2,
                                                    last_remaining=m.last_remaining)):
            return False
        self.save_shot("battle_win" if win else "battle_lose")

        # acknowledge battle result -> month rollover -> map or game over
        self.tap("a")
        over = m.check_over()
        if over == 0:
            over = m.end_turn()
        if over == 0:
            if not self.wait_screen(self.map_exp(m),
                                    "battle A -> month %d map" % m.month,
                                    200, snap=self.make_snap(m)):
                return False
        else:
            frame = "msg_win" if over == 1 else "msg_lose"
            if not self.wait_screen(self.plain(frame),
                                    "battle A -> %s" % frame, 200,
                                    snap=self.make_snap(m)):
                return False
        return True

    # ------------------------------------------------------------------
    # 3. edge messages: no gold / no target, by patching gold and owners
    # ------------------------------------------------------------------
    def test_messages(self):
        print("  edge messages (no gold / no target) ...")
        m = Model()
        self.boot()
        if not self.enter_game(m, 1, (1, 0, 1)):
            return False
        # open city menu
        self.tap("a")
        if not self.wait_screen(self.menu_exp(m, 0), "map A -> menucity_0",
                                90, snap=self.make_snap(m, menu_sel=0)):
            return False
        # patch gold to 50 so recruit fails
        base = self.state_addr(self.make_snap(m))
        if base is None:
            self.fail("could not locate WRAM state for gold patch")
            return False
        self.p.memory[base + 32:base + 34] = list(struct.pack("<H", 50))
        m.gold[m.ruler] = 50
        # the menu is still on screen with the old gold; A triggers msg
        self.tap("a")
        if not self.wait_screen(self.plain("msg_no_gold"), "no gold message",
                                90, snap=self.make_snap(m, menu_sel=0)):
            return False
        self.save_shot("msg_no_gold")
        self.tap("a")
        if not self.wait_screen(self.menu_exp(m, 0), "no gold A -> menu_0",
                                90, snap=self.make_snap(m, menu_sel=0)):
            return False
        # restore gold to 300
        base = self.state_addr(self.make_snap(m, menu_sel=0))
        self.p.memory[base + 32:base + 34] = list(struct.pack("<H", 300))
        m.gold[m.ruler] = 300
        # move to develop (reloads menu with restored gold)
        self.tap("down")
        if not self.wait_screen(self.menu_exp(m, 1), "menu down -> 1",
                                90, snap=self.make_snap(m, menu_sel=1)):
            return False
        self.tap("up")
        if not self.wait_screen(self.menu_exp(m, 0), "menu up -> 0",
                                60, snap=self.make_snap(m, menu_sel=0)):
            return False
        # patch all neighbours of 荊州 to Liu Bei so "出征" has no target
        base = self.state_addr(self.make_snap(m, menu_sel=0))
        for city in (3, 5):
            self.p.memory[base + city] = m.ruler
            m.owner[city] = m.ruler
        self.tap("down")
        if not self.wait_screen(self.menu_exp(m, 1), "menu down -> 1 (patched)",
                                90, snap=self.make_snap(m, menu_sel=1)):
            return False
        self.tap("down")
        if not self.wait_screen(self.menu_exp(m, 2), "menu down -> 2 (patched)",
                                60, snap=self.make_snap(m, menu_sel=2)):
            return False
        self.tap("a")
        if not self.wait_screen(self.plain("msg_no_target"),
                                "no target message", 90,
                                snap=self.make_snap(m, menu_sel=2)):
            return False
        self.save_shot("msg_no_target")
        self.tap("a")
        if not self.wait_screen(self.menu_exp(m, 2),
                                "no target A -> menu_2", 90,
                                snap=self.make_snap(m, menu_sel=2)):
            return False
        return True

    # ------------------------------------------------------------------
    # 4. passive campaign: Liu Bei / hard, only pressing START each month
    # ------------------------------------------------------------------
    def test_lose(self):
        print("  last stand -> 大勢已去 -> title ...")
        m = Model()
        self.boot()
        if not self.enter_game(m, 2, (1, 0, 1)):
            return False
        # Set up a one-city last stand: Liu Bei keeps only 成都 with 100
        # troops; all other cities belong to Cao Cao.  Ending the month lets
        # the AI take the last city and triggers the defeat screen.
        base = self.state_addr(self.make_snap(m))
        if base is None:
            self.fail("could not locate WRAM state for last-stand setup")
            return False
        owners = [1, 1, 1, 1, 1, 1, 1, 0]
        self.p.memory[base:base + 8] = owners
        self.p.memory[base + 8 + 2 * 7:base + 8 + 2 * 8] = list(
            struct.pack("<H", 100))
        m.owner = list(owners)
        m.troops[7] = 100
        self.tap("start")
        over = m.end_turn()
        if over != 2:
            self.fail("model: last stand did not end in defeat (over=%r)"
                      % over)
            return False
        if not self.wait_screen(self.plain("msg_lose"),
                                "last stand -> msg_lose", 200,
                                snap=self.make_snap(m)):
            return False
        self.save_shot("msg_lose")
        self.tap("a")
        got = self.wait_either(["title_0", "title_1"],
                               "msg_lose A -> title", 150)
        return got is not None

    # ------------------------------------------------------------------
    # 5. auto demo (SELECT): full plan from title to 天下統一
    # ------------------------------------------------------------------
    def build_auto_plan(self, m):
        """Return [(label, Exp, snap)] mirroring the C auto policy."""
        plan = []
        plan.append(("menu_0", self.plain("menu_0"), None))
        plan.append(("diff_1", self.plain("diff_1"), None))
        plan.append(("quiz_0_0", self.plain("quiz_0_0"), None))
        plan.append(("quiz_1_0", self.plain("quiz_1_0"), None))
        plan.append(("quiz_2_0", self.plain("quiz_2_0"), None))
        plan.append(("result_2", self.plain("result_2"), None))
        m.start_new_game(2, 1)
        state = 6
        menu_city_sel = 0
        guard = 0
        while guard < 5000:
            guard += 1
            if state == 6:
                plan.append(("map", self.map_exp(m), self.make_snap(m)))
                m.sel_city = m.auto_pick_city()
                menu_city_sel = 0
                state = 7
            elif state == 7:
                plan.append(("menucity_%d" % menu_city_sel,
                             self.menu_exp(m, menu_city_sel),
                             self.make_snap(m, menu_sel=menu_city_sel)))
                choice = m.auto_choose_menu()
                menu_city_sel = choice
                if choice == 0:
                    if m.gold[m.ruler] < 100:
                        state = 9
                    else:
                        m.recruit()
                        over = m.end_turn()
                        state = {0: 6, 1: 11, 2: 12}[over]
                elif choice == 1:
                    if m.gold[m.ruler] < 100:
                        state = 9
                    else:
                        m.develop()
                        over = m.end_turn()
                        state = {0: 6, 1: 11, 2: 12}[over]
                else:
                    if m.target_count == 0:
                        state = 10
                    else:
                        m.target_idx = 0
                        m.target_city = m.target_list[0]
                        state = 8
            elif state == 8:
                tc = m.target_list[m.target_idx]
                plan.append(("target_%d" % tc, self.target_exp(m, tc),
                             self.make_snap(m, menu_sel=2,
                                            target_count=m.target_count,
                                            target_idx=m.target_idx,
                                            target_city=tc,
                                            target_list=list(m.target_list))))
                win = m.resolve(m.sel_city, tc, m.ruler)
                m.last_remaining = m.troops[m.sel_city]
                state = 13 if win else 14
            elif state in (13, 14):
                self.pending_remaining = m.last_remaining
                label = "battle_win" if state == 13 else "battle_lose"
                plan.append((label, self.battle_exp(state == 13),
                             self.make_snap(m, menu_sel=2,
                                            last_remaining=m.last_remaining)))
                over = m.check_over()
                if over:
                    state = 11 if over == 1 else 12
                else:
                    over = m.end_turn()
                    state = {0: 6, 1: 11, 2: 12}[over]
            elif state == 9:
                plan.append(("msg_no_gold", self.plain("msg_no_gold"),
                             self.make_snap(m)))
                state = 7
            elif state == 10:
                plan.append(("msg_no_target", self.plain("msg_no_target"),
                             self.make_snap(m)))
                state = 7
            elif state in (11, 12):
                label = "msg_win" if state == 11 else "msg_lose"
                plan.append((label, self.plain(label), self.make_snap(m)))
                break
        return plan

    def test_auto(self):
        print("  SELECT auto demo (Sun Quan / normal -> 天下統一) ...")
        m = Model()
        plan = self.build_auto_plan(m)
        if plan[-1][0] != "msg_win":
            self.fail("auto plan ended with %s instead of msg_win"
                      % plan[-1][0])
            return False
        # remove consecutive duplicate screens (not expected, but robust)
        dedup = []
        for entry in plan:
            if dedup and dedup[-1][1].sig() == entry[1].sig():
                dedup[-1] = entry
            else:
                dedup.append(entry)
        plan = dedup

        self.boot()
        if not self.wait_screen(self.plain("title_0"), "auto title_0", 120):
            return False
        self.tap("select", hold=3)

        pos = 0
        shot_labels = {"map": "auto_map", "battle_win": "auto_battle_win",
                       "battle_lose": "auto_battle_lose",
                       "msg_win": "msg_win", "msg_no_gold": "auto_no_gold",
                       "msg_no_target": "auto_no_target"}
        taken = set()
        ticks = 0
        sig_cache = {}
        while pos < len(plan) and ticks < 60000:
            self.p.tick()
            self.ticks_run += 1
            ticks += 1
            sig = self.actual_sig()
            label, exp, snap = plan[pos]
            if sig == exp.sig():
                self.checks += 1
                self.frames_checked += 1
                if snap is not None:
                    self.check_ram("auto %d:%s" % (pos, label), snap)
                if label in shot_labels and label not in taken:
                    taken.add(label)
                    self.save_shot(shot_labels[label])
                if label == "msg_win" or label == "msg_lose":
                    print("    reached %s after %d emulator frames, "
                          "%d screens" % (label, ticks, pos + 1))
                pos += 1
        if pos < len(plan):
            msg = ("FAIL auto: stopped at screen %d/%d (%s) after %d frames"
                   % (pos, len(plan), plan[pos][0], ticks))
            print("    " + msg)
            self.failures.append(msg)
            if self.shots_dir:
                self._write_png(os.path.join(self.shots_dir,
                                             "_FAIL_auto_stopped.png"),
                                self._grab_rgb())
            return False
        # auto continues: after msg_win it must return to the title
        got = self.wait_either(["title_0", "title_1"],
                               "auto msg_win -> title", 200)
        return got is not None

    # ------------------------------------------------------------------
    def fail(self, text):
        print("    FAIL " + text)
        self.failures.append(text)

    def make_contact_sheet(self):
        if not self.shots_dir or not self.shots:
            return
        scale = 3
        cols = 3
        w, h, label_h, pad = 160 * scale, 144 * scale, 20, 12
        tiles = []
        for name, rgb in self.shots:
            im = Image.fromarray(rgb, "RGB").resize((w, h), Image.NEAREST)
            tiles.append((name, im))
        rows = (len(tiles) + cols - 1) // cols
        sheet = Image.new("RGB", (cols * (w + pad) + pad,
                                  rows * (h + label_h + pad) + pad),
                          (24, 24, 24))
        draw = ImageDraw.Draw(sheet)
        for i, (name, im) in enumerate(tiles):
            cx = pad + (i % cols) * (w + pad)
            cy = pad + (i // cols) * (h + label_h + pad)
            draw.text((cx + 2, cy + 3), "%02d  %s" % (i + 1, name),
                      fill=(255, 255, 255))
            sheet.paste(im, (cx, cy + label_h))
        sheet.save(os.path.join(self.shots_dir, "contact_sheet.png"))

    def run(self):
        print("ROM: %s (%d bytes)" % (self.rom, os.path.getsize(self.rom)))
        t0 = time.time()
        self.test_ui()
        self.test_manual()
        self.test_messages()
        self.test_lose()
        self.test_auto()
        self.make_contact_sheet()
        if self.p is not None:
            self.p.stop()
        rom_abs = os.path.abspath(self.rom)
        root_abs = os.path.abspath(ROOT)
        rel = os.path.relpath(rom_abs, root_abs)
        if rel.startswith(".."):
            rel = rom_abs
        summary = {
            "rom": rel,
            "rom_bytes": os.path.getsize(self.rom),
            "frames_packed": self.assets.meta["n_frames"],
            "max_tiles_per_frame": self.assets.meta["max_tiles"],
            "screens_verified": self.checks,
            "exact_frames": self.frames_checked,
            "emulator_ticks": self.ticks_run,
            "failures": self.failures,
            "elapsed_seconds": round(time.time() - t0, 2),
            "shots": [name for name, _ in self.shots],
        }
        if self.shots_dir:
            with open(os.path.join(self.shots_dir, "verify_summary.json"),
                      "w", encoding="utf-8") as fh:
                json.dump(summary, fh, ensure_ascii=False, indent=1)
        print("screens=%d exact_frames=%d failures=%d time=%.1fs"
              % (self.checks, self.frames_checked, len(self.failures),
                 summary["elapsed_seconds"]))
        if self.failures:
            for f in self.failures:
                print("  - " + f)
            raise SystemExit(1)
        print("ALL GAME BOY CHECKS PASSED")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--rom", default=DEFAULT_ROM)
    ap.add_argument("--shots-dir", default=None)
    args = ap.parse_args()
    Verifier(args.rom, args.shots_dir).run()


if __name__ == "__main__":
    main()
