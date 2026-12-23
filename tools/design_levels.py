# -*- coding: utf-8 -*-
"""谜局设计器：离线搜索每章后四关。

与 gen_levels.py（读盘关）的思路相反。那边追求"箭多、出路长"，考眼力；
这里追求**箭少、每一步都有得选、选错会死、而且死因看得见**。

做法：
    1. 地形按对称群生成 —— 一眼看上去是"设计过的"，也更好记
    2. 模拟退火：挪箭、转箭、改地形，只在可解的盘面之间走
    3. 目标函数盯着"随便点也能赢的概率"往目标值压，同时要求八种无脑打法全灭
    4. 剪枝：逐个拿掉元素，拿掉以后难度不变的就是凑数的，删掉

用法：
    python tools/design_levels.py search 5-8 60     # 每关搜 60 秒，候选写入 design/
    python tools/design_levels.py show 5            # 打印候选
"""
import json
import math
import multiprocessing as mp
import os
import random
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from core import settings as S      # noqa: E402
from core import solver as SV       # noqa: E402
from core.board import Level        # noqa: E402

OUT = os.path.join(ROOT, "design")

# ---------------------------------------------------------------- 对称群
# 每个元素：坐标变换；镜面在左右翻转下 "/" 与 "\" 互换
FLIP = {S.T_MIR_A: S.T_MIR_B, S.T_MIR_B: S.T_MIR_A,
        S.T_SW_A: S.T_SW_B, S.T_SW_B: S.T_SW_A}


def orbit(sym, w, h, c, r, t):
    if sym == "rot":        # 180° 旋转
        return {(c, r): t, (w - 1 - c, h - 1 - r): t}
    if sym == "lr":         # 左右镜像
        return {(c, r): t, (w - 1 - c, r): FLIP.get(t, t)}
    if sym == "quad":       # 四重旋转（方形盘）
        out, q = {}, t
        for _ in range(4):
            out[(c, r)] = q
            c, r, q = w - 1 - r, c, FLIP.get(q, q)
        return out
    return {(c, r): t}


