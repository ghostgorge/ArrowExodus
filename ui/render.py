# -*- coding: utf-8 -*-
"""棋盘渲染与动画。全部手绘图元，零素材依赖。

Stage 是一块"活的棋盘"：持有局面、播放动画、处理特效，对局、标题页演示、
机关图鉴共用它。走子**立即**落到局面上，动画只是补画过程 ——
所以连点不会被动画吞掉。
"""
import math
import random

import pygame

from core import settings as S
from . import widgets as W

mix, shade = W.mix, W.shade


# ====================================================================== 天色
_SKIES = {}


def sky(ch):
    """按章节配色画一张远山天色图，整张缓存。ch 是 S.CHAPTERS 里的一项。"""
    img = _SKIES.get(ch["id"])
    if img is not None:
        return img
    top, midc, low = ch["sky"]
    w, h = S.SCREEN_W, S.SCREEN_H
    big = pygame.Surface((w * 2, h * 2))
    horizon = h * 2 * 0.80
    for y in range(h * 2):
        k = min(1.0, y / horizon)
        col = mix(top, midc, k / 0.62) if k < 0.62 else \
            mix(midc, low, ((k - 0.62) / 0.38) ** 1.6)
        pygame.draw.line(big, col, (0, y), (w * 2, y))
    rng = random.Random(ch["id"] * 97)
    dark = sum(top)
    for _ in range(int(max(0, 170 - dark) * 0.9)):      # 天越暗星越多
        x, y = rng.randrange(w * 2), int(rng.random() ** 1.6 * horizon * 0.72)
        pygame.draw.circle(big, mix(top, (255, 255, 255), rng.uniform(.25, .7)),
                           (x, y), rng.choice((1, 1, 2)))
    ground = mix(top, (10, 12, 22), 0.55)
    for layer in range(4):                              # 四重远山
        k = layer / 3.0
        col = mix(mix(midc, low, 0.35), ground, 0.25 + 0.75 * k)
        base = h * 2 * (0.76 + 0.075 * layer)
        amp = 78 - 12 * layer
        ph = [rng.uniform(0, 7) for _ in range(4)]
        pts = [(0, h * 2)]
        for x in range(0, w * 2 + 16, 16):
            u = x / 420.0 * (1 + 0.16 * layer)
            v = (math.sin(u + ph[0]) + .5 * math.sin(u * 2.3 + ph[1])
                 + .28 * math.sin(u * 4.9 + ph[2]) + .10 * math.sin(u * 11 + ph[3]))
            pts.append((x, base - v * amp * 0.55))
        pts.append((w * 2, h * 2))
        pygame.draw.polygon(big, col, pts)
    img = _SKIES[ch["id"]] = pygame.transform.smoothscale(big, (w, h))
    return img


_BACK = [None]


def backdrop(surf, ch):
    """整页铺天色，并记住这一页用的是哪张，宽屏两侧要接着铺。"""
    _BACK[0] = ch
    surf.blit(sky(ch), (0, 0))


def draw_sides(whole, side, veil=0):
    """版面两侧用同一张天空的镜像接上，山线是连续的。"""
    ch = _BACK[0]
    if ch is None:
        return
    key = (ch["id"], "sides", side)
    pair = _SKIES.get(key)
    if pair is None:
        img = sky(ch)
        pair = _SKIES[key] = [pygame.transform.flip(
            img.subsurface((x, 0, side, S.SCREEN_H)), True, False).convert()
            for x in (0, S.SCREEN_W - side)]
    for img, x in zip(pair, (0, whole.get_width() - side)):
        whole.blit(img, (x, 0))
        if veil:
            W.panel(whole, (x, 0, side, S.SCREEN_H), (8, 10, 20), radius=0, alpha=veil)


def sky_card(ch, size, dimmed=False):
    """章节卡片里的那一小条天色。"""
    key = (ch["id"], size, dimmed)
    img = _SKIES.get(key)
    if img is None:
        full = sky(ch)
        w, h = size
        src_h = int(S.SCREEN_W * 0.62 * h / float(w))
        src = pygame.Rect(S.SCREEN_W * 0.2, S.SCREEN_H - src_h - 60,
                          S.SCREEN_W * 0.62, src_h).clip(full.get_rect())
        img = pygame.transform.smoothscale(full.subsurface(src), size).convert_alpha()
        if dimmed:
            veil = pygame.Surface(size, pygame.SRCALPHA)
            veil.fill((*S.PAL["plate"], 176))
            img.blit(veil, (0, 0))
        mask = pygame.Surface(size, pygame.SRCALPHA)
        W.panel(mask, (0, 0, w, h), (255, 255, 255), radius=14)
        img.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MIN)
        _SKIES[key] = img
    return img


