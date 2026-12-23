# -*- coding: utf-8 -*-
"""程序化音效与环境音乐 —— 不依赖任何素材文件。

极简解谜的听感目标：轻、干净、不打扰思考。
所以主音色用正弦与三角波，避免方波的刺耳感；失误音也做得很克制。
"""
import math

import numpy as np
import pygame

RATE = 44100


def _env(n, attack=0.004, decay=0.25, sustain=0.0):
    a = min(max(1, int(RATE * attack)), n)
    env = np.zeros(n, dtype=np.float32)
    env[:a] = np.linspace(0, 1, a, dtype=np.float32)
    rest = n - a
    if rest > 0:
        d = min(max(1, int(RATE * decay)), rest)
        env[a:a + d] = np.linspace(1, sustain, d, dtype=np.float32)
        if a + d < n:
            env[a + d:] = sustain
    return env


def _osc(freq, n, kind="sine"):
    t = np.arange(n, dtype=np.float32) / RATE
    f = freq(t) if callable(freq) else np.full(n, float(freq), dtype=np.float32)
    ph = np.cumsum(2 * math.pi * f / RATE, dtype=np.float32)
    if kind == "tri":
        return 2.0 * np.abs(2.0 * (ph / (2 * math.pi) % 1.0) - 1.0) - 1.0
    if kind == "saw":
        return 2.0 * (ph / (2 * math.pi) % 1.0) - 1.0
    return np.sin(ph)


def _lp(x, k=24):
    if k <= 1:
        return x
    return np.convolve(x, np.ones(k, dtype=np.float32) / k, mode="same").astype(np.float32)


