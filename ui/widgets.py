# -*- coding: utf-8 -*-
"""UI 基础设施：字体自适应 + 绘制助手 + 控件。

字体策略与上一个项目相同：先按系统逐个尝试中文字体，并**实际渲染一个汉字
验证字形存在**，找不到就整体切英文，而不是满屏豆腐块。
所有图标（三角、星星、锁）一律手绘，不用可能缺字形的 Unicode 符号。
"""
import math
import os

import pygame

from core import settings as S

_HAS_CJK = False
_FONT_PATH = None
_CACHE = {}

WIN_FONTS = [
    r"C:\Windows\Fonts\msyh.ttc", r"C:\Windows\Fonts\msyh.ttf",
    r"C:\Windows\Fonts\simhei.ttf", r"C:\Windows\Fonts\deng.ttf",
    r"C:\Windows\Fonts\simsun.ttc",
]
NIX_FONTS = [
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Medium.ttc",
    "/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc",
    "/System/Library/Fonts/PingFang.ttc",
]
NAMES = ["microsoftyahei", "msyh", "simhei", "dengxian", "simsun",
         "notosanscjksc", "notosanscjk", "sourcehansanssc",
         "wenquanyizenhei", "pingfangsc", "arialunicodems"]


def _glyph_ok(path, size=24):
    try:
        f = pygame.font.Font(path, size)
        return f.render("离阵", True, (255, 255, 255)).get_bounding_rect().width > size * 0.6
    except Exception:
        return False


def init_fonts(force_lang=""):
    global _HAS_CJK, _FONT_PATH
    _CACHE.clear()
    if force_lang == "en":
        _HAS_CJK, _FONT_PATH = False, None
        return
    cands = [p for p in WIN_FONTS + NIX_FONTS if os.path.exists(p)]
    for n in NAMES:
        try:
            p = pygame.font.match_font(n)
        except Exception:
            p = None
        if p:
            cands.append(p)
    for p in cands:
        if _glyph_ok(p):
            _FONT_PATH, _HAS_CJK = p, True
            return
    _HAS_CJK, _FONT_PATH = False, None


def has_cjk():
    return _HAS_CJK


def T(zh, en):
    return zh if _HAS_CJK else en


def font(size, bold=False):
    key = (size, bold)
    f = _CACHE.get(key)
    if f is None:
        if _FONT_PATH:
            f = pygame.font.Font(_FONT_PATH, size)
            f.set_bold(bold)
        else:
            f = pygame.font.SysFont("arial,dejavusans,freesans", size, bold=bold)
        _CACHE[key] = f
    return f


