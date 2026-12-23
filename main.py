# -*- coding: utf-8 -*-
"""《离阵 Arrow Exodus》—— 入口。

一款受 tap-away 类箭头谜题启发、但把"排序谜题"真正做深的极简解谜游戏。
运行：python main.py          打包：build.bat (Windows) / build.sh
"""
import math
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


def back_button(app, fn=None):
    """每个次级页面左上角同一个位置的返回键。"""
    b = W.Button((40, 28, 44, 44), "", fn or app.pop)
    draw = b.draw

    def paint(surf, focused):
        draw(surf, focused)
        W.tri(surf, b.rect.centerx, b.rect.centery, 9, -1, S.PAL["ink"])
    b.draw = paint
    return b


def header(surf, title, sub=""):
    r = W.text(surf, title, (104, 50), 30, S.PAL["ink"], midleft=True, bold=True)
    if sub:
        W.text(surf, sub, (r.right + 18, 53), 17, S.PAL["dim"], midleft=True)


def star_total(surf, app, right=1112, cy=50):
    sv = app.save
    r = W.text(surf, str(sv.data["dust"]), (right, cy), 19, S.PAL["ink"], right=True)
    W.dust(surf, r.x - 16, cy, 10)
    r = W.text(surf, "%d / %d" % (sv.total_stars(), S.TOTAL_LEVELS * 3),
               (r.x - 48, cy), 19, S.PAL["ink"], right=True)
    W.star(surf, r.x - 16, cy, 10, S.PAL["gold"])


def is_puzzle(d):
    return d.get("kind") == "puzzle"


def level_title(d):
    return W.T(*d["name"]) if d.get("name") else W.T("读盘", "Clear-out")


def next_goal(sv):
    """标题页"继续"要去的那一关：第一个已解锁、还没通关的。"""
    for d in LEVELS:
        if not sv.cleared(d["id"]) and sv.level_unlocked(LEVELS, d):
            return d
    return None


# ====================================================================== 标题
class TitleScene(Scene):
    """右半边是一盘自己在解的谜局 —— 玩法一眼就懂，不用文字解释。"""

    def __init__(self, app):
        super().__init__(app)
        self.pool = [d for d in LEVELS if is_puzzle(d) and d["w"] <= 7
                     and not d.get("turns")] or LEVELS[:4]
        self.rng = random.Random()
        self._load()
        self._menu()

    def _menu(self):
        app = self.app
        self.goal = next_goal(app.save)
        self.menu = W.Menu()
        x, y = 76, 356
        if self.goal:
            first = not app.save.data["stars"]
            lab = W.T("开始", "Play") if first else W.T(
                "继续  第 %d 关" % self.goal["id"], "Continue  %d" % self.goal["id"])
            self.menu.add(W.Button((x, y, 300, 58), lab, lambda: app.push(
                PlayScene(app, self.goal["id"])), style="primary", size=22))
            y += 76
        for lab, fn in ((W.T("选择章节", "Chapters"), lambda: app.push(ChapterScene(app))),
                        (W.T("机关图鉴", "Codex"), lambda: app.push(CodexScene(app))),
                        (W.T("设置", "Settings"), lambda: app.push(SettingsScene(app))),
                        (W.T("退出", "Quit"), app.quit)):
            self.menu.add(W.Button((x, y, 300, 44), lab, fn, style="ghost", size=19))
            y += 54

    def _load(self):
        d = self.rng.choice(self.pool)
        self.stage = R.Stage(Level.from_dict(d), (560, 96, 540, 540), max_tile=72)
        self.script = [tuple(m) for m in d["sol"]]
        self.wait = 1.4

    def resume(self):
        self._menu()

    def update(self, dt):
        super().update(dt)
        self.stage.update(dt)
        n = int(self.t / 0.4)               # 趁停在标题页，分批把十张天色图画好，
        if 0 < n <= len(S.CHAPTERS):        # 免得第一次进章节页时卡一下
            R.sky(S.CHAPTERS[n - 1])
        self.wait -= dt
        if self.wait > 0:
            return
        if not self.script:
            self._load()
            return
        run_move(self.stage, self.script.pop(0))
        self.wait = 0.85 if self.script else 1.8

    def event(self, ev):
        if ev.type == pygame.KEYDOWN and ev.key == pygame.K_ESCAPE:
            self.app.quit()
            return
        self.menu.handle(self.app, ev)

    def draw(self, surf):
        ch = chapter_of(self.goal["chapter"] if self.goal else 10)
        surf.blit(R.sky(ch), (0, 0))
        self.stage.draw(surf)
        W.text(surf, W.T(S.GAME_NAME_ZH, "Exodus"), (72, 116), 116 if W.has_cjk() else 88,
               S.PAL["ink"], bold=True)
        W.text(surf, W.T("让每一支箭，找到离开的顺序",
                         "Find the order that lets every arrow leave"),
               (78, 258), 21, S.PAL["ink"])
        sv = self.app.save
        W.star(surf, 88, 312, 10, S.PAL["gold"])
        r = W.text(surf, "%d / %d" % (sv.total_stars(), S.TOTAL_LEVELS * 3),
                   (106, 312), 18, S.PAL["ink"], midleft=True)
        W.dust(surf, r.right + 30, 312, 10)
        W.text(surf, str(sv.data["dust"]), (r.right + 46, 312), 18, S.PAL["ink"],
               midleft=True)
        self.menu.draw(surf)
        W.text(surf, "v" + S.VERSION, (S.SCREEN_W - 24, S.SCREEN_H - 24), 15,
               S.PAL["dim"], right=True)


