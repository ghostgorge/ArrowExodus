# -*- coding: utf-8 -*-
"""把各界面渲染成 PNG，便于快速检查视觉。用法: python tools/screenshot.py [目录]

使用独立的临时存档，不会碰玩家自己的进度。
"""
import os
import sys
import tempfile

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ["HOME"] = os.environ["APPDATA"] = tempfile.mkdtemp()
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pygame  # noqa: E402
import main as G  # noqa: E402


def shot(app, scene, path, steps=0):
    for _ in range(steps):
        scene.update(1 / 60.0)
    app.canvas.fill((0, 0, 0))
    scene.draw(app.canvas)
    pygame.image.save(app.canvas, path)
    print("saved", path)


def play(app, lid, moves=0, hover=None, turning=False):
    ps = G.PlayScene(app, lid)
    for mv in ps.d["sol"][:moves]:
        (ps.turn if len(mv) == 3 else ps.tap)(tuple(mv[:2]))
    for _ in range(90):
        ps.update(1 / 60.0)
    ps.hover = hover
    ps.turning = turning
    return ps


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else "/tmp/ae"
    os.makedirs(out, exist_ok=True)
    app = G.App()
    app.save.data["dust"] = 30

    def go(name, scene, steps=0):
        shot(app, scene, os.path.join(out, name + ".png"), steps)

    go("00_first_run", G.TitleScene(app), 60)
    for i in range(1, 81):
        app.save.data["stars"][str(i)] = 3 - (i % 3) // 2
    app.save.data["flawless"]["6"] = 1
    go("01_title", G.TitleScene(app), 100)
    go("02_chapters", G.ChapterScene(app))
    go("03_levels", G.LevelScene(app, 11))
    go("04_play_flow", play(app, 4, 2, (1, 4)), 30)
    go("05_play_turn", play(app, 5, 0, tuple(G.level_by_id(5)["sol"][0][:2]), True), 30)
    go("06_play_puzzle", play(app, 32, 1, tuple(G.level_by_id(32)["sol"][1][:2])), 30)
    go("07_play_dense", play(app, 76, 3))
    go("08_play_final", play(app, 88, 1, tuple(G.level_by_id(88)["sol"][1][:2])), 30)
    go("09_codex_switch", G.CodexScene(app, 5), 70)
    go("10_codex_lock", G.CodexScene(app, 10), 60)
    go("11_settings", G.SettingsScene(app))
    go("12_win", play(app, 30, 99), 90)
    ps = play(app, 40)                      # 点拨：第一级只问一句
    ps.do_hint()
    go("15_hint", ps, 60)
    ps = G.PlayScene(app, 80)               # 通关时电光沿关键一步重走
    for mv in ps.d["sol"]:
        (ps.turn if len(mv) == 3 else ps.tap)(tuple(mv[:2]))
    while not (ps.replay and ps.replay.runs[-1][1] and ps.replay.t > ps.replay.end - .75):
        ps.update(1 / 60.0)
    go("16_replay", ps)
    while ps.res_t < 1:
        ps.update(1 / 60.0)
    go("17_aha", ps)
    ps = play(app, 30)
    for _ in range(40):                     # 故意乱走，走到死
        legal = ps.level.legal_moves(ps.game.st)
        if ps.result or not legal:
            break
        ps.tap(next((m for m in legal if not G.SV.solvable(
            ps.level, ps.level.play(ps.game.st, m))), legal[0]))
    go("13_stuck", ps, 90)
    ps = play(app, 21)
    ps.game.mistakes = ps.game.hearts
    ps._check_fail()
    go("14_failed", ps, 60)
    pygame.quit()


if __name__ == "__main__":
    main()