def text(surf, s, pos, size=18, col=None, center=False, right=False,
         midleft=False, bold=False, shadow=True, alpha=255):
    col = col or S.PAL["ink"]
    f = font(size, bold)
    img = f.render(str(s), True, col)
    if alpha < 255:
        img = img.copy()
        img.set_alpha(alpha)
    rect = img.get_rect()
    if center:
        rect.center = pos
    elif right:
        rect.midright = pos
    elif midleft:
        rect.midleft = pos
    else:
        rect.topleft = pos
    if shadow:
        sh = f.render(str(s), True, (8, 9, 16))
        if alpha < 255:
            sh = sh.copy()
            sh.set_alpha(alpha // 2)
        surf.blit(sh, (rect.x + 2, rect.y + 2))
    surf.blit(img, rect)
    return rect


def panel(surf, rect, fill=None, border=None, radius=14, width=2, alpha=255):
    rect = pygame.Rect(rect)
    fill = fill if fill is not None else S.PAL["panel"]
    if alpha < 255:
        tmp = pygame.Surface(rect.size, pygame.SRCALPHA)
        pygame.draw.rect(tmp, (*fill, alpha), tmp.get_rect(), border_radius=radius)
        surf.blit(tmp, rect.topleft)
    else:
        pygame.draw.rect(surf, fill, rect, border_radius=radius)
    if border:
        pygame.draw.rect(surf, border, rect, width=width, border_radius=radius)
    return rect


def vgradient(surf, rect, top, bottom):
    rect = pygame.Rect(rect)
    for i in range(rect.h):
        k = i / max(1, rect.h - 1)
        pygame.draw.line(surf, (int(top[0] + (bottom[0] - top[0]) * k),
                                int(top[1] + (bottom[1] - top[1]) * k),
                                int(top[2] + (bottom[2] - top[2]) * k)),
                         (rect.x, rect.y + i), (rect.right, rect.y + i))


def tri(surf, cx, cy, size, direction, col):
    """手绘三角箭头，direction<0 向左，否则向右。"""
    if direction < 0:
        pts = [(cx + size, cy - size), (cx + size, cy + size), (cx - size, cy)]
    else:
        pts = [(cx - size, cy - size), (cx - size, cy + size), (cx + size, cy)]
    pygame.draw.polygon(surf, col, pts)


def star(surf, cx, cy, r, col, filled=True):
    pts = []
    for i in range(10):
        ang = -math.pi / 2 + i * math.pi / 5
        rad = r if i % 2 == 0 else r * 0.44
        pts.append((cx + math.cos(ang) * rad, cy + math.sin(ang) * rad))
    pygame.draw.polygon(surf, col, pts, 0 if filled else 2)


def heart(surf, cx, cy, r, col, filled=True):
    pts = []
    for i in range(24):
        t = i / 24.0 * math.tau
        x = 16 * math.sin(t) ** 3
        y = -(13 * math.cos(t) - 5 * math.cos(2 * t)
              - 2 * math.cos(3 * t) - math.cos(4 * t))
        pts.append((cx + x * r / 16.0, cy + y * r / 16.0))
    pygame.draw.polygon(surf, col, pts, 0 if filled else 2)


def padlock(surf, cx, cy, r, col):
    body = pygame.Rect(cx - r, cy - r * 0.2, r * 2, r * 1.4)
    pygame.draw.arc(surf, col, (cx - r * 0.7, cy - r * 1.25, r * 1.4, r * 1.4),
                    0.2, math.pi - 0.2, max(2, int(r * 0.32)))
    pygame.draw.rect(surf, col, body, border_radius=max(2, int(r * 0.3)))


# ====================================================================== 控件
class Widget:
    focusable = True

    def __init__(self, rect, label="", on=None, enabled=True, hint=""):
        self.rect = pygame.Rect(rect)
        self.label = label
        self.on = on
        self.enabled = enabled
        self.hint = hint
        self.hover = False

    def activate(self, app):
        if self.on and self.enabled:
            self.on()
            return True
        return False

    def click(self, app, pos):
        return self.activate(app)

    def drag(self, app, pos):
        return False

    def wheel(self, app, dy):
        return False

    def key(self, app, k):
        return False

    def draw(self, surf, focused):
        pass


class Button(Widget):
    def __init__(self, rect, label, on=None, enabled=True, col=None, hint="",
                 sub="", size=21):
        super().__init__(rect, label, on, enabled, hint)
        self.col = col or S.PAL["panel_lt"]
        self.sub = sub
        self.size = size

    def draw(self, surf, focused):
        r = self.rect
        base = self.col if self.enabled else (38, 42, 62)
        if focused or self.hover:
            base = tuple(min(255, c + 30) for c in base)
        panel(surf, r, base, S.PAL["gold"] if focused else None, radius=12, width=3)
        lum = 0.299 * base[0] + 0.587 * base[1] + 0.114 * base[2]
        dark = lum > 150
        col = (20, 22, 32) if dark else (S.PAL["ink"] if self.enabled
                                         else S.PAL["dim"])
        if self.sub:
            text(surf, self.label, (r.centerx, r.centery - 10), self.size, col,
                 center=True, bold=True, shadow=not dark)
            text(surf, self.sub, (r.centerx, r.centery + 13), 14,
                 (50, 54, 70) if dark else S.PAL["dim"], center=True,
                 shadow=not dark)
        else:
            text(surf, self.label, r.center, self.size, col, center=True,
                 bold=True, shadow=not dark)


class Cycler(Widget):
    def __init__(self, rect, label, options, index=0, on=None, hint=""):
        super().__init__(rect, label, on, True, hint)
        self.options = options
        self.index = max(0, min(len(options) - 1, index))

    @property
    def value(self):
        return self.options[self.index][1]

    def shift(self, d):
        self.index = (self.index + d) % len(self.options)
        if self.on:
            self.on(self.value)

    def activate(self, app):
        self.shift(1)
        return True

    def click(self, app, pos):
        self.shift(-1 if pos[0] < self.rect.centerx else 1)
        return True

    def wheel(self, app, dy):
        self.shift(1 if dy < 0 else -1)
        return True

    def key(self, app, k):
        if k in (pygame.K_LEFT, pygame.K_a):
            self.shift(-1)
            return True
        if k in (pygame.K_RIGHT, pygame.K_d):
            self.shift(1)
            return True
        return False

    def draw(self, surf, focused):
        r = self.rect
        panel(surf, r, S.PAL["panel_lt"] if (focused or self.hover)
              else S.PAL["panel"], S.PAL["gold"] if focused else None,
              radius=12, width=3)
        text(surf, self.label, (r.x + 16, r.centery), 18, S.PAL["dim"], midleft=True)
        acc = S.PAL["gold"] if focused else S.PAL["dim"]
        tri(surf, r.right - 150, r.centery, 7, -1, acc)
        text(surf, self.options[self.index][0], (r.right - 88, r.centery), 19,
             S.PAL["gold"], center=True, bold=True)
        tri(surf, r.right - 26, r.centery, 7, 1, acc)


class Slider(Widget):
    def __init__(self, rect, label, value, on=None, lo=0.0, hi=1.0, step=0.1):
        super().__init__(rect, label, on, True, "")
        self.value, self.lo, self.hi, self.step = value, lo, hi, step

    def track_rect(self):
        r = self.rect
        return pygame.Rect(r.right - 220, r.centery - 7, 140, 14)

    def shift(self, d):
        self.value = max(self.lo, min(self.hi, self.value + d * self.step))
        if self.on:
            self.on(self.value)

    def set_from_x(self, x):
        t = self.track_rect()
        frac = max(0.0, min(1.0, (x - t.x) / float(max(1, t.w))))
        steps = round(frac * (self.hi - self.lo) / self.step)
        self.value = max(self.lo, min(self.hi, self.lo + steps * self.step))
        if self.on:
            self.on(self.value)

    def click(self, app, pos):
        self.set_from_x(pos[0])
        return True

    def drag(self, app, pos):
        self.set_from_x(pos[0])
        return True

    def wheel(self, app, dy):
        self.shift(1 if dy > 0 else -1)
        return True

    def activate(self, app):
        if self.value >= self.hi - 1e-6:
            self.value = self.lo
            if self.on:
                self.on(self.value)
        else:
            self.shift(1)
        return True

    def key(self, app, k):
        if k in (pygame.K_LEFT, pygame.K_a):
            self.shift(-1)
            return True
        if k in (pygame.K_RIGHT, pygame.K_d):
            self.shift(1)
            return True
        return False

    def draw(self, surf, focused):
        r = self.rect
        panel(surf, r, S.PAL["panel_lt"] if (focused or self.hover)
              else S.PAL["panel"], S.PAL["gold"] if focused else None,
              radius=12, width=3)
        text(surf, self.label, (r.x + 16, r.centery), 18, S.PAL["dim"], midleft=True)
        t = self.track_rect()
        frac = (self.value - self.lo) / max(1e-6, self.hi - self.lo)
        pygame.draw.rect(surf, S.PAL["bg2"], t, border_radius=7)
        if frac > 0:
            pygame.draw.rect(surf, S.PAL["gold"],
                             (t.x, t.y, max(6, int(t.w * frac)), t.h),
                             border_radius=7)
        kx = t.x + int(t.w * frac)
        pygame.draw.circle(surf, S.PAL["ink"], (kx, t.centery), 8)
        pygame.draw.circle(surf, S.PAL["gold"], (kx, t.centery), 8, 2)
        text(surf, "%d%%" % round(frac * 100), (r.right - 16, r.centery), 17,
             S.PAL["ink"], right=True)


class Label(Widget):
    focusable = False

    def __init__(self, rect, label, size=18, col=None, center=False, bold=False):
        super().__init__(rect, label)
        self.size, self.col, self.center, self.bold = size, col or S.PAL["dim"], center, bold

    def draw(self, surf, focused):
        if self.center:
            text(surf, self.label, self.rect.center, self.size, self.col,
                 center=True, bold=self.bold)
        else:
            text(surf, self.label, self.rect.topleft, self.size, self.col,
                 bold=self.bold)


class Menu:
    def __init__(self, widgets=None, cols=1):
        self.widgets = widgets or []
        self.focus = 0
        self.cols = cols
        self.dragging = None
        self._ensure(1)

    def add(self, w):
        self.widgets.append(w)
        return w

    def _ensure(self, d=1):
        n = len(self.widgets)
        if not n:
            return
        for _ in range(n):
            w = self.widgets[self.focus % n]
            if w.focusable and w.enabled:
                self.focus %= n
                return
            self.focus += d
        self.focus = 0

    def move(self, d, app=None):
        if not self.widgets:
            return
        self.focus = (self.focus + d) % len(self.widgets)
        self._ensure(d)
        if app:
            app.audio.play("move")

    @property
    def current(self):
        return self.widgets[self.focus % len(self.widgets)] if self.widgets else None

    def handle(self, app, ev):
        if ev.type == pygame.KEYDOWN:
            if ev.key in (pygame.K_UP, pygame.K_w):
                self.move(-self.cols, app)
                return True
            if ev.key in (pygame.K_DOWN, pygame.K_s):
                self.move(self.cols, app)
                return True
            cur = self.current
            if self.cols > 1 and ev.key in (pygame.K_LEFT, pygame.K_RIGHT) \
                    and not isinstance(cur, (Cycler, Slider)):
                self.move(-1 if ev.key == pygame.K_LEFT else 1, app)
                return True
            if cur is not None and cur.key(app, ev.key):
                app.audio.play("move")
                return True
            if ev.key in (pygame.K_RETURN, pygame.K_SPACE, pygame.K_KP_ENTER):
                if cur is not None:
                    app.audio.play("click" if cur.activate(app) else "deny")
                return True
        elif ev.type == pygame.MOUSEMOTION:
            for i, w in enumerate(self.widgets):
                w.hover = w.focusable and w.enabled and w.rect.collidepoint(ev.pos)
                if w.hover:
                    self.focus = i
            if self.dragging is not None and ev.buttons[0]:
                self.dragging.drag(app, ev.pos)
                return True
        elif ev.type == pygame.MOUSEBUTTONDOWN and ev.button == 1:
            for i, w in enumerate(self.widgets):
                if w.focusable and w.enabled and w.rect.collidepoint(ev.pos):
                    self.focus = i
                    ok = w.click(app, ev.pos)
                    self.dragging = w
                    app.audio.play("click" if ok else "deny")
                    return True
        elif ev.type == pygame.MOUSEBUTTONUP and ev.button == 1:
            self.dragging = None
        elif ev.type == pygame.MOUSEWHEEL:
            cur = self.current
            if cur is not None and cur.hover and cur.wheel(app, ev.y):
                return True
            self.move(-self.cols if ev.y > 0 else self.cols, app)
            return True
        return False

    def draw(self, surf):
        for i, w in enumerate(self.widgets):
            w.draw(surf, i == self.focus % max(1, len(self.widgets)))
        cur = self.current
        if cur is not None and cur.hint:
            text(surf, cur.hint, (S.SCREEN_W // 2, S.SCREEN_H - 26), 16,
                 S.PAL["dim"], center=True)