class Audio:
    def __init__(self, sfx=0.6, music=0.3):
        self.ok = False
        self.sounds = {}
        self.sfx_vol, self.music_vol = sfx, music
        self.music = None
        self.chan = None
        self.rng = np.random.default_rng(7)
        try:
            pygame.mixer.pre_init(RATE, -16, 2, 512)
            pygame.mixer.init()
            pygame.mixer.set_num_channels(16)
            self.ok = True
            self._build()
        except Exception:
            self.ok = False

    def _mk(self, mono, vol=0.5):
        mono = np.clip(mono, -1, 1) * vol
        arr = (np.repeat(mono.reshape(-1, 1), 2, axis=1) * 32767).astype(np.int16)
        return pygame.sndarray.make_sound(np.ascontiguousarray(arr))

    def _build(self):
        rng = self.rng
        # 箭飞出：轻快上滑的"啵"
        n = int(RATE * 0.16)
        s = _osc(lambda t: 520 + 780 * np.minimum(1, t / 0.10), n, "sine") * _env(n, 0.004, 0.15)
        self.sounds["fly"] = self._mk(s, 0.26)
        # 每送走一支箭升一级的五声音阶（宫商角徵羽，跨两个八度）
        n = int(RATE * 0.24)
        for i, semi in enumerate((0, 2, 4, 7, 9, 12, 14, 16, 19, 21)):
            f = 523.25 * 2 ** (semi / 12.0)
            s = (_osc(f, n, "sine") + _osc(f * 2, n, "sine") * 0.25) \
                * _env(n, 0.003, 0.22)
            self.sounds["fly%d" % i] = self._mk(s, 0.20)
        # 拨转：两声棘轮
        k = int(RATE * 0.05)
        s = np.concatenate([_osc(f, k, "tri") * _env(k, 0.002, 0.045)
                            for f in (620, 930)])
        self.sounds["turn"] = self._mk(s, 0.24)
        # 撞碎裂墙
        n = int(RATE * 0.30)
        s = (_lp(rng.uniform(-1, 1, n).astype(np.float32), 26) * 1.8
             + _osc(lambda t: 190 * np.exp(-5 * t), n, "sine")) * _env(n, 0.002, 0.28)
        self.sounds["smash"] = self._mk(s, 0.34)
        # 被挡住：短而闷的一声，不刺耳
        n = int(RATE * 0.16)
        s = _osc(lambda t: 210 - 70 * t / 0.16, n, "tri") * _env(n, 0.004, 0.14)
        self.sounds["block"] = self._mk(_lp(s, 6), 0.30)
        # 传送
        n = int(RATE * 0.26)
        s = _osc(lambda t: 700 + 260 * np.sin(30 * t), n, "sine") * _env(n, 0.01, 0.24)
        self.sounds["portal"] = self._mk(s, 0.22)
        # 掉进陷坑
        n = int(RATE * 0.34)
        s = _osc(lambda t: 620 * np.exp(-3.6 * t) + 90, n, "sine") * _env(n, 0.004, 0.32)
        self.sounds["hole"] = self._mk(s, 0.26)
        # 双生同发：两个音叠一起
        n = int(RATE * 0.20)
        s = (_osc(660, n, "sine") + _osc(990, n, "sine") * 0.7) * _env(n, 0.004, 0.18)
        self.sounds["twin"] = self._mk(s, 0.24)
        # 通关：五音琶音
        segs = []
        for f in (523, 659, 784, 1047, 1319):
            k = int(RATE * 0.13)
            segs.append(_osc(f, k, "sine") * _env(k, 0.005, 0.12))
        self.sounds["clear"] = self._mk(np.concatenate(segs), 0.32)
        # 失败
        segs = []
        for f in (440, 349, 262):
            k = int(RATE * 0.18)
            segs.append(_osc(f, k, "tri") * _env(k, 0.006, 0.17))
        self.sounds["fail"] = self._mk(_lp(np.concatenate(segs), 4), 0.28)
        # 提示 / 扫描
        n = int(RATE * 0.22)
        self.sounds["hint"] = self._mk(
            _osc(lambda t: 880 + 500 * t / 0.22, n, "sine") * _env(n, 0.004, 0.2), 0.24)
        n = int(RATE * 0.42)
        self.sounds["scan"] = self._mk(
            _osc(lambda t: 400 + 900 * t / 0.42, n, "sine") * _env(n, 0.02, 0.4), 0.20)
        # UI
        n = int(RATE * 0.04)
        self.sounds["move"] = self._mk(_osc(760, n, "sine") * _env(n, 0.002, 0.035), 0.13)
        n = int(RATE * 0.08)
        self.sounds["click"] = self._mk(
            _osc(lambda t: 520 + 380 * t / 0.08, n, "sine") * _env(n, 0.002, 0.07), 0.18)
        n = int(RATE * 0.10)
        self.sounds["deny"] = self._mk(
            _osc(lambda t: 300 - 90 * t / 0.10, n, "tri") * _env(n, 0.002, 0.09), 0.16)
        n = int(RATE * 0.16)
        self.sounds["star"] = self._mk(
            _osc(lambda t: 1046 + 500 * t / 0.16, n, "sine") * _env(n, 0.004, 0.15), 0.24)
        n = int(RATE * 0.30)
        self.sounds["undo"] = self._mk(
            _osc(lambda t: 640 - 260 * t / 0.30, n, "sine") * _env(n, 0.006, 0.28), 0.18)
        self.music = self._music()

    def _music(self):
        """很淡的环境垫音：四个和弦缓慢循环，只当背景。"""
        bpm = 52.0
        beat = 60.0 / bpm
        bars = 4
        n = int(RATE * beat * 4 * bars)
        buf = np.zeros(n, dtype=np.float32)
        chords = [(196.00, 293.66, 392.00), (174.61, 261.63, 349.23),
                  (155.56, 233.08, 311.13), (174.61, 261.63, 392.00)]

        def put(start, wave):
            e = min(len(buf), start + len(wave))
            if e > start:
                buf[start:e] += wave[:e - start]

        for bar in range(bars):
            start = int(RATE * beat * 4 * bar)
            k = int(RATE * beat * 3.6)
            for f in chords[bar % len(chords)]:
                pad = _osc(f, k, "sine") * _env(k, 0.5, beat * 3.0, 0.0) * 0.12
                put(start, pad)
            for i in range(4):
                kk = int(RATE * beat * 0.5)
                note = _osc(chords[bar % 4][i % 3] * 2, kk, "sine") \
                    * _env(kk, 0.05, beat * 0.45) * 0.05
                put(start + int(RATE * beat * i), note)
        return self._mk(buf * 0.9, 0.5)

    def play(self, name):
        if not self.ok or self.sfx_vol <= 0.001:
            return
        s = self.sounds.get(name)
        if s is None:
            return
        try:
            s.set_volume(self.sfx_vol)
            s.play()
        except Exception:
            pass

    def start_music(self):
        if not self.ok or self.music is None or self.music_vol <= 0.001:
            return
        try:
            if self.chan is None or not self.chan.get_busy():
                self.music.set_volume(self.music_vol * 0.5)
                self.chan = self.music.play(loops=-1)
        except Exception:
            pass

    def set_volumes(self, sfx, music):
        self.sfx_vol, self.music_vol = sfx, music
        if self.music is None:
            return
        try:
            self.music.set_volume(music * 0.5)
            if music <= 0.001 and self.chan is not None:
                self.chan.stop()
                self.chan = None
            elif music > 0.001:
                self.start_music()
        except Exception:
            pass