# ====================================================================== 图元
def arrow_sprite(size, d, col):
    """圆角箭：粗杆 + 宽头，顶面一道亮边。"""
    def paint(big, k):
        m = big.get_width() / 2.0
        u = size * k
        dx, dy = S.DELTA[d]
        px, py = -dy, dx

        def at(f, s):
            return (m + dx * f * u + px * s * u, m + dy * f * u + py * s * u)

        def body(c, off):
            head = [at(.40, 0), at(.02, .30), at(.02, -.30)]
            tail = [at(.10, .105), at(.10, -.105), at(-.36, -.105), at(-.36, .105)]
            rad = u * .045
            for poly in (tail, head):
                pts = [(x, y + off) for x, y in poly]
                pygame.draw.polygon(big, c, pts)
                for i, p in enumerate(pts):            # 描圆角
                    q = pts[(i + 1) % len(pts)]
                    pygame.draw.line(big, c, p, q, int(rad * 2))
                    pygame.draw.circle(big, c, p, rad)
        body(shade(col, .48), u * .055)
        body(col, 0)
    return W.sprite(("arrow", round(size), d, tuple(col)), size, col, paint)


def draw_arrow(surf, cx, cy, size, d, col, alpha=255, twist=0.0):
    img = arrow_sprite(size, d, col)
    if abs(twist) > 1:
        img = pygame.transform.rotozoom(img, -twist, 1.0)
    W.blit_center(surf, img, cx, cy, alpha)


def _tile_sprite(name, tile, base, paint):
    return W.sprite((name, tile, tuple(base)), tile, base, paint)


def draw_mirror(surf, cx, cy, tile, side_a, col, alpha=255):
    def paint(big, k):
        m, a = big.get_width() / 2.0, tile * k * .33
        s = 1 if side_a else -1
        p, q = (m - a * s, m + a), (m + a * s, m - a)
        for c, wd in ((shade(col, .38), .17), (col, .10)):
            wpx = int(tile * k * wd)
            pygame.draw.line(big, c, p, q, wpx)
            for e in (p, q):
                pygame.draw.circle(big, c, e, wpx * .5)
        pygame.draw.line(big, (255, 255, 255), (p[0], p[1]), (q[0], q[1]),
                         max(1, int(tile * k * .02)))
    img = _tile_sprite("mir%d" % side_a, tile, col, paint)
    W.blit_center(surf, img, cx, cy, alpha)


def draw_switch(surf, cx, cy, tile, side_a, twist=0.0):
    """翻镜：圆形转台 + 当前镜面 + 下一面的淡影。"""
    col = S.PAL["switch"]

    def disc(big, k):
        m, a = big.get_width() / 2.0, tile * k * .45
        pygame.draw.circle(big, shade(col, .22), (m, m), a)
        for i in range(12):
            ang = i * math.tau / 12
            W.arc(big, shade(col, .62), m, m, a, ang, ang + math.tau / 24,
                  tile * k * .035)
    W.blit_center(surf, _tile_sprite("disc", tile, col, disc), cx, cy)
    draw_mirror(surf, cx, cy, tile, not side_a, shade(col, .75), alpha=70)
    if abs(twist) > 1:
        tmp = pygame.Surface((tile, tile), pygame.SRCALPHA)
        tmp.fill((*col, 0))
        draw_mirror(tmp, tile / 2, tile / 2, tile, side_a, col)
        W.blit_center(surf, pygame.transform.rotozoom(tmp, twist, 1.0), cx, cy)
    else:
        draw_mirror(surf, cx, cy, tile, side_a, col)


def draw_rock(surf, cx, cy, tile):
    col = S.PAL["rock"]

    def paint(big, k):
        u = tile * k
        r = pygame.Rect(u * .07, u * .07, u * .86, u * .86)
        rad = int(u * .16)
        pygame.draw.rect(big, shade(col, .55), r, border_radius=rad)
        pygame.draw.rect(big, shade(col, .82), (r.x, r.y, r.w, r.h - u * .09),
                         border_radius=rad)
        pygame.draw.polygon(big, shade(col, 1.12),
                            [(u * .20, u * .16), (u * .80, u * .16),
                             (u * .62, u * .40), (u * .30, u * .46)])
        pygame.draw.polygon(big, shade(col, .68),
                            [(u * .30, u * .46), (u * .62, u * .40),
                             (u * .74, u * .72), (u * .36, u * .74)])
    W.blit_center(surf, _tile_sprite("rock", tile, shade(col, .6), paint), cx, cy)


