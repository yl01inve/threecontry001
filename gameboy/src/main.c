/* main.c -- Game Boy (DMG) demo threecontry001.
 *
 * An original-asset, 160x144 4-shade strategy demo inspired by the classic
 * NES Three Kingdoms game.  All screens are pre-rendered by
 * gameboy/tools/build_gb.py into <= 220 unique 8x8 tiles and stored in MBC5
 * banks 8+.  The runtime loads a frame, then draws dynamic digits (HUD /
 * city stats), city owner flags and the selection cursor on top using fixed
 * VRAM tile slots 220..253.
 *
 * Flow: title -> menu -> difficulty -> 3-question hero quiz -> ruler result
 *       -> map / city command -> recruit / develop / attack -> monthly AI
 *       phase -> victory or defeat.
 *
 * Controls: D-pad move/select, A confirm, B cancel, START end turn,
 *           SELECT toggle automatic CPU demo (any other key cancels it).
 */
#include <gbdk/platform.h>
#include <stdint.h>
#include <string.h>
#include "gb_assets.h"

#define LCDC_VAL (LCDCF_ON | LCDCF_BGON | LCDCF_BG8000)

/* ---- blob access -------------------------------------------------------- */
static uint32_t table_off;

static uint8_t blob_read8(uint32_t off)
{
    uint8_t bank = (uint8_t)(DATA_BASE_BANK + (off >> 14));
    SWITCH_ROM_MBC5(bank);
    return *((volatile const uint8_t *)(0x4000u + (uint16_t)(off & 0x3FFFu)));
}

static uint32_t blob_read32(uint32_t off)
{
    uint32_t v;
    v = (uint32_t)blob_read8(off);
    v |= ((uint32_t)blob_read8(off + 1u) << 8);
    v |= ((uint32_t)blob_read8(off + 2u) << 16);
    v |= ((uint32_t)blob_read8(off + 3u) << 24);
    return v;
}

static void copy_rom_to_ram(uint32_t off, void *dstv, uint16_t len)
{
    volatile uint8_t *dst = (volatile uint8_t *)dstv;
    while (len) {
        uint8_t bank = (uint8_t)(DATA_BASE_BANK + (off >> 14));
        uint16_t inb = (uint16_t)(off & 0x3FFFu);
        uint16_t avail = (uint16_t)(0x4000u - inb);
        if (avail > len) avail = len;
        SWITCH_ROM_MBC5(bank);
        memcpy((void *)dst, (const void *)(0x4000u + inb), avail);
        off += avail;
        dst += avail;
        len -= avail;
    }
}

static void copy_rom_to_vram(uint32_t off, uint16_t vaddr, uint16_t len)
{
    copy_rom_to_ram(off, (void *)vaddr, len);
}

/* ---- VRAM helpers ------------------------------------------------------- */
static void lcd_on(void)
{
    BGP_REG = 0xE4u;
    LCDC_REG = LCDC_VAL;
}

/* Wait for the start of VBlank (LY 144) so VRAM/BG-map writes are safe.
 * (GBDK's wait_vbl_done() returns at the END of VBlank.) */
static void vram_wait(void)
{
    while (LY_REG >= 144u) ;
    while (LY_REG < 144u) ;
}

static void load_frame(uint8_t id)
{
    uint32_t off = blob_read32(table_off + (uint32_t)id * 4u);
    uint16_t nt;
    nt = (uint16_t)blob_read8(off) | ((uint16_t)blob_read8(off + 1u) << 8);
    LCDC_REG = 0x00u;
    copy_rom_to_vram(off + 2u, 0x9800u, 576u);
    copy_rom_to_vram(off + 2u + 576u, 0x8000u, (uint16_t)(nt * 16u));
    lcd_on();
    wait_vbl_done();
}

/* ---- deferred BG-map overlay queue --------------------------------------
 * Numbers are formatted (slow div/mod) while the LCD runs, then all BG map
 * writes are queued and committed in one go right after VBlank starts.
 * That keeps every write inside the ~10-scanline VBlank window. */
#define MAX_Q_CELLS 32
static uint16_t q_addr[MAX_Q_CELLS];   /* precomputed BG map address */
static uint8_t q_tile[MAX_Q_CELLS];
static uint8_t q_n;

static void q_cell(uint8_t col, uint8_t row, uint8_t tile)
{
    if (q_n < MAX_Q_CELLS) {
        q_addr[q_n] = (uint16_t)(0x9800u +
                                 (uint16_t)(uint8_t)(row) * 32u +
                                 (uint8_t)(col));
        q_tile[q_n] = tile;
        q_n++;
    }
}