def run_move(stage, mv):
    """演示用：直接在 Stage 上走一步。"""
    if len(mv) == 3:
        stage.turned(mv[:2], stage.level.turn(stage.st, mv[0], mv[1]))
        return
    st, info = stage.level.apply(stage.st, mv[0], mv[1])
    if st is None:
        stage.blocked(mv, info)
    else:
        stage.launched(info, st)


# ====================================================================== 章节
def mech_icon(surf, mech, cx, cy, tile):
    """一格大小的机关图标。"""
    arrow = {S.MECHANIC_PLAIN: (0, 0, S.RIGHT, 0, 0, 0, 0),
             S.MECHANIC_STEP: (0, 0, S.RIGHT, 2, 0, 0, 0),
             S.MECHANIC_LOCK: (0, 0, S.UP, 0, 3, 0, 0),
             S.MECHANIC_SPIN: (0, 0, S.UP, 0, 0, 1, 0),
             S.MECHANIC_TWIN: (0, 0, S.RIGHT, 0, 0, 0, 1)}.get(mech)
    if arrow:
        R.draw_piece(surf, arrow, cx, cy, tile, 0)
    elif mech == S.MECHANIC_TURN:
        R.draw_arrow(surf, cx, cy, tile * .62, S.UP, S.DIR_COLOR[S.UP])
        W.turn_icon(surf, cx, cy, tile * .58, S.PAL["gold"])
    else:
        ch = {S.MECHANIC_ROCK: S.T_ROCK, S.MECHANIC_CRACK: S.T_CRACK,
              S.MECHANIC_MIRROR: S.T_MIR_A, S.MECHANIC_SWITCH: S.T_SW_A,
              S.MECHANIC_PORTAL: S.T_PORTAL}.get(mech, S.T_HOLE)
        R.draw_terrain(surf, Level(1, 1, [ch], []), 0, 0, cx, cy, tile)


class ChapterCard(W.Widget):
    def __init__(self, rect, ch, app, on):
        sv = app.save
        super().__init__(rect, "", on, sv.chapter_unlocked(ch))
        self.ch, self.got = ch, sv.chapter_stars(ch["id"], LEVELS)
        self.short = ch["req_star"] - sv.total_stars()

    def draw(self, surf, focused):
        r, ch = self.rect.copy(), self.ch
        if self.enabled and (self.hover or focused):
            r.y -= 4
        surf.blit(R.sky_card(ch, r.size, dimmed=not self.enabled), r.topleft)
        if focused or self.hover:
            W.panel(surf, r, S.PAL["plate"], S.PAL["ink"], radius=14, width=2, alpha=0)
        W.panel(surf, (r.x + 8, r.bottom - 88, r.w - 16, 80), S.PAL["plate"],
                radius=10, alpha=232)
        W.text(surf, W.T(*ch["name"]), (r.x + 20, r.bottom - 64), 20,
               S.PAL["ink"] if self.enabled else S.PAL["dim"], midleft=True, bold=True)
        W.text(surf, str(ch["id"]), (r.x + 16, r.y + 24), 22,
               S.PAL["ink"] if self.enabled else S.PAL["dim"], midleft=True, bold=True)
        if not self.enabled:
            W.padlock(surf, r.centerx, r.y + 78, 20, S.PAL["dim"])
            W.text(surf, W.T("还差 %d 颗星" % self.short, "%d more stars" % self.short),
                   (r.x + 20, r.bottom - 34), 16, S.PAL["dim"], midleft=True)
            return
        mech = ch["mech"][0]
        W.panel(surf, (r.centerx - 38, r.y + 36, 76, 76), S.PAL["plate"], radius=16,
                alpha=214)
        mech_icon(surf, mech if mech != "all" else "hole", r.centerx, r.y + 74, 62)
        full = ch["levels"] * 3
        W.bar(surf, (r.x + 20, r.bottom - 38, r.w - 92, 8), self.got / float(full))
        W.text(surf, "%d/%d" % (self.got, full), (r.right - 20, r.bottom - 34), 15,
               S.PAL["gold"] if self.got == full else S.PAL["dim"], right=True)


