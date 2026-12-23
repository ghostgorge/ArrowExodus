# -*- coding: utf-8 -*-
"""离线烘焙资源：音效与配乐 -> assets/snd/*.wav，字体子集 -> assets/font/*.ttf，图标。

游戏运行时只读成品，不需要 numpy，也不依赖系统里装了什么中文字体，
所以 Windows、Linux、安卓上看到听到的完全一样。

    pip install numpy fonttools
    python tools/bake_assets.py snd
    python tools/bake_assets.py icon
    python tools/bake_assets.py font <NotoSansSC-Regular.ttf> <NotoSansSC-Bold.ttf>

改过界面文字以后要重跑 font：tools/verify.py 会检查有没有缺字。
"""
import glob
import math
import os
import sys
import wave

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RATE = 44100


# ====================================================================== 字体
def used_chars():
    """源码里出现过的全部字符，加上可打印 ASCII。"""
    chars = {chr(i) for i in range(32, 127)}
    for pat in ("main.py", "core/*.py", "ui/*.py"):
        for p in glob.glob(os.path.join(ROOT, pat)):
            with open(p, encoding="utf-8") as f:
                chars |= set(f.read())
    return "".join(sorted(c for c in chars if c >= " "))


def bake_font(regular, bold):
    from fontTools import subset
    text = used_chars()
    for src, name in ((regular, "NotoSansSC-Regular.ttf"), (bold, "NotoSansSC-Bold.ttf")):
        opt = subset.Options()
        opt.layout_features = ["kern"]
        opt.hinting = False
        opt.name_IDs = [0, 1, 2, 3, 4, 5, 6, 13, 14]
        f = subset.load_font(src, opt)
        s = subset.Subsetter(opt)
        s.populate(text=text)
        s.subset(f)
        out = os.path.join(ROOT, "assets", "font", name)
        subset.save_font(f, out, opt)
        print("%s  %d 字  %d KB" % (name, len(text), os.path.getsize(out) // 1024))


# ====================================================================== 音效
# 极简解谜的听感目标：轻、干净、不打扰思考。
# 主音色用正弦与三角波，避免方波的刺耳感；失误音也做得很克制。
def bake_snd():
    import numpy as np
    rng = np.random.default_rng(7)

    def env(n, attack=0.004, decay=0.25, sustain=0.0):
        a = min(max(1, int(RATE * attack)), n)
        e = np.zeros(n)
        e[:a] = np.linspace(0, 1, a)
        rest = n - a
        if rest > 0:
            d = min(max(1, int(RATE * decay)), rest)
            e[a:a + d] = np.linspace(1, sustain, d)
            e[a + d:] = sustain
        return e

    def osc(freq, n, kind="sine"):
        t = np.arange(n) / RATE
        f = freq(t) if callable(freq) else np.full(n, float(freq))
        ph = np.cumsum(2 * math.pi * f / RATE)
        if kind == "tri":
            return 2.0 * np.abs(2.0 * (ph / (2 * math.pi) % 1.0) - 1.0) - 1.0
        return np.sin(ph)

    def lp(x, k=24):
        return np.convolve(x, np.ones(k) / k, mode="same")

    def sec(s):
        return int(RATE * s)

    def write(name, mono, vol, step=1):
        data = (np.clip(mono, -1, 1)[::step] * vol * 32767).astype("<i2")
        with wave.open(os.path.join(ROOT, "assets", "snd", name + ".wav"), "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(RATE // step)
            w.writeframes(data.tobytes())

    # 每送走一支箭升一级的五声音阶（宫商角徵羽，跨两个八度）
    n = sec(0.24)
    for i, semi in enumerate((0, 2, 4, 7, 9, 12, 14, 16, 19, 21)):
        f = 523.25 * 2 ** (semi / 12.0)
        write("fly%d" % i, (osc(f, n) + osc(f * 2, n) * 0.25) * env(n, 0.003, 0.22), 0.20)
    k = sec(0.05)                                       # 拨转：两声棘轮
    write("turn", np.concatenate([osc(f, k, "tri") * env(k, 0.002, 0.045)
                                  for f in (620, 930)]), 0.24)
    n = sec(0.30)                                       # 撞碎裂墙
    write("smash", (lp(rng.uniform(-1, 1, n), 26) * 1.8
                    + osc(lambda t: 190 * np.exp(-5 * t), n)) * env(n, 0.002, 0.28), 0.34)
    n = sec(0.16)                                       # 被挡住：短而闷，不刺耳
    write("block", lp(osc(lambda t: 210 - 70 * t / 0.16, n, "tri")
                      * env(n, 0.004, 0.14), 6), 0.30)
    n = sec(0.34)                                       # 掉进陷坑
    write("hole", osc(lambda t: 620 * np.exp(-3.6 * t) + 90, n) * env(n, 0.004, 0.32), 0.26)
    n = sec(0.20)                                       # 双生同发：两个音叠一起
    write("twin", (osc(660, n) + osc(990, n) * 0.7) * env(n, 0.004, 0.18), 0.24)
    k = sec(0.13)                                       # 通关：五音琶音
    write("clear", np.concatenate([osc(f, k) * env(k, 0.005, 0.12)
                                   for f in (523, 659, 784, 1047, 1319)]), 0.32)
    k = sec(0.18)                                       # 失败
    write("fail", lp(np.concatenate([osc(f, k, "tri") * env(k, 0.006, 0.17)
                                     for f in (440, 349, 262)]), 4), 0.28)
    n = sec(0.22)                                       # 提示 / 扫描
    write("hint", osc(lambda t: 880 + 500 * t / 0.22, n) * env(n, 0.004, 0.2), 0.24)
    n = sec(0.42)
    write("scan", osc(lambda t: 400 + 900 * t / 0.42, n) * env(n, 0.02, 0.4), 0.20)
    n = sec(0.04)                                       # 界面
    write("move", osc(760, n) * env(n, 0.002, 0.035), 0.13)
    n = sec(0.08)
    write("click", osc(lambda t: 520 + 380 * t / 0.08, n) * env(n, 0.002, 0.07), 0.18)
    n = sec(0.10)
    write("deny", osc(lambda t: 300 - 90 * t / 0.10, n, "tri") * env(n, 0.002, 0.09), 0.16)
    n = sec(0.30)
    write("undo", osc(lambda t: 640 - 260 * t / 0.30, n) * env(n, 0.006, 0.28), 0.18)

    # 电流：高频噪声做底，叠几下随机的"噼啪"，再压一层下行的嗡鸣
    n = sec(0.62)
    t = np.arange(n) / RATE
    hiss = rng.uniform(-1, 1, n)
    hiss = hiss - lp(hiss, 9)
    gate = np.zeros(n)
    for _ in range(26):
        a = int(rng.uniform(0, 1) ** 1.6 * (n - 900))
        k = int(rng.uniform(120, 850))
        gate[a:a + k] = np.maximum(gate[a:a + k], rng.uniform(.35, 1) * np.linspace(1, 0, k))
    hum = np.sign(np.sin(2 * math.pi * 100 * t)) * .22 + np.sin(2 * math.pi * 200 * t) * .2
    write("zap", (hiss * gate * .9 + lp(hum, 10) * np.exp(-5 * t))
          * env(n, 0.001, 0.61), 0.34)
    # 悟：先是一声很低的落地，然后一个大七和弦慢慢铺开
    n = sec(2.2)
    t = np.arange(n) / RATE
    s = osc(lambda t: 92 * np.exp(-1.6 * t) + 42, n) * np.exp(-3.2 * t) * .8
    for i, f in enumerate((261.63, 392.0, 493.88, 659.26, 987.77)):
        d = sec(0.05 * i)
        s[d:] += (osc(f, n - d) + .3 * osc(f * 2, n - d)) * np.exp(-1.7 * t[:n - d]) \
            * np.minimum(1, t[:n - d] / .012) * .26
    write("aha", s, 0.42)

    # 很淡的环境垫音：四个和弦缓慢循环，只当背景
    beat, bars = 60.0 / 52.0, 4
    buf = np.zeros(sec(beat * 4 * bars))
    chords = [(196.00, 293.66, 392.00), (174.61, 261.63, 349.23),
              (155.56, 233.08, 311.13), (174.61, 261.63, 392.00)]

    def put(start, x):
        e = min(len(buf), start + len(x))
        buf[start:e] += x[:e - start]

    for bar in range(bars):
        start = sec(beat * 4 * bar)
        k = sec(beat * 3.6)
        for f in chords[bar]:
            put(start, osc(f, k) * env(k, 0.5, beat * 3.0) * 0.12)
        for i in range(4):
            kk = sec(beat * 0.5)
            put(start + sec(beat * i),
                osc(chords[bar][i % 3] * 2, kk) * env(kk, 0.05, beat * 0.45) * 0.05)
    write("music", buf * 0.9, 0.5, step=2)
    names = os.listdir(os.path.join(ROOT, "assets", "snd"))
    print("%d 个音频，共 %d KB" % (len(names), sum(
        os.path.getsize(os.path.join(ROOT, "assets", "snd", x)) for x in names) // 1024))


# ====================================================================== 图标
def bake_icon():
    """用游戏自己的图元画图标：assets/icon.png、icon.ico，以及安卓的自适应图标和启动图。"""
    import struct
    os.environ["SDL_VIDEODRIVER"] = "dummy"
    sys.path.insert(0, ROOT)
    import pygame
    pygame.init()
    pygame.display.set_mode((8, 8))
    from core import settings as S
    from ui import render as R, widgets as W
    W.init_fonts()
    n = 1024

    def back():
        full = R.sky(S.CHAPTERS[4])
        side = full.get_height()
        return pygame.transform.smoothscale(
            full.subsurface(((full.get_width() - side) // 2, 0, side, side)), (n, n))

    def front(k):
        """三支箭互相咬着，只有金色那支有出路。k 是图案占画布的比例。"""
        img = pygame.Surface((n, n), pygame.SRCALPHA)
        u = n * k / 2
        W.panel(img, (n / 2 - u, n / 2 - u, u * 2, u * 2), S.PAL["plate"],
                radius=int(u * .3), alpha=236)
        for c, r, d in ((0, 0, S.DOWN), (0, 1, S.RIGHT), (1, 1, S.UP), (1, 0, S.RIGHT)):
            x, y = n / 2 + (c - .5) * u * .92, n / 2 + (r - .5) * u * .92
            R.draw_arrow(img, x, y, u * .84, d, S.DIR_COLOR[d])
        return img

    def save(img, path, size):
        path = os.path.join(ROOT, path)
        pygame.image.save(pygame.transform.smoothscale(img, (size, size)), path)
        return path

    bg = back()
    icon = pygame.Surface((n, n), pygame.SRCALPHA)
    icon.blit(bg, (0, 0))
    icon.blit(front(.78), (0, 0))
    mask = pygame.Surface((n, n), pygame.SRCALPHA)
    pygame.draw.rect(mask, (255, 255, 255), (0, 0, n, n), border_radius=n // 5)
    icon.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MIN)
    save(icon, "assets/icon.png", 256)
    save(icon, "android/icon.png", 512)
    save(front(.52), "android/icon-fg.png", 432)        # 自适应图标四周会被裁掉
    save(bg, "android/icon-bg.png", 432)
    save(front(.62), "android/presplash.png", 512)
    blobs = []
    for size in (16, 32, 48, 64, 128, 256):             # .ico 就是一叠 PNG 加个目录
        with open(save(icon, "assets/_tmp.png", size), "rb") as f:
            blobs.append((size, f.read()))
    os.remove(os.path.join(ROOT, "assets/_tmp.png"))
    with open(os.path.join(ROOT, "assets", "icon.ico"), "wb") as f:
        f.write(struct.pack("<HHH", 0, 1, len(blobs)))
        off = 6 + 16 * len(blobs)
        for size, b in blobs:
            f.write(struct.pack("<BBBBHHII", size % 256, size % 256, 0, 0, 1, 32,
                                len(b), off))
            off += len(b)
        for _, b in blobs:
            f.write(b)


if __name__ == "__main__":
    if sys.argv[1:2] == ["font"] and len(sys.argv) == 4:
        bake_font(sys.argv[2], sys.argv[3])
    elif sys.argv[1:2] == ["snd"]:
        bake_snd()
    elif sys.argv[1:2] == ["icon"]:
        bake_icon()
    else:
        print(__doc__)