static void q_digit(uint8_t col, uint8_t row, uint8_t digit)
{
    uint8_t base = (uint8_t)(TILE_DIGIT0 + digit * 2u);
    q_cell(col, row, base);
    q_cell(col, row + 1u, (uint8_t)(base + 1u));
}

static void q_blank(uint8_t col, uint8_t row)
{
    q_cell(col, row, TILE_BLANK_DARK);
    q_cell(col, row + 1u, TILE_BLANK_DARK);
}

static void q_number(uint16_t value, uint8_t ndigits,
                     const uint8_t *cols, uint8_t row)
{
    uint8_t i;
    uint16_t v = value;
    for (i = 0; i < ndigits; i++) {
        uint8_t idx = (uint8_t)(ndigits - 1u - i);
        uint8_t d = (uint8_t)(v % 10u);
        v /= 10u;
        if (i > 0u && v == 0u && d == 0u) {
            q_blank(cols[idx], row);
        } else {
            q_digit(cols[idx], row, d);
        }
    }
}

static void commit_cells(void)
{
    uint8_t i;
    volatile uint8_t *dst;
    vram_wait();
    /* Tight loop: all queued cells (<= 32) must land inside one VBlank
     * (4560 T-cycles).  Addresses were computed while the LCD was running. */
    for (i = 0; i < q_n; i++) {
        dst = (volatile uint8_t *)q_addr[i];
        *dst = q_tile[i];
    }
    q_n = 0u;
}

static const uint8_t hud_year_cols[3] = {0, 1, 2};
static const uint8_t hud_month_cols[2] = {5, 6};
static const uint8_t hud_gold_cols[4] = {11, 12, 13, 14};
static const uint8_t hud_city_cols[1] = {17};
static const uint8_t city_troop_cols[4] = {2, 3, 4, 5};
static const uint8_t city_dev_cols[3] = {9, 10, 11};
static const uint8_t result_cols[4] = {4, 5, 6, 7};

/* ---- city geometry (generated into gb_assets.h) ------------------------ */
static const uint8_t city_flag_x[8] = {
    CITY0_FLAG_X, CITY1_FLAG_X, CITY2_FLAG_X, CITY3_FLAG_X,
    CITY4_FLAG_X, CITY5_FLAG_X, CITY6_FLAG_X, CITY7_FLAG_X
};
static const uint8_t city_flag_y[8] = {
    CITY0_FLAG_Y, CITY1_FLAG_Y, CITY2_FLAG_Y, CITY3_FLAG_Y,
    CITY4_FLAG_Y, CITY5_FLAG_Y, CITY6_FLAG_Y, CITY7_FLAG_Y
};
static const uint8_t city_cur_x[8] = {
    CITY0_CUR_X, CITY1_CUR_X, CITY2_CUR_X, CITY3_CUR_X,
    CITY4_CUR_X, CITY5_CUR_X, CITY6_CUR_X, CITY7_CUR_X
};
static const uint8_t city_cur_y[8] = {
    CITY0_CUR_Y, CITY1_CUR_Y, CITY2_CUR_Y, CITY3_CUR_Y,
    CITY4_CUR_Y, CITY5_CUR_Y, CITY6_CUR_Y, CITY7_CUR_Y
};

/* ---- game data ---------------------------------------------------------- */
static const uint8_t city_adj[8] = {
    0x02u, 0x19u, 0x88u, 0x56u, 0x2Au, 0x50u, 0xA8u, 0x44u
};
static const uint8_t init_owner[8] = {1, 1, 1, 1, 2, 2, 0, 0};
static const uint16_t init_troops[8] = {
    3000, 4000, 3500, 4500, 3000, 4500, 5000, 3500
};
static const uint8_t init_dev[8] = {30, 40, 35, 50, 35, 40, 30, 25};
static const uint16_t init_gold[3] = {300, 800, 400};
static const uint8_t start_city[3] = {6, 3, 5};

/* ---- runtime state ------------------------------------------------------ */
static uint8_t owner[8];
static uint16_t troops[8];
static uint8_t dev[8];
static uint16_t gold[3];

static uint8_t ruler;
static uint8_t diff;
static uint16_t year;
static uint8_t month;
static uint8_t sel_city;
static uint8_t menu_city_sel;
static uint8_t target_list[8];
static uint8_t target_count;
static uint8_t target_idx;
static uint8_t target_city;
static uint8_t cursor_city;
static uint8_t quiz_q;
static uint8_t quiz_sel;
static uint8_t quiz_ans[3];
static uint16_t last_remaining;
static uint16_t rng_state;
static uint8_t auto_mode;

