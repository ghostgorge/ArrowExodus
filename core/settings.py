# -*- coding: utf-8 -*-
"""《离阵 Arrow Exodus》全局常量。

玩法内核（来自 tap-away 类箭头谜题）：
    点一个箭头 -> 它沿自身方向飞出棋盘；只有整条出路是空的才飞得出去。
    挡住别人的箭头必须先走。本质是给"谁挡谁"的有向图找一个拓扑序。

本作在此之上加了十种自制机关，见 MECHANIC_INFO。
"""

GAME_NAME_ZH = "离阵"
GAME_NAME_EN = "Arrow Exodus"
VERSION = "5.0.0"

FPS = 60
SCREEN_W = 1152
SCREEN_H = 720

# ---------------------------------------------------------------- 方向
UP, RIGHT, DOWN, LEFT = 0, 1, 2, 3
DELTA = {UP: (0, -1), RIGHT: (1, 0), DOWN: (0, 1), LEFT: (-1, 0)}
DIR_NAME = {UP: ("上", "Up"), RIGHT: ("右", "Right"),
            DOWN: ("下", "Down"), LEFT: ("左", "Left")}
CW = {UP: RIGHT, RIGHT: DOWN, DOWN: LEFT, LEFT: UP}

# 镜面反射表
MIRROR_A = {RIGHT: UP, UP: RIGHT, LEFT: DOWN, DOWN: LEFT}      # "/"
MIRROR_B = {RIGHT: DOWN, DOWN: RIGHT, LEFT: UP, UP: LEFT}      # "\"

# ---------------------------------------------------------------- 地形
T_EMPTY = "."
T_ROCK = "#"        # 石块：永久阻挡
T_CRACK = "x"       # 裂墙：被箭头撞碎，箭头同时消耗掉
T_MIR_A = "/"       # 镜面：改变经过箭头的方向
T_MIR_B = "\\"
T_PORTAL = "o"      # 传送门：成对，进一个从另一个同向出来
T_HOLE = "h"        # 陷坑：箭头经过即被吞掉（算清除，但不能撞碎裂墙）
T_SW_A = "s"        # 翻镜，初始朝 "/"：每飞过一支箭就翻一面
T_SW_B = "z"        # 翻镜，初始朝 "\\"

MIRRORS = (T_MIR_A, T_MIR_B)
SWITCHES = (T_SW_A, T_SW_B)
PASSABLE = (T_EMPTY, T_MIR_A, T_MIR_B, T_SW_A, T_SW_B, T_PORTAL)
TERRAIN_CHARS = (T_EMPTY, T_ROCK, T_CRACK, T_MIR_A, T_MIR_B, T_PORTAL, T_HOLE,
                 T_SW_A, T_SW_B)

# ---------------------------------------------------------------- 箭头属性
# 箭头 = (col, row, dir, step, lock, spin)
#   step > 0 : 步数箭，点一下只走 step 格然后停下（可能落到别处继续挡路）
#   lock > 0 : 序锁箭，必须先清掉 lock 支箭才能点
#   spin = 1 : 旋转箭，每次成功操作后自身顺时针转 90°

MECHANIC_PLAIN = "plain"
MECHANIC_ROCK = "rock"
MECHANIC_CRACK = "crack"
MECHANIC_MIRROR = "mirror"
MECHANIC_PORTAL = "portal"
MECHANIC_STEP = "step"
MECHANIC_SPIN = "spin"
MECHANIC_LOCK = "lock"
MECHANIC_TWIN = "twin"
MECHANIC_SWITCH = "switch"
MECHANIC_TURN = "turn"

