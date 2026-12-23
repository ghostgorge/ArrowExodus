# -*- coding: utf-8 -*-
"""UI 基础设施：字体自适应 + 抗锯齿图元 + 控件。

字体策略：先按系统逐个尝试中文字体，并**实际渲染一个汉字验证字形存在**，
找不到就整体切英文，而不是满屏豆腐块。粗体只用真正的粗体字库 ——
pygame 的 set_bold 是把字形描粗一圈，汉字笔画会糊成一团，宁可不加粗。

所有图标（三角、星星、锁）一律手绘，不用可能缺字形的 Unicode 符号。
图元先放大四倍画再缩回来（pygame 的多边形没有抗锯齿），结果按参数缓存。
"""
import math
import os

import pygame

from core import settings as S

SS = 4                      # 超采样倍数

_HAS_CJK = False
_FONT_PATH = None
_BOLD_PATH = None
_FONTS = {}
_TEXT = {}
_SPRITES = {}

# (常规, 粗体)
FONT_FILES = [
    (r"C:\Windows\Fonts\msyh.ttc", r"C:\Windows\Fonts\msyhbd.ttc"),
    (r"C:\Windows\Fonts\msyh.ttf", r"C:\Windows\Fonts\msyhbd.ttf"),
    (r"C:\Windows\Fonts\deng.ttf", r"C:\Windows\Fonts\dengb.ttf"),
    (r"C:\Windows\Fonts\simhei.ttf", None),
    (r"C:\Windows\Fonts\simsun.ttc", None),
    ("/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
     "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc"),
    ("/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc", None),
    ("/System/Library/Fonts/PingFang.ttc", None),
    ("/System/Library/Fonts/STHeiti Medium.ttc", None),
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
    global _HAS_CJK, _FONT_PATH, _BOLD_PATH
    _FONTS.clear()
    _TEXT.clear()
    _HAS_CJK, _FONT_PATH, _BOLD_PATH = False, None, None
    if force_lang == "en":
        return
    cands = [(a, b) for a, b in FONT_FILES if os.path.exists(a)]
    for n in NAMES:
        try:
            p = pygame.font.match_font(n)
        except Exception:
            p = None
        if p:
            cands.append((p, None))
    for p, b in cands:
        if _glyph_ok(p):
            _FONT_PATH, _HAS_CJK = p, True
            if b and os.path.exists(b) and _glyph_ok(b):
                _BOLD_PATH = b
            return


def has_cjk():
    return _HAS_CJK


def T(zh, en):
    return zh if _HAS_CJK else en


def font(size, bold=False):
    key = (size, bold)
    f = _FONTS.get(key)
    if f is None:
        if _FONT_PATH:
            f = pygame.font.Font((bold and _BOLD_PATH) or _FONT_PATH, size)
        else:
            f = pygame.font.SysFont("segoeui,arial,dejavusans,freesans", size,
                                    bold=bold)
        _FONTS[key] = f
    return f


def _glyphs(s, size, col, bold):
    key = (s, size, col, bold)
    img = _TEXT.get(key)
    if img is None:
        if len(_TEXT) > 900:
            _TEXT.clear()
        img = _TEXT[key] = font(size, bold).render(s, True, col)
    return img


def text(surf, s, pos, size=18, col=None, center=False, right=False,
         midleft=False, bold=False, alpha=255):
    img = _glyphs(str(s), size, tuple(col or S.PAL["ink"]), bold)
    if alpha < 255:
        img = img.copy()
        img.set_alpha(max(0, alpha))
    rect = img.get_rect()
    if center:
        rect.center = pos
    elif right:
        rect.midright = pos
    elif midleft:
        rect.midleft = pos
    else:
        rect.topleft = pos
    surf.blit(img, rect)
    return rect


def wrap(s, size, width, bold=False):
    """按像素宽度折行。中文逐字断，英文按单词断；标点不放行首。"""
    f = font(size, bold)
    words = list(s) if _HAS_CJK else [w + " " for w in s.split(" ")]
    lines, line = [], ""
    for w in words:
        if line and f.size((line + w).rstrip())[0] > width \
                and w not in "，。、；：！？）】”":
            lines.append(line.rstrip())
            line = ""
        line += w
    if line.strip():
        lines.append(line.rstrip())
    return lines


def paragraph(surf, s, pos, size, width, col=None, leading=1.55):
    x, y = pos
    for line in wrap(s, size, width):
        text(surf, line, (x, y), size, col or S.PAL["dim"])
        y += int(size * leading)
    return y


# ====================================================================== 图元
def shade(col, k):
    return tuple(max(0, min(255, int(c * k))) for c in col)


def mix(a, b, k):
    return tuple(int(x + (y - x) * k) for x, y in zip(a, b))


def sprite(key, size, base, paint):
    """超采样精灵。paint(surf, k) 在 k 倍大小的画布上作画；base 是边缘混色用的底色。"""
    img = _SPRITES.get(key)
    if img is None:
        if len(_SPRITES) > 1500:
            _SPRITES.clear()
        w, h = (size, size) if isinstance(size, (int, float)) else size
        w, h = max(1, int(round(w))), max(1, int(round(h)))
        big = pygame.Surface((w * SS, h * SS), pygame.SRCALPHA)
        big.fill((*base[:3], 0))
        paint(big, SS)
        img = _SPRITES[key] = pygame.transform.smoothscale(big, (w, h))
    return img


def blit_center(surf, img, cx, cy, alpha=255):
    if alpha < 255:
        img = img.copy()
        img.set_alpha(max(0, alpha))
    surf.blit(img, (cx - img.get_width() / 2.0, cy - img.get_height() / 2.0))


def panel(surf, rect, fill=None, border=None, radius=14, width=2, alpha=255):
    rect = pygame.Rect(rect)
    fill = tuple(fill if fill is not None else S.PAL["panel"])
    border = tuple(border) if border else None
    key = ("panel", rect.size, fill, border, radius, width, alpha)

    def paint(big, k):
        area = big.get_rect()
        pygame.draw.rect(big, (*fill, alpha), area, border_radius=radius * k)
        if border:
            pygame.draw.rect(big, border, area, width=width * k,
                             border_radius=radius * k)
    surf.blit(sprite(key, rect.size, border or fill, paint), rect.topleft)
    return rect


def arc(big, col, cx, cy, r, a0, a1, width):
    """粗弧线。pygame.draw.arc 加宽后会漏像素，这里直接填一段圆环。
    角度按屏幕方向：0 在右，顺时针增大。"""
    n = max(6, int(abs(a1 - a0) * r / 6))
    outer, inner = [], []
    for i in range(n + 1):
        a = a0 + (a1 - a0) * i / n
        outer.append((cx + math.cos(a) * r, cy + math.sin(a) * r))
        inner.append((cx + math.cos(a) * (r - width), cy + math.sin(a) * (r - width)))
    pygame.draw.polygon(big, col, outer + inner[::-1])


def _shape(surf, name, cx, cy, r, col, paint):
    side = int(math.ceil(r * 2 + 4))
    blit_center(surf, sprite((name, round(r, 1), tuple(col)), side, col, paint),
                cx, cy)


def tri(surf, cx, cy, size, direction, col):
    """手绘三角，direction<0 向左，否则向右。"""
    def paint(big, k):
        m, a = big.get_width() / 2.0, size * k
        d = -1 if direction < 0 else 1
        pygame.draw.polygon(big, col, [(m - a * d * .7, m - a), (m - a * d * .7, m + a),
                                       (m + a * d * .9, m)])
    _shape(surf, "tri%d" % (1 if direction >= 0 else 0), cx, cy, size, col, paint)


def star(surf, cx, cy, r, col, filled=True):
    def paint(big, k):
        m = big.get_width() / 2.0
        pts = []
        for i in range(10):
            ang = -math.pi / 2 + i * math.pi / 5
            rad = r * k * (1 if i % 2 == 0 else 0.46)
            pts.append((m + math.cos(ang) * rad, m + math.sin(ang) * rad))
        pygame.draw.polygon(big, col, pts, 0 if filled else int(1.6 * k))
    _shape(surf, "star%d" % filled, cx, cy, r, col, paint)


def heart(surf, cx, cy, r, col, filled=True):
    def paint(big, k):
        m = big.get_width() / 2.0
        pts = []
        for i in range(40):
            t = i / 40.0 * math.tau
            x = 16 * math.sin(t) ** 3
            y = -(13 * math.cos(t) - 5 * math.cos(2 * t)
                  - 2 * math.cos(3 * t) - math.cos(4 * t))
            pts.append((m + x * r * k / 16.0, m + y * r * k / 16.0))
        pygame.draw.polygon(big, col, pts, 0 if filled else int(1.6 * k))
    _shape(surf, "heart%d" % filled, cx, cy, r, col, paint)


def dust(surf, cx, cy, r, col=None):
    """星尘：四角星芒。"""
    col = col or S.PAL["gold"]

    def paint(big, k):
        m = big.get_width() / 2.0
        pts = []
        for i in range(8):
            ang = -math.pi / 2 + i * math.pi / 4
            rad = r * k * (1 if i % 2 == 0 else 0.34)
            pts.append((m + math.cos(ang) * rad, m + math.sin(ang) * rad))
        pygame.draw.polygon(big, col, pts)
    _shape(surf, "dust", cx, cy, r, col, paint)


def padlock(surf, cx, cy, r, col):
    def paint(big, k):
        m, a = big.get_width() / 2.0, r * k
        arc(big, col, m, m - a * .34, a * .6, math.pi, math.tau, a * .28)
        for sx in (-1, 1):
            x = m + sx * a * .6 - (0 if sx < 0 else a * .28)
            pygame.draw.rect(big, col, (x, m - a * .34, a * .28, a * .4))
        pygame.draw.rect(big, col, (m - a * .85, m - a * .05, a * 1.7, a),
                         border_radius=int(a * .22))
    _shape(surf, "lock", cx, cy, r, col, paint)


def turn_icon(surf, cx, cy, r, col):
    """拨转：带箭头的圆弧（顺时针）。"""
    def paint(big, k):
        m, a = big.get_width() / 2.0, r * k * .94
        end = math.radians(-28)
        arc(big, col, m, m, a * .82, math.radians(-285), end, a * .24)
        ex, ey = m + math.cos(end) * a * .70, m + math.sin(end) * a * .70
        tx, ty = -math.sin(end), math.cos(end)          # 弧线末端的切线方向
        nx, ny = math.cos(end), math.sin(end)
        pygame.draw.polygon(big, col, [
            (ex + tx * a * .52, ey + ty * a * .52),
            (ex + nx * a * .40, ey + ny * a * .40),
            (ex - nx * a * .40, ey - ny * a * .40)])
    _shape(surf, "turn", cx, cy, r, col, paint)


def keycap(surf, s, right, cy, col=None):
    """按键提示。right 是右边缘的 x。"""
    col = col or S.PAL["dim"]
    w = max(24, font(14).size(s)[0] + 14)
    r = panel(surf, (right - w, cy - 12, w, 24), S.PAL["plate"], S.PAL["line"],
              radius=6, width=1)
    text(surf, s, r.center, 14, col, center=True)


def star_row(surf, cx, cy, n, r=11, gap=26, total=3):
    for i in range(total):
        star(surf, cx + (i - (total - 1) / 2.0) * gap, cy, r,
             S.PAL["gold"] if i < n else S.PAL["off"], filled=i < n)


def bar(surf, rect, frac, col=None, back=None):
    rect = pygame.Rect(rect)
    rad = rect.h // 2
    panel(surf, rect, back or S.PAL["off"], radius=rad)
    w = int(rect.w * max(0.0, min(1.0, frac)))
    if w > 0:
        panel(surf, (rect.x, rect.y, max(rect.h, w), rect.h),
              col or S.PAL["gold"], radius=rad)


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
            return self.on() is not False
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
    """style: primary 金底深字（一屏只放一个）/ solid 面板色 / ghost 只有文字。"""

    def __init__(self, rect, label, on=None, enabled=True, style="solid",
                 hint="", key="", size=19, cost=0, danger=False, icon=None,
                 icon_w=28):
        super().__init__(rect, label, on, enabled, hint)
        self.style, self.key_label, self.size = style, key, size
        self.cost, self.danger, self.icon = cost, danger, icon
        self.icon_w = icon_w
        self.active = False

    def draw(self, surf, focused):
        r, hot = self.rect, self.hover and self.enabled
        ink = S.PAL["ink"] if self.enabled else S.PAL["faint"]
        ring = S.PAL["ink"] if focused else None
        if self.style == "primary":
            fill = S.PAL["gold"] if not hot else mix(S.PAL["gold"], (255, 255, 255), .28)
            if not self.enabled:
                fill = S.PAL["off"]
            panel(surf, r, fill, ring, radius=12)
            ink = (34, 28, 18) if self.enabled else S.PAL["faint"]
        elif self.style == "ghost":
            panel(surf, r, S.PAL["panel_lt"] if hot or focused else S.PAL["plate"],
                  ring, radius=12, alpha=225 if hot or focused else 150)
        else:
            fill = S.PAL["panel_lt"] if hot else S.PAL["panel"]
            if self.active:
                fill = (96, 78, 40)
            if self.danger:
                fill = (150, 58, 70) if hot else (112, 46, 58)
            panel(surf, r, fill, ring or (S.PAL["gold"] if self.active
                                          else S.PAL["line"]),
                  radius=12, width=2 if (ring or self.active) else 1)
        side = bool(self.key_label or self.cost)
        x = r.x + 18
        if self.icon:
            self.icon(surf, r.x + 14 + self.icon_w // 2, r.centery, 10,
                      S.PAL["gold"] if self.enabled else S.PAL["faint"])
            x += self.icon_w
        if side or self.style == "ghost" or self.icon:
            text(surf, self.label, (x, r.centery), self.size, ink, midleft=True)
        else:
            text(surf, self.label, r.center, self.size, ink, center=True,
                 bold=self.style == "primary")
        rx = r.right - 12
        if self.key_label:
            keycap(surf, self.key_label, rx, r.centery)
            rx -= max(24, font(14).size(self.key_label)[0] + 14) + 10
        if self.cost:
            w = text(surf, str(self.cost), (rx, r.centery), 16,
                     S.PAL["gold"], right=True).w
            dust(surf, rx - w - 11, r.centery, 8)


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
        self.shift(-1 if pos[0] < self.rect.right - 104 else 1)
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
        _row(surf, self, focused)
        acc = S.PAL["ink"] if (focused or self.hover) else S.PAL["faint"]
        tri(surf, r.right - 188, r.centery, 7, -1, acc)
        text(surf, self.options[self.index][0], (r.right - 104, r.centery), 18,
             S.PAL["gold"], center=True)
        tri(surf, r.right - 22, r.centery, 7, 1, acc)


class Slider(Widget):
    def __init__(self, rect, label, value, on=None, lo=0.0, hi=1.0, step=0.1):
        super().__init__(rect, label, on, True, "")
        self.value, self.lo, self.hi, self.step = value, lo, hi, step

    def track_rect(self):
        r = self.rect
        return pygame.Rect(r.right - 260, r.centery - 5, 180, 10)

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
        _row(surf, self, focused)
        t = self.track_rect()
        frac = (self.value - self.lo) / max(1e-6, self.hi - self.lo)
        bar(surf, t, frac)
        kx = t.x + int(t.w * frac)

        def knob(big, k):
            m = big.get_width() // 2
            pygame.draw.circle(big, S.PAL["ink"], (m, m), 9 * k)
        blit_center(surf, sprite(("knob",), 20, S.PAL["ink"], knob), kx, t.centery)
        text(surf, "%d%%" % round(frac * 100), (r.right - 18, r.centery), 17,
             S.PAL["ink"], right=True)


def _row(surf, w, focused):
    panel(surf, w.rect, S.PAL["panel_lt"] if (focused or w.hover) else S.PAL["panel"],
          S.PAL["ink"] if focused else S.PAL["line"], radius=12,
          width=2 if focused else 1)
    text(surf, w.label, (w.rect.x + 18, w.rect.centery), 18, S.PAL["ink"],
         midleft=True)


class Menu:
    """一组控件。焦点框只在用过键盘之后才显示 —— 鼠标玩家不需要看到它，
    否则默认焦点会像是在推荐某个按钮。"""

    def __init__(self, widgets=None, cols=1):
        self.widgets = widgets or []
        self.focus = 0
        self.cols = cols
        self.dragging = None
        self.keyboard = False

    def add(self, w):
        self.widgets.append(w)
        return w

    def focus_on(self, w):
        self.focus = self.widgets.index(w)

    def _ensure(self, d=1):
        n = len(self.widgets)
        for _ in range(n):
            w = self.widgets[self.focus % n]
            if w.focusable and w.enabled:
                self.focus %= n
                return
            self.focus += 1 if d > 0 else -1
        self.focus = 0

    def move(self, d, app=None):
        if not self.widgets:
            return
        if self.keyboard:
            self.focus = (self.focus + d) % len(self.widgets)
        self.keyboard = True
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
            if self.cols > 1 and ev.key in (pygame.K_LEFT, pygame.K_RIGHT):
                self.move(-1 if ev.key == pygame.K_LEFT else 1, app)
                return True
            if cur is not None and self.keyboard and cur.key(app, ev.key):
                app.audio.play("move")
                return True
            if ev.key in (pygame.K_RETURN, pygame.K_SPACE, pygame.K_KP_ENTER):
                self._ensure()
                cur = self.current
                if cur is not None:
                    app.audio.play("click" if cur.activate(app) else "deny")
                return True
        elif ev.type == pygame.MOUSEMOTION:
            for i, w in enumerate(self.widgets):
                w.hover = w.focusable and w.enabled and w.rect.collidepoint(ev.pos)
                if w.hover:
                    self.focus = i
                    self.keyboard = False
            if self.dragging is not None and ev.buttons[0]:
                self.dragging.drag(app, ev.pos)
                return True
        elif ev.type == pygame.MOUSEBUTTONDOWN and ev.button == 1:
            for i, w in enumerate(self.widgets):
                if w.focusable and w.rect.collidepoint(ev.pos):
                    if not w.enabled:
                        app.audio.play("deny")
                        return True
                    self.focus = i
                    self.dragging = w
                    app.audio.play("click" if w.click(app, ev.pos) else "deny")
                    return True
        elif ev.type == pygame.MOUSEBUTTONUP and ev.button == 1:
            self.dragging = None
        elif ev.type == pygame.MOUSEWHEEL:
            cur = self.current
            if cur is not None and cur.hover and cur.wheel(app, ev.y):
                return True
        return False

    def draw(self, surf):
        for i, w in enumerate(self.widgets):
            w.draw(surf, self.keyboard and i == self.focus % len(self.widgets))
        cur = self.current
        if cur is not None and cur.hint and (cur.hover or self.keyboard):
            text(surf, cur.hint, (cur.rect.x + 4, cur.rect.bottom + 8), 15,
                 S.PAL["dim"])
