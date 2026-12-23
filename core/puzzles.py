# -*- coding: utf-8 -*-
"""每章后四关的谜局。这个文件是给人读、给人改的。

盘面写法（格子之间用空格隔开）：
    .  空     #  石块    x  裂墙    /  \\  镜面    s  z  翻镜（初始朝 /  \\）
    o  传送门（按从上到下、从左到右两两配对）      h  陷坑
    ^ > v <   箭，后面可以跟：
        2 / 3    步数箭        L3   序锁箭（先清掉 3 支）
        @        旋转箭        a b c d   双生箭（同字母成对）

sol 是一条官方解：每个走法写 "列,行"，拨转在前面加 T。
带 aha 的是奇局：ask 是不剧透的点拨，aha 是通关后揭晓的道理，key 是解里最关键的第几步。
改完盘面跑 python tools/verify.py，会重新求解并检查无脑打法是否全灭。
"""
from . import settings as S

GLYPH = {"^": S.UP, ">": S.RIGHT, "v": S.DOWN, "<": S.LEFT}


def parse_board(text):
    """字符盘 -> (w, h, rows, arrows)。"""
    rows, arrows = [], []
    for r, line in enumerate(x for x in text.strip("\n").splitlines() if x.strip()):
        cells = line.split()
        row = ""
        for c, tok in enumerate(cells):
            if tok[0] not in GLYPH:
                row += tok
                continue
            row += S.T_EMPTY
            step = lock = spin = link = 0
            tail = tok[1:]
            if tail.startswith("L"):
                lock = int(tail[1:])
            elif tail == "@":
                spin = 1
            elif tail.isdigit():
                step = int(tail)
            elif tail:
                link = ord(tail) - ord("a") + 1
            arrows.append([c, r, GLYPH[tok[0]], step, lock, spin, link])
        rows.append(row)
    return len(rows[0]), len(rows), rows, arrows


def format_board(level):
    """parse_board 的逆运算，给设计工具导出用。"""
    by = {(a[0], a[1]): a for a in level.start_arrows}
    glyph = {v: k for k, v in GLYPH.items()}
    out = []
    for r in range(level.h):
        cells = []
        for c in range(level.w):
            a = by.get((c, r))
            if a is None:
                cells.append(level.terrain[r][c])
                continue
            tail = str(a[3]) if a[3] else "L%d" % a[4] if a[4] else \
                "@" if a[5] else chr(ord("a") + a[6] - 1) if a[6] else ""
            cells.append(glyph[a[2]] + tail)
        out.append(" ".join(x.ljust(2) for x in cells).rstrip())
    return "\n".join(out)


def parse_sol(text):
    out = []
    for tok in text.split():
        c, r = tok.lstrip("T").split(",")
        out.append([int(c), int(r), 1] if tok[0] == "T" else [int(c), int(r)])
    return out


def format_sol(sol):
    return " ".join("%s%d,%d" % ("T" if len(m) == 3 else "", m[0], m[1]) for m in sol)


PUZZLES = []


