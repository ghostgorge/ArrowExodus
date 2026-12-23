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


def _add(lid, name, board, sol, turns=0, tip=None, ask=None, aha=None, key="", idea=""):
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
        d.update(ask=ask, aha=aha, key=[int(k) - 1 for k in key.split()],
                 idea=idea.split())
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
          "Head to head, neither can leave. Right-click one to twist it 90 degrees clockwise. Where will it fly, and who does that free?"))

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

_add(8, ("七连环", "Seven Links"), r"""
v  .  .  .  .  <
v  .  .  .  .  ^
.  .  .  .  .  .
v  >  .  .  >  ^
^  .  .  .  .  >
.  .  .  .  .  .
""", "5,4 T0,4 0,4 0,3 0,1 0,0 5,0 5,1 5,3 4,3 1,3", turns=1,
     idea="KNOTS", key="2",
     ask=("互相堵死的圈有好几个，拨转却只有一次。有没有哪支箭，每个圈都绕不开它？",
          "There are several deadlocked loops but only one turn. Is there an arrow that every loop runs through?"),
     aha=("互相堵死的圈一共有七个，却个个都要经过同一支箭。拧开它，全盘都松了。",
          "There are seven deadlocked loops, and every one of them runs through the same arrow. Turn it and the whole board comes loose."))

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

_add(16, ("回头是岸", "About-Face"), r"""
>  .  <  .  #  .
#  >  ^  .  .  .
>  >  ^  .  .  .
.  .  .  ^  .  .
.  .  .  .  .  .
.  .  .  .  .  .
""", "T0,0 T0,0 0,0 2,0 2,1 2,2 1,2 1,1 0,2 3,3", turns=2,
     idea="TURNROCK", key="1 2",
     ask=("两次拨转，一定要分给两支箭吗？",
          "Do two turns have to go to two different arrows?"),
     aha=("第一下拧完正对着石头，看着像废了。接着再拧一下，它就掉头飞走了：两次拨转，全给同一支箭。",
          "The first twist leaves it facing a rock, which looks wasted. Twist the same arrow again and it turns right around."))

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

_add(23, ("破釜沉舟", "Burn the Boats"), r"""
.  .  .  .  .  .  .
.  #  x  .  <  #  .
.  >  .  .  .  x  .
^  .  .  .  .  >  >
.  x  .  .  v  ^  .
<  #  .  >  x  #  .
.  .  ^  .  .  .  .
""", "0,3 0,5 3,5 4,1 2,6 4,4 6,3 5,3 5,4 1,2")

_add(24, ("名额", "No Vacancy"), r"""
.  .  #  .  #  .  .
#  x  v  <  >  x  #
.  .  x  .  x  .  .
.  ^  >  >  ^  ^  .
.  .  ^  .  <  .  .
""", "4,1 4,3 5,3 3,3 2,3 2,4 2,1 3,1 1,3 4,4",
     idea="QUOTA", key="1 2 6 8",
     ask=("先别撞。数两样东西：墙有几面？墙全拆光也照样被石头挡住的箭，有几支？",
          "Count two things first. How many walls? How many arrows would still hit rock if every wall were gone?"),
     aha=("四支箭对着石头，只能撞墙离场。墙也正好四面，所以一面都不能浪费在别的箭身上。",
          "Four arrows face rock and can only leave by smashing a wall. There are exactly four walls, so no other arrow may touch one."))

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

_add(30, ("排队", "The Queue"), r"""
.  ^  .  \  .  .
>  .  v  s  .  .
.  >  .  ^  .  .
^  .  v  <  .  .
.  .  .  .  .  .
.  .  .  .  .  .
""", "1,0 2,3 2,1 0,1 3,2 0,3 3,3 1,2")

_add(31, ("回廊", "Cloister"), r"""
v  .  .  /  .  <
.  .  .  .  .  ^
.  .  .  .  .  .
.  .  .  .  .  .
>  .  .  .  .  ^
s  <  v  v  <  .
""", "3,5 5,0 2,5 5,1 5,4 0,4 0,0 1,5 4,5")

