# -*- coding: utf-8 -*-
"""棋盘渲染与动画。全部手绘图元，零素材依赖。"""
import math
import random

import pygame

from core import settings as S
from . import widgets as W


def _shade(col, k):
    return tuple(max(0, min(255, int(c * k))) for c in col)


# ====================================================================== 动画
class Flight:
    """一支箭飞出去的动画。沿追踪到的路径逐格前进。"""

    def __init__(self, arrow, path, res, view, speed=0.055):
        self.arrow = arrow
        self.res = res
        self.pts = [view.center(arrow[0], arrow[1])]
        self.dirs = [arrow[2]]
        for (c, r, d) in path:
            self.pts.append(view.center(c, r))
            self.dirs.append(d)
        if res == "exit" and path:
            c, r, d = path[-1]
            dx, dy = S.DELTA[d]
            self.pts.append(view.center(c + dx * 2.2, r + dy * 2.2))
            self.dirs.append(d)
        elif res == "exit":
            dx, dy = S.DELTA[arrow[2]]
            self.pts.append(view.center(arrow[0] + dx * 2.2, arrow[1] + dy * 2.2))
            self.dirs.append(arrow[2])
        self.t = 0.0
        self.dur = max(0.16, speed * max(1, len(self.pts) - 1))
        self.done = False

    def update(self, dt):
        self.t += dt
        if self.t >= self.dur:
            self.done = True

    def pose(self):
        k = min(1.0, self.t / self.dur) if self.dur else 1.0
        seg = k * (len(self.pts) - 1)
        i = min(len(self.pts) - 2, int(seg))
        f = seg - i
        (x0, y0), (x1, y1) = self.pts[i], self.pts[i + 1]
        return (x0 + (x1 - x0) * f, y0 + (y1 - y0) * f), self.dirs[i + 1], k


class Fx:
    """粒子与飘字。"""

    def __init__(self):
        self.parts = []
        self.texts = []
        self.shake = 0.0

    def burst(self, x, y, col, n=14, spd=190, rng=random):
        for _ in range(n):
            a = rng.uniform(0, math.tau)
            v = rng.uniform(spd * 0.3, spd)
            self.parts.append([x, y, math.cos(a) * v, math.sin(a) * v,
                               rng.uniform(0.3, 0.7), col, rng.uniform(2, 4.5)])

    def ring(self, x, y, col, n=18):
        for i in range(n):
            a = i / float(n) * math.tau
            self.parts.append([x, y, math.cos(a) * 150, math.sin(a) * 150,
                               0.45, col, 3.0])

    def say(self, x, y, s, col, life=1.0, size=20):
        self.texts.append([x, y, s, col, life, life, size])

    def update(self, dt):
        self.shake = max(0.0, self.shake - dt * 30)
        for p in self.parts:
            p[4] -= dt
            p[0] += p[2] * dt
            p[1] += p[3] * dt
            p[3] += 220 * dt
            p[2] *= 0.97
        self.parts = [p for p in self.parts if p[4] > 0]
        for t in self.texts:
            t[4] -= dt
            t[1] -= 34 * dt
        self.texts = [t for t in self.texts if t[4] > 0]

    def draw(self, surf):
        for x, y, vx, vy, life, col, size in self.parts:
            s = max(1, int(size * life * 2))
            tmp = pygame.Surface((s * 2, s * 2), pygame.SRCALPHA)
            pygame.draw.circle(tmp, (*col, min(255, int(300 * life))), (s, s), s)
            surf.blit(tmp, (x - s, y - s))
        for x, y, s, col, life, maxl, size in self.texts:
            W.text(surf, s, (x, y), size, col, center=True,
                   alpha=max(0, min(255, int(255 * life / (maxl * 0.6)))))