# ---------------------------------------------------------------- 关卡规格
# n 箭数范围 · win 随便点能赢的目标概率 · 其余为地形/属性的数量范围
SPECS = {
    # 一、拨转：拆一个死循环
    5: dict(w=5, h=5, n=(4, 5), turns=1, win=.25, sym="rot"),
    6: dict(w=5, h=5, n=(6, 7), turns=1, win=.16, sym="rot"),
    7: dict(w=6, h=6, n=(8, 9), turns=1, win=.11, sym="rot"),
    8: dict(w=6, h=6, n=(9, 11), turns=2, win=.04, sym="rot"),
    # 二、石块 + 拨转
    13: dict(w=6, h=6, n=(6, 8), turns=1, win=.14, rock=(2, 4), sym="lr"),
    14: dict(w=6, h=6, n=(8, 9), turns=1, win=.11, rock=(4, 6), sym="rot"),
    15: dict(w=7, h=7, n=(9, 11), turns=2, win=.03, rock=(4, 8), sym="quad"),
    16: dict(w=7, h=7, n=(11, 13), turns=2, win=.015, rock=(4, 8), sym="lr"),
    # 三、裂墙：谁去撞
    21: dict(w=6, h=5, n=(5, 6), win=.40, crack=(1, 2), rock=(2, 4), sym="lr"),
    22: dict(w=6, h=6, n=(7, 8), win=.25, crack=(2, 3), rock=(4, 6), sym="rot"),
    23: dict(w=7, h=7, n=(8, 10), win=.14, crack=(2, 4), rock=(4, 8), sym="lr"),
    24: dict(w=7, h=7, n=(10, 12), win=.07, crack=(4, 5), rock=(4, 10), sym="quad"),
    # 四、翻镜：谁先过
    29: dict(w=5, h=5, n=(4, 5), win=.35, switch=(1, 1), rock=(2, 4), sym="rot"),
    30: dict(w=6, h=6, n=(6, 7), win=.18, switch=(2, 2), rock=(2, 6), sym="rot"),
    31: dict(w=7, h=7, n=(7, 9), win=.08, switch=(2, 3), mirror=(0, 2),
             rock=(4, 8), sym="lr"),
    32: dict(w=7, h=7, n=(8, 10), win=.03, switch=(4, 4), rock=(4, 8), sym="quad"),
    # 五、传送门
    37: dict(w=6, h=6, n=(6, 7), win=.30, portal=(2, 2), crack=(1, 2),
             rock=(2, 4), sym="rot"),
    38: dict(w=7, h=7, n=(7, 9), win=.15, portal=(2, 2), switch=(1, 2),
             rock=(4, 6), sym="rot"),
    39: dict(w=7, h=7, n=(8, 10), win=.06, portal=(2, 2), turns=1, switch=(1, 2),
             rock=(2, 6), sym="lr"),
    40: dict(w=8, h=8, n=(10, 12), win=.03, portal=(4, 4), switch=(2, 2),
             rock=(4, 8), sym="rot"),
    # 六、步数箭：搬家
    45: dict(w=6, h=6, n=(5, 7), win=.35, step=(2, 3), rock=(4, 6),
             crack=(0, 2), sym="rot"),
    46: dict(w=6, h=6, n=(7, 8), win=.18, step=(2, 3), crack=(1, 2),
             rock=(4, 6), sym="lr"),
    47: dict(w=7, h=7, n=(8, 9), win=.08, step=(3, 4), crack=(2, 3),
             rock=(4, 8), sym="rot"),
    48: dict(w=7, h=7, n=(9, 10), win=.03, step=(3, 4), switch=(2, 2),
             rock=(4, 8), sym="rot"),
    # 七、旋转箭：对拍子
    53: dict(w=5, h=5, n=(4, 6), win=.30, spin=(1, 1), rock=(2, 5), sym="rot"),
    54: dict(w=6, h=6, n=(6, 8), win=.15, spin=(2, 2), rock=(4, 8), sym="rot"),
    55: dict(w=7, h=7, n=(8, 10), win=.06, spin=(2, 3), rock=(6, 10), sym="lr"),
    56: dict(w=7, h=7, n=(9, 11), win=.02, spin=(3, 4), rock=(8, 12), sym="quad"),
    # 八、双生
    61: dict(w=6, h=6, n=(6, 8), win=.30, twin=(2, 2), crack=(2, 2),
             rock=(2, 4), sym="lr"),
    62: dict(w=7, h=7, n=(8, 10), win=.14, twin=(2, 3), switch=(1, 2),
             rock=(2, 6), sym="lr"),
    63: dict(w=7, h=7, n=(10, 11), win=.06, twin=(3, 3), crack=(2, 4),
             rock=(4, 6), sym="rot"),
    64: dict(w=8, h=8, n=(11, 13), win=.02, twin=(3, 4), switch=(2, 2),
             crack=(0, 2), rock=(4, 8), sym="rot"),
    # 九、序锁
    69: dict(w=6, h=6, n=(7, 8), win=.22, lock=(2, 3), crack=(2, 3),
             rock=(2, 6), sym="lr"),
    70: dict(w=7, h=7, n=(8, 10), win=.10, lock=(2, 3), switch=(2, 2),
             rock=(4, 6), sym="rot"),
    71: dict(w=7, h=7, n=(10, 11), win=.04, lock=(3, 4), switch=(1, 2),
             crack=(2, 2), rock=(4, 8), sym="lr"),
    72: dict(w=8, h=8, n=(10, 12), win=.015, lock=(3, 4), turns=1, switch=(2, 2),
             rock=(4, 8), sym="rot"),
    # 十、万象归墟
    77: dict(w=7, h=7, n=(9, 11), win=.05, switch=(2, 2), crack=(2, 2),
             spin=(1, 1), rock=(4, 6), sym="rot"),
    78: dict(w=8, h=8, n=(10, 12), win=.025, portal=(2, 2), switch=(2, 2),
             twin=(1, 2), hole=(0, 1), rock=(4, 8), sym="rot"),
    79: dict(w=8, h=8, n=(11, 12), win=.012, switch=(2, 4), crack=(2, 4),
             step=(1, 2), lock=(1, 2), rock=(4, 8), sym="lr"),
    80: dict(w=9, h=9, n=(12, 14), win=.006, switch=(4, 4), portal=(2, 2),
             crack=(2, 4), twin=(1, 1), spin=(1, 1), lock=(1, 2),
             rock=(4, 8), sym="rot"),
}
CHARS = dict(rock=(S.T_ROCK,), crack=(S.T_CRACK,), mirror=S.MIRRORS,
             switch=S.SWITCHES, portal=(S.T_PORTAL,), hole=(S.T_HOLE,))