def draw_crack(surf, cx, cy, tile):
    col = S.PAL["crack"]

    def paint(big, k):
        u = tile * k
        r = pygame.Rect(u * .07, u * .07, u * .86, u * .86)
        rad = int(u * .10)
        pygame.draw.rect(big, shade(col, .42), r, border_radius=rad)
        g = u * .035
        rows = ((.10, (.10, .52, .90)), (.37, (.10, .34, .72, .90)),
                (.64, (.10, .52, .90)))
        for y, xs in rows:                              # 三层砖
            for a, b in zip(xs, xs[1:]):
                pygame.draw.rect(big, shade(col, .94 if (a + y) * 10 % 2 < 1 else 1.05),
                                 (u * a + g / 2, u * y, u * (b - a) - g, u * .24),
                                 border_radius=int(u * .04))
        zig = [(.40, .08), (.54, .28), (.42, .46), (.60, .62), (.50, .92)]
        pygame.draw.lines(big, S.PAL["plate"], False,
                          [(u * x, u * y) for x, y in zig], int(u * .06))
        pygame.draw.lines(big, S.PAL["plate"], False,
                          [(u * .42, u * .46), (u * .22, u * .56)], int(u * .04))
    W.blit_center(surf, _tile_sprite("crack", tile, shade(col, .5), paint), cx, cy)


def draw_portal(surf, cx, cy, tile, col, tm):
    def ring(big, k):
        m = big.get_width() / 2.0
        u = tile * k
        pygame.draw.circle(big, shade(col, .28), (m, m), u * .40)
        pygame.draw.circle(big, S.PAL["plate"], (m, m), u * .24)
        for i in range(3):
            a = i * math.tau / 3
            W.arc(big, col, m, m, u * .40, a, a + 1.5, u * .07)
            W.arc(big, shade(col, .8), m, m, u * .27, a + 1.0, a + 2.1, u * .05)
    img = _tile_sprite("portal", tile, col, ring)
    step = int(tm * 40) % 120 // 4 * 4                  # 三重对称，120° 一个循环
    W.blit_center(surf, pygame.transform.rotozoom(img, step, 1.0) if step else img,
                  cx, cy)


def draw_hole(surf, cx, cy, tile):
    def paint(big, k):
        m, u = big.get_width() / 2.0, tile * k
        for i, c in enumerate((.9, .55, .3, .12)):
            pygame.draw.circle(big, mix((6, 7, 14), S.PAL["line"], c),
                               (m, m + u * .02 * i), u * (.42 - i * .07))
    W.blit_center(surf, _tile_sprite("hole", tile, S.PAL["line"], paint), cx, cy)


def draw_terrain(surf, level, c, r, cx, cy, tile, tm=0.0, flipped=False,
                 intact=True, twist=0.0):
    t = level.terrain[r][c]
    if t == S.T_ROCK:
        draw_rock(surf, cx, cy, tile)
    elif t == S.T_CRACK:
        if intact:
            draw_crack(surf, cx, cy, tile)
    elif t in S.MIRRORS:
        draw_mirror(surf, cx, cy, tile, t == S.T_MIR_A, S.PAL["mirror"])
    elif t in S.SWITCHES:
        draw_switch(surf, cx, cy, tile, (t == S.T_SW_A) != flipped, twist)
    elif t == S.T_PORTAL:
        pair = sorted({min(a, b, key=lambda p: (p[1], p[0]))
                       for a, b in level.portals.items()}, key=lambda p: (p[1], p[0]))
        head = min((c, r), level.portals.get((c, r), (c, r)),
                   key=lambda p: (p[1], p[0]))
        i = pair.index(head) if head in pair else 0
        draw_portal(surf, cx, cy, tile, S.PAL["portal"][i % 2], tm)
    elif t == S.T_HOLE:
        draw_hole(surf, cx, cy, tile)


