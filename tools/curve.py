# -*- coding: utf-8 -*-
"""难度曲线与奇局检查。直接跑会打印整条曲线：python tools/curve.py

难度 = "要往前想几步"：假设玩家会避开 k 步之内必然走死的走法，其余随便选，
k 至少多大时，他有一半以上的把握通关。比"随便点能不能过"更接近人的感受。
有拨转的关卡再算一种更像真人的打法：能飞的先送走，全堵死了才拧。两种打法取容易的那个。

奇局检查：每道奇局都绑着一个念头（下面 IDEAS 里的一种走法）。把整张局面图展开，
确认"允许这种走法有解，禁止这种走法就无解" —— 想不到它，怎么试都过不了。
"""
import os
import sys
from collections import deque
from concurrent.futures import ProcessPoolExecutor

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core import settings as S          # noqa: E402
from core.board import Level            # noqa: E402

CAP = 8                 # 再深人也想不过来，一律记作 8

IDEAS = {
    "LOOP": "同一支箭两次经过同一面翻镜",
    "SELF": "箭飞过自己腾出来的那一格",
    "TWINSW": "双生经过同一面翻镜，等于没翻",
    "TURNFREE": "拧一支本来就能飞的箭",
    "TURNROCK": "拧完正对石头，得再拧一次",
    "STEPSW": "步数箭替别人扳镜子，自己还留在盘上",
    "SACRIFICE": "墙后明明是活路，偏要它去撞墙",
    "FIRSTLAST": "开局就能飞的箭，留到最后",
    "LAP": "步数箭绕回起点，空走一圈等拍子",
    "STEPWALL": "步数箭去撞墙",
    "HOLD": "锁开了、箭也飞得动，却先走别的",
    "QUOTA": "对着石头的箭和裂墙一样多，一面墙只带走一支",
    "KNOTS": "好几个死圈共用同一支箭，只有拧它有用",
}


def ideas_of(lv, start_free, st, mv, info, nxt):
    """这一步用到了哪些念头。"""
    out = set()
    if len(mv) == 3:
        arrows = lv.arrow_map(st)
        if lv.probe(st, *mv[:2])["ok"]:
            out.add("TURNFREE")
        a = arrows[mv[:2]]
        res, _, end = lv.trace(set(arrows) - {mv[:2]}, st[1], a[0], a[1], S.CW[a[2]],
                               a[3] or None, flips=st[3])
        if res == "blocked" and lv.terrain[end[1]][end[0]] == S.T_ROCK:
            out.add("TURNROCK")
        return out
    seen = []
    for p in info["parts"]:
        a = p["arrow"]
        sw = [c[:2] for c in p["path"] if lv.terrain[c[1]][c[0]] in S.SWITCHES]
        seen.append(set(sw))
        if len(sw) != len(set(sw)):
            out.add("LOOP")
        if a[:2] in [c[:2] for c in p["path"]]:
            out.add("SELF")
        if p["res"] == "stop":
            if sw:
                out.add("STEPSW")
            if any(b[3] and b[:2] == p["end"][:2] for b in lv.start_arrows):
                out.add("LAP")
        elif p["res"] == "crack":
            if a[3]:
                out.add("STEPWALL")
            occ = {b[:2] for b in st[0]} - {a[:2]}
            if lv.trace(occ, frozenset(), a[0], a[1], a[2], a[3] or None,
                        flips=st[3])[0] == "exit":
                out.add("SACRIFICE")
    if len(seen) == 2 and seen[0] & seen[1]:
        out.add("TWINSW")
    if not nxt[0] and any(p["arrow"] in start_free for p in info["parts"]):
        out.add("FIRSTLAST")
    return out