ATTRS = dict(step=3, lock=4, spin=5)


# ---------------------------------------------------------------- 基因
class Genome:
    """terrain {(c,r):char} + arrows {(c,r):[dir,step,lock,spin,link]}"""

    def __init__(self, spec, ter=None, arr=None):
        self.spec, self.ter, self.arr = spec, ter or {}, arr or {}

    def copy(self):
        return Genome(self.spec, dict(self.ter),
                      {k: list(v) for k, v in self.arr.items()})

    def level(self):
        w, h = self.spec["w"], self.spec["h"]
        rows = ["".join(self.ter.get((c, r), S.T_EMPTY) for c in range(w))
                for r in range(h)]
        arrows = [(c, r) + tuple(v) for (c, r), v in self.arr.items()]
        return Level(w, h, rows, arrows, {"turns": self.spec.get("turns", 0)})

    def count(self, kind):
        if kind in CHARS:
            return sum(t in CHARS[kind] for t in self.ter.values())
        i = ATTRS.get(kind)
        if i:
            return sum(1 for v in self.arr.values() if v[i - 2])
        return len({v[4] for v in self.arr.values() if v[4]})      # twin

    def fits(self):
        n = len(self.arr)
        lo, hi = self.spec["n"]
        if not lo <= n <= hi:
            return False
        for kind in tuple(CHARS) + tuple(ATTRS) + ("twin",):
            lo, hi = self.spec.get(kind, (0, 0))
            if not lo <= self.count(kind) <= hi:
                return False
        links = [v[4] for v in self.arr.values() if v[4]]
        return all(links.count(k) == 2 for k in set(links))

    def empty(self):
        return [(c, r) for r in range(self.spec["h"]) for c in range(self.spec["w"])
                if (c, r) not in self.ter and (c, r) not in self.arr]


def seed_genome(rng, spec):
    g = Genome(spec)
    w, h, sym = spec["w"], spec["h"], spec["sym"]
    for kind in CHARS:
        lo, hi = spec.get(kind, (0, 0))
        want = rng.randint(lo, hi)
        for _ in range(60):
            if g.count(kind) >= want:
                break
            c, r = rng.randrange(w), rng.randrange(h)
            orb = orbit(sym, w, h, c, r, rng.choice(CHARS[kind]))
            if any(p in g.ter for p in orb) or g.count(kind) + len(orb) > hi:
                continue
            g.ter.update(orb)
    cells = g.empty()
    rng.shuffle(cells)
    n = rng.randint(*spec["n"])
    for i, p in enumerate(cells[:n]):
        g.arr[p] = [rng.randrange(4), 0, 0, 0, 0]
    keys = list(g.arr)
    rng.shuffle(keys)
    for link in range(1, rng.randint(*spec.get("twin", (0, 0))) + 1):
        if len(keys) >= 2:
            for _ in range(2):
                g.arr[keys.pop()][4] = link
    for kind, i in ATTRS.items():
        for _ in range(rng.randint(*spec.get(kind, (0, 0)))):
            if keys:
                g.arr[keys.pop()][i - 2] = attr_value(rng, kind, n)
    return g


