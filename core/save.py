# -*- coding: utf-8 -*-
"""存档：关卡星级、星尘、设置。

Windows -> %APPDATA%/ArrowExodus/save.json
其他     -> ~/.arrowexodus/save.json
"""
import json
import os
import sys

from . import settings as S


def save_dir():
    if sys.platform.startswith("win"):
        return os.path.join(os.environ.get("APPDATA") or os.path.expanduser("~"),
                            "ArrowExodus")
    return os.path.join(os.path.expanduser("~"), ".arrowexodus")


DEFAULT = {
    "version": 2,
    "stars": {},            # {"12": 3}
    "dust": 12,             # 星尘：提示与扫描的消耗品
    "settings": {"sfx": 0.6, "music": 0.3, "assist": False,
                 "fullscreen": False, "lang_force": ""},
    "flawless": {},         # 零误点、零提示、零撤销通关过的关
    "fresh": [],            # 旧存档里通过、但在 1.5 重做了的关，选关时标"新关"
    "stats": {"plays": 0, "cleared": 0, "mistakes": 0, "hints": 0, "perfect": 0},
}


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
            if old.get("version", 1) < 2:
                self._upgrade()
        except Exception:
            pass

    def _upgrade(self):
        """1.0 -> 1.5：每章后四关换成了新谜局。星数保留（否则已解锁的章节会锁回去），
        只标成"新关"提醒玩家值得再来一次。"""
        self.data["version"] = 2
        self.data["fresh"] = [
            int(k) for k, v in self.data["stars"].items()
            if v and (int(k) - 1) % 8 >= S.FLOW_PER_CHAPTER]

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
