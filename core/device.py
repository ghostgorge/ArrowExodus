# -*- coding: utf-8 -*-
"""运行环境：是不是安卓、是不是触屏、资源和存档放在哪。"""
import os
import sys

ANDROID = "ANDROID_ARGUMENT" in os.environ or hasattr(sys, "getandroidapilevel")
# 桌面上设 ARROW_TOUCH=1 可以预览触屏版的操作和排版
TOUCH = ANDROID or os.environ.get("ARROW_TOUCH") == "1"

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def asset(*parts):
    return os.path.join(ROOT, "assets", *parts)


def save_dir():
    if ANDROID:
        base = os.environ.get("ANDROID_PRIVATE") or os.path.expanduser("~")
        return os.path.join(base, "save")
    if sys.platform.startswith("win"):
        return os.path.join(os.environ.get("APPDATA") or os.path.expanduser("~"),
                            "ArrowExodus")
    return os.path.join(os.path.expanduser("~"), ".arrowexodus")


_VIBRATOR = None


def buzz(ms):
    """手机震一下。桌面上什么都不做；拿不到震动器也不影响游戏。"""
    global _VIBRATOR
    if not ANDROID or _VIBRATOR is False:
        return
    try:
        if _VIBRATOR is None:
            from jnius import autoclass
            act = autoclass("org.kivy.android.PythonActivity").mActivity
            _VIBRATOR = act.getSystemService("vibrator")
        _VIBRATOR.vibrate(int(ms))
    except Exception:
        _VIBRATOR = False
