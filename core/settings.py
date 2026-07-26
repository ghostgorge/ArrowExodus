# -*- coding: utf-8 -*-
"""《离阵 Arrow Exodus》全局常量。

玩法内核（来自 tap-away 类箭头谜题）：
    点一个箭头 -> 它沿自身方向飞出棋盘；只有整条出路是空的才飞得出去。
    挡住别人的箭头必须先走。本质是给"谁挡谁"的有向图找一个拓扑序。

本作在此之上加了六种自制机关，见 MECHANIC_INFO。
"""

GAME_NAME_ZH = "离阵"
GAME_NAME_EN = "Arrow Exodus"
VERSION = "1.0.0"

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

PASSABLE = (T_EMPTY, T_MIR_A, T_MIR_B, T_PORTAL)
TERRAIN_CHARS = (T_EMPTY, T_ROCK, T_CRACK, T_MIR_A, T_MIR_B, T_PORTAL, T_HOLE)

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
}

# ---------------------------------------------------------------- 章节
CHAPTERS = [
    {"id": 1, "name": ("初识箭阵", "First Flight"), "mech": [MECHANIC_PLAIN],
     "levels": 8, "req_star": 0, "hearts": 5, "slack": 8},
    {"id": 2, "name": ("顽石当路", "Stonework"), "mech": [MECHANIC_ROCK],
     "levels": 8, "req_star": 6, "hearts": 5, "slack": 8},
    {"id": 3, "name": ("撞碎裂墙", "Demolition"), "mech": [MECHANIC_CRACK],
     "levels": 8, "req_star": 16, "hearts": 5, "slack": 6},
    {"id": 4, "name": ("镜里折路", "Mirror Hall"), "mech": [MECHANIC_MIRROR],
     "levels": 8, "req_star": 28, "hearts": 5, "slack": 6},
    {"id": 5, "name": ("门中穿行", "Portal Run"), "mech": [MECHANIC_PORTAL],
     "levels": 8, "req_star": 42, "hearts": 5, "slack": 6},
    {"id": 6, "name": ("寸步为营", "Step by Step"), "mech": [MECHANIC_STEP],
     "levels": 8, "req_star": 56, "hearts": 4, "slack": 4},
    {"id": 7, "name": ("周而复始", "Clockwork"), "mech": [MECHANIC_SPIN],
     "levels": 8, "req_star": 70, "hearts": 4, "slack": 4},
    {"id": 8, "name": ("双生同发", "Twin Fate"), "mech": [MECHANIC_TWIN],
     "levels": 8, "req_star": 84, "hearts": 4, "slack": 3},
    {"id": 9, "name": ("次第开锁", "Sequence"), "mech": [MECHANIC_LOCK],
     "levels": 8, "req_star": 98, "hearts": 4, "slack": 3},
    {"id": 10, "name": ("万象归墟", "The Vortex"), "mech": ["all"],
     "levels": 8, "req_star": 112, "hearts": 3, "slack": 1},
]
TOTAL_LEVELS = sum(c["levels"] for c in CHAPTERS)

HEARTS = 5              # 每关误点次数上限
HINT_COST = 1           # 每次提示消耗的星尘
UNDO_FREE = 99          # 撤销不限次，但会影响评星

# ---------------------------------------------------------------- 配色（极简风）
PAL = {
    "bg": (18, 20, 32),
    "bg2": (26, 29, 46),
    "grid": (34, 38, 58),
    "cell": (40, 45, 68),
    "cell_hi": (56, 63, 94),
    "ink": (236, 240, 252),
    "dim": (128, 138, 170),
    "gold": (255, 202, 92),
    "green": (108, 220, 160),
    "red": (255, 104, 118),
    "rock": (86, 94, 124),
    "crack": (196, 148, 108),
    "mirror": (150, 226, 255),
    "portal": (188, 132, 255),
    "hole": (12, 12, 20),
    "path_ok": (120, 235, 190),
    "path_bad": (255, 110, 124),
    "panel": (30, 34, 52),
    "panel_lt": (44, 50, 76),
}

# 四个方向各一色，既好看也帮助辨认
DIR_COLOR = {
    UP: (110, 226, 214),
    RIGHT: (255, 196, 96),
    DOWN: (255, 130, 158),
    LEFT: (170, 150, 255),
}

STAR_RULES = (
    # (最多误点, 最多提示, 最多撤销) -> 星
    (0, 0, 0, 3),
    (1, 1, 3, 2),
    (99, 99, 99, 1),
)