def pill(surf, cx, cy, s, col, size=15):
    w = max(size + 8, W.font(size, True).size(s)[0] + 12)
    r = W.panel(surf, (cx - w / 2.0, cy - size / 2.0 - 4, w, size + 8),
                S.PAL["plate"], col, radius=(size + 8) // 2, width=2)
    W.text(surf, s, r.center, size, col, center=True, bold=True)


def draw_piece(surf, a, cx, cy, tile, cleared, tm=0.0, twist=0.0, alpha=255):
    """一支箭连同它身上的机关标记。"""
    c, r, d, step, lock, spin, link = a
    need = max(0, lock - cleared)
    col = S.DIR_COLOR[d]
    if link:
        tc = S.PAL["twin"][(link - 1) % len(S.PAL["twin"])]

        def ring(big, k):
            m, u = big.get_width() / 2.0, tile * k
            pygame.draw.circle(big, tc, (m, m), u * .47, int(u * .045))
            for i in (-1, 1):                          # 两侧的扣环
                pygame.draw.circle(big, tc, (m + i * u * .44, m), u * .055)
        W.blit_center(surf, _tile_sprite("twin", tile, tc, ring), cx, cy, alpha)
    if spin:
        # 金色齿圈 + 一个小三角标出下一拍会转向哪边
        def gear(big, k):
            m, u = big.get_width() / 2.0, tile * k
            for i in range(8):
                a0 = i * math.tau / 8
                W.arc(big, shade(S.PAL["gold"], .8), m, m, u * .47,
                      a0, a0 + math.tau / 13, u * .05)
        img = _tile_sprite("gear", tile, S.PAL["gold"], gear)
        ang = int(tm * 26) % 45 // 3 * 3
        W.blit_center(surf, pygame.transform.rotozoom(img, -ang, 1.0), cx, cy, alpha)
        nx, ny = S.DELTA[S.CW[d]]
        _chevron(surf, cx + nx * tile * .43, cy + ny * tile * .43, tile * .10,
                 S.CW[d], S.DIR_COLOR[S.CW[d]])
    size = tile * (.80 if (link or spin) else .94)
    draw_arrow(surf, cx, cy, size, d, shade(col, .42) if need else col, alpha, twist)
    if need and tile >= 30:
        W.padlock(surf, cx, cy - tile * .15, tile * .15, S.PAL["ink"])
        W.text(surf, str(need), (cx, cy + tile * .19), int(tile * .32),
               S.PAL["ink"], center=True, bold=True)
    if step and tile >= 30:
        pill(surf, cx + tile * .30, cy - tile * .30, str(step), S.PAL["green"],
             size=max(12, int(tile * .23)))


def _chevron(surf, cx, cy, r, d, col):
    def paint(big, k):
        m, a = big.get_width() / 2.0, r * k
        dx, dy = S.DELTA[d]
        px, py = -dy, dx
        pygame.draw.polygon(big, col, [
            (m + dx * a, m + dy * a),
            (m - dx * a * .5 + px * a, m - dy * a * .5 + py * a),
            (m - dx * a * .5 - px * a, m - dy * a * .5 - py * a)])
    W._shape(surf, "chev%d" % d, cx, cy, r, col, paint)


def path_line(surf, pts, col, tm, width=4, gap=13):
    """流动的虚线，跨传送门的那一跳传进来时断开成两段。"""
    phase = (tm * 34) % gap
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        dist = math.hypot(x1 - x0, y1 - y0)
        if dist < 1:
            continue
        ux, uy = (x1 - x0) / dist, (y1 - y0) / dist
        t = phase - gap
        while t < dist:
            a, b = max(0.0, t), min(dist, t + gap * .55)
            if b > a:
                pygame.draw.line(surf, col, (x0 + ux * a, y0 + uy * a),
                                 (x0 + ux * b, y0 + uy * b), width)
            t += gap
        phase = (phase - dist) % gap


# ====================================================================== 动画
class Flight:
    """一支箭的飞行。沿追踪到的路径匀速前进。"""

    def __init__(self, arrow, path, res, view, speed=0.042):
        self.arrow, self.res, self.path = arrow, res, path
        pts = [(view.center(arrow[0], arrow[1]), arrow[2])]
        prev = (arrow[0], arrow[1])
        self.jumps = set()                      # 这些段是传送，不画过程
        for (c, r, d) in path:
            if abs(c - prev[0]) + abs(r - prev[1]) > 1:
                self.jumps.add(len(pts) - 1)
            pts.append((view.center(c, r), d))
            prev = (c, r)
        if res == "exit":
            c, r, d = path[-1] if path else arrow[:3]
            dx, dy = S.DELTA[d]
            pts.append((view.center(c + dx * 2.4, r + dy * 2.4), d))
        self.pts = pts
        self.t = 0.0
        self.dur = max(0.15, speed * (len(pts) - 1 + (1.4 if res == "exit" else 0)))
        self.done = False

    def update(self, dt):
        self.t += dt
        self.done = self.t >= self.dur

    @property
    def seg(self):
        return min(1.0, self.t / self.dur) * (len(self.pts) - 1)

    def ahead(self, cell):
        """还没飞到 cell 的次数 —— 墙没撞到就不该碎，镜子没过就不该翻。"""
        i = self.seg
        return sum(1 for n, (c, r, _) in enumerate(self.path)
                   if (c, r) == cell and n + 1 > i)

    def pose(self):
        seg = self.seg
        i = min(len(self.pts) - 2, int(seg))
        f = seg - i
        if i in self.jumps:
            f = 0.0 if f < .5 else 1.0
        (x0, y0), d0 = self.pts[i]
        (x1, y1), d1 = self.pts[i + 1]
        return (x0 + (x1 - x0) * f, y0 + (y1 - y0) * f), \
            (d1 if f > .85 or i == len(self.pts) - 2 else d0), seg / (len(self.pts) - 1)


class Fx:
    """粒子与飘字。粒子用缩小代替淡出，不需要每帧新建透明画布。"""

    def __init__(self):
        self.parts = []
        self.texts = []

    def burst(self, x, y, col, n=12, spd=190, rng=random):
        for _ in range(n):
            a = rng.uniform(0, math.tau)
            v = rng.uniform(spd * 0.3, spd)
            life = rng.uniform(0.28, 0.62)
            self.parts.append([x, y, math.cos(a) * v, math.sin(a) * v,
                               life, life, col, rng.uniform(2.5, 5)])

    def ring(self, x, y, col, n=18, spd=150):
        for i in range(n):
            a = i / float(n) * math.tau
            self.parts.append([x, y, math.cos(a) * spd, math.sin(a) * spd,
                               0.5, 0.5, col, 3.5])

    def say(self, x, y, s, col, life=1.1, size=18):
        self.texts = [t for t in self.texts if math.hypot(t[0] - x, t[1] - y) > 40]
        self.texts.append([x, y, s, col, life, life, size])

    def update(self, dt):
        for p in self.parts:
            p[4] -= dt
            p[0] += p[2] * dt
            p[1] += p[3] * dt
            p[3] += 220 * dt
            p[2] *= 0.97
        self.parts = [p for p in self.parts if p[4] > 0]
        for t in self.texts:
            t[4] -= dt
            t[1] -= 26 * dt
        self.texts = [t for t in self.texts if t[4] > 0]

    def draw(self, surf):
        for x, y, _, _, life, full, col, size in self.parts:
            pygame.draw.circle(surf, col, (int(x), int(y)),
                               max(1, int(size * life / full)))
        for x, y, s, col, life, full, size in self.texts:
            a = max(0, min(255, int(255 * life / (full * 0.4))))
            w = W.font(size).size(s)[0] + 22
            W.panel(surf, (x - w / 2, y - 15, w, 30), S.PAL["plate"], radius=15,
                    alpha=int(a * .9) // 24 * 24)
            W.text(surf, s, (x, y), size, col, center=True, alpha=a)


# ====================================================================== 视图
class BoardView:
    PAD = 12

    def __init__(self, level, area, max_tile=78):
        self.level = level
        self.area = pygame.Rect(area)
        fit = min((self.area.w - self.PAD * 2) / level.w,
                  (self.area.h - self.PAD * 2) / level.h)
        self.tile = max(8, min(max_tile, int(fit)))
        self.bw = self.tile * level.w
        self.bh = self.tile * level.h
        self.ox = self.area.x + (self.area.w - self.bw) // 2
        self.oy = self.area.y + (self.area.h - self.bh) // 2

    def rect(self, c, r):
        return pygame.Rect(self.ox + c * self.tile, self.oy + r * self.tile,
                           self.tile, self.tile)

    def center(self, c, r):
        return (self.ox + (c + 0.5) * self.tile, self.oy + (r + 0.5) * self.tile)

    def cell_at(self, pos):
        c = int((pos[0] - self.ox) // self.tile)
        r = int((pos[1] - self.oy) // self.tile)
        if 0 <= c < self.level.w and 0 <= r < self.level.h:
            return c, r
        return None

    def draw_plate(self, surf):
        lv, tile, pad = self.level, self.tile, self.PAD
        key = ("plate", lv.w, lv.h, tile)

        def paint(big, k):
            pygame.draw.rect(big, S.PAL["plate"], big.get_rect(),
                             border_radius=18 * k)
            g = max(1, tile * k * .03)
            for r in range(lv.h):
                for c in range(lv.w):
                    pygame.draw.rect(
                        big, S.PAL["cell"] if (c + r) % 2 == 0 else S.PAL["cell_alt"],
                        ((pad + c * tile) * k + g, (pad + r * tile) * k + g,
                         tile * k - 2 * g, tile * k - 2 * g),
                        border_radius=int(tile * k * .14))
        img = W.sprite(key, (self.bw + pad * 2, self.bh + pad * 2),
                       S.PAL["plate"], paint)
        surf.blit(img, (self.ox - pad, self.oy - pad))


def thumbnail(level, size):
    """选关卡片上的缩略棋盘。"""
    big = pygame.Surface((size * 3, size * 3), pygame.SRCALPHA)
    big.fill((*S.PAL["plate"], 0))
    view = BoardView(level, (0, 0, size * 3, size * 3), max_tile=60)
    view.draw_plate(big)
    for r in range(level.h):
        for c in range(level.w):
            draw_terrain(big, level, c, r, *view.center(c, r), view.tile)
    for a in level.start_arrows:
        cx, cy = view.center(a[0], a[1])
        draw_piece(big, a[:3] + (0, 0) + a[5:], cx, cy, view.tile, 0)
    return pygame.transform.smoothscale(big, (size, size))


# ====================================================================== 活棋盘
class Stage:
    def __init__(self, level, area, max_tile=78, seed=1):
        self.level = level
        self.view = BoardView(level, area, max_tile)
        self.st = level.start_state()
        self.flights = []
        self.fx = Fx()
        self.rng = random.Random(seed)
        self.twist = {}         # 格子 -> 还没转完的角度
        self.flip = {}          # 翻镜 -> 还没翻完的角度
        self.nudge = {}         # 被挡住的箭 -> 往前顶一下的计时
        self.t = 0.0

    @property
    def busy(self):
        return bool(self.flights)

    def reset(self, st=None):
        """直接切到某个局面（撤销、重来），不播动画。"""
        self.st = st or self.level.start_state()
        self.flights = []
        self.twist.clear()
        self.flip.clear()

    # ---------------------------------------------------------------- 走子
    def launched(self, info, st):
        """局面已经算好，这里只负责把过程演出来。"""
        for part in info["parts"]:
            self.flights.append(Flight(part["arrow"], part["path"], part["res"],
                                       self.view))
        self.st = st
        for a in st[0]:
            if a[5]:
                self.twist[(a[0], a[1])] = -90.0

    def turned(self, cell, st):
        self.st = st
        self.twist[cell] = -90.0

    def blocked(self, cell, info):
        a = next((x for x in self.st[0] if (x[0], x[1]) == cell), None)
        if a:
            self.nudge[cell] = 0.26
        end = info.get("end")
        for p in info.get("parts", ()):
            if not p["ok"]:
                end = p["end"]
        if end:
            x, y = self.view.center(end[0], end[1])
            self.fx.burst(x, y, S.PAL["red"], 7, 110, self.rng)

    # ---------------------------------------------------------------- 循环
    def update(self, dt):
        self.t += dt
        self.fx.update(dt)
        for d in (self.twist, self.flip):
            for k in list(d):
                d[k] += dt * 560
                if d[k] >= 0:
                    del d[k]
        for k in list(self.nudge):
            self.nudge[k] -= dt
            if self.nudge[k] <= 0:
                del self.nudge[k]
        for f in self.flights:
            before = f.seg
            f.update(dt)
            for n, (c, r, _) in enumerate(f.path):
                if before < n + 1 <= f.seg:
                    if self.level.terrain[r][c] in S.SWITCHES:
                        self.flip[(c, r)] = -90.0
            if f.done:
                self._landed(f)
        self.flights = [f for f in self.flights if not f.done]

    def _landed(self, f):
        if f.res == "exit":
            c, r, d = f.path[-1] if f.path else f.arrow[:3]
            dx, dy = S.DELTA[d]
            x, y = self.view.center(c + dx * .8, r + dy * .8)
            self.fx.burst(x, y, S.DIR_COLOR[d], 9, 150, self.rng)
        elif f.res in ("crack", "hole"):
            x, y = self.view.center(f.path[-1][0], f.path[-1][1])
            if f.res == "crack":
                self.fx.burst(x, y, S.PAL["crack"], 20, 230, self.rng)
            else:
                self.fx.ring(x, y, S.PAL["dim"], 12, 90)

    # ---------------------------------------------------------------- 绘制
    def draw(self, surf, hover=None, preview=(), highlight=(), ghost=False, danger=()):
        lv, view, tile, st = self.level, self.view, self.view.tile, self.st
        view.draw_plate(surf)
        arrows = {(a[0], a[1]): a for a in st[0]}
        if hover:
            r = view.rect(*hover)
            W.panel(surf, r.inflate(-tile * .06, -tile * .06), S.PAL["cell_hi"],
                    radius=int(tile * .14))
        for r in range(lv.h):
            for c in range(lv.w):
                t = lv.terrain[r][c]
                if t == S.T_EMPTY:
                    continue
                ahead = sum(f.ahead((c, r)) for f in self.flights)
                cx, cy = view.center(c, r)
                draw_terrain(surf, lv, c, r, cx, cy, tile, self.t,
                             flipped=((c, r) in st[3]) != (ahead % 2 == 1),
                             intact=(c, r) in st[1] or ahead > 0,
                             twist=self.flip.get((c, r), 0.0))
        self._draw_chains(surf, arrows, hover)
        for info in preview:
            self._draw_preview(surf, info)
        moving = {f.path[-1][:2] for f in self.flights
                  if f.res == "stop" and f.path}
        for cell in danger:
            W.panel(surf, view.rect(*cell).inflate(-4, -4), S.PAL["red"], S.PAL["red"],
                    radius=int(tile * .14), alpha=70)
        for cell in highlight:
            pulse = 2 + int(2 + 2 * math.sin(self.t * 7))
            W.panel(surf, view.rect(*cell).inflate(-4, -4), S.PAL["cell_hi"],
                    S.PAL["gold"], radius=int(tile * .14), width=pulse)
        for a in st[0]:
            cell = (a[0], a[1])
            if cell in moving:
                continue
            cx, cy = view.center(*cell)
            if cell in self.nudge:
                k = math.sin(self.nudge[cell] / 0.26 * math.pi) * tile * .16
                dx, dy = S.DELTA[a[2]]
                cx, cy = cx + dx * k, cy + dy * k
            if ghost and cell == hover:
                draw_piece(surf, a, cx, cy, tile, st[2], self.t, alpha=70)
                draw_arrow(surf, cx, cy, tile * .94, S.CW[a[2]],
                           S.DIR_COLOR[S.CW[a[2]]], alpha=225)
                continue
            draw_piece(surf, a, cx, cy, tile, st[2], self.t,
                       self.twist.get(cell, 0.0))
        for f in self.flights:
            (x, y), d, k = f.pose()
            alpha = 255
            if f.res == "exit" and k > .78:
                alpha = int(255 * max(0.0, (1 - k) / .22))
            elif f.res == "hole" and k > .8:
                alpha = int(255 * max(0.0, (1 - k) / .2))
            draw_arrow(surf, x, y, tile * .94, d, S.DIR_COLOR[d], alpha)
        self.fx.draw(surf)

    def _draw_chains(self, surf, arrows, hover):
        """双生靠环的颜色配对；连线只在指着它时出现，避免满盘拉线。"""
        a = arrows.get(hover) if hover else None
        if not a or not a[6]:
            return
        mate = next((b for b in arrows.values() if b[6] == a[6] and b is not a), None)
        if mate:
            col = S.PAL["twin"][(a[6] - 1) % len(S.PAL["twin"])]
            pygame.draw.line(surf, shade(col, .7), self.view.center(a[0], a[1]),
                             self.view.center(mate[0], mate[1]), 3)

    def _draw_preview(self, surf, info):
        """画出这一步会发生什么：路线、落点、被谁挡住。"""
        view, tile = self.view, self.view.tile
        for p in info["parts"]:
            col = S.PAL["path_ok"] if info["ok"] else (
                S.PAL["path_bad"] if not p["ok"] else S.PAL["dim"])
            a = p["arrow"]
            run, prev, last = [view.center(a[0], a[1])], (a[0], a[1]), a[2]
            for (c, r, d) in p["path"]:
                if abs(c - prev[0]) + abs(r - prev[1]) > 1:     # 传送：断线
                    path_line(surf, run, col, self.t)
                    run = []
                run.append(view.center(c, r))
                prev, last = (c, r), d
            if p["res"] == "exit":
                dx, dy = S.DELTA[last]
                ex, ey = view.center(prev[0] + dx * .92, prev[1] + dy * .92)
                run.append((ex, ey))
            elif p["res"] == "blocked":
                ex, ey = view.center(p["end"][0], p["end"][1])
                dx, dy = S.DELTA[last]
                run.append((ex - dx * tile * .4, ey - dy * tile * .4))
            path_line(surf, run, col, self.t)
            if p["res"] == "exit":
                _chevron(surf, run[-1][0], run[-1][1], 9, last, col)
            elif p["res"] == "blocked":
                W.panel(surf, view.rect(p["end"][0], p["end"][1]).inflate(-4, -4),
                        S.PAL["path_bad"], S.PAL["path_bad"],
                        radius=int(tile * .14), alpha=60)
            elif p["res"] == "stop":
                draw_arrow(surf, *view.center(p["end"][0], p["end"][1]), tile * .8,
                           last, S.DIR_COLOR[last], alpha=120)
            elif p["res"] in ("crack", "hole"):
                W.panel(surf, view.rect(p["end"][0], p["end"][1]).inflate(-4, -4),
                        col, col, radius=int(tile * .14), alpha=50)


# ====================================================================== 电光
def bolt(surf, pts, rng, power=1.0, jag=7.0, col=None):
    """一道闪电：沿折线抖动，外层蓝光、内层白芯。每次调用形状都不同，所以会"噼啪"。"""
    col = col or S.PAL["bolt"]
    line = []
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        dist = math.hypot(x1 - x0, y1 - y0)
        n = max(1, int(dist / 15))
        ux, uy = (x1 - x0) / (dist or 1), (y1 - y0) / (dist or 1)
        for i in range(n):
            f = i / float(n)
            off = 0 if i == 0 else rng.uniform(-jag, jag)
            line.append((x0 + (x1 - x0) * f - uy * off, y0 + (y1 - y0) * f + ux * off))
    line.append(pts[-1])
    if len(line) < 2:
        return
    for w, c in ((9, shade(col, .32)), (5, shade(col, .75)), (2, (255, 255, 255))):
        pygame.draw.lines(surf, mix(S.PAL["plate"], c, min(1.0, power)), False, line,
                          max(1, round(w * power)))
    if power > .7:                                      # 分叉的小火花
        for _ in range(max(1, len(line) // 9)):
            x, y = rng.choice(line)
            a = rng.uniform(0, math.tau)
            r = rng.uniform(9, 24)
            pygame.draw.lines(surf, col, False, [
                (x, y), (x + math.cos(a) * r * .5 + rng.uniform(-4, 4),
                         y + math.sin(a) * r * .5 + rng.uniform(-4, 4)),
                (x + math.cos(a) * r, y + math.sin(a) * r)], 1)


class Replay:
    """通关后把整条思路在一两秒里重放一遍：每支箭的轨迹依次通电，
    走到关键的那一步停一下，最后全部一起亮。"""
    HOLD = 0.62

    def __init__(self, stage, moves, keys=()):
        self.view, self.fx = stage.view, stage.fx
        self.rng = random.Random(1)
        lv, st = stage.level, stage.level.start_state()
        self.runs = []                      # [(若干段折线, 是不是关键步)]
        gap = min(0.17, 1.7 / max(1, len(moves)))
        self.hold = min(self.HOLD, 1.3 / max(1, len(keys)))
        self.at, t = [], 0.12
        for i, mv in enumerate(moves):
            segs = []
            if len(mv) == 3:
                x, y = self.view.center(mv[0], mv[1])
                r = self.view.tile * .42
                segs.append([(x + r * math.cos(a * math.tau / 8),
                              y + r * math.sin(a * math.tau / 8)) for a in range(9)])
                st = lv.turn(st, mv[0], mv[1])
            else:
                st, info = lv.apply(st, mv[0], mv[1])
                for part in info["parts"]:
                    segs += self._segments(part)
            self.at.append(t)
            key = i in keys
            self.runs.append((segs, key))
            t += gap + (self.hold if key else 0)
        self.end = t + 0.1                  # 从这一刻起全体齐亮
        self.t = 0.0
        self.seen = 0
        self.lit = False

    def _segments(self, part):
        a = part["arrow"]
        run, prev, last, out = [self.view.center(a[0], a[1])], (a[0], a[1]), a[2], []
        for (c, r, d) in part["path"]:
            if abs(c - prev[0]) + abs(r - prev[1]) > 1:
                out.append(run)
                run = []
            run.append(self.view.center(c, r))
            prev, last = (c, r), d
        if part["res"] == "exit":
            dx, dy = S.DELTA[last]
            run.append(self.view.center(prev[0] + dx * 1.1, prev[1] + dy * 1.1))
        out.append(run)
        return [r for r in out if len(r) > 1]

    @property
    def done(self):
        return self.t > self.end + 0.55

    @property
    def glare(self):
        """齐亮瞬间的白光，0~1。"""
        return max(0.0, 1 - (self.t - self.end) * 3.2) if self.lit else 0.0

    def update(self, dt):
        """推进并返回这一帧新发生的事：'step' / 'key' / 'flash'。"""
        self.t += dt
        out = []
        while self.seen < len(self.runs) and self.t >= self.at[self.seen]:
            segs, key = self.runs[self.seen]
            out.append("key" if key else "step")
            if key:
                for seg in segs:
                    self.fx.ring(*seg[0], S.PAL["gold"], 20, 220)
            self.seen += 1
        if not self.lit and self.t >= self.end:
            self.lit = True
            out.append("flash")
        return out

    def draw(self, surf):
        fade = max(0.0, 1 - (self.t - self.end) / .55) if self.lit else 1.0
        for i, (segs, key) in enumerate(self.runs[:self.seen]):
            age = self.t - self.at[i]
            hot = self.lit or age < (self.hold if key else .16)
            power = (1.25 if key else 1.0) if hot else .42
            col = S.PAL["gold"] if key else None
            for seg in segs:
                bolt(surf, seg, self.rng, power * fade, 8.0 if hot else 3.0, col)


def flash(surf, k):
    """整屏泛白。k 0~1。"""
    if k > 0.02:
        v = int(96 * k)
        surf.fill((v, v, min(255, v + 18)), special_flags=pygame.BLEND_RGB_ADD)
