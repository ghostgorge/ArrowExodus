# -*- coding: utf-8 -*-
"""音效与配乐。成品由 tools/bake_assets.py 合成，这里只负责播放。
没有声卡时自动静音，不影响游戏。"""
import os

import pygame

from .device import asset

SND = asset("snd")


class Audio:
    def __init__(self, sfx=0.6, music=0.3):
        self.ok = False
        self.sounds = {}
        self.sfx_vol, self.music_vol = sfx, music
        self.music = None
        self.chan = None
        try:
            pygame.mixer.pre_init(44100, -16, 2, 512)
            pygame.mixer.init()
            pygame.mixer.set_num_channels(16)
            for name in os.listdir(SND):
                if name.endswith(".wav"):
                    self.sounds[name[:-4]] = pygame.mixer.Sound(os.path.join(SND, name))
            self.music = self.sounds.pop("music", None)
            self.ok = True
        except Exception:
            self.ok = False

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

    def pause(self, on):
        if self.ok:
            pygame.mixer.pause() if on else pygame.mixer.unpause()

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
