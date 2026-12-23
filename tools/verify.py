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
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [ROOT, os.path.join(ROOT, "tools")]

import curve as C  # noqa: E402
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
    check("共 88 关，编号连续", [d["id"] for d in LEVELS] == list(range(1, 89))
          and S.TOTAL_LEVELS == 88)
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


def climb():
    """由易到难，和"没想到那个念头就无解"。算法见 tools/curve.py。"""
    ds = {d["id"]: d for d in LEVELS if d.get("kind") == "puzzle"}
    res = {r[0]: r for r in C.study_all(ds.values())}
    chs = {}
    for lid, d in sorted(ds.items()):
        chs.setdefault(d["chapter"], []).append(res[lid])
    print("     章  要往前想几步        盲打通关率")
    for ch, xs in chs.items():
        print("     %-3d %-18s %s" % (ch, " ".join(str(x[3]) for x in xs),
                                      " ".join("%.3g%%" % (x[2] * 100) for x in xs)))
    ks = {ch: [x[3] for x in xs] for ch, xs in chs.items()}
    check("每章之内只升不降", all(k == sorted(k) for k in ks.values()))
    ends = [ks[c][-1] for c in sorted(ks)]
    check("每章收官关一章不比一章容易", ends == sorted(ends) and ends[0] >= 4, ends)
    check("没有一关能靠'别马上卡死'混过去", min(min(k) for k in ks.values()) >= 1)
    check("第十一章按盲打通关率从高到低排",
          [x[2] for x in chs[11]] == sorted((x[2] for x in chs[11]), reverse=True))
    odd = [d["id"] for d in LEVELS if d.get("aha")]
    check("奇局：每章第八关，加第十一章全部，共 18 道",
          odd == [c * 8 for c in range(1, 11)] + list(range(81, 89)))
    loose = [(r[0], r[4]) for r in res.values() if r[4]]
    check("奇局的念头全都非有不可（禁掉就无解）",
          not loose and all(ds[i]["idea"] for i in odd), loose)


def words():
    """提示和揭晓词放得下、不缺字。"""
    from fontTools.ttLib import TTFont
    import re
    src = "".join(open(os.path.join(ROOT, *p.split("/")), encoding="utf-8").read()
                  for p in ("main.py", "ui/widgets.py", "ui/render.py", "core/puzzles.py",
                            "core/settings.py"))
    # 界面文字都写在字符串字面量里；注释里的字不要求有
    need = set()
    for lit in re.findall(r'"((?:[^"\\\n]|\\.)*)"', re.sub(r'""".*?"""', "", src, flags=re.S)):
        need |= {c for c in lit if ord(c) > 126}
    for f in ("NotoSansSC-Regular.ttf", "NotoSansSC-Bold.ttf"):
        have = set(TTFont(os.path.join(ROOT, "assets", "font", f)).getBestCmap())
        miss = sorted(c for c in need if ord(c) not in have)
        check("字体不缺字 " + f, not miss, "".join(miss))
    app, bad = G.App(), []
    for touch in (False, True):
        G.W.TOUCH = G.TOUCH = touch
        for lang in ("", "en"):
            G.W.init_fonts(lang)
            for d in LEVELS:
                texts = [d[k] for k in ("tip", "ask", "aha") if d.get(k)]
                if not texts:
                    continue
                room = 548 - 16 - (334 if d.get("turns") else 262)
                for t in texts:
                    lines = G.W.wrap(G.how(*t), 16, 236)
                    if 54 + len(lines) * 25 > room:
                        bad.append((d["id"], "touch" if touch else "", lang, len(lines)))
                if d.get("aha") and len(G.W.wrap(G.W.T(*d["aha"]), 20, 460)) > 4:
                    bad.append((d["id"], "card", lang))
    G.W.TOUCH = G.TOUCH = False
    G.W.init_fonts("")
    check("提示在右栏里放得下（中英文，桌面与触屏）", not bad, bad)
    app.save.wipe()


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
    check("1.0 存档升级：星数保留，重做的关标成新关",
          sv.total_stars() == 5 and sv.data["fresh"] == [6] and sv.data["dust"] == 7
          and sv.st["sfx"] == 0.2 and sv.data["version"] == 5)
    with open(sv.path, "w") as f:
        json.dump({"version": 2, "stars": {"5": 3, "8": 3}, "dust": 1, "fresh": [5],
                   "flawless": {"5": 1, "8": 1}, "settings": {"sfx": 0.2}}, f)
    s2 = Save()
    check("1.5 存档升级：只有换过的关标成新关",
          s2.data["fresh"] == [5, 8] and s2.data["flawless"] == {"5": 1}
          and s2.total_stars() == 6)
    with open(sv.path, "w") as f:
        json.dump({"version": 3, "stars": {"5": 9, "x": 1, "999": 3}, "dust": "4"}, f)
    s3 = Save()
    check("别的版本写的存档：不认识的丢掉，不崩",
          s3.data["stars"] == {"5": 3} and s3.data["dust"] == 4)
    with open(sv.path, "w") as f:
        f.write('{"stars": [1, 2')
    check("坏存档：从头开始", Save().total_stars() == 0)
    sv.wipe()
    check("清空存档保留设置", sv.total_stars() == 0 and sv.st["sfx"] == 0.2)


