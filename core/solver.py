# -*- coding: utf-8 -*-
"""求解器与难度评估。

设计中一个关键发现（也决定了整个难度曲线怎么排）：

    只有"移除"类的关卡是**汇合的（confluent）**。
    移走一支箭只会让别人的出路更通畅，绝不会变差 ——
    所以此时"任何一步合法的走法都是安全的"，永远不会把自己走死。
    这类关卡的难点只在"看出哪几支是自由的"，是眼力题，不是规划题。

真正能制造"走错就死"的机关只有三类：
    裂墙  两支箭都指着同一面裂墙时，谁先撞碎会让另一支的路径延长，
          延长后可能撞上石块 —— 从此永远出不去。
    步数箭 它不离场，只搬家，能把自己或别人堵死。
    旋转箭 方向随每一步变化，时机错了就再也对不上。

所以后面几章必须靠这三样堆难度，而不是单纯把棋盘做大。
"""
import time

from .board import Level


def is_confluent(level):
    """是否为纯移除关卡（任何合法步都安全）。"""
    for a in level.start_arrows:
        if a[3] > 0 or a[5]:
            return False
    return not level.start_cracks


def greedy(level, st, order=None):
    """贪心求解：一路挑任何能走的走。汇合关卡下这就是完备算法。"""
    sol = []
    cur = st
    guard = len(cur[0]) * 4 + 20
    while not Level.is_win(cur) and guard > 0:
        guard -= 1
        moved = False
        for a in cur[0]:
            new, info = level.apply(cur, a[0], a[1])
            if new is None or info["res"] == "stop":
                continue
            cur = new
            sol.append((a[0], a[1]))
            moved = True
            break
        if not moved:
            return None
    return sol if Level.is_win(cur) else None


class Budget(Exception):
    pass


def solve(level, st, node_cap=60000, move_cap=None, deadline=None):
    """DFS + 记忆化失败状态。返回 (solution|None, nodes, timed_out)。"""
    if is_confluent(level):
        g = greedy(level, st)
        return g, 0, False
    if move_cap is None:
        n = len(st[0])
        steps = sum(1 for a in st[0] if a[3] > 0)
        move_cap = n + 3 * steps + 8
    dead = set()
    nodes = [0]
    sol = []

    def dfs(state, depth):
        if Level.is_win(state):
            return True
        if depth >= move_cap or state in dead:
            return False
        nodes[0] += 1
        if nodes[0] > node_cap:
            raise Budget()
        if deadline and nodes[0] % 512 == 0 and time.time() > deadline:
            raise Budget()
        cand = []
        for a in state[0]:
            new, info = level.apply(state, a[0], a[1])
            if new is None:
                continue
            # 先试真正离场的；搬家（stop）容易绕圈，放后面
            cand.append((1 if info["res"] == "stop" else 0, len(new[0]), new,
                         (a[0], a[1])))
        cand.sort(key=lambda x: (x[0], x[1]))
        for _, _, new, mv in cand:
            sol.append(mv)
            if dfs(new, depth + 1):
                return True
            sol.pop()
        dead.add(state)
        return False

    try:
        ok = dfs(st, 0)
    except Budget:
        return None, nodes[0], True
    except RecursionError:
        return None, nodes[0], True
    return (list(sol) if ok else None), nodes[0], False


def verify(level, sol):
    """回放一条解，确认它真的能通关。"""
    st = level.start_state()
    for (c, r) in sol:
        st, info = level.apply(st, c, r)
        if st is None:
            return False
    return Level.is_win(st)


def solvable(level, st, node_cap=20000, deadline=None):
    s, _, to = solve(level, st, node_cap=node_cap, deadline=deadline)
    if s is not None:
        return True
    return None if to else False


def analyze(level, node_cap=6000, budget_s=1.2, trap_samples=6, move_samples=4):
    """沿一条解统计难度指标。

    陷阱率只做**抽样**：在解上均匀取几个状态，每个状态再抽查几个合法走法。
    全量统计（每一步 × 每个走法各跑一次求解）在 9x9/40 箭的盘面上要几十秒，
    离线烘焙 80 关根本跑不完，而抽样对"排难度序"这个用途已经足够。
    """
    t0 = time.time()
    st0 = level.start_state()
    sol, _, to = solve(level, st0, node_cap=node_cap * 3, deadline=t0 + budget_s * 2)
    if sol is None:
        return None
    conf = is_confluent(level)
    st = st0
    free_ratios = []
    traps = []
    path_lens = []
    choices = []
    n_steps = len(sol)
    probe_at = set()
    if not conf and n_steps:
        stride = max(1, n_steps // max(1, trap_samples))
        probe_at = set(range(0, n_steps, stride))
    cache = {}
    for i, (c, r) in enumerate(sol):
        arrows = len(st[0])
        legal = level.legal_moves(st)
        if arrows:
            free_ratios.append(len(legal) / float(arrows))
        choices.append(len(legal))
        for a in st[0][:12]:
            info = level.probe(st, a[0], a[1])
            if info["ok"]:
                path_lens.append(len(info["path"]))
        if i in probe_at and legal and time.time() - t0 < budget_s:
            picks = legal[:move_samples]
            safe = 0
            for mv in picks:
                nxt, _ = level.apply(st, mv[0], mv[1])
                key = nxt
                if key in cache:
                    r2 = cache[key]
                else:
                    r2 = solvable(level, nxt, node_cap=node_cap,
                                  deadline=t0 + budget_s)
                    cache[key] = r2
                if r2 is not False:
                    safe += 1
            traps.append(1.0 - safe / float(len(picks)))
        st, _ = level.apply(st, c, r)

    def avg(xs, dv=0.0):
        return sum(xs) / float(len(xs)) if xs else dv

    n = len(level.start_arrows)
    stats = {
        "arrows": n,
        "sol_len": len(sol),
        "free_ratio": round(avg(free_ratios, 1.0), 3),
        "trap_ratio": round(avg(traps, 0.0), 3),
        "avg_path": round(avg(path_lens, 1.0), 2),
        "min_choice": min(choices) if choices else 0,
        "confluent": conf,
    }
    stats["score"] = round(
        26.0 * (1.0 - stats["free_ratio"])
        + 46.0 * stats["trap_ratio"]
        + 1.05 * min(n, 30)
        + 1.7 * min(stats["avg_path"], 12.0), 2)
    return stats, sol


def hint(level, st, canonical=None, node_cap=4000, rng=None):
    """给一个安全的走法。

    汇合关卡里任何合法步都安全，直接给一个即可；
    非汇合关卡先试官方解里还没走的那些，再退化为逐个验证。
    """
    legal = level.legal_moves(st)
    if not legal:
        return None
    if is_confluent(level):
        return legal[0] if rng is None else rng.choice(legal)
    if canonical:
        pending = [tuple(m) for m in canonical if tuple(m) in set(legal)]
        for mv in pending:
            nxt, _ = level.apply(st, mv[0], mv[1])
            if solvable(level, nxt, node_cap=node_cap) is not False:
                return mv
    for mv in legal:
        nxt, _ = level.apply(st, mv[0], mv[1])
        if solvable(level, nxt, node_cap=node_cap) is not False:
            return mv
    return legal[0]
