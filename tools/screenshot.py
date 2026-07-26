# -*- coding: utf-8 -*-
"""把各界面渲染成 PNG，便于快速检查视觉。用法: python tools/screenshot.py [目录]"""
import os
import sys

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pygame  # noqa: E402
import main as G  # noqa: E402
from core import settings as S  # noqa: E402


def shot(app, scene, path, steps=0, t=1.2):
    scene.t = t
    for _ in range(steps):
        scene.update(1 / 60.0)
    app.canvas.fill((0, 0, 0))
    scene.draw(app.canvas)
    pygame.image.save(app.canvas, path)
    print("saved", path)


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else "/tmp/ae"
    os.makedirs(out, exist_ok=True)
    app = G.App()
    app.save.data["dust"] = 30
    for i in range(1, 30):
        app.save.data["stars"][str(i)] = 3 - (i % 3)
    shot(app, G.TitleScene(app), os.path.join(out, "01_title.png"))
    shot(app, G.ChapterScene(app), os.path.join(out, "02_chapters.png"))
    shot(app, G.LevelScene(app, 1), os.path.join(out, "03_levels.png"))
    for lid, name in ((3, "04_play_easy"), (28, "05_play_mirror"),
                      (60, "06_play_twin"), (80, "07_play_final")):
        ps = G.PlayScene(app, lid)
        ps.hover = (1, 1)
        shot(app, ps, os.path.join(out, name + ".png"), steps=30)
    cx = G.CodexScene(app)
    for p, nm in ((3, "08_codex_mirror"), (7, "09_codex_twin")):
        cx.page = p
        cx._build()
        shot(app, cx, os.path.join(out, nm + ".png"))
    shot(app, G.SettingsScene(app), os.path.join(out, "10_settings.png"))
    # 通关画面
    ps = G.PlayScene(app, 1)
    ps.result = "win"
    ps.win_info = (3, 11)
    shot(app, ps, os.path.join(out, "11_win.png"), t=1.6)
    pygame.quit()


if __name__ == "__main__":
    main()
