# -*- coding: utf-8 -*-
"""《离阵 Arrow Exodus》—— 入口。

一款受 tap-away 类箭头谜题启发、但把"排序谜题"真正做深的极简解谜游戏。
运行：python main.py          打包：build.bat (Windows) / build.sh
"""
import os
import random
import sys

import pygame

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

try:
    from core import settings as S            # noqa: E402
    from core.audio import Audio              # noqa: E402
    from core.board import Level, Game        # noqa: E402
    from core.levels import LEVELS            # noqa: E402
    from core.save import Save, save_dir      # noqa: E402
    from core import solver as SV             # noqa: E402
    from ui import widgets as W               # noqa: E402
    from ui import render as R                # noqa: E402
except ImportError as _err:
    _here = os.path.dirname(os.path.abspath(__file__))
    print("=" * 64)
    print("  Missing modules:", _err)
    print("  main.py needs the core\\ and ui\\ folders next to it.")
    print("  main.py 不能单独运行，必须和 core / ui 文件夹放在一起。")
    print("  Current folder:", _here)
    print("  Contents:", ", ".join(sorted(os.listdir(_here))[:20]) or "(empty)")
    print("=" * 64)
    sys.exit(2)


def level_by_id(lid):
    return next((d for d in LEVELS if d["id"] == lid), None)


def chapter_of(cid):
    return next(c for c in S.CHAPTERS if c["id"] == cid)


def _dpi_aware():
    if not sys.platform.startswith("win"):
        return
    try:
        import ctypes
        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(2)
        except Exception:
            ctypes.windll.user32.SetProcessDPIAware()
    except Exception:
        pass


# ====================================================================== 场景基类
class Scene:
    def __init__(self, app):
        self.app = app
        self.t = 0.0

    def event(self, ev):
        pass

    def update(self, dt):
        self.t += dt

    def draw(self, surf):
        pass


def backdrop(surf, t):
    W.vgradient(surf, (0, 0, S.SCREEN_W, S.SCREEN_H), (24, 27, 44), (14, 16, 26))
    import math
    for i in range(14):
        x = (i * 149 + t * (12 + i % 5) * 2) % (S.SCREEN_W + 200) - 100
        y = 60 + (i * 71) % (S.SCREEN_H - 120) + 12 * math.sin(t * 0.7 + i)
        d = i % 4
        col = S.DIR_COLOR[d]
        s = pygame.Surface((60, 60), pygame.SRCALPHA)
        R.draw_arrow_shape(s, 30, 30, 44, d, (*col,), alpha=22)
        surf.blit(s, (x, y))