def click(app, scene, pos, button=1):
    scene.event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, pos=pos, button=button))


def touch(app):
    """触屏：按下看出路，松手发射，滑开取消。"""
    G.TOUCH = True
    ps = G.PlayScene(app, 1)
    x, y = (int(v) for v in ps.view.center(*ps.d["sol"][0]))
    ev = pygame.event.Event
    down = ev(pygame.MOUSEBUTTONDOWN, pos=(x, y), button=1)
    ps.event(down)
    seen = ps.hover is not None and not ps.game.moves
    ps.event(ev(pygame.MOUSEMOTION, pos=(5, 5), rel=(0, 0), buttons=(1, 0, 0)))
    ps.event(ev(pygame.MOUSEBUTTONUP, pos=(5, 5), button=1))
    away = ps.game.moves == 0
    ps.event(down)
    ps.event(ev(pygame.MOUSEBUTTONUP, pos=(x, y), button=1))
    check("触屏：按下预览、滑开取消、松手发射", seen and away and ps.game.moves == 1)
    G.TOUCH = False
    app.window = pygame.display.set_mode((1600, 720))
    app._recalc()
    app.stack = [ps]
    app.render()
    app.present()
    e = app.map_event(ev(pygame.MOUSEBUTTONDOWN, pos=(224 + x, y), button=1))
    back = app.map_event(ev(pygame.KEYDOWN, key=pygame.K_AC_BACK))
    check("宽屏两侧补天空，点击坐标不偏；安卓返回键等于 Esc",
          e.pos == (x, y) and back.key == pygame.K_ESCAPE)
    app.apply_display()


def android():
    """安卓主循环：系统发来的尺寸变化、切后台、切回来，都不能让游戏重建窗口或崩掉。"""
    ev, keep = pygame.event.Event, (G.ANDROID, pygame.display.set_mode)
    G.ANDROID, calls = True, []
    pygame.quit()                       # 手机上窗口是从零开的；普通窗口不能半路换成 SCALED
    try:
        app = G.App()
        size = app.window.get_size()
        pygame.display.set_mode = lambda *a, **k: calls.append(a)
        todo = [ev(pygame.VIDEORESIZE, size=(2340, 1080), w=2340, h=1080),
                ev(pygame.APP_WILLENTERBACKGROUND), ev(pygame.APP_DIDENTERBACKGROUND),
                ev(pygame.APP_WILLENTERFOREGROUND), ev(pygame.APP_DIDENTERFOREGROUND),
                ev(pygame.VIDEORESIZE, size=(1080, 2340), w=1080, h=2340),
                ev(pygame.WINDOWFOCUSLOST), ev(pygame.WINDOWFOCUSGAINED),
                ev(pygame.KEYDOWN, key=pygame.K_F11, mod=0, unicode="")]
        seen = len(todo)
        tick = app.scene.update

        def step(dt):
            tick(dt)
            if todo:
                pygame.event.post(todo.pop(0))
            else:
                app.running = False
        app.scene.update = step
        app.run()
        ok = not calls and not todo
    finally:
        G.ANDROID, pygame.display.set_mode = keep
    pygame.init()
    pygame.display.set_mode((64, 64))
    G.W.init_fonts("")
    check("安卓：转屏、切后台再回来都不重建窗口", ok, (size, seen, calls))


