# 三國志 GAME BOY DEMO — threecontry001

以經典三國題材自製的 **Game Boy (DMG)** 策略遊戲 DEMO，分支 `Gameboy`。
ROM `threecontry001.gb` 以 **GBDK-2020**（C + SDCC）編譯，MBC5、512 KB、160×144 四色，
所有畫面皆由程式化像素美術＋OFL 點陣字型在建置時預先渲染，**不使用任何原 NES ROM 的程式或美術**。

> 本作是受經典 NES 三國志遊戲啟發的**原創同人致敬 DEMO**，與原作品權利人無關。

## 線上遊玩（GitHub Pages）

**https://yl01inve.github.io/threecontry001/**

- 頁面使用自帶的 [WasmBoy](https://github.com/torch2424/wasmBoy) 單檔模擬器（`docs/wasmboy.wasm.umd.js`）直接執行 `docs/threecontry001.gb`。
- 支援鍵盤、實體遊戲手把（Gamepad API）、手機虛擬按鍵、全螢幕、重新開始，以及 IndexedDB 存檔／讀檔。
- 開機預設 **手動操作**；按 `SELECT`（或頁面上的「CPU 自動演示」按鈕）可切換 CPU 自動遊玩（孫權／中級劇本；
  在約 55 回合、遊戲內 194 年 6 月完成天下統一），按其他鍵即可接手。

![三國志 Game Boy DEMO 遊戲畫面](verify/gb/contact_sheet.png)

## 遊戲內容

- **英雄性格測驗**：三題選擇題，依分數推薦主公（劉備／曹操／孫權），結果畫面可用方向鍵改選。
- **難度**：初級（AI 攻擊門檻 135%、城池上限 4500 兵、玩家起始金 +200）、
  中級（120%、5500 兵）、上級（105%、6500 兵、AI 每月金 +20、玩家起始金 −100）。
- **地圖與八座城池**：北平、鄴城、長安、洛陽、徐州、建業、荊州、成都，以鄰接圖連結；
  每座城有兵力、防禦（開發度）與勢力旗幟（劉／曹／孫／無主）。
- **城市指令**（每執行一次即結束該月回合）：
  - **徵兵**：花費 100 金，兵力 +1000（上限 9999）。
  - **開發**：花費 100 金，防禦 +10（上限 100）。
  - **出征**：攻擊相鄰敵城；目標依防禦力由弱到強排序，可用方向鍵切換。
- **戰鬥**：`有效防禦 = 兵力 + 兵力 × 防禦 ÷ 200`；雙方各有 ±10% 隨機浮動。
  - 勝：佔領該城、防禦減半（最低 10），佔領守軍依剩餘兵力配置。
  - 敗：攻方損失一半兵力（最低保留 100），守方損失攻方損失的一半。
- **主公親征（玩家加成）**：玩家攻擊力 **+35%**、戰損係數 **1/3**（AI 為 1/2）、
  佔領後守軍為剩餘兵力的 **1/2**（AI 為 1/4），讓八城爭霸能在數十回合內分出勝負。
- **每月結算**：玩家與 AI 收入依城池數與開發總和計算，AI 依難度門檻出兵或徵兵。
- **勝負**：佔領全部 8 城 →「天下統一」；失去所有城池 →「大勢已去」。
- **CPU 自動演示**（`SELECT`）：在標題、選單、難度、測驗、結果、地圖與城市指令各畫面自動決策，
  依「可攻打就打、否則有錢就徵兵、否則開發」的策略遊玩；按任一非 SELECT 鍵可取消。

### 操作

| 按鍵 | 功能 | 網頁鍵盤 | 手把（標準對應） |
|---|---|---|---|
| 方向鍵 | 移動／選擇／切換目標 | 方向鍵 | 方向鍵／左搖桿 |
| A | 確認／進入城市指令 | `X` | A（下方） |
| B | 取消／返回 | `Z` | B（右方） |
| START | 結束回合（地圖）／確認 | `Enter` | START |
| SELECT | 切換 CPU 自動演示 | `Shift` | SELECT |

## 技術規格

- **平台**：Game Boy DMG（160×144，4 灰階，LCDC `0x91`，BGP `0xE4`）。
- **卡帶**：MBC5 + RAM + battery（`-Wl-yt0x19`），512 KB ROM，標題 `THREECNTRY001`。
- **畫面**：66 張預先渲染 frame（標題 2、選單 2、說明 1、難度 3、測驗 6、結果 3、
  地圖 32（8 城 × 4 勢力）、城市指令 3、出征目標 8、戰鬥結果 2、訊息 4）。
  每張 frame 以 tile clustering 壓到 **≤ 220 個唯一 8×8 2bpp tile**（實際最大 215），
  打包成 196,608 bytes 的資料 blob，存於 MBC5 bank 8 起共 12 個 bank。
- **動態疊層**：固定 VRAM tile 220–253（數字 0–9 各 2 tiles、勢力旗 4、游標 1、深／淺空白）。
  執行時在 VBlank 以預先算好位址的佇列一次寫入 BG map（≤ 32 格，約 160 cycles／格），
  顯示 HUD（年／月／金／城數）、各城旗幟、游標、城市兵力／防禦與戰鬥殘兵。
- **字型**：Fusion Pixel 12px Monospaced 繁體中文（SIL OFL 1.1，`gameboy/font/`）。
- **RNG**：16-bit xorshift（`0xACE1 ^ (主公 << 5) ^ 難度`），與模擬器逐步一致。

## 建置

需求：**GBDK-2020 4.6.0**（預設 `/opt/gbdk`，可用 `GBDK_HOME` 指定）、Python 3（`numpy`、`Pillow`）；
驗證另需 `pyboy`。

```sh
cd gameboy
make              # 產生 gameboy/build/threecontry001.gb 與根目錄 threecontry001.gb
make verify       # 無頭 PyBoy 驗證，輸出 verify/gb/ 截圖與 summary
make web          # 更新 docs/（index.html、WasmBoy、ROM、預覽圖）
```

或直接執行：

```sh
python3 gameboy/tools/build_gb.py
python3 gameboy/tools/verify_gb.py --shots-dir verify/gb
```

`build_gb.py` 會重新渲染 66 張 frame（輸出預覽至 `verify/gb/frames/`）、產生 `gameboy/build/gen/` 下的
`gb_assets.h`、`reserved.c` 與 `bank_*.c`，最後呼叫 GBDK `lcc` 編譯並複製 ROM 到根目錄；
`--no-compile` 只產生資料與預覽。編譯需要 GBDK `lcc` 與專案內含的 C 原始碼，`gameboy/build/` 不進版控。

## 驗證

`gameboy/tools/verify_gb.py` 以 PyBoy 無頭執行 ROM，並用一份獨立的 Python 規則模型
（RNG、戰鬥、AI、收入、佔領與勝負）逐步對照 **VRAM 與 WRAM**：

- **畫面比對**：可見 20×18 BG map ＋ map 內每個 tile 的 2bpp 資料（含動態 tile 220–253）逐位元組相同。
- **RAM 比對**：在 WRAM 中定位遊戲狀態，核對兵力、防禦、金、勢力、主公、難度、年月、選取城市、RNG。
- **涵蓋流程**：標題閃爍／選單切換／操作說明／難度切換／測驗上下題與結果改選；
  劉備中級手動流程（地圖移動、城市指令選單、徵兵、開發、出征目標切換、戰鬥勝利與月份結算）；
  無金／無目標訊息（以測試腳本設定狀態觸發）；最後一城失守 →「大勢已去」→ 回標題；
  `SELECT` 自動演示由標題到「天下統一」（孫權中級，201 個畫面全部吻合、10330 幀），再回標題。

目前結果：**317 個畫面比對全部通過**（`verify/gb/verify_summary.json`），截圖見
`verify/gb/contact_sheet.png` 與 `verify/gb/01_title.png` … `17_msg_win.png`。

## 專案結構

```
threecontry001.gb         最新建置的 Game Boy ROM（512 KB，與 docs/ 內相同）
gameboy/
  src/main.c              遊戲邏輯、狀態機、VRAM 佇列疊層、自動演示（GBDK C）
  tools/build_gb.py       像素美術、BDF 字型渲染、66 張 frame、tile packing、ROM 編譯
  tools/verify_gb.py      PyBoy 驗證腳本（VRAM＋WRAM 規則模型）
  web/index.html          網頁 DEMO 原始碼（WasmBoy、手把、存讀檔、虛擬按鍵）
  font/                   Fusion Pixel 12px 繁體中文 BDF（OFL）
  Makefile                make / make verify / make web
  build/                  建置輸出（版控忽略，可重建）
docs/                     GitHub Pages 靜態網站（index.html、ROM、WasmBoy、cover.png）
verify/gb/                驗證截圖、contact_sheet、summary、66 張 frame 預覽
.github/workflows/        GitHub Pages 部署 workflow（main / Gameboy）
```

## 說明與致謝

- ROM 中的所有畫面、肖像、地圖、旗幟與 UI 皆由 `gameboy/tools/build_gb.py` 以程式繪製，
  文字使用 [Fusion Pixel Font](https://github.com/TakWolf/fusion-pixel-font)（SIL OFL 1.1）。
- 網頁模擬器 [WasmBoy](https://github.com/torch2424/wasmBoy)（GPL-3.0-or-later），
  授權檔見 `gameboy/web/wasmboy-LICENSE.txt`。
- 遊戲靈感來自 1989 年 NES 版《三國志》；本專案**不包含**任何原始 NES ROM、圖像或音樂資料，
  為獨立製作之同人致敬技術展示。