_add(32, ("绕梁", "Full Circle"), r"""
/  .  .  .  .  .  \
.  v  .  v  .  <  .
.  .  .  v  .  .  .
.  .  .  s  <  .  .
>  .  .  .  .  v  v
.  >  .  .  .  >  .
\  .  .  >  .  .  z
""", "6,4 5,5 1,5 1,1 5,4 0,4 3,6 4,3 3,2 3,1 5,1",
     idea="LOOP", key="7",
     ask=("翻镜不认人。一支箭要是绕了一圈回来，看到的会是镜子的哪一面？",
          "A flip mirror treats every pass the same. If an arrow comes round again, which side will it see?"),
     aha=("它绕着四面镜子飞了整整一圈。回来时，那面镜子已经被它自己翻过来了，正好放它出去。",
          "It flew all the way round the four mirrors. Its own first pass had already flipped the last one, so the door was open."))

# ---------------------------------------------------------------- 5 门中穿行
_add(37, ("此出彼入", "In Here, Out There"), r"""
.  .  .  .  .  .  o
.  z  .  .  #  .  .
.  .  .  .  #  v  .
v  .  .  <  .  <  .
.  .  #  .  .  .  .
.  .  #  >  v  z  .
o  .  .  .  .  .  v
""", "4,5 6,6 0,3 3,3 5,3 5,2 3,5",
     tip=("从一扇门进去，从另一扇同方向出来。两扇门连着，等于两行箭互相挡路。",
          "Enter one portal, leave the other in the same direction. Linked rows block each other."))

_add(38, ("借道", "Shortcut"), r"""
^  .  <  <  .  .
o  .  x  .  .  #
.  .  .  .  .  .
.  .  .  .  .  .
#  .  >  x  <  o
.  .  .  ^  .  .
""", "0,0 2,0 3,0 4,4 2,4 3,5")

_add(39, ("四门阵", "Four Gates"), r"""
.  .  .  .  .  #  .  o
z  <  .  .  v  .  .  #
>  .  .  .  .  v  .  .
^  v  .  .  .  .  .  o
o  >  .  .  .  >  .  .
.  .  .  .  .  .  .  v
#  .  .  .  .  .  >  z
o  .  #  .  .  .  .  .
""", "4,1 5,4 1,4 1,3 5,2 0,2 0,3 1,1 7,5 6,6")

_add(40, ("衔尾", "Ouroboros"), r"""
>  ^  .  o  >  v  >
v  .  .  .  .  .  v
s  .  .  <  .  .  .
o  .  >  z  ^  .  o
.  .  .  .  .  .  .
.  .  .  .  .  >  .
.  .  .  o  .  .  .
""", "1,0 6,1 5,5 5,0 6,0 4,0 4,3 3,2 0,1 2,3 0,0",
     idea="SELF", key="8",
     ask=("箭飞走以后，它原来站的那一格，会变成什么？",
          "Once an arrow takes off, what becomes of the cell it was standing on?"),
     aha=("箭一动身，原来的位置就空了。它从门里绕回来，正好穿过自己刚刚腾出来的那一格。",
          "The moment an arrow leaves, its cell is empty. This one came back through a portal and flew straight across the spot it had just left."))

# ---------------------------------------------------------------- 6 寸步为营
_add(45, ("让路", "Make Way"), r"""
<  .  .  <  .  .
^  .  >1 .  v  .
.  .  .  ^3 <  .
.  x  #  #  x  .
.  #  .  .  #  .
.  .  .  .  .  .
""", "0,0 0,1 3,0 3,2 4,2 4,1 2,1 3,1 4,1 5,1",
     tip=("步数箭点一下只走圈里写的格数。它停在哪，就挡在哪；它往前撞，也能撞碎裂墙。",
          "A step arrow moves only the number of cells shown. Wherever it stops, it blocks. It can smash walls too."))

_add(46, ("挪一步", "One Step"), r"""
.  .  .  .  .  .
#  ^  v  .  .  .
.  >1 x  <  .  #
#  .  .  x  .  .
.  .  .  .  .  #
v1 .  .  .  .  .
""", "0,5 1,1 1,2 2,1 3,2")

_add(47, ("搬运工", "Porters"), r"""
.  .  .  v  .  .  .
#  .  .  .  >  .  >1
>2 .  v3 x  <  .  #
.  .  .  <  .  .  .
#  .  .  x  .  .  .
.  <2 .  .  .  .  #
.  .  .  .  .  .  .
""", "1,5 3,3 6,1 4,1 2,2 2,5 0,2 2,2 3,0 4,2")

