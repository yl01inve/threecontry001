; constants.inc - Shared constants for the game
; Include in all modules that need game constants

; =============================================================================
; Game State IDs
; =============================================================================
DEF GAME_STATE_TITLE      = 0
DEF GAME_STATE_MENU       = 1
DEF GAME_STATE_HELP       = 2
DEF GAME_STATE_DIFFICULTY = 3
DEF GAME_STATE_QUIZ       = 4
DEF GAME_STATE_RESULT     = 5
DEF GAME_STATE_MAP        = 6
DEF GAME_STATE_CITY_MENU  = 7
DEF GAME_STATE_TARGET     = 8
DEF GAME_STATE_BATTLE_WIN = 9
DEF GAME_STATE_BATTLE_LOSE = 10
DEF GAME_STATE_NO_GOLD    = 11
DEF GAME_STATE_NO_TARGET  = 12
DEF GAME_STATE_VICTORY    = 13
DEF GAME_STATE_DEFEAT     = 14

; =============================================================================
; Frame IDs
; =============================================================================
DEF FRAME_TITLE_0       = 0
DEF FRAME_TITLE_1       = 1
DEF FRAME_MENU_0        = 2
DEF FRAME_MENU_1        = 3
DEF FRAME_HELP          = 4
DEF FRAME_DIFF_BASE     = 5
DEF FRAME_QUIZ_BASE     = 8
DEF FRAME_RESULT_BASE   = 14
DEF FRAME_MAP_BASE      = 17
DEF FRAME_CITY_MENU_BASE = 49
DEF FRAME_TARGET_BASE   = 52
DEF FRAME_BATTLE_WIN    = 60
DEF FRAME_BATTLE_LOSE   = 61
DEF FRAME_MSG_NO_GOLD   = 62
DEF FRAME_MSG_NO_TARGET = 63
DEF FRAME_MSG_WIN       = 64
DEF FRAME_MSG_LOSE      = 65

; =============================================================================
; Tile IDs
; =============================================================================
DEF TILE_DIGIT0     = 220
DEF TILE_FLAG_BASE  = 240
DEF TILE_CURSOR     = 244
DEF TILE_BLANK_DARK = 252
DEF TILE_BLANK_LIGHT = 253

; =============================================================================
; Difficulty
; =============================================================================
DEF DIFF_EASY   = 0
DEF DIFF_NORMAL = 1
DEF DIFF_HARD   = 2

; =============================================================================
; Rulers
; =============================================================================
DEF RULER_LIU_BEI = 0
DEF RULER_CAO_CAO = 1
DEF RULER_SUN_QUAN = 2

; =============================================================================
; City Indices
; =============================================================================
DEF CITY_BEIPING  = 0
DEF CITY_YECHENG  = 1
DEF CITY_CHANGAN  = 2
DEF CITY_LUOYANG  = 3
DEF CITY_XUZHOU   = 4
DEF CITY_JIANYE   = 5
DEF CITY_JINGZHOU = 6
DEF CITY_CHENGDU  = 7

; =============================================================================
; Save Data
; =============================================================================
DEF SAVE_DATA_SIZE  = 1 + 1 + 2 + 1 + 8 + 16 + 8 + 6 + 1 + 1 + 1 + 2 + 1 + 2 + 1