def scenes():
    app = G.App()
    surf, slow = app.canvas, 0
    for d in LEVELS:                                # 每关都真的用鼠标点一遍
        ps = G.PlayScene(app, d["id"])
        for mv in d["sol"]:
            x, y = ps.view.center(mv[0], mv[1])
            click(app, ps, (int(x), int(y)), 3 if len(mv) == 3 else 1)
        if ps.result != "win" or ps.win_info[0] != 3:
            check("第 %d 关鼠标通关" % d["id"], False, ps.result)
        if d.get("aha"):
            want = {tuple(d["sol"][k]) for k in d["key"]}
            if ps.sparked != want or sum(k for _, k in ps.replay.runs) != len(want):
                check("第 %d 关关键步放电" % d["id"], False, (ps.sparked, want))
        n = 0
        while ps.res_t < .5 and n < 900:            # 回放必须自己走完，露出结算卡
            ps.update(1 / 30.0)
            n += 1
        slow = max(slow, ps.replay.end + .55)
        ps.draw(surf)
    check("88 关用鼠标连点（不等动画）全部三星", app.save.total_stars() == 264,
          app.save.total_stars())
    check("电光回放不超过 4 秒（点一下可跳过）", slow < 4, "最长 %.1f 秒" % slow)

    for lid, name in ((5, "谜局"), (32, "奇局"), (1, "读盘")):
        ps = G.PlayScene(app, lid)
        d0 = app.save.data["dust"]
        ps.do_hint()
        free = app.save.data["dust"] == d0 and ps.game.stars() == 3 and ps.note
        ps.draw(surf)
        got = []
        for _ in range(2 if ps.puzzle else 1):
            ps.do_hint()
            ps.draw(surf)
            got.append(ps.game.stars())
        paid = d0 - app.save.data["dust"]
        check("%s：点拨免费不扣星，之后每级 1 星尘、降一颗星，最后点亮一步" % name,
              free and paid == len(got) and got == [2, 1][:len(got)] and ps.highlight)
    ps = G.PlayScene(app, 21)                       # 标出的死路必须真的是死路
    ps.do_hint()
    ps.do_hint()
    ex = SV.Explorer(ps.level)
    real = {m for m in ps.level.legal_moves(ps.game.st)
            if not ex.alive(ps.level.play(ps.game.st, m))}
    check("标红的恰好是会走死的那几支", ps.danger == real and real, real)
    touch(app)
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
                   G.LevelScene(app, 11), G.PlayScene(app, 88), G.CodexScene(app, 3), G.SettingsScene(app)):
            for _ in range(5):
                sc.update(0.3)
                sc.draw(surf)
    check("中英文全部场景可渲染", True)
    pygame.quit()


def main():
    # 可以只跑其中几项：python tools/verify.py climb words
    parts = (rules, levels, puzzles, climb, helpers, saves, words, android, scenes)
    for part in parts:
        if not sys.argv[1:] or part.__name__ in sys.argv[1:]:
            part()
    print("\n总体:", "ALL PASS" if ok_all else "有问题")
    return 0 if ok_all else 1


if __name__ == "__main__":
    sys.exit(main())