# ====================================================================== 标题
class TitleScene(Scene):
    def __init__(self, app):
        super().__init__(app)
        cx = S.SCREEN_W // 2
        items = [
            (W.T("开始闯关", "Play"), lambda: app.push(ChapterScene(app))),
            (W.T("机关图鉴", "Codex"), lambda: app.push(CodexScene(app))),
            (W.T("设置", "Settings"), lambda: app.push(SettingsScene(app))),
            (W.T("退出", "Quit"), app.quit),
        ]
        self.menu = W.Menu()
        for i, (lab, fn) in enumerate(items):
            self.menu.add(W.Button((cx - 150, 320 + i * 64, 300, 52), lab, fn))

    def event(self, ev):
        self.menu.handle(self.app, ev)
        if ev.type == pygame.KEYDOWN and ev.key == pygame.K_ESCAPE:
            self.app.quit()

    def draw(self, surf):
        backdrop(surf, self.t)
        W.text(surf, W.T(S.GAME_NAME_ZH, S.GAME_NAME_EN), (S.SCREEN_W // 2, 150),
               84, S.PAL["gold"], center=True, bold=True)
        W.text(surf, W.T("让每一支箭，找到离开的顺序",
                         "Find the order that lets every arrow leave"),
               (S.SCREEN_W // 2, 224), 22, S.PAL["dim"], center=True)
        sv = self.app.save
        W.text(surf, W.T("★ %d / %d      星尘 %d"
                         % (sv.total_stars(), S.TOTAL_LEVELS * 3, sv.data["dust"]),
                         "Stars %d / %d    Dust %d"
                         % (sv.total_stars(), S.TOTAL_LEVELS * 3, sv.data["dust"])),
               (S.SCREEN_W // 2, 268), 20, S.PAL["ink"], center=True)
        self.menu.draw(surf)
        W.text(surf, "v" + S.VERSION, (S.SCREEN_W - 14, S.SCREEN_H - 22), 14,
               S.PAL["dim"], right=True)


# ====================================================================== 章节
class ChapterScene(Scene):
    def __init__(self, app):
        super().__init__(app)
        self.menu = W.Menu(cols=2)
        sv = app.save
        for i, ch in enumerate(S.CHAPTERS):
            x = 90 + (i % 2) * 500
            y = 130 + (i // 2) * 96
            got = sv.chapter_stars(ch["id"], LEVELS)
            unlocked = sv.chapter_unlocked(ch)
            sub = (W.T("★ %d / %d" % (got, ch["levels"] * 3),
                       "%d / %d stars" % (got, ch["levels"] * 3)) if unlocked
                   else W.T("需要 ★ %d" % ch["req_star"],
                            "needs %d stars" % ch["req_star"]))
            col = S.PAL["panel_lt"] if unlocked else (34, 37, 54)
            if ch["id"] == 10 and unlocked:
                col = (92, 46, 76)
            self.menu.add(W.Button(
                (x, y, 460, 78),
                "%d. %s" % (ch["id"], W.T(*ch["name"])),
                (lambda c=ch: app.push(LevelScene(app, c["id"]))),
                enabled=unlocked, col=col, sub=sub))
        self.menu.add(W.Button((90, S.SCREEN_H - 92, 200, 48),
                               W.T("返回", "Back"), app.pop))

    def event(self, ev):
        self.menu.handle(self.app, ev)
        if ev.type == pygame.KEYDOWN and ev.key == pygame.K_ESCAPE:
            self.app.pop()

    def draw(self, surf):
        backdrop(surf, self.t)
        W.text(surf, W.T("章节", "Chapters"), (90, 58), 40, S.PAL["gold"], bold=True)
        sv = self.app.save
        W.text(surf, W.T("总星数 ★ %d" % sv.total_stars(),
                         "Total %d stars" % sv.total_stars()),
               (S.SCREEN_W - 90, 74), 20, S.PAL["ink"], right=True)
        self.menu.draw(surf)


# ====================================================================== 选关
class LevelScene(Scene):
    def __init__(self, app, cid):
        super().__init__(app)
        self.cid = cid
        ch = chapter_of(cid)
        self.ch = ch
        levels = [d for d in LEVELS if d["chapter"] == cid]
        self.menu = W.Menu(cols=4)
        sv = app.save
        for i, d in enumerate(levels):
            x = 130 + (i % 4) * 220
            y = 200 + (i // 4) * 170
            unlocked = sv.level_unlocked(LEVELS, d)
            self.menu.add(LevelButton((x, y, 180, 140), d, unlocked, sv,
                                      (lambda dd=d: app.push(PlayScene(app, dd["id"])))))
        self.menu.add(W.Button((130, S.SCREEN_H - 92, 200, 48),
                               W.T("返回", "Back"), app.pop))

    def event(self, ev):
        self.menu.handle(self.app, ev)
        if ev.type == pygame.KEYDOWN and ev.key == pygame.K_ESCAPE:
            self.app.pop()

    def draw(self, surf):
        backdrop(surf, self.t)
        W.text(surf, "%d. %s" % (self.cid, W.T(*self.ch["name"])), (130, 58), 40,
               S.PAL["gold"], bold=True)
        mech = self.ch["mech"]
        if mech and mech[0] != "all":
            info = S.MECHANIC_INFO.get(mech[0])
            if info:
                W.text(surf, W.T(*info[0]) + "：" + W.T(*info[1]), (130, 112), 17,
                       S.PAL["dim"])
        else:
            W.text(surf, W.T("全部机关同台。心跳只有 3 下，看清楚再点。",
                             "Every mechanic at once. Only 3 hearts."),
                   (130, 112), 17, S.PAL["red"])
        self.menu.draw(surf)


class LevelButton(W.Widget):
    def __init__(self, rect, d, unlocked, sv, on):
        super().__init__(rect, str(d["index"]), on, unlocked)
        self.d = d
        self.sv = sv

    def draw(self, surf, focused):
        r = self.rect
        d = self.d
        stars = self.sv.stars_of(d["id"])
        base = (36, 40, 60) if not self.enabled else (
            S.PAL["panel_lt"] if stars == 0 else (46, 66, 76))
        if focused or self.hover:
            base = tuple(min(255, c + 26) for c in base)
        W.panel(surf, r, base, S.PAL["gold"] if focused else None, radius=14, width=3)
        if not self.enabled:
            W.padlock(surf, r.centerx, r.centery, 16, S.PAL["dim"])
            return
        W.text(surf, str(d["id"]), (r.centerx, r.y + 30), 30, S.PAL["ink"],
               center=True, bold=True)
        W.text(surf, W.T("%dx%d · %d 箭" % (d["w"], d["h"], len(d["arrows"])),
                         "%dx%d · %d" % (d["w"], d["h"], len(d["arrows"]))),
               (r.centerx, r.y + 62), 15, S.PAL["dim"], center=True)
        for i in range(3):
            W.star(surf, r.centerx - 26 + i * 26, r.y + 96, 11,
                   S.PAL["gold"] if i < stars else (54, 58, 80), filled=i < stars)
        W.text(surf, W.T("最少 %d 步" % d["par"], "par %d" % d["par"]),
               (r.centerx, r.bottom - 16), 13, S.PAL["dim"], center=True)


# ====================================================================== 对局
class PlayScene(Scene):
    def __init__(self, app, lid):
        super().__init__(app)
        self.d = level_by_id(lid)
        self.ch = chapter_of(self.d["chapter"])
        self.level = Level.from_dict(self.d)
        self.game = Game(self.level, hearts=self.d.get("hearts", S.HEARTS),
                         limit=self.d.get("limit", 0))
        area = pygame.Rect(40, 96, S.SCREEN_W - 380, S.SCREEN_H - 150)
        self.view = R.BoardView(self.level, area)
        self.fx = R.Fx()
        self.flights = []
        self.hidden = set()
        self.hover = None
        self.highlight = set()
        self.hl_t = 0.0
        self.assist_used = False
        self.result = None
        self.rng = random.Random(lid * 7919)
        self.shake_t = 0.0
        px = S.SCREEN_W - 300
        self.menu = W.Menu()
        self.menu.add(W.Button((px, 320, 250, 46), W.T("提示 (1 星尘)", "Hint (1)"),
                               self.do_hint))
        self.menu.add(W.Button((px, 374, 250, 46), W.T("扫描 (3 星尘)", "Scan (3)"),
                               self.do_scan))
        self.menu.add(W.Button((px, 428, 120, 46), W.T("撤销", "Undo"), self.do_undo))
        self.menu.add(W.Button((px + 130, 428, 120, 46), W.T("重来", "Retry"),
                               self.do_retry))
        self.menu.add(W.Button((px, 494, 250, 46), W.T("返回选关", "Back"), app.pop))
        app.save.data["stats"]["plays"] += 1
        app.audio.start_music()

    # ---------------- 辅助
    @property
    def preview_on(self):
        return self.d["chapter"] <= 2 or self.app.save.st.get("assist")

    def do_hint(self):
        if self.result or self.flights:
            return False
        if not self.app.save.spend_dust(1):
            self.fx.say(S.SCREEN_W // 2, 120, W.T("星尘不够", "Not enough dust"),
                        S.PAL["red"])
            return False
        mv = SV.hint(self.level, self.game.st, self.d.get("sol"), rng=self.rng)
        if mv:
            self.highlight = {mv}
            self.hl_t = 4.0
            self.game.hints += 1
            self.app.audio.play("hint")
            self.app.save.data["stats"]["hints"] += 1
        return True

    def do_scan(self):
        if self.result or self.flights:
            return False
        if not self.app.save.spend_dust(3):
            self.fx.say(S.SCREEN_W // 2, 120, W.T("星尘不够", "Not enough dust"),
                        S.PAL["red"])
            return False
        self.highlight = set(self.level.legal_moves(self.game.st))
        self.hl_t = 2.5
        self.game.hints += 1
        self.app.audio.play("scan")
        return True

    def do_undo(self):
        if self.result or self.flights:
            return False
        if self.game.undo():
            self.app.audio.play("undo")
            self.hidden.clear()
            return True
        return False

    def do_retry(self):
        self.game = Game(self.level, hearts=self.d.get("hearts", S.HEARTS),
                         limit=self.d.get("limit", 0))
        self.flights = []
        self.hidden.clear()
        self.highlight.clear()
        self.result = None
        return True

    # ---------------- 交互
    def tap(self, cell):
        if self.result or self.flights:
            return
        arrows = {(a[0], a[1]): a for a in self.game.st[0]}
        if cell not in arrows:
            return
        info = self.game.probe(*cell)
        if not info["ok"]:
            self.game.mistakes += 1
            self.app.save.data["stats"]["mistakes"] += 1
            self.app.audio.play("block")
            self.fx.shake = 9
            x, y = self.view.center(*cell)
            why = info.get("why")
            msg = {"locked": W.T("还锁着", "Locked"),
                   "blocked": W.T("出路被挡", "Blocked"),
                   "loop": W.T("绕不出去", "Endless loop")}.get(why,
                                                                W.T("走不了", "Blocked"))
            if why == "locked" and info.get("need"):
                msg = W.T("还差 %d 支" % info["need"], "need %d more" % info["need"])
            self.fx.say(x, y - self.view.tile * 0.6, msg, S.PAL["red"], 1.0, 18)
            if info.get("end"):
                ex, ey = self.view.center(info["end"][0], info["end"][1])
                self.fx.burst(ex, ey, S.PAL["red"], 8, 120, self.rng)
            self._check_fail()
            return
        # 合法：先播动画，动画结束再落状态
        for part in info["parts"]:
            a = part["arrow"]
            self.flights.append(R.Flight(a, part["path"], part["res"], self.view))
            self.hidden.add((a[0], a[1]))
        self.pending = cell
        snd = {"crack": "smash", "hole": "hole", "stop": "click"}.get(
            info["parts"][0]["res"], "fly")
        if len(info["parts"]) > 1:
            snd = "twin"
        self.app.audio.play(snd)
        self.highlight.clear()

    def _land(self):
        cell = getattr(self, "pending", None)
        if cell is None:
            return
        info_before = self.game.probe(*cell)
        ok, info = self.game.tap(*cell)
        self.pending = None
        self.hidden.clear()
        if not ok:
            return
        for part in info["parts"]:
            a = part["arrow"]
            res = part["res"]
            if res == "crack" and part["end"]:
                ex, ey = self.view.center(part["end"][0], part["end"][1])
                self.fx.burst(ex, ey, S.PAL["crack"], 18, 210, self.rng)
                self.fx.shake = 7
            elif res == "hole" and part["end"]:
                ex, ey = self.view.center(part["end"][0], part["end"][1])
                self.fx.ring(ex, ey, S.PAL["portal"], 12)
            elif res == "exit" and part["path"]:
                c, r, dd = part["path"][-1]
                ex, ey = self.view.center(c, r)
                self.fx.burst(ex, ey, S.DIR_COLOR[dd], 10, 170, self.rng)
        if self.game.won():
            self._win()
        else:
            self._check_fail()

    def _check_fail(self):
        why = self.game.failed()
        if why and not self.result:
            self.result = why
            self.app.audio.play("fail")

    def _win(self):
        sv = self.app.save
        stars = self.game.stars()
        if self.assist_used and self.d["chapter"] > 2:
            stars = min(stars, 2)
        gained = sv.set_stars(self.d["id"], stars)
        dust = 2 + stars * 2 + (3 if gained else 0)
        sv.add_dust(dust)
        sv.data["stats"]["cleared"] += 1
        if stars == 3:
            sv.data["stats"]["perfect"] += 1
        sv.save()
        self.app.audio.play("clear")
        self.result = "win"
        self.win_info = (stars, dust)
        for _ in range(3):
            self.fx.ring(S.SCREEN_W // 2, S.SCREEN_H // 2, S.PAL["gold"], 20)

    # ---------------- 循环
    def event(self, ev):
        if ev.type == pygame.KEYDOWN:
            if ev.key == pygame.K_ESCAPE:
                self.app.pop()
                return
            if ev.key in (pygame.K_r,):
                self.do_retry()
                return
            if ev.key in (pygame.K_z, pygame.K_BACKSPACE):
                self.do_undo()
                return
            if ev.key == pygame.K_h:
                self.do_hint()
                return
            if self.result == "win" and ev.key in (pygame.K_RETURN, pygame.K_SPACE):
                self.next_level()
                return
            if self.result and self.result != "win" and ev.key in (
                    pygame.K_RETURN, pygame.K_SPACE):
                self.do_retry()
                return
        if ev.type == pygame.MOUSEMOTION:
            self.hover = self.view.cell_at(ev.pos)
        if ev.type == pygame.MOUSEBUTTONDOWN and ev.button == 1:
            cell = self.view.cell_at(ev.pos)
            if self.result == "win":
                self.next_level()
                return
            if self.result:
                self.do_retry()
                return
            if cell is not None:
                self.tap(cell)
                return
        self.menu.handle(self.app, ev)

    def next_level(self):
        nxt = level_by_id(self.d["id"] + 1)
        if nxt is None:
            self.app.pop()
            return
        self.app.replace(PlayScene(self.app, nxt["id"]))

    def update(self, dt):
        self.t += dt
        self.fx.update(dt)
        if self.hl_t > 0:
            self.hl_t -= dt
            if self.hl_t <= 0:
                self.highlight.clear()
        if self.preview_on and self.d["chapter"] > 2:
            self.assist_used = True
        for fl in self.flights:
            fl.update(dt)
        if self.flights and all(f.done for f in self.flights):
            self.flights = []
            self._land()

    def draw(self, surf):
        backdrop(surf, self.t * 0.4)
        ox = oy = 0
        if self.fx.shake > 0.3:
            ox = int(self.rng.uniform(-self.fx.shake, self.fx.shake) * 0.5)
            oy = int(self.rng.uniform(-self.fx.shake, self.fx.shake) * 0.5)
        board = pygame.Surface((S.SCREEN_W, S.SCREEN_H), pygame.SRCALPHA)
        prev = None
        if self.preview_on and self.hover and not self.flights and not self.result:
            arrows = {(a[0], a[1]) for a in self.game.st[0]}
            if self.hover in arrows:
                prev = self.game.probe(*self.hover)
        R.draw_board(board, self.level, self.game.st, self.view, self.t,
                     hover=self.hover, preview=prev, highlight=self.highlight,
                     hidden=self.hidden)
        R.draw_flights(board, self.flights, self.view.tile)
        surf.blit(board, (ox, oy))
        self.fx.draw(surf)
        self._draw_hud(surf)
        self.menu.draw(surf)
        if self.result:
            self._draw_result(surf)

    def _draw_hud(self, surf):
        d, g = self.d, self.game
        W.text(surf, W.T("第 %d 关" % d["id"], "Level %d" % d["id"]), (40, 34), 30,
               S.PAL["gold"], bold=True)
        W.text(surf, "%d. %s" % (self.ch["id"], W.T(*self.ch["name"])),
               (170, 46), 18, S.PAL["dim"], midleft=True)
        px = S.SCREEN_W - 300
        W.panel(surf, (px - 16, 96, 282, 200), S.PAL["panel"], S.PAL["panel_lt"])
        # 心跳
        W.text(surf, W.T("心跳", "Hearts"), (px, 118), 17, S.PAL["dim"], midleft=True)
        for i in range(g.hearts):
            W.heart(surf, px + 78 + i * 26, 118, 9,
                    S.PAL["red"] if i < g.hearts_left else (54, 58, 80),
                    filled=i < g.hearts_left)
        rows = [
            (W.T("剩余箭", "Arrows"), "%d / %d" % (g.left, g.total)),
            (W.T("已用步", "Moves"),
             "%d%s" % (g.moves, (" / %d" % g.limit) if g.limit else "")),
            (W.T("最少步", "Par"), str(d["par"])),
            (W.T("误点", "Mistakes"), str(g.mistakes)),
        ]
        for i, (k, v) in enumerate(rows):
            W.text(surf, k, (px, 152 + i * 30), 17, S.PAL["dim"], midleft=True)
            W.text(surf, v, (px + 250, 152 + i * 30), 18, S.PAL["ink"], right=True)
        W.text(surf, W.T("星尘 %d" % self.app.save.data["dust"],
                         "Dust %d" % self.app.save.data["dust"]),
               (px, 296), 18, S.PAL["gold"], midleft=True)
        tips = W.T("Z 撤销 · R 重来 · H 提示 · Esc 返回",
                   "Z undo · R retry · H hint · Esc back")
        W.text(surf, tips, (S.SCREEN_W - 300, S.SCREEN_H - 60), 15, S.PAL["dim"])
        if self.preview_on:
            W.text(surf, W.T("辅助预览：开" + ("（本关最多两星）"
                                              if d["chapter"] > 2 else ""),
                             "Assist ON" + (" (max 2 stars)"
                                            if d["chapter"] > 2 else "")),
                   (40, S.SCREEN_H - 34), 15, S.PAL["green"])

    def _draw_result(self, surf):
        s = pygame.Surface((S.SCREEN_W, S.SCREEN_H), pygame.SRCALPHA)
        s.fill((8, 9, 16, 205))
        surf.blit(s, (0, 0))
        cx, cy = S.SCREEN_W // 2, S.SCREEN_H // 2
        if self.result == "win":
            stars, dust = self.win_info
            W.text(surf, W.T("全部离阵！", "All Clear!"), (cx, cy - 130), 56,
                   S.PAL["gold"], center=True, bold=True)
            for i in range(3):
                k = min(1.0, max(0.0, self.t * 2 - i * 0.35))
                W.star(surf, cx - 90 + i * 90, cy - 40, 34 * (0.6 + 0.4 * k),
                       S.PAL["gold"] if i < stars else (54, 58, 80), filled=i < stars)
            W.text(surf, W.T("用了 %d 步（最少 %d）· 误点 %d · 星尘 +%d"
                             % (self.game.moves, self.d["par"],
                                self.game.mistakes, dust),
                             "%d moves (par %d) · %d mistakes · +%d dust"
                             % (self.game.moves, self.d["par"],
                                self.game.mistakes, dust)),
                   (cx, cy + 30), 20, S.PAL["ink"], center=True)
            W.text(surf, W.T("点击或回车：下一关    Esc：返回",
                             "Click / Enter: next    Esc: back"),
                   (cx, cy + 80), 18, S.PAL["dim"], center=True)
        else:
            msg = {"hearts": W.T("心跳耗尽了", "Out of hearts"),
                   "moves": W.T("步数用完了", "Out of moves"),
                   "stuck": W.T("没有能走的箭了", "No legal move left")}.get(
                self.result, W.T("失败", "Failed"))
            W.text(surf, msg, (cx, cy - 60), 48, S.PAL["red"], center=True, bold=True)
            W.text(surf, W.T("这一关是可解的 —— 换个顺序再试一次。",
                             "This level IS solvable - try another order."),
                   (cx, cy + 6), 20, S.PAL["ink"], center=True)
            W.text(surf, W.T("点击或回车：重来    Esc：返回",
                             "Click / Enter: retry    Esc: back"),
                   (cx, cy + 56), 18, S.PAL["dim"], center=True)


# ====================================================================== 图鉴
class CodexScene(Scene):
    DEMOS = {
        S.MECHANIC_PLAIN: (5, 3, ["....."] * 3, [(1, 1, S.RIGHT), (3, 1, S.UP)]),
        S.MECHANIC_ROCK: (5, 3, [".....", "..#..", "....."],
                          [(1, 1, S.RIGHT), (3, 1, S.LEFT)]),
        S.MECHANIC_CRACK: (5, 3, [".....", "..x..", "....."],
                           [(0, 1, S.RIGHT), (4, 1, S.LEFT)]),
        S.MECHANIC_MIRROR: (5, 3, [".....", "..\\..", "....."],
                            [(0, 1, S.RIGHT)]),
        S.MECHANIC_PORTAL: (5, 3, ["o...o", ".....", "....."],
                            [(0, 1, S.UP)]),
        S.MECHANIC_STEP: (5, 3, [".....", ".....", "....."],
                          [(0, 1, S.RIGHT, 2)]),
        S.MECHANIC_SPIN: (5, 3, [".....", ".....", "....."],
                          [(2, 1, S.RIGHT, 0, 0, 1)]),
        S.MECHANIC_TWIN: (5, 3, [".....", ".....", "....."],
                          [(1, 1, S.LEFT, 0, 0, 0, 1), (3, 1, S.RIGHT, 0, 0, 0, 1)]),
        S.MECHANIC_LOCK: (5, 3, [".....", ".....", "....."],
                          [(1, 1, S.LEFT), (3, 1, S.RIGHT, 0, 2)]),
    }
    ORDER = [S.MECHANIC_PLAIN, S.MECHANIC_ROCK, S.MECHANIC_CRACK,
             S.MECHANIC_MIRROR, S.MECHANIC_PORTAL, S.MECHANIC_STEP,
             S.MECHANIC_SPIN, S.MECHANIC_TWIN, S.MECHANIC_LOCK]

    def __init__(self, app):
        super().__init__(app)
        self.page = 0
        self.menu = W.Menu()
        self.menu.add(W.Button((90, S.SCREEN_H - 92, 150, 48),
                               W.T("上一页", "Prev"), lambda: self.turn(-1)))
        self.menu.add(W.Button((252, S.SCREEN_H - 92, 150, 48),
                               W.T("下一页", "Next"), lambda: self.turn(1)))
        self.menu.add(W.Button((S.SCREEN_W - 250, S.SCREEN_H - 92, 160, 48),
                               W.T("返回", "Back"), app.pop))
        self._build()

    def turn(self, d):
        self.page = (self.page + d) % len(self.ORDER)
        self._build()
        return True

    def _build(self):
        key = self.ORDER[self.page]
        w, h, rows, arrows = self.DEMOS[key]
        self.level = Level(w, h, rows, arrows)
        self.view = R.BoardView(self.level,
                                pygame.Rect(S.SCREEN_W // 2 + 40, 200, 440, 260))
        self.st = self.level.start_state()

    def event(self, ev):
        if ev.type == pygame.KEYDOWN:
            if ev.key == pygame.K_ESCAPE:
                self.app.pop()
                return
            if ev.key in (pygame.K_LEFT, pygame.K_RIGHT):
                self.turn(-1 if ev.key == pygame.K_LEFT else 1)
                return
        self.menu.handle(self.app, ev)

    def draw(self, surf):
        backdrop(surf, self.t)
        key = self.ORDER[self.page]
        name, desc = S.MECHANIC_INFO[key]
        W.text(surf, W.T("机关图鉴", "Codex"), (90, 58), 40, S.PAL["gold"], bold=True)
        W.text(surf, "%d / %d" % (self.page + 1, len(self.ORDER)),
               (S.SCREEN_W - 90, 74), 20, S.PAL["dim"], right=True)
        W.text(surf, W.T(*name), (90, 150), 38, S.PAL["ink"], bold=True)
        y = 220
        line = ""
        limit = 17 if W.has_cjk() else 40
        for ch in W.T(*desc):
            line += ch
            if len(line) >= limit:
                W.text(surf, line, (90, y), 20, S.PAL["dim"])
                y += 30
                line = ""
        if line:
            W.text(surf, line, (90, y), 20, S.PAL["dim"])
        R.draw_board(surf, self.level, self.st, self.view, self.t)
        W.text(surf, W.T("← → 翻页", "Left / Right to flip"),
               (S.SCREEN_W // 2 + 260, 500), 16, S.PAL["dim"], center=True)


# ====================================================================== 设置
class SettingsScene(Scene):
    def __init__(self, app):
        super().__init__(app)
        st = app.save.st
        x, w, h, gap = 90, 560, 46, 58
        y = 160
        self.menu = W.Menu()
        self.menu.add(W.Slider((x, y, w, h), W.T("音效音量", "SFX"),
                               st.get("sfx", 0.6), self.set_sfx))
        y += gap
        self.menu.add(W.Slider((x, y, w, h), W.T("音乐音量", "Music"),
                               st.get("music", 0.3), self.set_music))
        y += gap
        self.menu.add(W.Cycler(
            (x, y, w, h), W.T("辅助预览", "Assist preview"),
            [(W.T("关", "Off"), False), (W.T("常开", "Always"), True)],
            1 if st.get("assist") else 0, self.set_assist,
            hint=W.T("常开会显示每支箭的完整出路；第三章起开启后本关最多两星。",
                     "Always-on shows every path; caps stars at 2 from ch.3.")))
        y += gap
        self.menu.add(W.Cycler((x, y, w, h), W.T("全屏", "Fullscreen"),
                               [(W.T("窗口", "Window"), False),
                                (W.T("全屏", "Fullscreen"), True)],
                               1 if st.get("fullscreen") else 0, self.set_full))
        y += gap
        self.menu.add(W.Cycler((x, y, w, h), W.T("界面语言", "Language"),
                               [(W.T("自动", "Auto"), ""), ("English", "en")],
                               1 if st.get("lang_force") == "en" else 0,
                               self.set_lang))
        y += gap + 12
        self.menu.add(W.Button((x, y, 220, 48), W.T("清空存档", "Reset"),
                               self.reset, col=(120, 54, 66)))
        self.menu.add(W.Button((x + 240, y, 180, 48), W.T("返回", "Back"), app.pop))

    def set_sfx(self, v):
        self.app.save.st["sfx"] = v
        self.app.audio.set_volumes(v, self.app.save.st.get("music", 0.3))

    def set_music(self, v):
        self.app.save.st["music"] = v
        self.app.audio.set_volumes(self.app.save.st.get("sfx", 0.6), v)

    def set_assist(self, v):
        self.app.save.st["assist"] = v

    def set_full(self, v):
        self.app.save.st["fullscreen"] = v
        self.app.apply_display()

    def set_lang(self, v):
        self.app.save.st["lang_force"] = v
        W.init_fonts(v)
        self.app.save.save()
        self.app.stack = [TitleScene(self.app)]
        self.app.push(SettingsScene(self.app))

    def reset(self):
        import json
        from core.save import DEFAULT
        self.app.save.data = json.loads(json.dumps(DEFAULT))
        self.app.save.save()
        return True

    def event(self, ev):
        self.menu.handle(self.app, ev)
        if ev.type == pygame.KEYDOWN and ev.key == pygame.K_ESCAPE:
            self.app.save.save()
            self.app.pop()

    def draw(self, surf):
        backdrop(surf, self.t)
        W.text(surf, W.T("设置", "Settings"), (90, 58), 40, S.PAL["gold"], bold=True)
        self.menu.draw(surf)
        W.text(surf, W.T("存档位置：", "Save file: ") + self.app.save.path,
               (90, S.SCREEN_H - 40), 14, S.PAL["dim"])


# ====================================================================== App
class App:
    def __init__(self):
        _dpi_aware()
        os.environ.setdefault("SDL_VIDEO_CENTERED", "1")
        pygame.init()
        self.save = Save()
        self.audio = Audio(self.save.st.get("sfx", 0.6),
                           self.save.st.get("music", 0.3))
        pygame.display.set_caption("%s / %s v%s" %
                                   (S.GAME_NAME_ZH, S.GAME_NAME_EN, S.VERSION))
        self.canvas = None
        self.window = None
        self.screen = None
        self.scale = 1.0
        self.view = pygame.Rect(0, 0, S.SCREEN_W, S.SCREEN_H)
        self._scaled = None
        self.apply_display()
        W.init_fonts(self.save.st.get("lang_force", ""))
        self.clock = pygame.time.Clock()
        self.running = True
        self.stack = [TitleScene(self)]
        self.audio.start_music()

    def apply_display(self):
        base = (S.SCREEN_W, S.SCREEN_H)
        if self.save.st.get("fullscreen"):
            self.window = pygame.display.set_mode((0, 0), pygame.FULLSCREEN)
        else:
            try:
                dw, dh = pygame.display.get_desktop_sizes()[0]
            except Exception:
                dw, dh = 1920, 1080
            k = min(1.0, (dw * 0.96) / base[0], (dh * 0.86) / base[1])
            self.window = pygame.display.set_mode(
                (max(768, int(base[0] * k)), max(480, int(base[1] * k))),
                pygame.RESIZABLE)
        if self.canvas is None:
            self.canvas = pygame.Surface(base).convert()
        self.screen = self.canvas
        self._recalc()

    def _recalc(self):
        ww, wh = self.window.get_size()
        k = min(ww / float(S.SCREEN_W), wh / float(S.SCREEN_H))
        vw, vh = max(1, int(S.SCREEN_W * k)), max(1, int(S.SCREEN_H * k))
        self.view = pygame.Rect((ww - vw) // 2, (wh - vh) // 2, vw, vh)
        self.scale = k
        self._scaled = (None if (vw, vh) == (S.SCREEN_W, S.SCREEN_H)
                        else pygame.Surface((vw, vh)).convert())

    def present(self):
        self.window.fill((0, 0, 0))
        if self._scaled is None:
            self.window.blit(self.canvas, self.view.topleft)
        else:
            pygame.transform.smoothscale(self.canvas, self.view.size, self._scaled)
            self.window.blit(self._scaled, self.view.topleft)
        pygame.display.flip()

    def map_event(self, ev):
        if ev.type in (pygame.MOUSEMOTION, pygame.MOUSEBUTTONDOWN,
                       pygame.MOUSEBUTTONUP):
            d = dict(ev.dict)
            k = max(1e-6, self.scale)
            if "pos" in d:
                x, y = d["pos"]
                d["pos"] = (int((x - self.view.x) / k), int((y - self.view.y) / k))
            if "rel" in d:
                rx, ry = d["rel"]
                d["rel"] = (int(rx / k), int(ry / k))
            return pygame.event.Event(ev.type, d)
        return ev

    def push(self, sc):
        self.stack.append(sc)

    def pop(self):
        if len(self.stack) > 1:
            self.stack.pop()
            self.save.save()
        else:
            self.quit()

    def replace(self, sc):
        if self.stack:
            self.stack.pop()
        self.push(sc)

    @property
    def scene(self):
        return self.stack[-1]

    def quit(self):
        self.save.save()
        self.running = False

    def run(self):
        while self.running:
            dt = min(0.1, self.clock.tick(S.FPS) / 1000.0)
            for ev in pygame.event.get():
                if ev.type == pygame.QUIT:
                    self.quit()
                elif ev.type == pygame.KEYDOWN and ev.key == pygame.K_F11:
                    self.save.st["fullscreen"] = not self.save.st.get("fullscreen")
                    self.apply_display()
                elif ev.type == pygame.VIDEORESIZE:
                    if not self.save.st.get("fullscreen"):
                        self.window = pygame.display.set_mode(ev.size,
                                                              pygame.RESIZABLE)
                    self._recalc()
                else:
                    self.scene.event(self.map_event(ev))
            self.scene.update(dt)
            self.scene.draw(self.canvas)
            self.present()
        pygame.quit()


def selftest():
    os.environ["SDL_VIDEODRIVER"] = "dummy"
    os.environ["SDL_AUDIODRIVER"] = "dummy"
    pygame.init()
    W.init_fonts()
    from core import solver as SVX
    bad = 0
    for d in LEVELS:
        lv = Level.from_dict(d)
        if not SVX.verify(lv, [tuple(x) for x in d["sol"]]):
            print("!! Lv%d 解重放失败" % d["id"])
            bad += 1
    print("关卡验收: %d/%d 可通关" % (len(LEVELS) - bad, len(LEVELS)))
    surf = pygame.Surface((S.SCREEN_W, S.SCREEN_H))
    app = None
    try:
        app = App()
        for sc in (TitleScene(app), ChapterScene(app), LevelScene(app, 1),
                   PlayScene(app, 1), PlayScene(app, 80), CodexScene(app),
                   SettingsScene(app)):
            sc.update(0.016)
            sc.draw(surf)
        print("场景渲染: OK")
    except Exception:
        import traceback
        traceback.print_exc()
        bad += 1
    print("cjk font:", W.has_cjk())
    print("selftest:", "OK" if bad == 0 else "FAILED")
    pygame.quit()
    return 0 if bad == 0 else 1


def main():
    if "--selftest" in sys.argv:
        sys.exit(selftest())
    if "--version" in sys.argv:
        print("%s %s" % (S.GAME_NAME_EN, S.VERSION))
        sys.exit(0)
    app = App()
    try:
        app.run()
    except Exception:
        import traceback
        tb = traceback.format_exc()
        traceback.print_exc()
        try:
            os.makedirs(save_dir(), exist_ok=True)
            with open(os.path.join(save_dir(), "crash.log"), "a",
                      encoding="utf-8") as f:
                f.write("=" * 60 + "\n" + tb)
        except Exception:
            pass
        raise


if __name__ == "__main__":
    main()