def attr_value(rng, kind, n):
    return {"step": lambda: rng.randint(1, 3), "spin": lambda: 1,
            "lock": lambda: rng.randint(1, max(1, n - 2))}[kind]()


def mutate(rng, g):
    g = g.copy()
    spec = g.spec
    w, h, sym = spec["w"], spec["h"], spec["sym"]
    k = rng.random()
    keys = list(g.arr)
    if k < .30:                                 # 挪一支箭
        cells = g.empty()
        if keys and cells:
            v = g.arr.pop(rng.choice(keys))
            g.arr[rng.choice(cells)] = v
    elif k < .52:                               # 转一支箭
        g.arr[rng.choice(keys)][0] = rng.randrange(4)
    elif k < .60:                               # 加一支
        cells = g.empty()
        if cells:
            g.arr[rng.choice(cells)] = [rng.randrange(4), 0, 0, 0, 0]
    elif k < .68:                               # 减一支
        v = g.arr[rng.choice(keys)]
        if not any(v[1:]):
            g.arr = {p: x for p, x in g.arr.items() if x is not v}
    elif k < .76:                               # 两支箭互换属性
        a, b = rng.choice(keys), rng.choice(keys)
        g.arr[a][1:], g.arr[b][1:] = g.arr[b][1:], g.arr[a][1:]
    elif k < .82:                               # 改数值
        kind = rng.choice([x for x in ATTRS if spec.get(x)] or ["none"])
        if kind != "none":
            i = ATTRS[kind] - 2
            v = g.arr[rng.choice(keys)]
            v[i] = 0 if (v[i] and rng.random() < .4) else \
                attr_value(rng, kind, len(keys))
    else:                                       # 动地形（整条轨道一起动）
        kinds = [x for x in CHARS if spec.get(x)]
        if kinds:
            kind = rng.choice(kinds)
            mine = [p for p, t in g.ter.items() if t in CHARS[kind]]
            if mine and rng.random() < .75:
                c, r = rng.choice(mine)
                for p in orbit(sym, w, h, c, r, g.ter[(c, r)]):
                    g.ter.pop(p, None)
            if rng.random() < .75:
                orb = orbit(sym, w, h, rng.randrange(w), rng.randrange(h),
                            rng.choice(CHARS[kind]))
                if not any(p in g.ter or p in g.arr for p in orb):
                    g.ter.update(orb)
    return g


# ---------------------------------------------------------------- 评分
def evaluate(g, cap=3500):
    """返回 (score, stats, sol)；不可解或超规格返回 None。"""
    if not g.fits():
        return None
    spec = g.spec
    lv = g.level()
    got = SV.analyze(lv, node_cap=cap, budget_s=0.8)
    if got is None:
        return None
    st, sol = got
    rnd = max(st["random"], 1e-4)
    goal = spec["win"]
    s = -2.2 * abs(math.log(rnd / goal)) if rnd > goal else \
        -0.7 * abs(math.log(rnd / goal))
    s -= 0.9 * st["bots"]
    s += 3.0 * st["tight"]
    s -= 0.5 * max(0.0, 2.0 - st["choice"]) + 0.35 * max(0.0, st["choice"] - 4.5)
    if spec.get("turns"):
        s += 0.35 * min(4, decoys(lv))
    # 开局就能走光大半，后面才是谜题 —— 不如直接从谜题开始
    s -= 0.25 * max(0, st["sol_len"] - spec["n"][1] - spec.get("turns", 0) - 2)
    return s, st, sol