_add(48, ("扳道工", "The Switchman"), r"""
^  <  .  .  .  .
>1 z  .  .  s  .
.  .  .  .  .  .
.  .  .  .  ^  .
.  s  .  <  .  <
.  .  .  .  ^1 .
""", "4,5 0,1 1,2 1,3 0,4 3,4 0,0 1,0 4,3 4,4 4,3 4,2 5,1 5,4",
     idea="STEPSW", key="2 4",
     ask=("带数字的箭路过翻镜，也会把它翻面。除了离场，它还能替别人做点什么？",
          "A step arrow flips mirrors too. Besides leaving, what could it do for the others?"),
     aha=("步数箭路过翻镜，镜子照样翻面，它自己却还留在盘上。先让它当扳道工，替别人把道岔扳好。",
          "A step arrow flips the mirror and stays on the board. Use it as a switchman and set the points for everyone else."))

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

_add(54, ("齿轮", "Gears"), r"""
.  .  .  .  .  .  .
.  .  .  .  .  .  .
#  .  #  .  #  .  #
.  >  >@ v  v@ .  .
.  v  .  .  <  .  .
.  .  .  .  >@ .  .
.  .  #  v  #  .  .
""", "1,4 3,6 3,3 4,3 2,3 1,3 4,5 4,4")

_add(55, ("四时", "Four Seasons"), r"""
#  .  .  <@ #  .  #
.  >  .  .  .  .  .
#  .  .  .  .  .  .
v@ .  .  .  .  .  .
.  .  ^  .  .  v  #
.  ^  .  >  .  .  .
#  >@ #  .  >@ .  #
""", "1,1 0,3 1,5 1,6 2,4 4,6 3,5 3,0 5,4")

_add(56, ("空转", "The Idle Lap"), r"""
.  .  .  .  .  .  .
.  .  .  .  .  .  .
.  .  /  >1 \  .  <
.  .  v  .  v  .  .
.  .  \  >@ s  >@ <@
.  .  .  .  >  .  .
.  .  >  .  .  .  .
""", "4,5 3,4 5,4 2,3 6,4 4,3 3,2 4,3 3,4 2,3 3,2 4,3 5,4 6,4 6,2 2,6",
     idea="LAP", key="12",
     ask=("绕了一圈又回到原地，真的等于什么都没做吗？",
          "It went all the way round and ended up where it began. Did nothing really change?"),
     aha=("这一圈没有白走。它头一回路过时把镜子翻了面，再绕回来，出口就开了。",
          "The lap was not wasted. Its first pass flipped the mirror, so the second time round the way out was open."))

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

_add(63, ("生死与共", "For Better or Worse"), r"""
.  .  .  .  >b .  s  .
.  .  .  .  vb .  ^c .
.  #  .  .  .  .  #  .
.  .  .  .  .  .  .  .
.  .  .  <c .  .  .  .
va #  v  .  .  .  #  .
.  .  v  .  >  >  v  .
.  s  .  .  .  va .  .
""", "0,5 2,6 2,5 6,6 5,6 4,6 4,0 3,4")

_add(64, ("负负得正", "Two Negatives"), r"""
.  .  .  .  v  .  .
.  >a .  .  >  .  .
.  >  s  <  z  .  .
.  .  >  >  ^  .  .
.  >b z  va s  <  .
.  .  ^b .  .  .  .
.  .  .  .  .  .  .
""", "4,1 3,4 4,0 4,3 3,3 2,3 3,2 1,4 5,4 1,2",
     idea="TWINSW", key="8",
     ask=("一支箭路过，镜子翻一面。要是两支箭同时路过呢？",
          "One arrow flips a mirror once. What if two arrows cross it together?"),
     aha=("双生同时穿过同一面翻镜，翻两次等于没翻。道岔原封不动，后面的箭照走不误。",
          "Twins crossing the same mirror flip it twice, which is no flip at all. The track stays set for whoever comes next."))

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

_add(71, ("最后一把锁", "The Last Lock"), r"""
.  .  .  .  z  .  <L5 >
.  .  .  .  ^  .  .  .
.  <  #  .  #  .  .  ^
.  .  .  >  .  .  .  .
.  .  .  .  .  .  .  .
vL3 .  .  #  .  #  .  ^L1
.  .  v  .  .  .  .  .
>  .  <L5 z  .  .  .  .
""", "1,2 3,3 7,0 7,2 7,5 6,0 4,1 T0,7 0,7 0,5 2,7 2,6", turns=1)