# ====================================================================== 视图
class BoardView:
    def __init__(self, level, area):
        self.level = level
        self.area = pygame.Rect(area)
        n = max(level.w, level.h)
        self.tile = max(28, min(66, int(min(self.area.w / level.w,
                                            self.area.h / level.h)) - 4))
        self.bw = self.tile * level.w
        self.bh = self.tile * level.h
        self.ox = self.area.x + (self.area.w - self.bw) // 2
        self.oy = self.area.y + (self.area.h - self.bh) // 2
        self.n = n

    def rect(self, c, r):
        return pygame.Rect(self.ox + c * self.tile, self.oy + r * self.tile,
                           self.tile, self.tile)

    def center(self, c, r):
        return (self.ox + (c + 0.5) * self.tile, self.oy + (r + 0.5) * self.tile)

    def cell_at(self, pos):
        x, y = pos
        c = int((x - self.ox) // self.tile)
        r = int((y - self.oy) // self.tile)
        if 0 <= c < self.level.w and 0 <= r < self.level.h:
            return c, r
        return None


# ====================================================================== 图元
def draw_arrow_shape(surf, cx, cy, size, d, col, alpha=255):
    """箭头本体：粗短的三角头 + 方尾。"""
    dx, dy = S.DELTA[d]
    px, py = -dy, dx
    L = size * 0.46
    Wd = size * 0.30
    head = (cx + dx * L, cy + dy * L)
    bl = (cx - dx * L * 0.15 + px * Wd, cy - dy * L * 0.15 + py * Wd)
    br = (cx - dx * L * 0.15 - px * Wd, cy - dy * L * 0.15 - py * Wd)
    tail = [(cx - dx * L * 0.2 + px * Wd * 0.42, cy - dy * L * 0.2 + py * Wd * 0.42),
            (cx - dx * L * 0.2 - px * Wd * 0.42, cy - dy * L * 0.2 - py * Wd * 0.42),
            (cx - dx * L * 0.95 - px * Wd * 0.42, cy - dy * L * 0.95 - py * Wd * 0.42),
            (cx - dx * L * 0.95 + px * Wd * 0.42, cy - dy * L * 0.95 + py * Wd * 0.42)]
    if alpha < 255:
        tmp = pygame.Surface((size * 2, size * 2), pygame.SRCALPHA)
        off = (size - cx, size - cy)
        pygame.draw.polygon(tmp, (*col, alpha),
                            [(head[0] + off[0], head[1] + off[1]),
                             (bl[0] + off[0], bl[1] + off[1]),
                             (br[0] + off[0], br[1] + off[1])])
        pygame.draw.polygon(tmp, (*col, alpha),
                            [(p[0] + off[0], p[1] + off[1]) for p in tail])
        surf.blit(tmp, (cx - size, cy - size))
        return
    pygame.draw.polygon(surf, _shade(col, 0.55),
                        [(head[0], head[1] + 2), (bl[0], bl[1] + 2), (br[0], br[1] + 2)])
    pygame.draw.polygon(surf, col, [head, bl, br])
    pygame.draw.polygon(surf, col, tail)


def draw_terrain_cell(surf, rect, t, tm, intact=True):
    """画一格地形。tm 是全局时间，用于传送门等动效。"""
    x, y, w, h = rect
    if t == S.T_ROCK:
        pygame.draw.rect(surf, S.PAL["rock"], rect.inflate(-4, -4), border_radius=7)
        pygame.draw.rect(surf, _shade(S.PAL["rock"], 1.35),
                         (x + 6, y + 6, w - 12, h * 0.34), border_radius=5)
        pygame.draw.rect(surf, _shade(S.PAL["rock"], 0.6), rect.inflate(-4, -4),
                         width=2, border_radius=7)
    elif t == S.T_CRACK:
        if not intact:
            return
        pygame.draw.rect(surf, S.PAL["crack"], rect.inflate(-5, -5), border_radius=6)
        pygame.draw.rect(surf, _shade(S.PAL["crack"], 1.25),
                         (x + 7, y + 7, w - 14, h * 0.28), border_radius=4)
        cx, cy = rect.center
        pts = [(cx - w * 0.22, y + 7), (cx + w * 0.05, cy - h * 0.08),
               (cx - w * 0.10, cy + h * 0.08), (cx + w * 0.18, y + h - 8)]
        pygame.draw.lines(surf, _shade(S.PAL["crack"], 0.45), False, pts, 3)
    elif t in (S.T_MIR_A, S.T_MIR_B):
        cx, cy = rect.center
        k = w * 0.34
        if t == S.T_MIR_A:
            a, b = (cx - k, cy + k), (cx + k, cy - k)
        else:
            a, b = (cx - k, cy - k), (cx + k, cy + k)
        pygame.draw.line(surf, _shade(S.PAL["mirror"], 0.4), a, b, 9)
        pygame.draw.line(surf, S.PAL["mirror"], a, b, 5)
        pygame.draw.line(surf, (255, 255, 255), a, b, 1)
    elif t == S.T_PORTAL:
        cx, cy = rect.center
        for i in range(3):
            rad = w * 0.13 + i * w * 0.11 + 1.6 * math.sin(tm * 3 + i)
            pygame.draw.circle(surf, _shade(S.PAL["portal"], 1.0 - i * 0.22),
                               (int(cx), int(cy)), int(rad), 2)
    elif t == S.T_HOLE:
        cx, cy = rect.center
        pygame.draw.circle(surf, (6, 6, 12), (int(cx), int(cy)), int(w * 0.36))
        pygame.draw.circle(surf, _shade(S.PAL["dim"], 0.5), (int(cx), int(cy)),
                           int(w * 0.36), 2)


def draw_badges(surf, rect, a, cleared, tm):
    """箭头上的机关标记：步数 / 序锁 / 旋转。"""
    x, y, w, h = rect
    if a[3] > 0:
        pygame.draw.circle(surf, (16, 18, 28), (int(x + w - 11), int(y + 11)), 9)
        pygame.draw.circle(surf, S.PAL["green"], (int(x + w - 11), int(y + 11)), 9, 2)
        W.text(surf, str(a[3]), (x + w - 11, y + 11), 13, S.PAL["green"],
               center=True, shadow=False, bold=True)
    if a[4] > 0:
        locked = a[4] > cleared
        col = S.PAL["red"] if locked else S.PAL["green"]
        W.padlock(surf, x + 12, y + h - 12, 7, col)
        W.text(surf, str(a[4]), (x + 24, y + h - 11), 13, col, midleft=True,
               shadow=False, bold=True)
    if a[5]:
        cx, cy = x + w - 12, y + h - 12
        for i in range(3):
            ang = tm * 2.4 + i * math.tau / 3
            pygame.draw.arc(surf, S.PAL["gold"], (cx - 9, cy - 9, 18, 18),
                            ang, ang + 1.0, 3)


def draw_board(surf, level, st, view, tm, hover=None, preview=None,
               highlight=(), hidden=(), fx=None):
    lv, tile = level, view.tile
    pygame.draw.rect(surf, S.PAL["bg2"],
                     (view.ox - 8, view.oy - 8, view.bw + 16, view.bh + 16),
                     border_radius=12)
    # 底格
    for r in range(lv.h):
        for c in range(lv.w):
            rect = view.rect(c, r)
            base = S.PAL["cell"] if (c + r) % 2 == 0 else _shade(S.PAL["cell"], 0.92)
            pygame.draw.rect(surf, base, rect.inflate(-2, -2), border_radius=6)
    # 地形
    for r in range(lv.h):
        for c in range(lv.w):
            t = lv.terrain[r][c]
            if t != S.T_EMPTY:
                draw_terrain_cell(surf, view.rect(c, r), t, tm,
                                  intact=(c, r) in st[1])
    # 传送门连线
    done = set()
    for a, b in lv.portals.items():
        if (b, a) in done:
            continue
        done.add((a, b))
        pa, pb = view.center(*a), view.center(*b)
        pygame.draw.line(surf, (*S.PAL["portal"], 60), pa, pb, 1)
    # 双生连线
    arrows = {(a[0], a[1]): a for a in st[0]}
    seen = set()
    for a in st[0]:
        if not a[6] or a[6] in seen:
            continue
        mate = next((b for b in st[0] if b[6] == a[6] and b is not a), None)
        if mate is None:
            continue
        seen.add(a[6])
        pa, pb = view.center(a[0], a[1]), view.center(mate[0], mate[1])
        pygame.draw.line(surf, _shade(S.PAL["gold"], 0.55), pa, pb, 3)
        n = max(2, int(math.hypot(pb[0] - pa[0], pb[1] - pa[1]) / 14))
        for i in range(n + 1):
            f = i / float(n)
            pygame.draw.circle(surf, S.PAL["gold"],
                               (int(pa[0] + (pb[0] - pa[0]) * f),
                                int(pa[1] + (pb[1] - pa[1]) * f)), 2)
    # 出路预览
    if preview:
        ok = preview["ok"]
        col = S.PAL["path_ok"] if ok else S.PAL["path_bad"]
        pts = [view.center(hover[0], hover[1])] + \
              [view.center(c, r) for (c, r, d) in preview["path"]]
        if ok and preview.get("res") == "exit" and preview["path"]:
            c, r, d = preview["path"][-1]
            dx, dy = S.DELTA[d]
            pts.append(view.center(c + dx * 1.6, r + dy * 1.6))
        for i in range(len(pts) - 1):
            _dotted(surf, pts[i], pts[i + 1], col, tm)
        if not ok and preview.get("end"):
            ex, ey = view.center(preview["end"][0], preview["end"][1])
            k = tile * 0.22
            pygame.draw.line(surf, col, (ex - k, ey - k), (ex + k, ey + k), 4)
            pygame.draw.line(surf, col, (ex + k, ey - k), (ex - k, ey + k), 4)
    # 高亮（提示 / 扫描）
    for (c, r) in highlight:
        rect = view.rect(c, r)
        pulse = 2 + 2 * math.sin(tm * 7)
        pygame.draw.rect(surf, S.PAL["gold"], rect.inflate(-2, -2),
                         width=int(2 + pulse), border_radius=6)
    # 箭头
    for a in st[0]:
        if (a[0], a[1]) in hidden:
            continue
        rect = view.rect(a[0], a[1])
        cx, cy = rect.center
        col = S.DIR_COLOR[a[2]]
        if a[4] > st[2]:
            col = _shade(col, 0.5)
        if hover == (a[0], a[1]):
            pygame.draw.rect(surf, S.PAL["cell_hi"], rect.inflate(-2, -2),
                             border_radius=6)
        if a[6]:
            pygame.draw.circle(surf, S.PAL["gold"], (int(cx), int(cy)),
                               int(tile * 0.42), 2)
        draw_arrow_shape(surf, cx, cy, tile * 0.92, a[2], col)
        draw_badges(surf, rect, a, st[2], tm)


def _dotted(surf, p0, p1, col, tm, gap=9):
    dx, dy = p1[0] - p0[0], p1[1] - p0[1]
    dist = math.hypot(dx, dy)
    if dist < 1:
        return
    n = max(1, int(dist / gap))
    off = (tm * 22) % gap / float(gap)
    for i in range(n):
        f = (i + off) / n
        if f > 1:
            continue
        x, y = p0[0] + dx * f, p0[1] + dy * f
        pygame.draw.circle(surf, col, (int(x), int(y)), 3)


def draw_flights(surf, flights, tile):
    for fl in flights:
        (x, y), d, k = fl.pose()
        col = S.DIR_COLOR[d]
        alpha = 255
        if fl.res == "exit" and k > 0.65:
            alpha = int(255 * max(0.0, (1.0 - k) / 0.35))
        draw_arrow_shape(surf, x, y, tile * 0.92, d, col, alpha=alpha)