/* ---- RNG ---------------------------------------------------------------- */
static uint8_t rng_byte(void)
{
    uint16_t x = rng_state;
    x ^= (uint16_t)(x << 7);
    x ^= (uint16_t)(x >> 9);
    x ^= (uint16_t)(x << 8);
    rng_state = x;
    return (uint8_t)x;
}

static uint8_t rng_range(uint8_t n)
{
    return (uint8_t)(rng_byte() % n);
}

/* ---- helpers ------------------------------------------------------------ */
static uint8_t count_owned(uint8_t f)
{
    uint8_t i, n = 0;
    for (i = 0; i < 8; i++) if (owner[i] == f) n++;
    return n;
}

static uint16_t dev_sum(uint8_t f)
{
    uint8_t i;
    uint16_t s = 0;
    for (i = 0; i < 8; i++) if (owner[i] == f) s += dev[i];
    return s;
}

static void start_new_game(uint8_t r)
{
    uint8_t i;
    ruler = r;
    for (i = 0; i < 8; i++) {
        owner[i] = init_owner[i];
        troops[i] = init_troops[i];
        dev[i] = init_dev[i];
    }
    for (i = 0; i < 3; i++) gold[i] = init_gold[i];
    if (diff == 0u) gold[r] += 200u;
    if (diff == 2u) gold[r] -= 100u;
    year = 190u;
    month = 1u;
    sel_city = start_city[r];
    cursor_city = 0xFFu;
    rng_state = (uint16_t)(0xACE1u ^ ((uint16_t)r << 5) ^ (uint16_t)diff);
}


static void draw_hud_digits(void)
{
    q_number(year, 3, hud_year_cols, 0);
    q_number(month, 2, hud_month_cols, 0);
    q_number(gold[ruler], 4, hud_gold_cols, 0);
    q_number((uint16_t)count_owned(ruler), 1, hud_city_cols, 0);
    commit_cells();
}

static void draw_flags(void)
{
    uint8_t i;
    for (i = 0; i < 8; i++) {
        q_cell(city_flag_x[i], city_flag_y[i],
               (uint8_t)(TILE_FLAG_BASE + owner[i]));
    }
    commit_cells();
}

static void draw_city_digits(uint8_t city)
{
    q_number(troops[city], 4, city_troop_cols, BOTTOM_ROW);
    q_number(dev[city], 3, city_dev_cols, BOTTOM_ROW);
    commit_cells();
}

static void draw_cursor_at(uint8_t city)
{
    q_cell(city_cur_x[city], city_cur_y[city], TILE_CURSOR);
    commit_cells();
    cursor_city = city;
}

static void move_cursor(uint8_t new_city)
{
    if (new_city == cursor_city) return;
    if (cursor_city < 8u) {
        q_cell(city_cur_x[cursor_city], city_cur_y[cursor_city],
               TILE_BLANK_LIGHT);
    }
    q_cell(city_cur_x[new_city], city_cur_y[new_city], TILE_CURSOR);
    commit_cells();
    cursor_city = new_city;
}

static uint8_t count_enemy_neighbors(uint8_t city)
{
    uint8_t i, n = 0;
    for (i = 0; i < 8; i++) {
        if ((city_adj[city] & (1u << i)) && owner[i] != ruler) n++;
    }
    return n;
}

static uint16_t def_power(uint8_t city)
{
    uint16_t d = troops[city];
    return (uint16_t)(d + (uint16_t)(((uint32_t)d * dev[city]) / 200u));
}

/* Targets are ordered weakest-first so the default cursor sits on the
 * easiest city to take (and the auto demo picks it up automatically). */
static void build_targets(uint8_t city)
{
    uint8_t i, j, n = 0, tmp;
    uint16_t d, dt;
    for (i = 0; i < 8; i++) {
        if ((city_adj[city] & (1u << i)) && owner[i] != ruler) {
            target_list[n++] = i;
        }
    }
    for (i = 1; i < n; i++) {
        tmp = target_list[i];
        dt = def_power(tmp);
        j = i;
        while (j > 0) {
            d = def_power(target_list[j - 1u]);
            if (d <= dt) break;
            target_list[j] = target_list[j - 1u];
            j--;
        }
        target_list[j] = tmp;
    }
    target_count = n;
}

/* ---- screen presentation ------------------------------------------------ */
static void show_map_screen(void)
{
    uint8_t id = (uint8_t)(FRAME_MAP_BASE + sel_city * 4u + owner[sel_city]);
    load_frame(id);
    draw_hud_digits();
    draw_flags();
    draw_cursor_at(sel_city);
    draw_city_digits(sel_city);
}

static void show_city_menu_screen(void)
{
    load_frame((uint8_t)(FRAME_MENU_CITY_BASE + menu_city_sel));
    draw_hud_digits();
    draw_flags();
    draw_cursor_at(sel_city);
}