def _add(lid, name, board, sol, turns=0, tip=None, ask=None, aha=None, key=""):
    from .board import Level
    w, h, rows, arrows = parse_board(board)
    ch = S.CHAPTERS[(lid - 1) // 8]
    d = {"id": lid, "chapter": ch["id"], "index": (lid - 1) % 8 + 1,
         "kind": "puzzle", "name": name, "w": w, "h": h, "rows": rows,
         "arrows": arrows, "hearts": ch["hearts"], "limit": 0, "turns": turns,
         "sol": parse_sol(sol)}
    if tip:
        d["tip"] = tip
    if aha:                     # 奇局：ask 点拨，aha 道理，key 关键步（官方解的第几步）
        d.update(ask=ask, aha=aha, key=[int(k) - 1 for k in key.split()])
    d["par"] = len(d["sol"])
    d["mech"] = sorted(Level.from_dict(d).mechanics())
    PUZZLES.append(d)


# ====================================================================== 谜局

# ---------------------------------------------------------------- 1 初识箭阵
_add(5, ("对头", "Head-On"), r"""
.  .  .  .  .
.  .  v  .  .
.  >  >  <  .
.  .  .  .  .
.  .  .  ^  .
""", "T3,2 3,2 2,2 1,2 2,1 3,4", turns=1,
     tip=("两支箭迎面顶着，谁都走不了。右键一支，把它顺时针拧 90°。拧之前先想好：它往哪飞，飞走以后谁能动。",
          "Two arrows face each other and neither can leave. Right-click one to twist it 90 degrees clockwise. Think first: where will it fly, and who does that free?"))

_add(6, ("十字路口", "Crossroads"), r"""
.  .  v  .  .
.  v  .  .  .
.  >  >  <  .
.  .  .  ^  .
.  .  .  .  .
""", "T3,2 3,2 2,2 1,2 1,1 2,0 3,3", turns=1)

_add(7, ("堵车", "Gridlock"), r"""
.  .  .  v  .  .
>  >  v  .  .  .
.  .  .  ^  .  <
.  .  >  ^  .  .
.  .  .  ^  .  .
.  .  .  .  .  .
""", "T3,0 3,0 3,2 3,3 2,3 2,1 1,1 0,1 3,4 5,2", turns=1,
     tip=("先把能走的都送走，剩下的才是真正咬死的那一圈。只要拆开其中一环。",
          "Send off everything that can leave. What remains is the real knot. Break one link."))

_add(8, ("回头", "About-Face"), r"""
.  .  >  .  v  .
.  .  .  .  v  .
.  >  .  .  v  .
.  .  .  .  .  .
>  ^  .  .  .  .
.  .  .  .  ^  <
""", "T4,5 T4,5 4,5 4,2 1,2 1,4 0,4 4,1 4,0 2,0 5,5", turns=2,
     tip=("两次拨转，不一定要给两支箭。",
          "Two turns do not have to go to two arrows."))


# ---------------------------------------------------------------- 2 顽石当路
_add(13, ("石门", "Stone Gate"), r"""
.  #  .  .  #  .
.  v  .  .  .  .
.  v  .  v  .  .
.  .  v  .  .  .
.  >  >  ^  .  .
.  .  .  .  .  .
""", "T3,4 3,4 2,4 1,4 1,2 1,1 2,3 3,2", turns=1,
     tip=("石块不会走。箭头对着石头，就只能靠拧。",
          "Rocks never move. An arrow aimed at one can only be twisted."))

_add(14, ("磐石", "Bedrock"), r"""
.  v  .  .  <  v
>  v  .  .  .  .
.  v  #  #  .  .
.  .  #  #  .  v
.  >  .  .  .  ^
.  .  .  .  .  .
""", "T5,4 5,4 1,4 1,2 1,1 0,1 1,0 4,0 5,3 5,0", turns=1)

_add(15, ("四角", "Four Corners"), r"""
v  >  .  v  .  .  .
v  #  .  .  .  #  .
>  .  >  ^  <  .  .
.  .  .  .  .  .  .
.  .  ^  .  .  .  .
.  #  .  .  .  #  .
.  .  .  .  .  .  .
""", "T3,2 T4,2 4,2 3,2 2,2 0,2 0,1 0,0 2,4 3,0 1,0", turns=2)

_add(16, ("石林", "Stone Forest"), r"""
>  .  <  #  .  .  .
.  .  #  .  #  .  .
.  ^  #  .  #  .  .
.  .  .  .  .  .  ^
.  v  .  .  v  .  .
^  .  .  .  .  >  .
^  <  .  <  .  .  <
""", "1,2 4,4 5,5 6,3 T0,0 T0,0 0,0 0,5 0,6 1,6 1,4 2,0 3,6 6,6", turns=2)


# ---------------------------------------------------------------- 3 撞碎裂墙
_add(21, ("炮灰", "Cannon Fodder"), r"""
.  .  .  ^  .  .
.  .  .  .  v  .
#  x  >  ^  x  #
<  .  .  .  .  .
.  .  .  .  .  .
""", "0,3 3,0 3,2 2,2 4,1",
     tip=("裂墙要拿一支箭去撞，撞完两样都没了。好几支箭都能去撞的时候，想想谁更需要那条路。",
          "Smashing a cracked wall costs an arrow. When several could do it, ask who needs the open road more."))

_add(22, ("两面墙", "Two Walls"), r"""
#  >  .  x  .  <
.  .  .  .  .  ^
<  #  .  .  .  .
.  .  .  ^  #  .
.  .  .  .  .  .
>  .  x  .  <  #
""", "0,2 0,5 4,5 5,0 1,0 3,3 5,1")

_add(23, ("左支右绌", "Stretched Thin"), r"""
.  .  .  .  .  .  .
#  ^  .  .  .  .  #
x  .  .  >  ^  .  x
.  ^  .  .  v  .  <
.  .  .  .  .  .  .
.  .  .  .  .  .  ^
#  .  .  .  v  .  #
""", "1,1 1,3 4,2 4,6 4,3 6,3 6,5 3,2")

_add(24, ("破釜沉舟", "Burn the Boats"), r"""
.  .  .  .  .  .  .
.  #  x  .  <  #  .
.  >  .  .  .  x  .
^  .  .  .  .  >  >
.  x  .  .  v  ^  .
<  #  .  >  x  #  .
.  .  ^  .  .  .  .
""", "0,3 0,5 3,5 4,1 2,6 4,4 6,3 5,3 5,4 1,2")


# ---------------------------------------------------------------- 4 镜里折路
_add(29, ("道岔", "The Junction"), r"""
.  .  .  .  .
#  .  .  .  ^
>  >  s  .  ^
.  .  ^  .  #
.  .  .  .  .
""", "4,1 4,2 2,3 1,2 0,2",
     tip=("镜子每过一支箭就翻一面。先数清楚：谁要往上，谁要往下，再排队。",
          "The mirror flips after every arrow. Count who needs to go up and who down, then line them up."))

_add(30, ("轮流", "Taking Turns"), r"""
.  #  .  .  .  .
.  .  ^  .  s  .
.  .  ^  .  .  .
.  v  .  .  .  .
^  s  ^  .  .  <
.  .  .  .  #  .
""", "0,4 2,1 2,2 2,4 5,4 1,3")

_add(31, ("双轨", "Twin Tracks"), r"""
.  >  s  .  z  .  .
.  .  .  .  ^  .  .
.  .  ^  .  .  .  .
.  .  ^  .  ^  .  .
#  .  .  .  .  .  #
.  .  .  ^  ^  .  .
.  .  #  .  #  .  .
""", "1,0 3,5 4,1 2,2 4,3 2,3 4,5")

_add(32, ("回廊", "Cloister"), r"""
.  .  ^  .  .  .  .
.  s  ^  .  .  z  <
.  ^  #  .  #  ^  .
.  ^  .  .  .  .  .
.  ^  #  .  #  ^  .
.  z  .  >  .  s  .
.  .  .  .  .  .  .
""", "2,0 2,1 6,1 1,2 5,2 1,3 5,4 1,4 3,5")


# ---------------------------------------------------------------- 5 门中穿行
_add(37, ("借道", "Shortcut"), r"""
^  .  <  <  .  .
o  .  x  .  .  #
.  .  .  .  .  .
.  .  .  .  .  .
#  .  >  x  <  o
.  .  .  ^  .  .
""", "0,0 2,0 3,0 4,4 2,4 3,5",
     tip=("从一扇门进去，从另一扇同方向出来。两扇门连着，等于两行箭互相挡路。",
          "Enter one portal, leave the other in the same direction. Linked rows block each other."))

_add(38, ("此出彼入", "In Here, Out There"), r"""
.  .  .  .  .  .  o
.  z  .  .  #  .  .
.  .  .  .  #  v  .
v  .  .  <  .  <  .
.  .  #  .  .  .  .
.  .  #  >  v  z  .
o  .  .  .  .  .  v
""", "4,5 6,6 0,3 3,3 5,3 5,2 3,5")

_add(39, ("照影", "Reflections"), r"""
.  .  o  .  o  .  .
.  .  .  .  .  .  .
.  .  v  .  v  .  .
>  .  s  <  z  .  <
.  .  .  .  .  .  .
.  #  .  .  .  #  .
.  v  >  .  <  .  .
""", "1,6 T2,6 2,6 3,3 4,6 2,2 0,3 4,2 6,3", turns=1)

_add(40, ("四门阵", "Four Gates"), r"""
.  .  .  .  .  #  .  o
z  <  .  .  v  .  .  #
>  .  .  .  .  v  .  .
^  v  .  .  .  .  .  o
o  >  .  .  .  >  .  .
.  .  .  .  .  .  .  v
#  .  .  .  .  .  >  z
o  .  #  .  .  .  .  .
""", "4,1 5,4 1,4 1,3 5,2 0,2 0,3 1,1 7,5 6,6")


# ---------------------------------------------------------------- 6 寸步为营
_add(45, ("挪一步", "One Step"), r"""
.  .  .  .  .  .
#  ^  v  .  .  .
.  >1 x  <  .  #
#  .  .  x  .  .
.  .  .  .  .  #
v1 .  .  .  .  .
""", "0,5 1,1 1,2 2,1 3,2",
     tip=("步数箭点一下只走圈里写的格数。它停在哪，就挡在哪；它往前撞，也能撞碎裂墙。",
          "A step arrow moves only the number of cells shown. Wherever it stops, it blocks. It can smash walls too."))

_add(46, ("让路", "Make Way"), r"""
<  .  .  <  .  .
^  .  >1 .  v  .
.  .  .  ^3 <  .
.  x  #  #  x  .
.  #  .  .  #  .
.  .  .  .  .  .
""", "0,0 0,1 3,0 3,2 4,2 4,1 2,1 3,1 4,1 5,1")

_add(47, ("搬运工", "Porters"), r"""
.  .  .  v  .  .  .
#  .  .  .  >  .  >1
>2 .  v3 x  <  .  #
.  .  .  <  .  .  .
#  .  .  x  .  .  .
.  <2 .  .  .  .  #
.  .  .  .  .  .  .
""", "1,5 3,3 6,1 4,1 2,2 2,5 0,2 2,2 3,0 4,2")

_add(48, ("走走停停", "Stop and Go"), r"""
.  .  <2 .  .  .  >3
.  .  .  #  >  s  .
.  .  .  .  #  .  .
.  ^2 ^  .  <  <  .
.  .  #  .  .  .  .
<  s  .  #  .  ^  .
.  .  .  .  .  .  .
""", "0,5 6,0 1,3 1,1 2,0 0,0 2,3 4,3 5,3 5,5 4,1")


# ---------------------------------------------------------------- 7 周而复始
_add(53, ("等一拍", "Wait a Beat"), r"""
<  .  .  ^  .
<@ .  .  .  #
.  >  .  .  .
#  .  .  .  .
.  .  .  .  .
""", "0,0 0,1 1,2 3,0",
     tip=("每发射一支箭，旋转箭就顺时针转 90°。圈上的小三角指着它下一拍的方向。",
          "It turns 90 degrees clockwise after every launch. The small triangle shows where it will point next."))

_add(54, ("两只钟", "Two Clocks"), r"""
.  .  >  .  .  .
<  .  .  #  .  .
.  #  ^@ .  #  .
.  #  .  ^@ #  .
^  .  #  .  .  .
.  .  .  <  .  .
""", "0,1 3,5 3,3 2,0 2,2 0,4")

_add(55, ("齿轮", "Gears"), r"""
.  .  .  .  .  .  .
.  .  .  .  .  .  .
#  .  #  .  #  .  #
.  >  >@ v  v@ .  .
.  v  .  .  <  .  .
.  .  .  .  >@ .  .
.  .  #  v  #  .  .
""", "1,4 3,6 3,3 4,3 2,3 1,3 4,5 4,4")

_add(56, ("四时", "Four Seasons"), r"""
#  .  .  <@ #  .  #
.  >  .  .  .  .  .
#  .  .  .  .  .  .
v@ .  .  .  .  .  .
.  .  ^  .  .  v  #
.  ^  .  >  .  .  .
#  >@ #  .  >@ .  #
""", "1,1 0,3 1,5 1,6 2,4 4,6 3,5 3,0 5,4")


# ---------------------------------------------------------------- 8 双生同发
_add(61, ("同进退", "In Step"), r"""
.  .  .  .  va .
.  .  .  >b .  ^
#  x  .  >b x  #
.  .  .  .  v  .
.  .  .  .  .  .
va .  .  .  >  .
""", "4,5 4,3 5,1 3,1 0,5",
     tip=("同色圈里的两支箭是一对，点一支等于两支同时发射，两条出路都得通。指着其中一支可以看到它的同伴。",
          "Two arrows with the same coloured ring fire together, and both paths must be clear. Hover one to see its partner."))

_add(62, ("牵连", "Entangled"), r"""
.  z  .  .  >  s  .
^b .  >  .  .  .  .
.  ^b .  .  .  .  .
#  .  v  .  .  ^  #
.  .  v  .  .  >a .
.  ^a >  .  .  .  .
.  .  .  .  .  .  .
""", "2,1 2,5 2,4 2,3 4,0 5,3 0,1 1,5")

_add(63, ("连坐", "Collateral"), r"""
.  .  .  #  .  .  .
.  .  .  .  >c .  .
v  .  .  x  .  #  .
.  x  .  .  .  x  <b
.  #  ^b x  <a ^  .
>  va .  ^c .  .  .
.  v  .  #  .  .  .
""", "1,6 1,5 3,5 0,5 0,2 5,4 2,4")

_add(64, ("生死与共", "For Better or Worse"), r"""
.  .  .  .  >b .  s  .
.  .  .  .  vb .  ^c .
.  #  .  .  .  .  #  .
.  .  .  .  .  .  .  .
.  .  .  <c .  .  .  .
va #  v  .  .  .  #  .
.  .  v  .  >  >  v  .
.  s  .  .  .  va .  .
""", "0,5 2,6 2,5 6,6 5,6 4,6 4,0 3,4")


# ---------------------------------------------------------------- 9 次第开锁
_add(69, ("钥匙的次序", "Order of Keys"), r"""
.  >  .  .  .  .  .
.  .  .  .  #  .  >L5
#  .  .  .  .  s  .
.  .  .  ^  .  .  <
>  s  <  .  .  .  #
.  ^L6 #  .  .  .  .
.  .  .  <L4 .  .  .
""", "1,0 0,4 3,3 6,3 3,6 6,1 1,5 2,4",
     tip=("锁上的数字，是还要先送走几支箭才能动它。锁着的箭照样挡路，所以先送谁，得替它留好出口。",
          "The number is how many arrows must leave before it unlocks. A locked arrow still blocks, so plan its exit before you spend the others."))

_add(70, ("数到三", "Count to Three"), r"""
#  .  .  .  .  #
.  .  >  .  .  .
<L2 .  .  .  ^L3 v
.  .  .  .  .  .
x  .  >  .  .  x
.  .  .  ^  ^  ^L2
""", "2,1 3,5 0,2 4,2 4,5 5,5 2,4 5,2")

_add(71, ("两厢", "Two Wings"), r"""
z  .  .  .  .  >L1 s
^  .  .  .  .  <L2 ^
.  <  .  >L4 .  .  ^
.  .  .  .  .  .  .
#  ^  #  .  #  ^L6 #
x  .  .  .  .  .  x
.  ^  .  .  .  .  .
""", "1,2 1,4 1,6 5,0 6,1 0,1 5,1 5,4 6,2 3,2")

_add(72, ("最后一把锁", "The Last Lock"), r"""
.  .  .  .  z  .  <L5 >
.  .  .  .  ^  .  .  .
.  <  #  .  #  .  .  ^
.  .  .  >  .  .  .  .
.  .  .  .  .  .  .  .
vL3 .  .  #  .  #  .  ^L1
.  .  v  .  .  .  .  .
>  .  <L5 z  .  .  .  .
""", "1,2 3,3 7,0 7,2 7,5 6,0 4,1 T0,7 0,7 0,5 2,7 2,6", turns=1)


# ---------------------------------------------------------------- 10 万象归墟
_add(77, ("百川", "Many Rivers"), r"""
.  .  <  .  #  #  .
.  .  ^  .  .  >@ .
.  .  x  .  .  v  .
<  z  >  .  .  z  .
.  ^  .  .  x  >  >
.  .  .  .  .  .  .
.  #  #  .  .  .  .
""", "0,3 2,0 2,1 6,4 5,1 5,4 2,3 5,2 1,4")

_add(78, ("双城", "Two Cities"), r"""
.  v  .  <a o  #  .  .
#  .  .  .  .  vb .  .
.  .  .  .  .  s  <  .
.  .  .  .  .  .  .  .
>  .  .  .  v  .  .  .
>a .  s  .  .  <  .  .
.  .  .  .  .  .  .  #
.  .  #  o  <  .  >b .
""", "1,0 0,5 4,7 4,4 0,4 5,5 6,2 5,1")

_add(79, ("天平", "The Scales"), r"""
.  #  .  .  .  vL2 #  .
.  .  .  .  v  .  >  .
.  .  x  s  z  x  .  .
.  .  .  .  v  ^  .  .
.  .  .  >L6 .  ^  .  .
.  .  .  .  <3 .  .  .
.  #  .  z  s  <2 #  .
.  .  .  .  ^  .  .  <
""", "6,1 4,5 1,5 5,0 4,1 5,3 5,4 3,4 4,3 4,7 5,6 7,7")

_add(80, ("离阵", "Exodus"), r"""
.  .  .  ^L8 .  .  z  <  <
^a .  .  .  .  .  .  .  .
v  .  .  .  .  .  .  #  .
v  .  .  .  #  .  .  x  .
s  .  o  .  .  .  o  <a s
^@ x  ^  .  #  .  .  .  ^L2
.  #  .  v  .  .  >  .  .
.  .  .  .  .  .  .  .  .
.  .  z  .  .  .  .  .  .
""", "0,3 3,6 6,6 8,5 0,5 0,1 0,2 3,0 2,5 7,0 8,0",
     tip=("前面学过的机关，大半都聚在这里。慢慢看，不赶时间。",
          "Most of what you have learned meets here. Take your time."))