MECHANIC_INFO = {
    MECHANIC_PLAIN: (("基础箭", "Arrow"),
                     ("点一下就沿箭头方向飞出去。出路上有任何箭头或石块都飞不动。",
                      "Tap to fly out along its direction. Any arrow or rock on the way blocks it.")),
    MECHANIC_ROCK: (("石块", "Rock"),
                    ("永久障碍，炸不掉也推不动，只能绕开思路。",
                     "A permanent obstacle. Plan around it.")),
    MECHANIC_CRACK: (("裂墙", "Cracked Wall"),
                     ("挡路，但可以拿一支箭去撞碎它 —— 箭和墙同时消失。",
                      "Blocks the way, but an arrow can smash it. Both are removed.")),
    MECHANIC_MIRROR: (("镜面", "Mirror"),
                      ("经过的箭头会被折 90°，出路不再是一条直线。",
                       "Bends a passing arrow by 90 degrees. Paths are no longer straight.")),
    MECHANIC_PORTAL: (("传送门", "Portal"),
                      ("成对出现，箭头从一个进去、从另一个同方向出来。",
                       "Comes in pairs. An arrow enters one and exits the other, same direction.")),
    MECHANIC_STEP: (("步数箭", "Step Arrow"),
                    ("点一下只走上面写的格数就停下，会跑到别处继续挡路 —— 也可以当搬运工。",
                     "Moves exactly N cells and stops, becoming an obstacle elsewhere.")),
    MECHANIC_SPIN: (("旋转箭", "Spinner"),
                    ("每当有任何一步成功，它就顺时针转 90°。棋盘会随你的节奏变形。",
                     "Rotates 90 degrees clockwise after every successful move.")),
    MECHANIC_LOCK: (("序锁箭", "Sequence Lock"),
                    ("锁上标着数字，必须先清掉那么多支箭才点得动它。",
                     "Locked until the required number of arrows have left.")),
    MECHANIC_TWIN: (("双生箭", "Twin Arrows"),
                    ("两支箭用锁链连着，点一支等于同时点两支 —— 必须两条出路同时通畅，"
                     "而且它们还会互相挡路。",
                     "Chained pair: both fire at once, both paths must be clear, "
                     "and they can block each other.")),
    MECHANIC_TURN: (("拨转", "Turn"),
                    ("右键一支箭，把它顺时针拧 90°。次数有限 —— 用来拆开互相堵死的循环。",
                     "Right-click an arrow to twist it 90 degrees clockwise. "
                     "Few uses: break the loop that has jammed.")),
    MECHANIC_SWITCH: (("翻镜", "Flip Mirror"),
                      ("每飞过一支箭，它就翻一面。下一支箭会被折向相反的方向 —— 谁先过，很重要。",
                       "Flips each time an arrow passes, so the next one bends the "
                       "other way. Who goes first matters.")),
}

# 能制造死局的机关。一关里若一样都没有，任何合法步都安全，只考眼力。
TRAP_MECHS = (MECHANIC_CRACK, MECHANIC_STEP, MECHANIC_SPIN,
              MECHANIC_SWITCH, MECHANIC_TURN)

# ---------------------------------------------------------------- 章节
# 每章八关：前四关"读盘"（箭多，考眼力），后四关"谜局"（箭少，考顺序），
# 其中第八关是"奇局"：靠一个念头才能过。第十一章八关全是奇局。
FLOW_PER_CHAPTER = 4