static void show_target_screen(void)
{
    target_city = target_list[target_idx];
    load_frame((uint8_t)(FRAME_TARGET_BASE + target_city));
    draw_hud_digits();
    draw_flags();
    draw_cursor_at(target_city);
    draw_city_digits(target_city);
}

static void show_battle_screen(uint8_t win)
{
    load_frame(win ? FRAME_BATTLE_WIN : FRAME_BATTLE_LOSE);
    q_number(last_remaining, 4, result_cols, BOTTOM_ROW);
    commit_cells();
}

/* ---- input -------------------------------------------------------------- */
static uint8_t prev_keys;

static uint8_t read_pressed(void)
{
    uint8_t keys, pressed;
    wait_vbl_done();
    keys = joypad();
    pressed = (uint8_t)(keys & (uint8_t)(~prev_keys));
    prev_keys = keys;
    if (pressed & J_SELECT) {
        auto_mode ^= 1u;
        pressed &= (uint8_t)(~J_SELECT);
    } else if (pressed) {
        auto_mode = 0u;
    }
    return pressed;
}

/* ---- battle ------------------------------------------------------------- */
/* Player units fight with the ruler's hero bonus: +35% attack power,
 * lighter losses (1/3 instead of 1/2) and twice the occupation garrison. */
static uint16_t player_attack_power(uint16_t a)
{
    return (uint16_t)(((uint32_t)a * 135u) / 100u);
}

static uint8_t resolve_battle(uint8_t src, uint8_t dst, uint8_t attacker)
{
    uint16_t A = troops[src];
    uint16_t D = troops[dst];
    uint16_t V = dev[dst];
    uint16_t def_eff;
    uint16_t atk_eff;
    uint16_t loss, rem, garrison;
    uint8_t r1, r2, win, is_player;
    uint32_t ap, dp;

    def_eff = (uint16_t)(D + (uint16_t)(((uint32_t)D * V) / 200u));
    r1 = rng_range(21u);
    r2 = rng_range(21u);
    is_player = (uint8_t)(attacker == ruler);
    atk_eff = is_player ? player_attack_power(A) : A;
    ap = (uint32_t)atk_eff * (uint32_t)(100u + r1);
    dp = (uint32_t)def_eff * (uint32_t)(100u + r2);
    win = (uint8_t)(ap > dp);
    if (win) {
        loss = (uint16_t)(def_eff / (is_player ? 3u : 2u));
        if (loss >= A) loss = (A > 100u) ? (uint16_t)(A - 100u) : 0u;
        rem = (uint16_t)(A - loss);
        garrison = (uint16_t)(rem / (is_player ? 2u : 4u));
        if (garrison < 200u) garrison = 200u;
        troops[src] = rem;
        troops[dst] = garrison;
        dev[dst] = (uint8_t)(dev[dst] / 2u);
        if (dev[dst] < 10u) dev[dst] = 10u;
        owner[dst] = attacker;
    } else {
        loss = (uint16_t)(A / 2u);
        rem = (uint16_t)(A - loss);
        if (rem < 100u) rem = 100u;
        troops[src] = rem;
        loss = (uint16_t)(loss / 2u);
        if (loss >= troops[dst]) {
            troops[dst] = 100u;
        } else {
            troops[dst] = (uint16_t)(troops[dst] - loss);
            if (troops[dst] < 100u) troops[dst] = 100u;
        }
    }
    return win;
}

static void ai_phase(void)
{
    uint8_t f, c, t, best_src, best_dst;
    uint16_t threshold, cap;
    uint32_t best_margin;
    threshold = (diff == 0u) ? 135u : ((diff == 1u) ? 120u : 105u);
    cap = (diff == 0u) ? 4500u : ((diff == 1u) ? 5500u : 6500u);
    for (f = 0; f < 3; f++) {
        if (f == ruler) continue;
        gold[f] += (uint16_t)(30u + 20u * count_owned(f) + dev_sum(f) / 25u);
        if (diff == 2u) gold[f] += 20u;
        if (gold[f] > 9999u) gold[f] = 9999u;
        best_src = 0xFFu;
        best_dst = 0xFFu;
        best_margin = 0u;
        for (c = 0; c < 8; c++) {
            if (owner[c] != f) continue;
            for (t = 0; t < 8; t++) {
                if (!(city_adj[c] & (1u << t))) continue;
                if (owner[t] == f) continue;
                {
                    uint32_t atk = (uint32_t)troops[c] * 100u;
                    uint32_t def = (uint32_t)def_power(t) * threshold;
                    if (atk > def) {
                        uint32_t margin = atk - def;
                        if (best_src == 0xFFu || margin > best_margin) {
                            best_src = c;
                            best_dst = t;
                            best_margin = margin;
                        }
                    }
                }
            }
        }
        if (best_src != 0xFFu) {
            resolve_battle(best_src, best_dst, f);
        } else if (gold[f] >= 100u) {
            uint8_t weak = 0xFFu;
            uint16_t weak_t = 0xFFFFu;
            for (c = 0; c < 8; c++) {
                if (owner[c] != f) continue;
                if (troops[c] >= cap) continue;
                if (troops[c] < weak_t) {
                    weak_t = troops[c];
                    weak = c;
                }
            }
            if (weak != 0xFFu) {
                uint16_t nt = (uint16_t)(troops[weak] + 1000u);
                if (nt > cap) nt = cap;
                troops[weak] = nt;
                gold[f] -= 100u;
            }
        }
    }
}

