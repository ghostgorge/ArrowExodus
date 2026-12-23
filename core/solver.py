# -*- coding: utf-8 -*-
"""求解器与难度评估。

决定整个关卡设计的一个事实：

    只有"移除"类的关卡是**汇合的（confluent）**。
    移走一支箭只会让别人的出路更通畅，绝不会变差 ——
    所以此时任何一步合法的走法都是安全的，永远不会把自己走死。
    这类关卡是眼力题，不是规划题，加再多箭也一样。

能制造"走错就死"的是有**记忆**的东西：
    裂墙    一次性资源，谁去撞碎它，决定了谁的路被改写。
    翻镜    每过一支箭翻一面，先后顺序改写后来者的去向。
    拨转    次数有限，拧错一支就没有第二次机会。
    步数箭  不离场，只搬家，能把自己或别人堵死。
    旋转箭  方向随每一步变化，时机错了就对不上。
"""
import time

from . import settings as S
from .board import Level


def is_monotone(level):
    """发射任何一支合法的箭都绝不会变差（拨转次数另算）。"""
    for a in level.start_arrows:
        if a[3] > 0 or a[5]:
            return False
    if level.start_cracks:
        return False
    return not any(t in S.SWITCHES for row in level.terrain for t in row)


def is_confluent(level):
    """任何合法步都安全：既单调，又没有拨转可以浪费。"""
    return is_monotone(level) and not level.turns


class Budget(Exception):
    pass


class Explorer:
    """带记忆的精确求解。同一个实例可以反复问不同局面，记忆表共用。"""

    def __init__(self, level, node_cap=60000, deadline=None):
        self.level = level
        self.cap = node_cap
        self.deadline = deadline
        self.nodes = 0
        self.memo = {}          # 局面 -> 通往胜利的下一步；None 表示死局
        self._open = set()      # 正在展开、尚无结论的局面
        self._looped = False    # 步数箭绕回了还没有结论的局面
        self.monotone = is_monotone(level)

    def _moves(self, st):
        lv = self.level
        legal = lv.legal_moves(st)
        if self.monotone and legal:
            return legal[:1]                  # 单调关卡里先发射总是对的
        if st[4] > 0:
            legal = legal + [(a[0], a[1], 1) for a in st[0]]
        return legal

    def next_move(self, st):
        """返回安全的下一步；死局返回 None；超预算抛 Budget。"""
        if st in self.memo:
            return self.memo[st]
        if Level.is_win(st):
            return ()
        if st in self._open:
            self._looped = True
            return None
        self.nodes += 1
        if self.nodes > self.cap or (
                self.deadline and self.nodes % 256 == 0
                and time.time() > self.deadline):
            raise Budget()
        self._open.add(st)
        cand = []
        for mv in self._moves(st):
            nxt = self.level.play(st, mv)
            cand.append((len(mv), len(nxt[0]), mv, nxt))
        cand.sort(key=lambda x: x[:2])        # 先离场，再搬家，最后才拨转
        for _, _, mv, nxt in cand:
            if self.next_move(nxt) is not None:
                self._open.discard(st)
                self.memo[st] = mv
                return mv
        self._open.discard(st)
        if not self._open:
            self._looped = False
        if not self._looped:                  # 绕过圈的"死"未必是真死，不记
            self.memo[st] = None
        return None

    def alive(self, st):
        return self.next_move(st) is not None

    def solution(self, st):
        out = []
        while not Level.is_win(st):
            mv = self.next_move(st)
            if mv is None:
                return None
            out.append(mv)
            st = self.level.play(st, mv)
        return out


def solve(level, st, node_cap=60000, deadline=None):
    """返回 (solution|None, nodes, timed_out)。"""
    ex = Explorer(level, node_cap, deadline)
    try:
        return ex.solution(st), ex.nodes, False
    except (Budget, RecursionError):
        return None, ex.nodes, True


def verify(level, sol):
    """回放一条解，确认它真的能通关。"""
    st = level.start_state()
    for mv in sol:
        st = level.play(st, tuple(mv))
        if st is None:
            return False
    return Level.is_win(st)


def solvable(level, st, node_cap=20000, deadline=None):
    """True / False / None（算不完，不知道）。"""
    s, _, to = solve(level, st, node_cap=node_cap, deadline=deadline)
    if s is not None:
        return True
    return None if to else False


# ====================================================================== 无脑打法
# 谜局的验收线：下面这些不含任何判断的打法必须全部失败。
def _edge(level, st, mv):
    return min(mv[0], mv[1], level.w - 1 - mv[0], level.h - 1 - mv[1])


def _plen(level, st, mv):
    return len(level.probe(st, mv[0], mv[1])["path"])


def _smash(level, st, mv):
    return any(p["res"] == "crack"
               for p in level.probe(st, mv[0], mv[1])["parts"])


BOTS = (
    ("剥洋葱", lambda lv, st, m: (_edge(lv, st, m), m[1], m[0])),
    ("先救里面", lambda lv, st, m: (-_edge(lv, st, m), m[1], m[0])),
    ("最短出路", lambda lv, st, m: (_plen(lv, st, m), m[1], m[0])),
    ("最长出路", lambda lv, st, m: (-_plen(lv, st, m), m[1], m[0])),
    ("从上往下", lambda lv, st, m: (m[1], m[0])),
    ("从下往上", lambda lv, st, m: (-m[1], -m[0])),
    ("能砸就砸", lambda lv, st, m: (not _smash(lv, st, m), m[1], m[0])),
    ("能不砸就不砸", lambda lv, st, m: (_smash(lv, st, m), m[1], m[0])),
)


