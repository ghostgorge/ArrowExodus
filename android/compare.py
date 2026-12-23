# -*- coding: utf-8 -*-
"""模拟器截图对不对：python android/compare.py smoke

在桌面上用触屏版式走一遍 smoke.sh 里同样的操作，把每一步的画面和模拟器截图比对。
每张截图都要最像它该是的那个画面，平均色差也不能大。
"""
import os
import sys
import tempfile

os.environ.update(SDL_VIDEODRIVER="dummy", SDL_AUDIODRIVER="dummy", ARROW_TOUCH="1",
                  HOME=tempfile.mkdtemp())
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pygame               # noqa: E402
import main as G            # noqa: E402

SHOTS = [("1-title", "title"), ("2-play", "play"), ("3-nudge", "nudge"),
         ("4-back", "title"), ("5-chapters", "chapters"), ("6-resume", "chapters")]
SMALL = (160, 74)


def thumb(surf, card=False):
    """card：只看右栏提示卡那一块。对局画面点没点提示，差别只在那里。"""
    if card:
        k = surf.get_height() / 720.0
        surf = surf.subsurface((int(surf.get_width() / 2 + 224 * k), int(180 * k),
                                int(310 * k), int(240 * k)))
    s = pygame.transform.smoothscale(surf.convert(24), SMALL)
    return pygame.image.tobytes(s, "RGB")


def diff(a, b):
    return sum(abs(x - y) for x, y in zip(a, b)) / float(len(a))


def content(surf):
    """去掉挖孔屏两侧的黑边。"""
    s = pygame.transform.smoothscale(surf.convert(24), (surf.get_width(), 40))
    lit = [x for x in range(s.get_width())
           if max(max(s.get_at((x, y))[:3]) for y in range(40)) > 12]
    return surf.subsurface((lit[0], 0, lit[-1] - lit[0] + 1, surf.get_height()))


def references(size):
    app = G.App()
    app.window = pygame.display.set_mode(size)
    app._recalc()

    def shot():
        for _ in range(150):
            app.scene.update(1 / 60.0)
        app.render()
        return thumb(app.whole), thumb(app.whole, True)

    def tap(x, y):
        for kind in (pygame.MOUSEBUTTONDOWN, pygame.MOUSEBUTTONUP):
            app.scene.event(pygame.event.Event(kind, pos=(x, y), button=1))

    out = {"title": shot()}
    tap(226, 385)
    out["play"] = shot()
    tap(974, 573)
    out["nudge"] = shot()
    app.pop()
    shot()
    tap(226, 454)
    out["chapters"] = shot()
    return out


def main(folder):
    pygame.init()
    pygame.display.set_mode((64, 64))
    bad, refs, size = 0, None, None
    for name, want in SHOTS:
        full = pygame.image.load(os.path.join(folder, name + ".png"))
        img = content(full)
        if img.get_size() != size:
            size = img.get_size()
            refs = references(size)
        me, card = thumb(img), thumb(img, True)
        d = {k: diff(me, r[0]) for k, r in refs.items()}
        best = min(d, key=d.get)
        if best in ("play", "nudge"):
            best = min(("play", "nudge"), key=lambda k: diff(card, refs[k][1]))
        ok = best == want and d[want] < 12
        bad += not ok
        print("%s %-11s 屏幕 %s 画面 %s  应是 %s，最像 %s  色差 %s" % (
            "PASS" if ok else "FAIL", name, full.get_size(), img.get_size(), want, best,
            " ".join("%s=%.1f" % kv for kv in d.items())))
    return bad


if __name__ == "__main__":
    sys.exit(1 if main(sys.argv[1]) else 0)
