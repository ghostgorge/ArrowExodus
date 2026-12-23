# -*- coding: utf-8 -*-
"""完整回归：规则、关卡验收、无脑打法、对局层、存档升级、渲染。"""
import json
import os
import sys
import tempfile
import time

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ["HOME"] = os.environ["APPDATA"] = tempfile.mkdtemp()    # 不碰真存档
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pygame  # noqa: E402
import main as G  # noqa: E402
from core import puzzles as P           # noqa: E402
from core import settings as S          # noqa: E402
from core import solver as SV           # noqa: E402
from core.board import Game, Level      # noqa: E402
from core.levels import LEVELS          # noqa: E402

ok_all = True


def check(name, cond, extra=""):
    global ok_all
    print("%s %s  %s" % ("PASS" if cond else "FAIL", name, extra), flush=True)
    ok_all = ok_all and bool(cond)


def rules():
    lv = Level(4, 3, ["....", "..s.", "...."], [(0, 1, S.RIGHT), (1, 1, S.RIGHT)])
    st, a = lv.apply(lv.start_state(), 1, 1)
    st, b = lv.apply(st, 0, 1)
    check("翻镜：同向两支箭先后飞向相反两侧",
          a["path"][-1][2] == S.UP and b["path"][-1][2] == S.DOWN and not st[3])
    lv = Level(3, 1, ["..."], [(0, 0, S.RIGHT), (2, 0, S.LEFT, 0, 0, 1)], {"turns": 1})
    st = lv.start_state()
    nx = lv.turn(st, 0, 0)
    d = {(x[0], x[1]): x[2] for x in nx[0]}
    check("拨转：只转选中的箭、扣一次、旋转箭不跟着转",
          d == {(0, 0): S.DOWN, (2, 0): S.LEFT} and nx[4] == 0
          and lv.turn(nx, 0, 0) is None)
    g = Game(lv)
    g.turn(0, 0)
    g.undo()
    check("拨转可以撤销并退还次数", g.st == st and g.turns_left == 1)


def levels():
    lvs = {d["id"]: Level.from_dict(d) for d in LEVELS}
    check("共 80 关，编号连续", [d["id"] for d in LEVELS] == list(range(1, 81)))
    bad = [i for i, d in enumerate(LEVELS, 1) if not SV.verify(lvs[i], d["sol"])]
    check("官方解可重放通关", not bad, bad)
    fails = []
    for d in LEVELS:
        g = Game(lvs[d["id"]], hearts=d["hearts"], limit=d.get("limit", 0))
        if not all(g.play(tuple(m)) for m in d["sol"]) or not g.won() \
                or g.stars() != 3 or not g.flawless():
            fails.append(d["id"])
    check("对局层按解走：三星且一气呵成", not fails, fails)
    bad = [d["id"] for d in LEVELS if d.get("kind") == "puzzle" and
           P.parse_board(P.format_board(lvs[d["id"]]))[2:] !=
           (d["rows"], [list(a) for a in sorted(map(tuple, d["arrows"]),
                                                key=lambda a: (a[1], a[0]))])]
    check("谜局字符盘往返一致", not bad, bad)


def puzzles():
    """谜局的底线：八种无脑打法全灭，随便点基本赢不了。"""
    dumb, loose, dead, rows = [], [], [], {}
    for d in LEVELS:
        if d.get("kind") != "puzzle":
            continue
        lv = Level.from_dict(d)
        won = SV.brainless(lv)
        if won:
            dumb.append((d["id"], won))
        rnd = SV.random_win(lv, 200000)
        if rnd > 0.42:
            loose.append((d["id"], round(rnd, 2)))
        if not set(d["mech"]) & set(S.TRAP_MECHS):
            dead.append(d["id"])
        rows.setdefault(d["chapter"], []).append((rnd, len(d["arrows"])))
    check("八种无脑打法在每一关谜局都失败", not dumb, dumb)
    check("随便点的通关率都不超过 42%", not loose, loose)
    check("每关谜局都有能走死的机关", not dead, dead)
    print("     章  随便点的通关率（四关）        箭数")
    for ch, xs in sorted(rows.items()):
        print("     %-3d %s   %s" % (ch, " ".join("%5.1f%%" % (r * 100) for r, _ in xs),
                                    " ".join("%2d" % n for _, n in xs)))
    first = sum(r for r, _ in rows[1] + rows[2] + rows[3]) / 12
    last = sum(r for r, _ in rows[8] + rows[9] + rows[10]) / 12
    check("后三章明显难于前三章", last < first / 2, "%.3f -> %.3f" % (first, last))


