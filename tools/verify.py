# -*- coding: utf-8 -*-
"""完整回归：关卡验收、玩法功能、渲染像素检查、难度曲线单调性。"""
import os
import sys
from collections import Counter

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pygame  # noqa: E402
from core import settings as S      # noqa: E402
from core.board import Level, Game  # noqa: E402
from core.levels import LEVELS      # noqa: E402
from core import solver as SV       # noqa: E402
from ui import widgets as W         # noqa: E402
from ui import render as R          # noqa: E402

ok_all = True


def check(name, cond, extra=""):
    global ok_all
    print("%-34s %s %s" % (name, "PASS" if cond else "FAIL", extra))
    if not cond:
        ok_all = False


def main():
    global ok_all
    pygame.init()
    W.init_fonts()

    # 1. 每关的官方解都能重放通关
    bad = [d["id"] for d in LEVELS
           if not SV.verify(Level.from_dict(d), [tuple(x) for x in d["sol"]])]
    check("80 关官方解可重放通关", not bad, str(bad[:5]))

    # 2. 用 Game 走一遍（含双生、步数、旋转）确认对局层一致
    fails = []
    for d in LEVELS:
        lv = Level.from_dict(d)
        g = Game(lv, hearts=d.get("hearts", 5), limit=d.get("limit", 0))
        for (c, r) in d["sol"]:
            if not g.tap(c, r)[0]:
                fails.append(d["id"])
                break
        if not g.won() and d["id"] not in fails:
            fails.append(d["id"])
    check("对局层按解走能通关", not fails, str(fails[:5]))

    # 3. 步数上限不会卡死官方解
    over = [d["id"] for d in LEVELS
            if d.get("limit") and len(d["sol"]) > d["limit"]]
    check("官方解不超步数上限", not over, str(over[:5]))

    # 4. 误点会扣心跳、撤销可回退
    d = LEVELS[20]
    lv = Level.from_dict(d)
    g = Game(lv, hearts=5)
    illegal = None
    for a in g.st[0]:
        if not g.probe(a[0], a[1])["ok"]:
            illegal = (a[0], a[1])
            break
    if illegal:
        before = g.hearts_left
        g.tap(*illegal)
        check("误点扣心跳", g.hearts_left == before - 1)
    else:
        check("误点扣心跳", True, "(该关首步无非法目标，跳过)")
    n0 = g.left
    g.tap(*d["sol"][0])
    g.undo()
    check("撤销能回到上一步", g.left == n0)

    # 5. 提示给出的一定是合法步
    hint_bad = []
    for d in LEVELS[::7]:
        lv = Level.from_dict(d)
        st = lv.start_state()
        mv = SV.hint(lv, st, d.get("sol"))
        if mv is None or not lv.probe(st, mv[0], mv[1])["ok"]:
            hint_bad.append(d["id"])
    check("提示给出的都是合法步", not hint_bad, str(hint_bad))

    # 6. 难度曲线：章节平均难度应逐章上升
    per = {}
    for d in LEVELS:
        per.setdefault(d["chapter"], []).append(d["stats"]["score"])
    avgs = [sum(v) / len(v) for k, v in sorted(per.items())]
    mono = all(avgs[i] < avgs[i + 1] for i in range(len(avgs) - 1))
    check("章节平均难度逐章上升", mono,
          " ".join("%.0f" % a for a in avgs))

    # 7. 章内难度也递增
    inner = []
    for cid, scores in sorted(per.items()):
        if any(scores[i] > scores[i + 1] for i in range(len(scores) - 1)):
            inner.append(cid)
    check("章内难度递增", not inner, str(inner))

    # 8. 机关覆盖：每种机关都真的出现在关卡里
    seen = Counter()
    for d in LEVELS:
        for m in d["mech"]:
            seen[m] += 1
    need = [S.MECHANIC_ROCK, S.MECHANIC_CRACK, S.MECHANIC_MIRROR,
            S.MECHANIC_PORTAL, S.MECHANIC_STEP, S.MECHANIC_SPIN,
            S.MECHANIC_TWIN, S.MECHANIC_LOCK]
    check("八种机关全部登场", all(seen[m] > 0 for m in need),
          " ".join("%s%d" % (m[:4], seen[m]) for m in need))

    # 9. 渲染像素检查：棋盘区域确实画出了四个方向色的箭头
    surf = pygame.Surface((S.SCREEN_W, S.SCREEN_H))
    d = LEVELS[79]
    lv = Level.from_dict(d)
    view = R.BoardView(lv, pygame.Rect(40, 96, S.SCREEN_W - 380, S.SCREEN_H - 150))
    surf.fill((0, 0, 0))
    R.draw_board(surf, lv, lv.start_state(), view, 1.0)
    hits = {}
    for dd, col in S.DIR_COLOR.items():
        n = 0
        for y in range(view.oy, view.oy + view.bh, 3):
            for x in range(view.ox, view.ox + view.bw, 3):
                if surf.get_at((x, y))[:3] == col:
                    n += 1
        hits[dd] = n
    check("四个方向的箭头都渲染出来", all(v > 20 for v in hits.values()),
          str(hits))

    # 10. 终章棋盘的复杂度
    d = LEVELS[-1]
    check("终章 9x9 且八种机关齐备",
          d["w"] == 9 and len(d["mech"]) >= 8,
          "%dx%d 箭%d 机关%d 自由率%.2f"
          % (d["w"], d["h"], len(d["arrows"]), len(d["mech"]),
             d["stats"]["free_ratio"]))

    print("\n总体:", "ALL PASS" if ok_all else "有问题")
    pygame.quit()
    return 0 if ok_all else 1


if __name__ == "__main__":
    sys.exit(main())