class Graph:
    """全部可达局面。边上记着念头，之后所有问题都在这张图上回答。"""

    def __init__(self, lv, ideas=False):
        s0 = lv.start_state()
        free = {a for a in s0[0] if lv.probe(s0, a[0], a[1])["ok"]}
        ids, self.nodes, self.edges = {s0: 0}, [s0], []
        for st in self.nodes:
            es = []
            for mv in ([] if Level.is_win(st) else lv.all_moves(st)):
                if len(mv) == 3:
                    nx, info = lv.turn(st, mv[0], mv[1]), None
                else:
                    nx, info = lv.apply(st, mv[0], mv[1])
                if nx not in ids:
                    ids[nx] = len(self.nodes)
                    self.nodes.append(nx)
                es.append((ids[nx], mv,
                           ideas_of(lv, free, st, mv, info, nx) if ideas else ()))
            locked = {a[:2] for a in st[0] if a[4]}
            if any(len(e[1]) == 2 and e[1] in locked for e in es):
                for e in es:
                    if ideas and (len(e[1]) == 3 or e[1] not in locked):
                        e[2].add("HOLD")
            self.edges.append(es)
        n = len(self.nodes)
        self.won = [Level.is_win(st) for st in self.nodes]
        rev = [[] for _ in range(n)]
        for i, es in enumerate(self.edges):
            for e in es:
                rev[e[0]].append(i)
        self.alive = self.won[:]
        q = deque(i for i in range(n) if self.won[i])
        while q:
            for p in rev[q.popleft()]:
                if not self.alive[p]:
                    self.alive[p] = True
                    q.append(p)
        # doom[i]：从 i 出发，最多再走几步就必然卡死
        self.doom, left = [999] * n, [len(es) for es in self.edges]
        q = deque(i for i in range(n) if not self.won[i] and not left[i])
        for i in q:
            self.doom[i] = 0
        while q:
            i = q.popleft()
            for p in rev[i]:
                left[p] -= 1
                if left[p] == 0:
                    self.doom[p] = self.doom[i] + 1
                    q.append(p)

    def chance(self, k):
        """会往前看 k 步的玩家的通关率。两种习惯里取成绩好的。"""
        turns = any(len(e[1]) == 3 for es in self.edges[:1] for e in es)
        return max(self._chance(k, False), self._chance(k, True) if turns else 0.0)

    def _chance(self, k, last):
        """last：把拨转留到没有安全的发射时才用。"""
        v = [1.0 if w else 0.0 for w in self.won]
        for _ in range(60):
            moved = 0.0
            for i in range(len(v) - 1, -1, -1):
                if self.won[i] or not self.alive[i]:
                    continue
                es = [e for e in self.edges[i] if self.doom[e[0]] > k]
                if last:
                    es = [e for e in es if len(e[1]) == 2] or es
                xs = [v[e[0]] for e in es]
                new = sum(xs) / len(xs) if xs else 0.0
                moved = max(moved, abs(new - v[i]))
                v[i] = new
            if moved < 1e-6:
                break
        return v[0]

    def depth(self):
        return next((k for k in range(CAP) if self.chance(k) >= .5), CAP)

    def solvable_without(self, idea):
        seen, q = {0}, [0]
        for i in q:
            if self.won[i]:
                return True
            for j, _, tags in self.edges[i]:
                if idea not in tags and j not in seen and self.alive[j]:
                    seen.add(j)
                    q.append(j)
        return False


def loops(lv):
    """先把能飞的都送走，剩下的箭互相堵成了哪些圈（A 的路上有 B，B 的路上有……A）。"""
    st = lv.start_state()
    while lv.legal_moves(st):
        st = lv.play(st, lv.legal_moves(st)[0])
    at = lv.arrow_map(st)
    ahead = {}
    for (c, r), a in at.items():
        _, path, _ = lv.trace(set(), st[1], c, r, a[2], flips=st[3])
        ahead[(c, r)] = [p[:2] for p in path if p[:2] in at]
    out = set()

    def walk(first, cur, path):
        for n in ahead[cur]:
            if n == first:
                out.add(tuple(path))
            elif n > first and n not in path:
                walk(first, n, path + [n])
    for p in ahead:
        walk(p, p, [p])
    return out


def bound(lv, g, idea):
    """念头是不是非有不可。"""
    if idea == "QUOTA":
        st, walls, stuck = lv.start_state(), 0, 0
        walls = len(lv.start_cracks)
        for a in st[0]:
            res, _, end = lv.trace(set(), frozenset(), a[0], a[1], a[2], None)
            stuck += res == "blocked"
        return walls >= 2 and stuck == walls
    if idea == "KNOTS":
        good = {e[1][:2] for i, es in enumerate(g.edges) if g.alive[i]
                for e in es if len(e[1]) == 3 and g.alive[e[0]]}
        rings = loops(lv)
        return lv.turns == 1 and len(good) == 1 and len(rings) > 1 \
            and good <= set.intersection(*map(set, rings))
    return g.alive[0] and not g.solvable_without(idea)


def study(d):
    """返回 (关号, 局面数, 盲打通关率, 要往前想几步, 没绑住的念头)。

    盲打 = 只避开"点完当场全盘卡死"的那几支，其余随便点，也就是 k = 0。"""
    lv = Level.from_dict(d)
    want = d.get("idea", [])
    g = Graph(lv, bool(want))
    return (d["id"], len(g.nodes), g.chance(0), g.depth(),
            [i for i in want if not bound(lv, g, i)])


def study_all(ds):
    with ProcessPoolExecutor(min(4, os.cpu_count() or 1)) as ex:
        return list(ex.map(study, sorted(ds, key=lambda d: d["id"])))


if __name__ == "__main__":
    from core.levels import LEVELS
    rows = study_all([d for d in LEVELS if d.get("kind") == "puzzle"])
    for lid, n, p, k, miss in rows:
        d = next(x for x in LEVELS if x["id"] == lid)
        print("%3d  想 %d 步  盲打 %7.3f%%  局面 %6d  %s  %s%s" % (
            lid, k, p * 100, n, d["name"][0], " ".join(d.get("idea", [])),
            "  !! 没绑住 %s" % miss if miss else ""))