# sky = (天顶, 半空, 地平线)。十一章从破晓走到雷雨，天色就是进度条。
CHAPTERS = [
    {"id": 1, "name": ("初识箭阵", "First Flight"), "mech": [MECHANIC_PLAIN, MECHANIC_TURN],
     "levels": 8, "req_star": 0, "hearts": 5, "slack": 8,
     "sky": ((26, 32, 62), (92, 70, 108), (232, 150, 118))},
    {"id": 2, "name": ("顽石当路", "Stonework"), "mech": [MECHANIC_ROCK, MECHANIC_TURN],
     "levels": 8, "req_star": 6, "hearts": 5, "slack": 8,
     "sky": ((24, 50, 76), (62, 108, 126), (222, 194, 150))},
    {"id": 3, "name": ("撞碎裂墙", "Demolition"), "mech": [MECHANIC_CRACK],
     "levels": 8, "req_star": 16, "hearts": 5, "slack": 6,
     "sky": ((54, 40, 62), (146, 82, 74), (238, 172, 108))},
    {"id": 4, "name": ("镜里折路", "Mirror Hall"), "mech": [MECHANIC_MIRROR, MECHANIC_SWITCH],
     "levels": 8, "req_star": 28, "hearts": 5, "slack": 6,
     "sky": ((14, 46, 64), (36, 104, 118), (156, 212, 198))},
    {"id": 5, "name": ("门中穿行", "Portal Run"), "mech": [MECHANIC_PORTAL, MECHANIC_SWITCH],
     "levels": 8, "req_star": 42, "hearts": 5, "slack": 6,
     "sky": ((34, 24, 72), (92, 58, 136), (210, 138, 192))},
    {"id": 6, "name": ("寸步为营", "Step by Step"), "mech": [MECHANIC_STEP],
     "levels": 8, "req_star": 56, "hearts": 4, "slack": 4,
     "sky": ((18, 44, 46), (50, 94, 78), (196, 202, 134))},
    {"id": 7, "name": ("周而复始", "Clockwork"), "mech": [MECHANIC_SPIN],
     "levels": 8, "req_star": 70, "hearts": 4, "slack": 4,
     "sky": ((46, 30, 40), (124, 72, 50), (238, 178, 92))},
    {"id": 8, "name": ("双生同发", "Twin Fate"), "mech": [MECHANIC_TWIN],
     "levels": 8, "req_star": 84, "hearts": 4, "slack": 3,
     "sky": ((42, 24, 56), (128, 56, 92), (240, 150, 140))},
    {"id": 9, "name": ("次第开锁", "Sequence"), "mech": [MECHANIC_LOCK],
     "levels": 8, "req_star": 98, "hearts": 4, "slack": 3,
     "sky": ((12, 24, 54), (34, 64, 116), (140, 168, 212))},
    {"id": 10, "name": ("万象归墟", "The Vortex"), "mech": ["all"],
     "levels": 8, "req_star": 112, "hearts": 3, "slack": 1,
     "sky": ((8, 8, 20), (36, 20, 56), (156, 54, 86))},
    {"id": 11, "name": ("电光石火", "Lightning"), "mech": ["all"],
     "levels": 8, "req_star": 126, "hearts": 4, "slack": 0,
     "sky": ((10, 12, 26), (30, 44, 82), (96, 132, 190))},
]
TOTAL_LEVELS = sum(c["levels"] for c in CHAPTERS)

HEARTS = 5              # 每关误点次数上限
# 提示分三级，一级比一级说得透：点拨（方向，免费）→ 说破（道理）→ 走一步（答案）
HINT_COST = (0, 1, 1)
SCAN_COST = 3           # 扫描：点亮所有能飞的箭（只在读盘关有用）
REWIND_COST = 2         # 回到岔路口：退回最后一个还有救的局面

# ---------------------------------------------------------------- 配色
PAL = {
    "ink": (242, 244, 252),
    "dim": (184, 192, 218),
    "faint": (112, 122, 154),
    "gold": (255, 206, 104),
    "green": (118, 224, 166),
    "red": (255, 112, 124),
    # 棋盘与面板：全程同一块深色底板，天色怎么变，箭的辨识度都不变
    "plate": (22, 26, 41),
    "cell": (35, 41, 62),
    "cell_alt": (31, 36, 55),
    "cell_hi": (60, 69, 102),
    "panel": (26, 31, 48),
    "panel_lt": (48, 56, 84),
    "line": (66, 76, 110),
    "off": (62, 69, 96),
    # 机关
    "rock": (98, 106, 134),
    "crack": (206, 146, 102),
    "mirror": (160, 228, 255),
    "switch": (200, 238, 118),
    "portal": ((190, 138, 255), (104, 226, 190)),
    "twin": ((255, 206, 104), (120, 214, 255), (255, 150, 200), (160, 236, 140)),
    "path_ok": (130, 238, 192),
    "path_bad": (255, 112, 124),
    "bolt": (150, 214, 255),
}

# 四个方向各一色，既好看也帮助辨认
DIR_COLOR = {
    UP: (98, 222, 206),
    RIGHT: (255, 194, 92),
    DOWN: (255, 124, 142),
    LEFT: (160, 158, 255),
}

# 撤销不扣星：想做可以推敲的谜题，就不能惩罚推敲。
STAR_RULES = (
    # (最多误点, 最多提示) -> 星
    (0, 0, 3),
    (1, 1, 2),
    (99, 99, 1),
)
