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
    "version": 1,
    "stars": {},            # {"12": 3}
    "dust": 12,             # 星尘：提示与扫描的消耗品
    "settings": {"sfx": 0.6, "music": 0.3, "assist": False,
                 "fullscreen": False, "lang_force": ""},
    "seen_codex": [],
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
                self._merge(self.data, json.load(f))
        except Exception:
            pass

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
        if d["index"] == 1:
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