class ChapterScene(Scene):
    def __init__(self, app):
        super().__init__(app)
        self.resume()

    def resume(self):
        app = self.app
        self.menu = W.Menu(cols=5)
        for i, ch in enumerate(S.CHAPTERS):
            self.menu.add(ChapterCard(
                (56 + (i % 5) * 211, 122 + (i // 5) * 278, 196, 256), ch, app,
                lambda c=ch: app.push(LevelScene(app, c["id"]))))
        self.menu.add(back_button(app))
        opened = [c for c in S.CHAPTERS if app.save.chapter_unlocked(c)]
        self.sky = opened[-1]

    def event(self, ev):
        if ev.type == pygame.KEYDOWN and ev.key == pygame.K_ESCAPE:
            self.app.pop()
            return
        self.menu.handle(self.app, ev)

    def draw(self, surf):
        surf.blit(R.sky(self.sky), (0, 0))
        header(surf, W.T("十章天色", "Ten Skies"))
        star_total(surf, self.app)
        self.menu.draw(surf)


# ====================================================================== 选关
class LevelCard(W.Widget):
    THUMBS = {}

    def __init__(self, rect, d, app, on):
        super().__init__(rect, "", on, app.save.level_unlocked(LEVELS, d))
        self.d = d
        self.stars = app.save.stars_of(d["id"])
        self.fresh = d["id"] in app.save.data["fresh"]
        self.flawless = app.save.data["flawless"].get(str(d["id"]))
        if d["id"] not in self.THUMBS:
            self.THUMBS[d["id"]] = R.thumbnail(Level.from_dict(d), 160)

    def draw(self, surf, focused):
        r, d = self.rect.copy(), self.d
        hot = self.enabled and (self.hover or focused)
        if hot:
            r.y -= 4
        W.panel(surf, r, S.PAL["panel_lt"] if hot else S.PAL["panel"],
                S.PAL["ink"] if hot else (S.PAL["gold"] if self.flawless
                                          else S.PAL["line"]),
                radius=16, width=2 if (hot or self.flawless) else 1, alpha=240)
        W.blit_center(surf, self.THUMBS[d["id"]], r.centerx, r.y + 92,
                      alpha=255 if self.enabled else 60)
        W.text(surf, str(d["id"]), (r.x + 18, r.bottom - 48), 24,
               S.PAL["ink"] if self.enabled else S.PAL["faint"], midleft=True, bold=True)
        if not self.enabled:
            W.padlock(surf, r.centerx, r.y + 92, 18, S.PAL["dim"])
        name = level_title(d) if is_puzzle(d) else W.T(
            "%d 支箭" % len(d["arrows"]), "%d arrows" % len(d["arrows"]))
        W.text(surf, name, (r.x + 58, r.bottom - 47), 17,
               S.PAL["ink"] if self.enabled else S.PAL["faint"], midleft=True)
        if self.enabled:
            W.star_row(surf, r.x + 82, r.bottom - 21, self.stars, r=8, gap=20)
            tag = W.T("新关", "NEW") if self.fresh else (
                W.T("一气呵成", "Flawless") if self.flawless else "")
            if tag:
                W.text(surf, tag, (r.right - 16, r.bottom - 21), 15, S.PAL["gold"],
                       right=True)


class LevelScene(Scene):
    def __init__(self, app, cid):
        super().__init__(app)
        self.ch = chapter_of(cid)
        self.resume()

    def resume(self):
        app = self.app
        self.menu = W.Menu(cols=4)
        for i, d in enumerate(x for x in LEVELS if x["chapter"] == self.ch["id"]):
            self.menu.add(LevelCard(
                (56 + (i % 4) * 265, 144 + (i // 4) * 286, 245, 236), d, app,
                lambda dd=d: app.push(PlayScene(app, dd["id"]))))
        self.menu.add(back_button(app))

    def event(self, ev):
        if ev.type == pygame.KEYDOWN and ev.key == pygame.K_ESCAPE:
            self.app.pop()
            return
        self.menu.handle(self.app, ev)

    def draw(self, surf):
        surf.blit(R.sky(self.ch), (0, 0))
        header(surf, W.T(*self.ch["name"]),
               W.T("第 %d 章" % self.ch["id"], "Chapter %d" % self.ch["id"]))
        star_total(surf, self.app)
        for y, name, desc in (
                (118, W.T("读盘", "Clear-out"),
                 W.T("箭多，考眼力。找出此刻能飞的那几支。",
                     "Many arrows. Spot the ones that can fly now.")),
                (404, W.T("谜局", "Puzzle"),
                 W.T("箭少，考顺序。走错会死，出路全程可见，撤销不扣星。",
                     "Few arrows. Order matters. Paths are shown, undo is free."))):
            r = W.text(surf, name, (58, y), 20, S.PAL["ink"], midleft=True, bold=True)
            W.text(surf, desc, (r.right + 14, y + 1), 16, S.PAL["ink"], midleft=True)
        self.menu.draw(surf)


# ====================================================================== 对局
class PlayScene(Scene):
    PX, PW = 836, 276

    def __init__(self, app, lid):
        super().__init__(app)
        self.d = level_by_id(lid)
        self.ch = chapter_of(self.d["chapter"])
        self.level = Level.from_dict(self.d)
        self.puzzle = is_puzzle(self.d)
        self.stage = R.Stage(self.level, (40, 92, 764, 570), seed=lid * 7919)
        self.rng = random.Random(lid * 7919)
        self.view = self.stage.view
        self._menus()
        app.save.data["stats"]["plays"] += 1
        app.audio.start_music()
        self.do_retry()

    def _menus(self):
        app, x, w = self.app, self.PX, self.PW
        self.menu = W.Menu()
        self.menu.add(back_button(app))
        y = 610
        half = (w - 12) // 2
        self.menu.add(W.Button((x, y, half, 50), W.T("撤销", "Undo"), self.do_undo, key="Z"))
        self.menu.add(W.Button((x + half + 12, y, half, 50), W.T("重来", "Retry"),
                               self.do_retry, key="R"))
        y -= 62
        self.menu.add(W.Button((x, y, w, 50), W.T("提示一步", "Hint"), self.do_hint,
                               key="H", cost=S.HINT_COST))
        if not self.preview_free:
            y -= 62
            self.menu.add(W.Button((x, y, w, 50), W.T("扫描能飞的箭", "Scan"),
                                   self.do_scan, key="S", cost=S.SCAN_COST))
        self.turn_btn = None
        if self.level.turns:
            self.turn_btn = self.menu.add(W.Button(
                (x, 262, w, 56), W.T("拨转", "Turn"), self.toggle_turn, key="T",
                icon=W.turn_icon))
        self.tools_top = y

    # ---------------- 状态
    @property
    def preview_free(self):
        """谜局的难点在顺序，不在数格子，所以出路全程可见。读盘关只在前两章给。"""
        return self.puzzle or self.d["chapter"] <= 2

    @property
    def preview_on(self):
        return self.preview_free or self.app.save.st.get("assist")

    def _say(self, zh, en, col=None):
        self.stage.fx.say(self.view.area.centerx, self.view.area.y + 24, W.T(zh, en),
                          col or S.PAL["red"], 1.6, 18)

    def _pay(self, n):
        if self.app.save.spend_dust(n):
            return True
        self._say("星尘不够", "Not enough stardust")
        return False

    def _set_result(self, res):
        """win / hearts 弹卡片；stuck / moves / dead 在右栏给补救办法，棋盘照样看得见。"""
        self.result = res
        self.res_t = 0.0
        self.over = W.Menu(cols=3)
        cx, cy = self.view.area.center
        if res == "win":
            y = cy + 92
            self.over.add(W.Button((cx - 204, y, 168, 52), W.T("下一关", "Next"),
                                   self.next_level, style="primary"))
            self.over.add(W.Button((cx - 24, y, 108, 52), W.T("重玩", "Replay"),
                                   self.do_retry))
            self.over.add(W.Button((cx + 96, y, 108, 52), W.T("选关", "Levels"),
                                   self.app.pop))
        elif res == "hearts":
            y = cy + 44
            self.over.add(W.Button((cx - 144, y, 168, 52), W.T("重来", "Retry"),
                                   self.do_retry, style="primary"))
            self.over.add(W.Button((cx + 36, y, 108, 52), W.T("选关", "Levels"),
                                   self.app.pop))
        elif res:
            # 就地补救：放在右栏，和平时的按钮同一位置，棋盘不被挡住
            x, w, half = self.PX, self.PW, (self.PW - 12) // 2
            self.over.cols = 1
            if res != "moves":      # 步数用完时局面本身仍可解，没有岔路口可回
                self.over.add(W.Button((x, 548, w, 50),
                                       W.T("回到岔路口", "Back to the fork"),
                                       self.do_rewind, key="B", cost=S.REWIND_COST))
            self.over.add(W.Button((x, 610, half, 50), W.T("撤销", "Undo"),
                                   self.do_undo, key="Z"))
            self.over.add(W.Button((x + half + 12, 610, half, 50), W.T("重来", "Retry"),
                                   self.do_retry, key="R"))

    @property
    def soft(self):
        """可以就地补救的失败。"""
        return self.result in ("stuck", "moves", "dead")

    # ---------------- 按钮动作
    def do_retry(self):
        self.game = Game(self.level, hearts=self.d.get("hearts", S.HEARTS),
                         limit=self.d.get("limit", 0))
        self.stage.reset()
        self.highlight, self.hl_t = set(), 0.0
        self.hover = None
        self.turning = False
        self.assist_used = False
        self.win_info = None
        self._set_result(None)
        return True

    def do_undo(self):
        if self.result and not self.soft:
            return False
        if not self.game.undo():
            return False
        self._after_rewind()
        return True

    def do_rewind(self):
        if self.result not in ("stuck", "dead"):
            return False
        idx = SV.last_safe_index(self.level, self.game.stack)
        if idx >= len(self.game.stack) - 1 or not self._pay(S.REWIND_COST):
            return False
        back = len(self.game.stack) - 1 - idx
        self.game.rewind(idx)
        self.game.hints += 1
        self._after_rewind()
        self._say("退了 %d 步。岔路口就在这里" % back,
                  "Back %d moves. The fork is here" % back, S.PAL["gold"])
        return True

    def _after_rewind(self):
        self.app.audio.play("undo")
        self.stage.reset(self.game.st)
        self.highlight.clear()
        self.turning = False
        self._set_result(None)

    def do_hint(self):
        if self.result or not self._pay(S.HINT_COST):
            return False
        self.game.hints += 1
        self.app.save.data["stats"]["hints"] += 1
        self.app.audio.play("hint")
        mv, dead = SV.hint(self.level, self.game.st, self.d.get("sol"))
        if mv is None:
            self._set_result("dead" if dead else None)
            return True
        self.highlight, self.hl_t = {mv[:2]}, 4.0
        if len(mv) == 3:
            self.turning = True
            self._say("拧这一支", "Turn this one", S.PAL["gold"])
        return True

    def do_scan(self):
        if self.result or self.preview_free or not self._pay(S.SCAN_COST):
            return False
        self.highlight = set(self.level.legal_moves(self.game.st))
        self.hl_t = 2.5
        self.game.hints += 1
        self.app.audio.play("scan")
        return True

    def toggle_turn(self):
        if self.result or not self.level.turns:
            return False
        if not self.turning and self.game.turns_left <= 0:
            self._say("拨转用完了", "No turns left")
            return False
        self.turning = not self.turning
        return True

    # ---------------- 走子
    def turn(self, cell):
        if self.result or cell not in self._arrows():
            return
        if self.game.turns_left <= 0:
            if self.level.turns:
                self._say("拨转用完了", "No turns left")
                self.app.audio.play("deny")
            return
        self.game.turn(*cell)
        self.turning = False
        self.highlight.clear()
        self.app.audio.play("turn")
        self.stage.turned(cell, self.game.st)
        self._check_fail()

    def _arrows(self):
        return {(a[0], a[1]) for a in self.game.st[0]}

    def tap(self, cell):
        if self.result or cell not in self._arrows():
            return
        if self.turning:
            self.turn(cell)
            return
        cleared = self.game.st[2]
        ok, info = self.game.tap(*cell)
        if not ok:
            self._miss(cell, info)
            return
        self.highlight.clear()
        self.stage.launched(info, self.game.st)
        res = info["parts"][0]["res"]
        # 每送走一支，音高往上爬一级：一口气解完会听到一段上行旋律
        self.app.audio.play({"crack": "smash", "hole": "hole", "stop": "click"}.get(
            res, "fly%d" % min(9, cleared * 10 // max(1, self.game.total))))
        if len(info["parts"]) > 1:
            self.app.audio.play("twin")
        if self.game.won():
            self._win()
        else:
            self._check_fail()

    def _miss(self, cell, info):
        self.app.save.data["stats"]["mistakes"] += 1
        self.app.audio.play("block")
        why = info.get("why")
        msg = {"locked": W.T("还差 %d 支离场" % info.get("need", 0),
                             "%d more must leave" % info.get("need", 0)),
               "loop": W.T("绕不出去", "Endless loop")}.get(
            why, W.T("被挡住了", "Blocked"))
        x, y = self.view.center(*cell)
        self.stage.fx.say(x, y - self.view.tile * 0.7, msg, S.PAL["red"])
        self.stage.blocked(cell, info)
        self._check_fail()

    def _check_fail(self):
        why = self.game.failed()
        if why and not self.result:
            self._set_result(why)
            self.app.audio.play("fail")

    def _win(self):
        sv = self.app.save
        lid = self.d["id"]
        stars = self.game.stars()
        if self.assist_used:
            stars = min(stars, 2)
        gained = sv.set_stars(lid, stars)
        dust = 2 + stars * 2 + (3 if gained else 0)
        sv.add_dust(dust)
        flawless = self.game.flawless() and not self.assist_used
        if flawless:
            sv.data["flawless"][str(lid)] = 1
        if lid in sv.data["fresh"]:
            sv.data["fresh"].remove(lid)
        sv.data["stats"]["cleared"] += 1
        if stars == 3:
            sv.data["stats"]["perfect"] += 1
        sv.save()
        self.win_info = (stars, dust, flawless)
        self._set_result("win")

    def next_level(self):
        nxt = level_by_id(self.d["id"] + 1)
        if nxt is None or not self.app.save.level_unlocked(LEVELS, nxt):
            self.app.pop()
            return
        self.app.replace(PlayScene(self.app, nxt["id"]))

    # ---------------- 循环
    def event(self, ev):
        if ev.type == pygame.KEYDOWN:
            keys = {pygame.K_ESCAPE: self._escape, pygame.K_r: self.do_retry,
                    pygame.K_z: self.do_undo, pygame.K_BACKSPACE: self.do_undo,
                    pygame.K_h: self.do_hint, pygame.K_t: self.toggle_turn,
                    pygame.K_s: self.do_scan, pygame.K_b: self.do_rewind}
            if ev.key in keys:
                keys[ev.key]()
                return
            if not self.result and self._cursor(ev.key):
                return
        # 结算卡片完全出现之前不接受点击，免得连点最后一支箭时误触"下一关"
        if self.result and self.res_t > 0.25 and self.over.handle(self.app, ev):
            return
        if ev.type == pygame.MOUSEMOTION:
            self.hover = self.view.cell_at(ev.pos)
        if ev.type == pygame.MOUSEBUTTONDOWN and not self.result:
            cell = self.view.cell_at(ev.pos)
            if cell is not None and ev.button in (1, 3):
                self.tap(cell) if ev.button == 1 else self.turn(cell)
                return
        if ev.type == pygame.KEYDOWN:
            return
        if not self.result:
            self.menu.handle(self.app, ev)
        elif self.soft and ev.type == pygame.MOUSEBUTTONDOWN \
                and self.menu.widgets[0].rect.collidepoint(ev.pos):
            self.app.pop()

    def _escape(self):
        if self.turning:
            self.turning = False
        else:
            self.app.pop()

    def _cursor(self, key):
        """方向键移动光标，回车/空格发射：全键盘也能玩。"""
        step = {pygame.K_UP: S.UP, pygame.K_RIGHT: S.RIGHT,
                pygame.K_DOWN: S.DOWN, pygame.K_LEFT: S.LEFT}.get(key)
        if step is not None:
            c, r = self.hover or (self.level.w // 2, self.level.h // 2)
            if self.hover:
                c, r = c + S.DELTA[step][0], r + S.DELTA[step][1]
            self.hover = (c % self.level.w, r % self.level.h)
            return True
        if key in (pygame.K_RETURN, pygame.K_SPACE, pygame.K_KP_ENTER):
            if self.hover:
                self.tap(self.hover)
            return True
        return False

    def update(self, dt):
        self.t += dt
        self.stage.update(dt)
        if self.result:
            if self.result != "win" or not self.stage.busy:
                if self.result == "win" and self.res_t == 0:
                    self.app.audio.play("clear")
                    for i in range(3):
                        self.stage.fx.ring(*self.view.area.center, S.DIR_COLOR[i],
                                           22, 200 + i * 90)
                self.res_t += dt
        if self.hl_t > 0:
            self.hl_t -= dt
            if self.hl_t <= 0:
                self.highlight.clear()
        if self.preview_on and not self.preview_free:
            self.assist_used = True

    # ---------------- 绘制
    def draw(self, surf):
        surf.blit(R.sky(self.ch), (0, 0))
        hover = self.hover if self.hover in self._arrows() else None
        prev = None
        ghost = bool(hover and self.turning and not self.result)
        if hover and not self.result and (self.preview_on or ghost):
            st = self.game.st
            if ghost:
                st = self.level.turn(st, *hover) or st
            prev = self.level.probe(st, *hover)
        shown = [prev] if prev else []
        if self.result == "stuck" and not self.stage.busy:      # 死因：谁被什么挡住
            shown = [self.level.probe(self.game.st, *c) for c in self._arrows()]
        self.stage.draw(surf, hover=hover if not self.result else None, preview=shown,
                        highlight=self.highlight, ghost=ghost)
        self._draw_hud(surf)
        if self.soft:
            self.menu.widgets[0].draw(surf, False)          # 只留返回键
            self._draw_rescue(surf)
            return
        self.menu.draw(surf)
        if self.result and self.res_t > 0:
            self._draw_card(surf)
        elif not self.result:
            s, col = self._status(hover, prev)
            if s:
                W.text(surf, s, (self.view.area.centerx, 688), 17, col, center=True)

    def _status(self, hover, prev):
        ink, red = S.PAL["ink"], S.PAL["red"]
        if self.turning:
            return W.T("点一支箭，把它顺时针拧 90°。Esc 取消",
                       "Click an arrow to twist it 90 degrees. Esc to cancel"), S.PAL["gold"]
        if prev and not prev["ok"]:
            if prev["why"] == "locked":
                return W.T("还差 %d 支离场才能解锁" % prev["need"],
                           "%d more must leave first" % prev["need"]), red
            return W.T("这条路现在走不通", "This path is blocked"), red
        if self.game.turns_left and not self.level.legal_moves(self.game.st):
            return W.T("全都堵住了。右键一支箭，把它拧 90°",
                       "Jammed. Right-click an arrow to twist it"), S.PAL["gold"]
        if self.preview_on and not self.preview_free:
            return W.T("辅助预览已开，本关最多两星",
                       "Assist is on: 2 stars at most here"), ink
        return "", ink

    def _draw_hud(self, surf):
        d, g, x, w = self.d, self.game, self.PX, self.PW
        header(surf, W.T("第 %d 关" % d["id"], "Level %d" % d["id"]),
               (level_title(d) + "    " if self.puzzle else "") + W.T(*self.ch["name"]))
        gap = 27
        for i in range(g.hearts):
            W.heart(surf, x + w - 12 - (g.hearts - 1 - i) * gap, 50, 10,
                    S.PAL["red"] if i < g.hearts_left else S.PAL["off"],
                    filled=i < g.hearts_left)
        # 进度
        W.panel(surf, (x, 92, w, 154), S.PAL["panel"], S.PAL["line"], radius=16,
                width=1)
        W.text(surf, W.T("还剩", "Left"), (x + 20, 118), 17, S.PAL["dim"], midleft=True)
        r = W.text(surf, str(g.left), (x + 20, 162), 46, S.PAL["ink"], midleft=True,
                   bold=True)
        W.text(surf, W.T("/ %d 支箭" % g.total, "/ %d" % g.total),
               (r.right + 10, 171), 18, S.PAL["dim"], midleft=True)
        W.bar(surf, (x + 20, 196, w - 40, 8), 1 - g.left / float(max(1, g.total)))
        moves = W.T("已走 %d 步" % g.moves, "%d moves" % g.moves)
        if g.limit:
            moves = W.T("已走 %d / %d 步" % (g.moves, g.limit),
                        "%d / %d moves" % (g.moves, g.limit))
        W.text(surf, moves, (x + 20, 226), 16, S.PAL["dim"], midleft=True)
        W.dust(surf, x + w - 60, 226, 8)
        W.text(surf, str(self.app.save.data["dust"]), (x + w - 20, 226), 16,
               S.PAL["dim"], right=True)
        y = 262
        if self.turn_btn:
            self.turn_btn.active = self.turning
            self.turn_btn.label = W.T("拨转 × %d", "Turn × %d") % g.turns_left
            y += 72
        if not self.soft:
            self._draw_tip(surf, x, y, w, self.tools_top - 16 - y)

    def _draw_tip(self, surf, x, y, w, h):
        """右栏中段：这一关在讲什么。放不下就不画。"""
        if self.d.get("tip"):
            title, body = level_title(self.d), W.T(*self.d["tip"])
        else:
            mech = next((m for m in self.ch["mech"] if m in self.d["mech"]), None)
            if mech is None:
                return
            title, body = (W.T(*t) for t in S.MECHANIC_INFO[mech])
        lines = W.wrap(body, 16, w - 40)
        need = 54 + len(lines) * 25
        if need > h:
            return
        W.panel(surf, (x, y, w, need), S.PAL["panel"], S.PAL["line"], radius=16,
                width=1)
        W.text(surf, title, (x + 20, y + 26), 18, S.PAL["ink"], midleft=True, bold=True)
        for i, line in enumerate(lines):
            W.text(surf, line, (x + 20, y + 45 + i * 25), 16, S.PAL["dim"])

    def _draw_rescue(self, surf):
        title, body = {
            "stuck": (W.T("走进死胡同了", "Dead end"),
                      W.T("没有能走的箭了。真正走错的是更早的某一步。",
                          "No move left. The real mistake was earlier.")),
            "moves": (W.T("步数用完了", "Out of moves"),
                      W.T("有步数箭多走了冤枉路。", "A step arrow took a detour.")),
            "dead": (W.T("已经救不回来了", "Beyond saving"),
                     W.T("从这个局面出发，怎么走都清不完。",
                         "This position can no longer be solved.")),
        }[self.result]
        x, w = self.PX, self.PW
        k = min(1.0, self.res_t * 5)
        lines = W.wrap(body, 17, w - 40)
        h = 66 + len(lines) * 27
        y = (532 if self.result != "moves" else 594) - h + int((1 - k) * 16)
        W.panel(surf, (x, y, w, h), S.PAL["plate"], S.PAL["red"], radius=16, width=2)
        W.text(surf, title, (x + 20, y + 28), 20, S.PAL["red"], midleft=True, bold=True)
        for i, line in enumerate(lines):
            W.text(surf, line, (x + 20, y + 50 + i * 27), 17, S.PAL["ink"])
        self.over.draw(surf)

    def _draw_card(self, surf):
        k = min(1.0, self.res_t * 4)
        veil = W.panel
        veil(surf, (0, 0, S.SCREEN_W, S.SCREEN_H), (8, 10, 20), radius=0,
             alpha=int(k * 6) * 20)
        cx, cy = self.view.area.center
        rise = int((1 - k) ** 2 * 40)
        if self.result == "win":
            stars, dust, flawless = self.win_info
            W.panel(surf, (cx - 240, cy - 180 + rise, 480, 350), S.PAL["panel"],
                    S.PAL["gold"] if flawless else S.PAL["line"], radius=24, width=2)
            W.text(surf, W.T("全部离阵", "All Clear"), (cx, cy - 126 + rise), 40,
                   S.PAL["ink"], center=True, bold=True)
            for i in range(3):
                p = max(0.0, min(1.0, self.res_t * 3.2 - .5 - i * .55))
                pop = 1 + .35 * math.sin(p * math.pi)
                on = i < stars and p > 0
                W.star(surf, cx - 82 + i * 82, cy - 48 + rise,
                       int(31 * (pop if on else 1)),
                       S.PAL["gold"] if on else S.PAL["off"], filled=on)
            line = W.T("用了 %d 步" % self.game.moves, "%d moves" % self.game.moves)
            if self.game.mistakes:
                line += W.T("，误点 %d 次", ", %d mistakes") % self.game.mistakes
            if self.game.hints:
                line += W.T("，提示 %d 次", ", %d hints") % self.game.hints
            W.text(surf, line, (cx, cy + 16 + rise), 18, S.PAL["ink"], center=True)
            tag = W.T("一气呵成    ", "Flawless    ") if flawless else ""
            r = W.text(surf, tag + "+%d" % dust, (cx + 8, cy + 48 + rise), 17,
                       S.PAL["gold"], center=True)
            W.dust(surf, r.right + 14, cy + 48 + rise, 8)
        else:
            W.panel(surf, (cx - 220, cy - 120 + rise, 440, 250), S.PAL["panel"],
                    S.PAL["line"], radius=24, width=2)
            W.text(surf, W.T("心跳耗尽", "Out of hearts"), (cx, cy - 66 + rise), 36,
                   S.PAL["red"], center=True, bold=True)
            W.text(surf, W.T("点到被挡住的箭会掉心跳。先看清出路再点。",
                             "Tapping a blocked arrow costs a heart."),
                   (cx, cy - 14 + rise), 17, S.PAL["ink"], center=True)
        if k >= 1:
            self.over.draw(surf)


# ====================================================================== 图鉴
class CodexScene(Scene):
    """左边列出全部机关，右边循环演示。演示盘就是真的规则内核在跑。"""
    E5 = "....."
    DEMOS = [
        (S.MECHANIC_PLAIN, [E5, E5, E5], [(1, 1, S.RIGHT), (3, 1, S.UP)], {},
         [(1, 1), (3, 1), (1, 1)]),
        (S.MECHANIC_TURN, [E5, E5, E5], [(1, 1, S.RIGHT), (3, 1, S.LEFT)],
         {"turns": 1}, [(1, 1), (3, 1, 1), (3, 1), (1, 1)]),
        (S.MECHANIC_ROCK, [E5, "...#.", E5], [(1, 1, S.RIGHT), (1, 2, S.RIGHT)], {},
         [(1, 1), (1, 2), (1, 1)]),
        (S.MECHANIC_CRACK, [E5, "...x.", E5], [(1, 1, S.RIGHT), (0, 1, S.RIGHT)], {},
         [(1, 1), (0, 1)]),
        (S.MECHANIC_MIRROR, [E5, "...\\.", E5], [(0, 1, S.RIGHT)], {}, [(0, 1)]),
        (S.MECHANIC_SWITCH, [E5, "...s.", E5],
         [(0, 1, S.RIGHT), (1, 1, S.RIGHT), (2, 1, S.RIGHT)], {},
         [(2, 1), (1, 1), (0, 1)]),
        (S.MECHANIC_PORTAL, ["...o.", E5, ".o..."], [(3, 2, S.UP)], {}, [(3, 2)]),
        (S.MECHANIC_STEP, [E5, E5, E5], [(0, 1, S.RIGHT, 2)], {},
         [(0, 1), (2, 1), (4, 1)]),
        (S.MECHANIC_SPIN, [E5, E5, E5],
         [(2, 1, S.RIGHT, 0, 0, 1), (0, 0, S.UP), (0, 2, S.DOWN)], {},
         [(0, 0), (0, 2), (2, 1)]),
        (S.MECHANIC_TWIN, [E5, E5, E5],
         [(1, 1, S.LEFT, 0, 0, 0, 1), (3, 1, S.UP, 0, 0, 0, 1), (3, 0, S.RIGHT)], {},
         [(1, 1), (3, 0), (1, 1)]),
        (S.MECHANIC_LOCK, [E5, E5, E5],
         [(0, 1, S.UP), (2, 1, S.UP), (4, 1, S.UP, 0, 2)], {},
         [(4, 1), (0, 1), (2, 1), (4, 1)]),
    ]

    def __init__(self, app, page=0):
        super().__init__(app)
        self.menu = W.Menu()
        for i, demo in enumerate(self.DEMOS):
            b = self.menu.add(W.Button((56, 112 + i * 52, 250, 46),
                                       W.T(*S.MECHANIC_INFO[demo[0]][0]),
                                       lambda k=i: self.show(k), icon_w=46))
            b.icon = lambda surf, x, y, r, col, m=demo[0]: mech_icon(surf, m, x, y, 34)
        self.menu.add(back_button(app))
        self.show(page)

    def show(self, page):
        self.page = page % len(self.DEMOS)
        for i in range(len(self.DEMOS)):
            self.menu.widgets[i].active = i == self.page
        _, rows, arrows, meta, script = self.DEMOS[self.page]
        self.stage = R.Stage(Level(5, 3, rows, arrows, dict(meta)),
                             (350, 112, 740, 380), max_tile=104)
        self.script = list(script)
        self.wait = 0.8

    def update(self, dt):
        super().update(dt)
        self.stage.update(dt)
        self.wait -= dt
        if self.wait <= 0:
            if self.script:
                run_move(self.stage, self.script.pop(0))
                self.wait = 1.1 if self.script else 1.8
            else:
                self.show(self.page)

    def event(self, ev):
        if ev.type == pygame.KEYDOWN:
            if ev.key == pygame.K_ESCAPE:
                self.app.pop()
                return
            step = {pygame.K_LEFT: -1, pygame.K_UP: -1,
                    pygame.K_RIGHT: 1, pygame.K_DOWN: 1}.get(ev.key)
            if step:
                self.show(self.page + step)
                self.app.audio.play("move")
                return
        self.menu.handle(self.app, ev)

    def draw(self, surf):
        surf.blit(R.sky(S.CHAPTERS[self.page % 10]), (0, 0))
        header(surf, W.T("机关图鉴", "Codex"))
        self.menu.draw(surf)
        self.stage.draw(surf)
        name, desc = S.MECHANIC_INFO[self.DEMOS[self.page][0]]
        W.panel(surf, (350, 510, 740, 160), S.PAL["panel"], S.PAL["line"], radius=18,
                width=1)
        W.text(surf, W.T(*name), (378, 546), 26, S.PAL["ink"], midleft=True, bold=True)
        W.paragraph(surf, W.T(*desc), (378, 574), 18, 684)


# ====================================================================== 设置
class SettingsScene(Scene):
    def __init__(self, app):
        super().__init__(app)
        st = app.save.st
        x, w, h, gap = 104, 620, 54, 66
        y = 118
        self.confirm = 0.0
        self.menu = W.Menu()
        self.menu.add(W.Slider((x, y, w, h), W.T("音效音量", "Sound effects"),
                               st.get("sfx", 0.6), self.set_sfx))
        y += gap
        self.menu.add(W.Slider((x, y, w, h), W.T("音乐音量", "Music"),
                               st.get("music", 0.3), self.set_music))
        y += gap
        self.menu.add(W.Cycler((x, y, w, h), W.T("显示", "Display"),
                               [(W.T("窗口", "Window"), False),
                                (W.T("全屏", "Fullscreen"), True)],
                               1 if st.get("fullscreen") else 0, self.set_full))
        y += gap
        self.menu.add(W.Cycler((x, y, w, h), W.T("界面语言", "Language"),
                               [(W.T("自动", "Auto"), ""), ("English", "en")],
                               1 if st.get("lang_force") == "en" else 0,
                               self.set_lang))
        y += gap
        self.menu.add(W.Cycler(
            (x, y, w, h), W.T("读盘关也显示出路", "Show paths in clear-outs"),
            [(W.T("关", "Off"), False), (W.T("开", "On"), True)],
            1 if st.get("assist") else 0, self.set_assist,
            hint=W.T("第三章起的读盘关打开后最多两星。谜局始终显示出路，不受影响。",
                     "Caps clear-outs at 2 stars from chapter 3. Puzzles always show paths.")))
        y += gap + 50
        self.reset_btn = self.menu.add(W.Button(
            (x, y, 260, 50), W.T("清空存档", "Erase progress"), self.reset, danger=True))
        self.menu.add(back_button(app, self.leave))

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
        """清空存档不可恢复，必须连点两次。"""
        if self.confirm <= 0:
            self.confirm = 4.0
            self.reset_btn.label = W.T("再点一次，确认清空", "Click again to confirm")
            return True
        self.app.save.wipe()
        self.confirm = 0.0
        self.reset_btn.label = W.T("已清空", "Erased")
        return True

    def update(self, dt):
        super().update(dt)
        if self.confirm > 0:
            self.confirm -= dt
            if self.confirm <= 0:
                self.reset_btn.label = W.T("清空存档", "Erase progress")

    def leave(self):
        self.app.save.save()
        self.app.pop()

    def event(self, ev):
        if ev.type == pygame.KEYDOWN and ev.key == pygame.K_ESCAPE:
            self.leave()
            return
        self.menu.handle(self.app, ev)

    def draw(self, surf):
        surf.blit(R.sky(S.CHAPTERS[8]), (0, 0))
        header(surf, W.T("设置", "Settings"))
        self.menu.draw(surf)
        W.text(surf, W.T("存档位置  ", "Save file  ") + self.app.save.path,
               (104, S.SCREEN_H - 40), 15, S.PAL["dim"])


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
            if hasattr(self.scene, "resume"):       # 星数可能变了，重建卡片
                self.scene.resume()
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
        if not SVX.verify(lv, d["sol"]):
            print("!! Lv%d 解重放失败" % d["id"])
            bad += 1
    print("关卡验收: %d/%d 可通关" % (len(LEVELS) - bad, len(LEVELS)))
    surf = pygame.Surface((S.SCREEN_W, S.SCREEN_H))
    app = None
    try:
        app = App()
        for sc in (TitleScene(app), ChapterScene(app), LevelScene(app, 1),
                   PlayScene(app, 1), PlayScene(app, 80), CodexScene(app, 5),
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
