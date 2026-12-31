; text.asm - Text rendering for Chinese/Japanese text
; Uses pre-rendered text frames stored in ROM
    SECTION "text_Code", ROM0

    INCLUDE "hardware.asm"
    INCLUDE "inc/constants.inc"

; =============================================================================
; Text frame IDs for different screens
; =============================================================================
DEF FRAME_TITLE_0 = 0
DEF FRAME_TITLE_1 = 1
DEF FRAME_MENU_0 = 2
DEF FRAME_MENU_1 = 3
DEF FRAME_HELP = 4
DEF FRAME_DIFF_BASE = 5
DEF FRAME_QUIZ_BASE = 8
DEF FRAME_RESULT_BASE = 14
DEF FRAME_MAP_BASE = 17
DEF FRAME_CITY_MENU_BASE = 49
DEF FRAME_TARGET_BASE = 52
DEF FRAME_BATTLE_WIN = 60
DEF FRAME_BATTLE_LOSE = 61
DEF FRAME_MSG_NO_GOLD = 62
DEF FRAME_MSG_NO_TARGET = 63
DEF FRAME_MSG_WIN = 64
DEF FRAME_MSG_LOSE = 65

; =============================================================================
; DrawText - Draw text string at position
; hl = string pointer (null-terminated)
; b = x, c = y
; =============================================================================
DrawText:
    push bc
    push hl
.char_loop:
    ld a, [hl+]
    and a
    jr z, .done
    ; Check if ASCII (1 byte) or CJK (2 bytes in our encoding)
    cp $80
    jr c, .ascii
    ; CJK - need second byte
    ld d, a
    ld a, [hl+]
    ; Look up in font table
    ; For now, skip
    jr .char_loop
.ascii:
    ; Draw ASCII character
    ; Convert to tile index
    sub $20
    add a, TILE_ASCII_BASE
    push bc
    push hl
    ld b, b
    ld c, c
    call QueueVRAM
    pop hl
    pop bc
    inc b
    jr .char_loop
.done:
    pop hl
    pop bc
    ret

DEF TILE_ASCII_BASE = 128

; =============================================================================
; DrawNumber - Draw number as digits
; hl = value (16-bit), b = digits, c = x, d = y
; =============================================================================
DrawNumber:
    ; Convert to BCD and queue digits
    ret

; =============================================================================
; Message strings (stored in ROM for reference)
; Actual rendering uses pre-rendered frames
; =============================================================================

; Title screen
StrTitle:         DB "三國志 GAME BOY", 0
StrPressStart:    DB "PRESS START", 0

; Menu
StrStartGame:     DB "開始遊戲", 0
StrHelp:          DB "遊戲說明", 0

; Help
StrHelpText:      DB "十字鍵:移動/選擇", 0
StrHelpText2:     DB "A鍵:確認/進入", 0
StrHelpText3:     DB "B鍵:取消/返回", 0
StrHelpText4:     DB "START:結束回合", 0
StrHelpText5:     DB "SELECT:CPU演示", 0

; Difficulty
StrDiffEasy:      DB "初級", 0
StrDiffNormal:    DB "中級", 0
StrDiffHard:      DB "上級", 0

; Quiz questions
StrQuiz1:         DB "問題 1: 您更傾向於?", 0
StrQuiz1A:        DB "仁德治國", 0
StrQuiz1B:        DB "權謀天下", 0

StrQuiz2:         DB "問題 2: 面對強敵時?", 0
StrQuiz2A:        DB "謀定而後動", 0
StrQuiz2B:        DB "果斷出擊", 0

StrQuiz3:         DB "問題 3: 治國重點?", 0
StrQuiz3A:        DB "民生安定", 0
StrQuiz3B:        DB "軍事擴張", 0

; Results
StrRecommend:     DB "推薦主公:", 0
StrLiuBei:        DB "劉備", 0
StrCaoCao:        DB "曹操", 0
StrSunQuan:       DB "孫權", 0

; City commands
StrRecruit:       DB "徵兵", 0
StrDevelop:       DB "開發", 0
StrAttack:        DB "出征", 0

; Messages
StrNoGold:        DB "金錢不足!", 0
StrNoTarget:      DB "無可攻擊目標!", 0
StrBattleWin:     DB "戰鬥勝利!", 0
StrBattleLose:    DB "戰鬥失敗!", 0
StrVictory:       DB "天下統一!", 0
StrDefeat:        DB "大勢已去!", 0

; HUD labels
StrYear:          DB "年", 0
StrMonth:         DB "月", 0
StrGold:          DB "金", 0
StrCities:        DB "城", 0

; City stats
StrTroops:        DB "兵力", 0
StrDev:           DB "開發", 0