def bot_wins(level, key, cap=80):
    """按一条固定规则走到底。没得走时拨转第一支"拧完就能飞"的箭。"""
    st = level.start_state()
    for _ in range(cap):
        if Level.is_win(st):
            return True
        legal = level.legal_moves(st)
        if legal:
            st = level.play(st, min(legal, key=lambda m: key(level, st, m)))
            continue
        pick = None
        for a in (st[0] if st[4] > 0 else ()):
            nxt = level.turn(st, a[0], a[1])
            if level.probe(nxt, a[0], a[1])["ok"]:
                pick = nxt
                break
        if pick is None:
            return False
        st = pick
    return False


def brainless(level):
    """能一次通关的无脑打法名单。"""
    return [name for name, key in BOTS if bot_wins(level, key)]


class RandomPlay:
    """精确计算"有箭能飞就等概率乱点、点不动了才乱拨"的通关概率。

    没有拨转的关卡里，概率大于 0 与"还有救"完全等价，
    所以一次遍历同时得到难度和每个局面的生死。
    """

    def __init__(self, level, node_cap=60000, deadline=None):
        self.level, self.cap, self.deadline = level, node_cap, deadline
        self.memo = {}

    def __call__(self, st):
        if Level.is_win(st):
            return 1.0
        memo = self.memo
        if st in memo:
            return memo[st]
        if len(memo) > self.cap or (
                self.deadline and len(memo) % 128 == 0
                and time.time() > self.deadline):
            raise Budget()
        memo[st] = 0.0
        moves = self.level.legal_moves(st)
        if not moves and st[4] > 0:
            moves = [(a[0], a[1], 1) for a in st[0]]
        if moves:
            memo[st] = sum(self(self.level.play(st, m)) for m in moves) / len(moves)
        return memo[st]


def random_win(level, node_cap=60000):
    return RandomPlay(level, node_cap)(level.start_state())


# ====================================================================== 难度评估
def analyze(level, node_cap=60000, budget_s=8.0):
    """精确统计难度指标。返回 (stats, sol)，算不完或无解返回 None。

    random   随便点也能通关的概率。1.0 = 不用动脑
    tight    沿解走，"能点的箭里至少一半是死路"的步数占比
    choice   平均每步有几个合法走法
    """
    deadline = time.time() + budget_s
    st = level.start_state()
    try:
        play = RandomPlay(level, node_cap, deadline)
        rnd = play(st)
        if level.turns:
            ex = Explorer(level, node_cap, deadline)
            alive, sol = ex.alive, ex.solution(st)
        else:
            def alive(s):
                return play(s) > 0
            sol = _walk(level, st, alive) if rnd > 0 else None
        if sol is None:
            return None
        choice, tight = [], 0
        for mv in sol:
            legal = level.legal_moves(st)
            if legal:
                safe = sum(alive(level.play(st, m)) for m in legal)
                choice.append(len(legal))
                tight += safe * 2 <= len(legal)
            else:
                safe = sum(alive(level.turn(st, a[0], a[1])) for a in st[0])
                tight += safe * 2 <= len(st[0])
            st = level.play(st, mv)
    except (Budget, RecursionError):
        return None
    return {"arrows": len(level.start_arrows), "sol_len": len(sol),
            "random": round(rnd, 4), "tight": round(tight / float(len(sol)), 3),
            "choice": round(sum(choice) / float(max(1, len(choice))), 2),
            "bots": len(brainless(level))}, sol


def _walk(level, st, alive, guard=120):
    """沿着还有救的局面走到底；优先选离场箭多的走法，避免步数箭绕路。"""
    sol = []
    while not Level.is_win(st):
        guard -= 1
        nxt = [(len(n[0]), m, n) for m, n in
               ((m, level.play(st, m)) for m in level.legal_moves(st)) if alive(n)]
        if not nxt or guard < 0:
            return None
        _, mv, st = min(nxt, key=lambda x: x[:2])
        sol.append(mv)
    return sol


# ====================================================================== 提示
def hint(level, st, canonical=None, node_cap=8000, budget_s=0.8):
    """给一个安全的走法。返回 (走法 | None, 是否确定已经死局)。

    先沿官方解找还没走的步并验证，再从头求解。
    算不完时退化为"任给一个合法步"，绝不会把死局谎报成有救。
    """
    legal = level.legal_moves(st)
    if is_confluent(level):
        return (legal[0] if legal else None), not legal
    ex = Explorer(level, node_cap, time.time() + budget_s)
    try:
        for mv in canonical or ():
            mv = tuple(mv)
            if len(mv) == 2 and mv in legal and ex.alive(level.play(st, mv)):
                return mv, False
        mv = ex.next_move(st)
        return (mv or None), mv is None
    except (Budget, RecursionError):
        return (legal[0] if legal else None), False


def last_safe_index(level, stack, node_cap=20000, budget_s=1.5):
    """状态栈里最后一个还有救的位置，供"回到岔路口"使用。"""
    ex = Explorer(level, node_cap, time.time() + budget_s)
    for i in range(len(stack) - 1, -1, -1):
        try:
            if ex.alive(stack[i]):
                return i
        except (Budget, RecursionError):
            return max(0, i)
    return 0