_add(72, ("按捺", "Hold Your Fire"), r"""
>  x  v  .  v  .  >
.  ^  .  .  .  >  .
.  .  .  .  .  .  .
.  .  vL2 .  v  .  .
.  .  .  .  .  .  .
#  >  x  <L5 x  v  #
.  .  .  .  .  .  .
""", "5,1 0,0 5,5 6,0 1,1 3,5 2,3 2,0 1,5 4,3 4,0",
     idea="HOLD", key="6 7",
     ask=("锁开了，箭也飞得动。可它这一走，会用掉谁的墙？",
          "It is unlocked and free to go. But whose wall would it be using up?"),
     aha=("锁一开它就能往下撞墙，可那面墙要留给锁得更久的那支箭。能走不等于该走，忍到那边先撞开，它自己就有路了。",
          "Once unlocked it can smash the wall below, but that wall is for the arrow that stays locked longer. Hold it back until the other one breaks through, and its road is clear."))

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

_add(79, ("合流", "Confluence"), r"""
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

_add(80, ("清道", "Clearing the Track"), r"""
/  x  .  v  <  x  \
.  ^  .  ^@ .  .  .
.  .  .  .  .  .  .
^  ^  .  s  .  ^  >@
^  .  .  .  .  .  .
.  .  .  ^  .  .  .
\  .  .  ^  .  .  z
""", "6,3 3,1 5,3 3,5 3,0 4,0 0,3 1,1 1,3 3,6 0,4",
     idea="LOOP SACRIFICE", key="3 11",
     ask=("四角的镜子连成一条环线，环线上却横着两面墙。谁去撞，谁来跑？",
          "The corner mirrors form a circuit, with two walls across it. Who breaks them, and who gets to run?"),
     aha=("先有两支箭舍身撞开环线上的墙，最后一支才能绕满一整圈。等它回来，角上的镜子已经被它自己翻好了。",
          "Two arrows give themselves up to clear the walls, and only then can the last one run a full lap. By the time it returns, its own first pass has set the mirror."))

# ---------------------------------------------------------------- 11 电光石火
_add(81, ("两清", "Called Even"), r"""
.  .  .  <a .  .  .
.  .  .  .  va .  .
.  <  z  <  s  <b .
v  <  <  .  <  .  .
.  .  s  v  z  <b .
>  .  ^  .  .  .  .
.  .  .  .  .  .  .
""", "3,4 2,5 0,5 1,2 0,3 1,3 2,3 4,3 5,2 4,1 3,2",
     idea="TWINSW", key="9",
     ask=("有一面镜子，你不希望它被翻动。谁能穿过去，又不留下痕迹？",
          "There is a mirror you do not want changed. Who can pass through and leave no trace?"),
     aha=("两支箭一起穿过，翻过去又翻回来，镜子就当没人来过。要紧的那面镜子，得留给双生去过。",
          "Two arrows cross together, flip it over and back, and the mirror never knows. The mirror that matters is for the twins."))

_add(82, ("侧身", "Sidestep"), r"""
/  .  .  .  .  .  \
.  .  .  ^  .  .  .
>  .  .  .  .  .  v
.  >  v  s  >  v  .
v  .  .  ^  .  .  .
.  .  .  ^  .  .  v
\  .  .  .  .  .  z
""", "T6,5 2,3 5,3 4,3 3,1 1,3 3,4 3,5 6,5 6,2 0,2 0,4", turns=1,
     idea="TURNFREE LOOP", key="1 12",
     ask=("右下那支箭本来就能飞。可它一飞，会碰到什么？",
          "The arrow at the lower right can already fly. What would it touch on the way out?"),
     aha=("它明明能直接飞走，可那样会把角上的镜子多翻一次。拧它一下，让它从侧面离场。",
          "It could have flown straight out, but that would flip the corner mirror once too often. Turn it, and let it leave by the side."))

_add(83, ("两头扳道", "Two Switchmen"), r"""
.  >  >  >1 >  s
.  .  .  .  .  .
.  .  .  .  .  .
.  .  .  .  .  .
.  .  .  .  .  .
.  >1 ^  ^  >  z
""", "4,0 3,0 4,0 5,1 5,2 5,3 5,4 4,5 2,0 3,5 2,5 1,5 2,5 3,5 4,5 5,4 5,3 5,2 5,1 1,0",
     idea="STEPSW", key="3 15",
     ask=("盘上有两支带数字的箭。要紧的不是它们去哪，而是路过哪。",
          "Two arrows carry numbers. What matters is not where they go but what they pass."),
     aha=("两支步数箭，两个扳道工。它们每路过一次角上的镜子，就替别人改一次道，自己反倒不急着走。",
          "Two step arrows, two switchmen. Each pass through a corner mirror resets the track for someone else."))

_add(84, ("寸劲", "One-Inch Punch"), r"""
.  .  #  .  .  .
.  .  <  v1 .  .
.  >1 x  x  <  #
.  v  .  x  <  .
.  .  ^  ^  .  .
.  .  .  #  .  .
""", "2,4 1,2 2,2 3,1 3,2 4,2 3,4 1,3 4,3 2,1",
     idea="STEPWALL QUOTA", key="3 5",
     ask=("步数箭一次只挪一格。可要是墙就在它面前呢？",
          "A step arrow only moves one cell. But what if the wall is right in front of it?"),
     aha=("步数箭走不远，却撞得碎墙。让它们一格一格挪到墙跟前，拿自己换一条路。",
          "Step arrows do not get far, but they can break walls. Walk them up to the wall and trade them for an open road."))

_add(85, ("压轴", "Last Act"), r"""
z  .  <  .  .  >  s
>  v  .  .  .  .  .
.  .  .  .  .  .  ^
.  .  .  ^  .  .  .
^  .  .  .  .  .  .
v  .  .  .  .  .  v
s  >  .  .  ^  ^  z
""", "5,0 5,6 4,6 1,6 6,5 0,5 3,3 1,1 0,1 0,4 2,0 6,2",
     idea="FIRSTLAST", key="12",
     ask=("开局就能飞的箭里，有一支千万不能先走。",
          "One of the arrows that can fly right now must not go early."),
     aha=("它开局一步就能走，却要留到最后一个。“能走的先走”是最自然的想法，也正是这一关的坑。",
          "It could leave on move one, yet it has to go last. Taking whatever is free is the natural idea, and here it is the trap."))

_add(86, ("按兵不动", "Stand By"), r"""
.  .  ^  .  vL5 .  .
>  >L1 x  .  x  <  ^
.  .  ^  .  ^  .  .
.  .  .  .  #  .  .
<  .  .  <  .  .  <
.  .  .  .  .  .  .
.  .  .  .  .  .  .
""", "6,1 0,4 2,0 3,4 6,4 4,0 5,1 1,1 2,2 0,1 4,2",
     idea="HOLD", key="6 8",
     ask=("左边那面墙，该由谁来撞？答案不是离它最近的那支。",
          "Who should smash the wall on the left? Not the arrow closest to it."),
     aha=("墙要留给最远处那支箭来撞，而它面前还隔着另一面墙、另一把锁。锁开了也得按兵不动，等这一串走完。",
          "That wall is for the farthest arrow, which is itself behind another wall and another lock. Unlocked or not, stand by until that chain has played out."))

_add(87, ("拆墙的人", "The Wallbreaker"), r"""
.  .  .  .  .  .  .
.  .  v  .  #  .  .
.  #  >  x  v  <  .
.  >  x  .  x  .  .
.  v  ^  x  ^  .  .
.  .  #  ^  >  >  .
.  >  .  .  .  .  .
""", "4,4 1,6 3,5 1,4 5,5 4,5 4,2 5,2 2,2 2,1 2,4 1,3",
     idea="SACRIFICE", key="3",
     ask=("谁都在等别人先把墙撞开。那谁来撞？",
          "Everyone is waiting for someone else to break the wall. So who does it?"),
     aha=("等别人拆了墙，它本来飞得出去。可要是它也等，就没有人拆墙了。",
          "If someone else broke the wall, it could fly free. But if it waits too, nobody breaks the wall."))

_add(88, ("离阵", "Exodus"), r"""
/  .  <  .  .  >  .  \
.  .  .  .  .  .  ^  .
v  .  .  .  .  .  .  .
.  .  .  .  ^  .  .  .
x  .  <  .  .  .  .  x
v  .  .  .  .  .  .  v
.  >  .  .  .  .  .  >
\  .  .  .  .  >L5 ^L5 z
""", "4,3 7,6 1,6 7,5 6,1 6,7 5,7 0,5 5,0 0,2 2,0 2,4",
     idea="LOOP", key="11",
     ask=("跑道上有墙，有锁，还有挡路的箭。谁来跑这最后一圈？",
          "The track has walls, locks and arrows in the way. Who runs the last lap?"),
     aha=("墙撞开，锁解开，跑道空出来，它才起跑。绕场整整一圈，穿过自己出发的那一格，镜子才放它离阵。",
          "Walls down, locks off, track clear: only then does it run. A full lap, straight across its own starting cell, and the mirror finally lets it out."))