static void next_month(void)
{
    month++;
    if (month > 12u) {
        month = 1u;
        year++;
        if (year > 999u) year = 999u;
    }
}

static uint8_t check_game_over(void)
{
    uint8_t pc = count_owned(ruler);
    if (pc == 0u) return 2u;  /* lose */
    if (pc == 8u) return 1u;  /* win */
    return 0u;
}

static void end_player_turn(void)
{
    uint8_t i;
    ai_phase();
    gold[ruler] += (uint16_t)(40u + 25u * count_owned(ruler) +
                              dev_sum(ruler) / 20u);
    if (gold[ruler] > 9999u) gold[ruler] = 9999u;
    next_month();
    /* if selected city was lost, move selection to another owned city */
    if (owner[sel_city] != ruler) {
        for (i = 0; i < 8; i++) {
            uint8_t idx = (uint8_t)((sel_city + i) & 7u);
            if (owner[idx] == ruler) {
                sel_city = idx;
                break;
            }
        }
    }
}

/* ---- auto-demo helpers -------------------------------------------------- */
static uint8_t auto_pick_city(void)
{
    uint8_t i, best = 0xFFu;
    uint16_t best_t = 0;
    for (i = 0; i < 8; i++) {
        if (owner[i] != ruler) continue;
        if (count_enemy_neighbors(i) == 0u) continue;
        if (best == 0xFFu || troops[i] > best_t) {
            best = i;
            best_t = troops[i];
        }
    }
    if (best == 0xFFu) {
        for (i = 0; i < 8; i++) {
            if (owner[i] == ruler) { best = i; break; }
        }
    }
    return best;
}

static uint8_t auto_choose_menu(void)
{
    uint8_t i;
    build_targets(sel_city);
    if (target_count > 0u) {
        uint16_t atk = player_attack_power(troops[sel_city]);
        for (i = 0; i < target_count; i++) {
            uint16_t need = def_power(target_list[i]);
            need = (uint16_t)(need + need / 4u);
            if (atk >= need) return 2u;
        }
    }
    if (gold[ruler] >= 100u) return 0u;
    if (target_count > 0u) return 2u;
    return 1u;
}