def helpers():
    slow, wrong, lied = [], [], []
    for d in LEVELS:
        lv = Level.from_dict(d)
        t = time.time()
        mv, dead = SV.hint(lv, lv.start_state(), d["sol"])
        slow.append(time.time() - t)
        if mv is None or dead or lv.play(lv.start_state(), mv) is None:
            wrong.append(d["id"])
        if d.get("kind") != "puzzle":
            continue
        # 故意走进死局：提示必须如实说"没救了"，并且能退回岔路口
        g = Game(lv)
        ex = SV.Explorer(lv)
        for _ in range(60):
            nxt = [m for m in lv.all_moves(g.st) if not ex.alive(lv.play(g.st, m))]
            if nxt:
                g.play(nxt[0])
                break
            g.play(ex.next_move(g.st))
        mv, dead = SV.hint(lv, g.st, d["sol"])
        i = SV.last_safe_index(lv, g.stack)
        if mv is not None or not dead or i != len(g.stack) - 2:
            lied.append(d["id"])
    check("开局提示合法", not wrong, wrong)
    check("提示不卡顿", max(slow) < 1.2, "最慢 %.2fs" % max(slow))
    check("死局如实告知，且能退回岔路口", not lied, lied)


def saves():
    from core.save import Save, save_dir
    os.makedirs(save_dir(), exist_ok=True)
    with open(os.path.join(save_dir(), "save.json"), "w") as f:
        json.dump({"version": 1, "stars": {"1": 3, "6": 2}, "dust": 7,
                   "settings": {"sfx": 0.2}, "seen_codex": []}, f)
    sv = Save()
    check("旧存档升级：星数保留，重做的关标成新关",
          sv.total_stars() == 5 and sv.data["fresh"] == [6] and sv.data["dust"] == 7
          and sv.st["sfx"] == 0.2 and sv.data["version"] == 2)
    sv.wipe()
    check("清空存档保留设置", sv.total_stars() == 0 and sv.st["sfx"] == 0.2)


def click(app, scene, pos, button=1):
    scene.event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, pos=pos, button=button))


def scenes():
    app = G.App()
    surf = app.canvas
    for d in LEVELS:                                # 每关都真的用鼠标点一遍
        ps = G.PlayScene(app, d["id"])
        for mv in d["sol"]:
            x, y = ps.view.center(mv[0], mv[1])
            click(app, ps, (int(x), int(y)), 3 if len(mv) == 3 else 1)
        if ps.result != "win" or ps.win_info[0] != 3:
            check("第 %d 关鼠标通关" % d["id"], False, ps.result)
        ps.draw(surf)
    check("80 关用鼠标连点（不等动画）全部三星", app.save.total_stars() == 240,
          app.save.total_stars())

    ps = G.PlayScene(app, 1)
    d0 = app.save.data["dust"]
    ps.do_hint()
    check("提示扣 1 星尘并降到两星", app.save.data["dust"] == d0 - 1
          and ps.game.stars() == 2)
    ps = G.PlayScene(app, 21)
    lv = ps.level
    ex = SV.Explorer(lv)
    while not ps.result:
        legal = lv.legal_moves(ps.game.st)
        ps.tap(next((m for m in legal if not ex.alive(lv.play(ps.game.st, m))), legal[0]))
    check("走死后棋盘停在原地，给出补救横幅", ps.result == "stuck" and ps.soft)
    ps.do_rewind()
    check("回到岔路口之后局面可解", ps.result is None and ex.alive(ps.game.st))

    t0, n = time.time(), 0
    heavy = G.PlayScene(app, 76)
    heavy.draw(surf)
    while time.time() - t0 < 1.0:
        heavy.update(1 / 60.0)
        heavy.draw(surf)
        n += 1
    check("满盘 34 箭每帧耗时", n > 90, "约 %d 帧/秒" % n)
    for lang in ("en", ""):
        G.W.init_fonts(lang)
        for sc in (G.TitleScene(app), G.ChapterScene(app), G.LevelScene(app, 10),
                   G.PlayScene(app, 80), G.CodexScene(app, 3), G.SettingsScene(app)):
            for _ in range(5):
                sc.update(0.3)
                sc.draw(surf)
    check("中英文全部场景可渲染", True)
    pygame.quit()


def main():
    for part in (rules, levels, puzzles, helpers, saves, scenes):
        part()
    print("\n总体:", "ALL PASS" if ok_all else "有问题")
    return 0 if ok_all else 1


if __name__ == "__main__":
    sys.exit(main())