def decoys(lv):
    """拧完马上能飞、却通不了关的箭有几支。它们才是拨转关的谜面。"""
    st = lv.start_state()
    ex = SV.Explorer(lv, 5000)
    for _ in range(40):
        legal = lv.legal_moves(st)
        if not legal:
            break
        st = lv.play(st, legal[0])
    bad = 0
    try:
        for a in st[0]:
            nx = lv.turn(st, a[0], a[1])
            if nx and lv.probe(nx, a[0], a[1])["ok"] and not ex.alive(nx):
                bad += 1
    except SV.Budget:
        pass
    return bad


def prune(g, cur, seconds=8.0):
    """逐个拿掉元素；拿掉以后并没有变简单的，就是凑数的。"""
    t_end = time.time() + seconds
    changed = True
    while changed and time.time() < t_end:
        changed = False
        w, h, sym = g.spec["w"], g.spec["h"], g.spec["sym"]
        items = [("a", p) for p in g.arr if not any(g.arr[p][1:])] + \
                [("t", p) for p in g.ter]
        for kind, p in items:
            if time.time() > t_end:
                break
            t = g.copy()
            if kind == "a":
                t.arr.pop(p, None)
            else:
                if p not in t.ter:
                    continue
                for q in orbit(sym, w, h, p[0], p[1], t.ter[p]):
                    t.ter.pop(q, None)
            got = evaluate(t)
            if got and got[0] >= cur[0] - 0.05:
                g, cur, changed = t, got, True
                break
    return g, cur


def anneal(args):
    lid, seed, seconds = args
    spec = SPECS[lid]
    rng = random.Random(seed)
    best = []
    t_end = time.time() + seconds
    while time.time() < t_end:
        g = cur = None
        for _ in range(4000):
            g = seed_genome(rng, spec)
            cur = evaluate(g)
            if cur or time.time() > t_end:
                break
        if not cur:
            continue
        top_g, top = g, cur
        steps = 900
        for i in range(steps):
            if time.time() > t_end:
                break
            temp = 0.9 * (1 - i / steps) + 0.02
            n = mutate(rng, g)
            got = evaluate(n)
            if got and (got[0] >= cur[0]
                        or rng.random() < math.exp((got[0] - cur[0]) / temp)):
                g, cur = n, got
                if cur[0] > top[0]:
                    top_g, top = g, cur
        top_g, top = prune(top_g, top)
        best.append((round(top[0], 3), top_g.level().to_dict(), top[1],
                     [list(m) for m in top[2]]))
    best.sort(key=lambda x: -x[0])
    return best[:6]


def search(ids, seconds, seed0=7):
    os.makedirs(OUT, exist_ok=True)
    n = mp.cpu_count()
    with mp.Pool(n) as pool:
        for lid in ids:
            jobs = [(lid, seed0 * 1000003 + lid * 101 + k, seconds) for k in range(n)]
            got = [x for part in pool.map(anneal, jobs) for x in part]
            got.sort(key=lambda x: -x[0])
            with open(os.path.join(OUT, "%02d.json" % lid), "w") as f:
                json.dump(got[:10], f)
            if got:
                s, _, st, _ = got[0]
                print("Lv%-3d 候选%-3d 最佳%6.2f  %s" % (lid, len(got), s, st),
                      flush=True)
            else:
                print("Lv%-3d 没有候选" % lid, flush=True)


def ids_of(arg):
    out = []
    for part in arg.split(","):
        lo, _, hi = part.partition("-")
        out += [i for i in range(int(lo), int(hi or lo) + 1) if i in SPECS]
    return out


def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd == "search":
        search(ids_of(sys.argv[2]), float(sys.argv[3]) if len(sys.argv) > 3 else 30,
               int(sys.argv[4]) if len(sys.argv) > 4 else 7)
    elif cmd == "show":
        for lid in ids_of(sys.argv[2]):
            with open(os.path.join(OUT, "%02d.json" % lid)) as f:
                for i, (s, d, st, sol) in enumerate(json.load(f)):
                    print("Lv%d #%d %.2f %s" % (lid, i, s, st))
    else:
        print(__doc__)


if __name__ == "__main__":
    main()