/* ---- main --------------------------------------------------------------- */
void main(void)
{
    uint8_t i, p, state, t, win, over;
    uint8_t menu_sel_l, diff_sel, result_sel, recommend;
    uint8_t quiz_scores[3];

    LCDC_REG = 0x00u;
    SCX_REG = 0u;
    SCY_REG = 0u;
    WX_REG = 0u;
    WY_REG = 0u;
    BGP_REG = 0xE4u;

    /* load reserved tiles 220..253 */
    {
        uint16_t n;
        const uint8_t *src = reserved_tiles;
        volatile uint8_t *dst = (volatile uint8_t *)(0x8000u +
                                                     TILE_DIGIT0 * 16u);
        for (n = 0; n < (uint16_t)(N_RESERVED_TILES * 16); n++) {
            dst[n] = src[n];
        }
    }
    table_off = blob_read8(8u) | ((uint32_t)blob_read8(9u) << 8) |
                ((uint32_t)blob_read8(10u) << 16) |
                ((uint32_t)blob_read8(11u) << 24);

    lcd_on();
    wait_vbl_done();

    auto_mode = 0u;
    prev_keys = 0u;
    state = 0u; /* title */
    menu_sel_l = 0u;
    diff_sel = 1u;
    result_sel = 0u;
    quiz_q = 0u;
    quiz_scores[0] = quiz_scores[1] = quiz_scores[2] = 0u;

    for (;;) {
        /* ---------------- title ---------------- */
        if (state == 0u) {
            uint8_t blink = 0u;
            load_frame(FRAME_TITLE_0);
            t = 0u;
            i = 0u;
            for (;;) {
                p = read_pressed();
                if (p & (J_START | J_A)) {
                    menu_sel_l = 0u;
                    state = 1u;
                    break;
                }
                if (auto_mode) {
                    t++;
                    if (t > 60u) {
                        menu_sel_l = 0u;
                        state = 1u;
                        break;
                    }
                } else {
                    t = 0u;
                }
                if (++i >= 28u) {
                    i = 0u;
                    blink ^= 1u;
                    load_frame((uint8_t)(FRAME_TITLE_0 + blink));
                }
            }
            continue;
        }

        /* ---------------- main menu ---------------- */
        if (state == 1u) {
            load_frame((uint8_t)(FRAME_MENU_0 + menu_sel_l));
            t = 0u;
            for (;;) {
                p = read_pressed();
                if (p & (J_UP | J_DOWN | J_LEFT | J_RIGHT)) {
                    menu_sel_l ^= 1u;
                    load_frame((uint8_t)(FRAME_MENU_0 + menu_sel_l));
                    t = 0u;
                    continue;
                }
                if (p & (J_A | J_START)) {
                    if (menu_sel_l == 0u) {
                        diff_sel = 1u;
                        state = 2u;
                    } else {
                        state = 3u;
                    }
                    break;
                }
                if (p & J_B) {
                    state = 0u;
                    break;
                }
                if (auto_mode) {
                    t++;
                    if (t > 40u) {
                        menu_sel_l = 0u;
                        diff_sel = 1u;
                        state = 2u;
                        break;
                    }
                } else t = 0u;
            }
            continue;
        }

        /* ---------------- help ---------------- */
        if (state == 3u) {
            load_frame(FRAME_HELP);
            t = 0u;
            for (;;) {
                p = read_pressed();
                if (p & (J_A | J_B | J_START)) {
                    menu_sel_l = 1u;
                    state = 1u;
                    break;
                }
                if (auto_mode) {
                    t++;
                    if (t > 90u) {
                        menu_sel_l = 1u;
                        state = 1u;
                        break;
                    }
                } else t = 0u;
            }
            continue;
        }

        /* ---------------- difficulty ---------------- */
        if (state == 2u) {
            load_frame((uint8_t)(FRAME_DIFF_BASE + diff_sel));
            t = 0u;
            for (;;) {
                p = read_pressed();
                if (p & (J_UP | J_LEFT)) {
                    if (diff_sel > 0u) diff_sel--;
                    load_frame((uint8_t)(FRAME_DIFF_BASE + diff_sel));
                    t = 0u;
                    continue;
                }
                if (p & (J_DOWN | J_RIGHT)) {
                    if (diff_sel < 2u) diff_sel++;
                    load_frame((uint8_t)(FRAME_DIFF_BASE + diff_sel));
                    t = 0u;
                    continue;
                }
                if (p & (J_A | J_START)) {
                    diff = diff_sel;
                    quiz_q = 0u;
                    quiz_sel = 0u;
                    state = 4u;
                    break;
                }
                if (p & J_B) {
                    state = 1u;
                    break;
                }
                if (auto_mode) {
                    t++;
                    if (t > 45u) {
                        diff_sel = 1u;
                        diff = diff_sel;
                        quiz_q = 0u;
                        quiz_sel = 0u;
                        state = 4u;
                        break;
                    }
                } else t = 0u;
            }
            continue;
        }

        /* ---------------- quiz ---------------- */
        if (state == 4u) {
            load_frame((uint8_t)(FRAME_QUIZ_BASE + quiz_q * 2u + quiz_sel));
            t = 0u;
            for (;;) {
                p = read_pressed();
                if (p & (J_LEFT | J_RIGHT | J_UP | J_DOWN)) {
                    quiz_sel ^= 1u;
                    load_frame((uint8_t)(FRAME_QUIZ_BASE + quiz_q * 2u +
                                         quiz_sel));
                    t = 0u;
                    continue;
                }
                if ((p & (J_A | J_START)) ||
                    (auto_mode && ++t > 35u)) {
                    if (auto_mode && !(p & (J_A | J_START))) {
                        /* CPU picks option 0 for Q1/Q3, option 1 for Q2 */
                        quiz_sel = (quiz_q == 1u) ? 1u : 0u;
                    }
                    quiz_ans[quiz_q] = quiz_sel;
                    if (quiz_q == 2u) {
                        quiz_scores[0] = quiz_scores[1] = quiz_scores[2] = 0u;
                        /* Q1 */
                        if (quiz_ans[0] == 0u) {
                            quiz_scores[0] += 2u; quiz_scores[2] += 1u;
                        } else {
                            quiz_scores[1] += 2u; quiz_scores[2] += 1u;
                        }
                        /* Q2 */
                        if (quiz_ans[1] == 0u) {
                            quiz_scores[0] += 2u; quiz_scores[2] += 1u;
                        } else {
                            quiz_scores[1] += 3u; quiz_scores[2] += 1u;
                        }
                        /* Q3 */
                        if (quiz_ans[2] == 0u) {
                            quiz_scores[2] += 3u;
                        } else {
                            quiz_scores[0] += 1u; quiz_scores[1] += 1u;
                        }
                        recommend = 0u;
                        if (quiz_scores[1] > quiz_scores[recommend])
                            recommend = 1u;
                        if (quiz_scores[2] > quiz_scores[recommend])
                            recommend = 2u;
                        result_sel = recommend;
                        state = 5u;
                    } else {
                        quiz_q++;
                        quiz_sel = 0u;
                        load_frame((uint8_t)(FRAME_QUIZ_BASE + quiz_q * 2u));
                    }
                    t = 0u;
                    if (state == 5u) break;
                    continue;
                }
                if (p & J_B) {
                    if (quiz_q == 0u) {
                        state = 2u;
                        break;
                    }
                    quiz_q--;
                    quiz_sel = 0u;
                    load_frame((uint8_t)(FRAME_QUIZ_BASE + quiz_q * 2u));
                    t = 0u;
                    continue;
                }
                if (!auto_mode) t = 0u;
            }
            continue;
        }

        /* ---------------- quiz result / ruler select ---------------- */
        if (state == 5u) {
            load_frame((uint8_t)(FRAME_RESULT_BASE + result_sel));
            t = 0u;
            for (;;) {
                p = read_pressed();
                if (p & (J_LEFT | J_UP)) {
                    result_sel = (uint8_t)((result_sel + 2u) % 3u);
                    load_frame((uint8_t)(FRAME_RESULT_BASE + result_sel));
                    t = 0u;
                    continue;
                }
                if (p & (J_RIGHT | J_DOWN)) {
                    result_sel = (uint8_t)((result_sel + 1u) % 3u);
                    load_frame((uint8_t)(FRAME_RESULT_BASE + result_sel));
                    t = 0u;
                    continue;
                }
                if ((p & (J_A | J_START)) ||
                    (auto_mode && ++t > 50u)) {
                    start_new_game(result_sel);
                    state = 6u;
                    break;
                }
                if (p & J_B) {
                    state = 1u;
                    menu_sel_l = 0u;
                    break;
                }
                if (!auto_mode) t = 0u;
            }
            continue;
        }

        /* ---------------- map ---------------- */
        if (state == 6u) {
            show_map_screen();
            t = 0u;
            for (;;) {
                p = read_pressed();
                if (p & (J_LEFT | J_RIGHT)) {
                    uint8_t dir = (p & J_RIGHT) ? 1u : 7u;
                    for (i = 1u; i < 8u; i++) {
                        uint8_t idx = (uint8_t)((sel_city + dir * i) & 7u);
                        if (owner[idx] == ruler) break;
                    }
                    if (i < 8u) {
                        sel_city = (uint8_t)((sel_city + dir * i) & 7u);
                        load_frame((uint8_t)(FRAME_MAP_BASE +
                                             sel_city * 4u +
                                             owner[sel_city]));
                        draw_hud_digits();
                        draw_flags();
                        cursor_city = 0xFFu;
                        draw_cursor_at(sel_city);
                        draw_city_digits(sel_city);
                    }
                    t = 0u;
                    continue;
                }
                if (p & J_A) {
                    menu_city_sel = 0u;
                    state = 7u;
                    break;
                }
                if (p & J_START) {
                    end_player_turn();
                    over = check_game_over();
                    if (over == 1u) state = 11u;
                    else if (over == 2u) state = 12u;
                    else {
                        show_map_screen();
                        t = 0u;
                    }
                    if (over) break;
                    continue;
                }
                if (auto_mode) {
                    t++;
                    if (t > 45u) {
                        sel_city = auto_pick_city();
                        menu_city_sel = 0u;
                        state = 7u;
                        break;
                    }
                } else t = 0u;
            }
            continue;
        }

        /* ---------------- city command menu ---------------- */
        if (state == 7u) {
            show_city_menu_screen();
            t = 0u;
            for (;;) {
                p = read_pressed();
                if (p & (J_UP | J_LEFT)) {
                    menu_city_sel = (uint8_t)((menu_city_sel + 2u) % 3u);
                    show_city_menu_screen();
                    t = 0u;
                    continue;
                }
                if (p & (J_DOWN | J_RIGHT)) {
                    menu_city_sel = (uint8_t)((menu_city_sel + 1u) % 3u);
                    show_city_menu_screen();
                    t = 0u;
                    continue;
                }
                if ((p & (J_A | J_START)) ||
                    (auto_mode && ++t > 35u)) {
                    if (auto_mode && !(p & (J_A | J_START))) {
                        menu_city_sel = auto_choose_menu();
                    }
                    if (menu_city_sel == 0u) {         /* recruit */
                        if (gold[ruler] < 100u) {
                            state = 9u;            /* no gold */
                        } else {
                            uint16_t nt;
                            gold[ruler] -= 100u;
                            nt = (uint16_t)(troops[sel_city] + 1000u);
                            if (nt > 9999u) nt = 9999u;
                            troops[sel_city] = nt;
                            end_player_turn();
                            over = check_game_over();
                            state = (over == 1u) ? 11u :
                                    ((over == 2u) ? 12u : 6u);
                        }
                    } else if (menu_city_sel == 1u) {  /* develop */
                        if (gold[ruler] < 100u) {
                            state = 9u;
                        } else {
                            gold[ruler] -= 100u;
                            dev[sel_city] = (uint8_t)(dev[sel_city] + 10u);
                            if (dev[sel_city] > 100u) dev[sel_city] = 100u;
                            end_player_turn();
                            over = check_game_over();
                            state = (over == 1u) ? 11u :
                                    ((over == 2u) ? 12u : 6u);
                        }
                    } else {                           /* attack */
                        build_targets(sel_city);
                        if (target_count == 0u) {
                            state = 10u;           /* no target */
                        } else {
                            target_idx = 0u;
                            state = 8u;
                        }
                    }
                    break;
                }
                if (p & J_B) {
                    state = 6u;
                    break;
                }
                if (!auto_mode) t = 0u;
            }
            continue;
        }

        /* ---------------- target select ---------------- */
        if (state == 8u) {
            show_target_screen();
            t = 0u;
            for (;;) {
                p = read_pressed();
                if (p & (J_LEFT | J_UP | J_RIGHT | J_DOWN)) {
                    target_idx = (uint8_t)((target_idx + 1u) % target_count);
                    show_target_screen();
                    t = 0u;
                    continue;
                }
                if ((p & (J_A | J_START)) ||
                    (auto_mode && ++t > 40u)) {
                    uint8_t src = sel_city;
                    uint8_t dst = target_list[target_idx];
                    win = resolve_battle(src, dst, ruler);
                    last_remaining = troops[src];
                    show_battle_screen(win);
                    state = win ? 13u : 14u;
                    break;
                }
                if (p & J_B) {
                    state = 7u;
                    break;
                }
                if (!auto_mode) t = 0u;
            }
            continue;
        }

        /* ---------------- battle result ---------------- */
        if (state == 13u || state == 14u) {
            t = 0u;
            for (;;) {
                p = read_pressed();
                if ((p & (J_A | J_B | J_START)) ||
                    (auto_mode && ++t > 55u)) {
                    over = check_game_over();
                    if (over == 1u || over == 2u) {
                        state = (over == 1u) ? 11u : 12u;
                    } else {
                        end_player_turn();
                        over = check_game_over();
                        state = (over == 1u) ? 11u :
                                ((over == 2u) ? 12u : 6u);
                    }
                    break;
                }
                if (!auto_mode) t = 0u;
            }
            continue;
        }

        /* ---------------- message: no gold ---------------- */
        if (state == 9u) {
            load_frame(FRAME_MSG_NO_GOLD);
            t = 0u;
            for (;;) {
                p = read_pressed();
                if ((p & (J_A | J_B | J_START)) ||
                    (auto_mode && ++t > 50u)) {
                    state = 7u;
                    break;
                }
                if (!auto_mode) t = 0u;
            }
            continue;
        }

        /* ---------------- message: no target ---------------- */
        if (state == 10u) {
            load_frame(FRAME_MSG_NO_TARGET);
            t = 0u;
            for (;;) {
                p = read_pressed();
                if ((p & (J_A | J_B | J_START)) ||
                    (auto_mode && ++t > 50u)) {
                    state = 7u;
                    break;
                }
                if (!auto_mode) t = 0u;
            }
            continue;
        }

        /* ---------------- final messages ---------------- */
        if (state == 11u || state == 12u) {
            load_frame((state == 11u) ? FRAME_MSG_WIN : FRAME_MSG_LOSE);
            t = 0u;
            for (;;) {
                p = read_pressed();
                if ((p & (J_A | J_B | J_START)) ||
                    (auto_mode && ++t > 90u)) {
                    state = 0u;
                    break;
                }
                if (!auto_mode) t = 0u;
            }
            continue;
        }

        /* unknown state -> reset to title */
        state = 0u;
    }
}
