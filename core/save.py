# -*- coding: utf-8 -*-
"""存档：关卡星级、星尘、设置。

Windows -> %APPDATA%/ArrowExodus/save.json
安卓     -> 应用私有目录/save/save.json
其他     -> ~/.arrowexodus/save.json
"""
import json
import os

from . import settings as S
from .device import save_dir


DEFAULT = {
    "version": 5,
    "stars": {},            # {"12": 3}
    "dust": 12,             # 星尘：提示与扫描的消耗品
    "settings": {"sfx": 0.6, "music": 0.3, "assist": False,
                 "fullscreen": False, "lang_force": ""},
    "flawless": {},         # 零误点、零提示、零撤销通关过的关
    "fresh": [],            # 旧存档里通过、但后来重做了的关，选关时标"新关"
    "stats": {"plays": 0, "cleared": 0, "mistakes": 0, "hints": 0, "perfect": 0},
}


# 5.0 相对 1.5 换掉或挪动过的谜局
CHANGED = {8, 16, 23, 24, 30, 31, 32, 37, 38, 39, 40, 45, 46, 48,
           54, 55, 56, 63, 64, 71, 72, 79, 80}


class Save:
    def __init__(self):
        self.path = os.path.join(save_dir(), "save.json")
        self.data = json.loads(json.dumps(DEFAULT))
        self.load()

    def load(self):
        try:
            with open(self.path, "r", encoding="utf-8") as f:
                old = json.load(f)
            self._merge(self.data, old)
            self._clean()
            if old.get("version", 1) != DEFAULT["version"]:
                self._upgrade(old.get("version", 1))
        except Exception:               # 存档坏了就从头来，别让游戏打不开
            self.data = json.loads(json.dumps(DEFAULT))

    def _clean(self):
        """同一个存档位置可能是别的版本写的：只留认得的关号和合理的数值。"""
        d = self.data
        d["stars"] = {str(int(k)): max(0, min(3, int(v))) for k, v in d["stars"].items()
                      if str(k).isdigit() and 1 <= int(k) <= S.TOTAL_LEVELS}
        d["dust"] = max(0, int(d["dust"]))
        d["fresh"] = [i for i in d["fresh"] if isinstance(i, int)]
    def _upgrade(self, old):
        """换过的谜局：星数保留（否则已解锁的章节会锁回去），
        只标成"新关"提醒玩家值得再来一次。"""
        self.data["version"] = DEFAULT["version"]
        done = {int(k) for k, v in self.data["stars"].items() if v}
        new = {i for i in done if (i - 1) % 8 >= S.FLOW_PER_CHAPTER}
        if old == 2:                    # 1.5 的存档只有一部分谜局变了
            new &= CHANGED
        self.data["fresh"] = sorted(new | (set(self.data["fresh"]) & done))
        for i in new:
            self.data["flawless"].pop(str(i), None)

    def wipe(self):
        """清空进度，保留音量、语言这些设置。"""
        keep = self.data["settings"]
        self.data = json.loads(json.dumps(DEFAULT))
        self.data["settings"] = keep
        self.save()

    def _merge(self, base, new):
        for k, v in new.items():
            if isinstance(v, dict) and isinstance(base.get(k), dict):
                self._merge(base[k], v)
            else:
                base[k] = v

    def save(self):
        try:
            os.makedirs(os.path.dirname(self.path), exist_ok=True)
            tmp = self.path + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(self.data, f, ensure_ascii=False)
            os.replace(tmp, self.path)
            return True
        except Exception:
            return False

    # -------------------------------------------------- 便捷访问
    @property
    def st(self):
        return self.data["settings"]

    def stars_of(self, lid):
        return int(self.data["stars"].get(str(lid), 0))

    def set_stars(self, lid, n):
        cur = self.stars_of(lid)
        if n > cur:
            self.data["stars"][str(lid)] = int(n)
            return n - cur
        return 0

    def total_stars(self):
        return sum(int(v) for v in self.data["stars"].values())

    def cleared(self, lid):
        return self.stars_of(lid) > 0

    def chapter_stars(self, ch_id, levels):
        return sum(self.stars_of(d["id"]) for d in levels
                   if d["chapter"] == ch_id)

    def chapter_unlocked(self, ch):
        return self.total_stars() >= ch["req_star"]

    def level_unlocked(self, levels, d):
        ch = next(c for c in S.CHAPTERS if c["id"] == d["chapter"])
        if not self.chapter_unlocked(ch):
            return False
        # 读盘和谜局各走各的：一关谜局卡住，不会堵死后面的读盘关
        if d["index"] in (1, S.FLOW_PER_CHAPTER + 1):
            return True
        prev = next((x for x in levels if x["chapter"] == d["chapter"]
                     and x["index"] == d["index"] - 1), None)
        return prev is None or self.cleared(prev["id"])

    def spend_dust(self, n):
        if self.data["dust"] < n:
            return False
        self.data["dust"] -= n
        return True

    def add_dust(self, n):
        self.data["dust"] += n
