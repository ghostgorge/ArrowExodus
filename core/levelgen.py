# -*- coding: utf-8 -*-
"""读盘关生成器（谜局在 tools/design_levels.py）。

核心手法是**逆序构造**，可解性是造出来的，不靠碰运气：

    从空棋盘开始一支一支往里放箭。只有当这支箭在"已放好的箭"面前出路通畅，
    才允许放下。把放置顺序**倒过来**就是一条合法解 ——
    最后放的最先走（它当时路是空的），倒数第二支等它走了路也空……

两个扩展让机关也能纳入这套构造：

裂墙依赖（先砸墙、再过人）
    追踪时把"尚未指定砸墙者"的裂墙当作**已经碎掉**处理 ——
    因为先放的箭在游戏里最后走，那时墙确实已经碎了。
    等某一轮把某支箭指定为某面墙的砸墙者，这面墙才对**后续放置**变成实心；
    后续放置的箭在游戏里更早走，那时墙还立着。顺序自然对上。

双生箭
    一轮里放两支：各自的出路都要在"对方也在场"的前提下通畅。
    它们在游戏里同时发射，互相挡路的关系正好成立。
"""
import time

from . import settings as S
from .board import Level
from . import solver as SV


# ====================================================================== 地形
def make_terrain(rng, w, h, rocks=0, cracks=0, mirrors=0, portals=0, holes=0):
    rows = [[S.T_EMPTY] * w for _ in range(h)]
    inner = [(c, r) for r in range(h) for c in range(w)
             if 0 < c < w - 1 and 0 < r < h - 1]
    outer = [(c, r) for r in range(h) for c in range(w)
             if not (0 < c < w - 1 and 0 < r < h - 1)]
    rng.shuffle(inner)
    rng.shuffle(outer)
    pool = inner + outer          # 优先放内部，边缘尽量留给出口

    def take(n, chars):
        put = 0
        while put < n and pool:
            c, r = pool.pop(0)
            if rows[r][c] != S.T_EMPTY:
                continue
            rows[r][c] = chars if isinstance(chars, str) else rng.choice(chars)
            put += 1

    take(rocks, S.T_ROCK)
    take(cracks, S.T_CRACK)
    take(mirrors, (S.T_MIR_A, S.T_MIR_B))
    take(portals * 2, S.T_PORTAL)
    take(holes, S.T_HOLE)
    return ["".join(r) for r in rows]


# ====================================================================== 逆序构造
def _candidates(lv, occupied, intact, cells, pending, prefer_long):
    """所有可放置项：(权重, c, r, d, res, end, 负责砸的墙 或 None)。"""
    out = []
    for (c, r) in cells:
        if (c, r) in occupied:
            continue
        for d in (S.UP, S.RIGHT, S.DOWN, S.LEFT):
            res, path, end = lv.trace(occupied, intact, c, r, d)
            if res in ("exit", "hole"):
                out.append(((1 + len(path)) ** prefer_long, c, r, d, res, end, None))
        for key in pending:
            for d in (S.UP, S.RIGHT, S.DOWN, S.LEFT):
                res, path, end = lv.trace(occupied, intact | {key}, c, r, d)
                if res == "crack" and (end[0], end[1]) == key:
                    out.append(((2 + len(path)) ** prefer_long * 1.6,
                                c, r, d, res, end, key))
    return out


def _pick(rng, cand):
    total = sum(x[0] for x in cand)
    acc = 0.0
    target = rng.random() * total
    for x in cand:
        acc += x[0]
        if acc >= target:
            return x
    return cand[-1]


def build_base(rng, w, h, rows, n_arrows, prefer_long=2.0, twins=0):
    """返回 (Level, 解序列)。解里双生箭只算一步。失败返回 (None, None)。"""
    lv = Level(w, h, rows, [])
    cells = [(c, r) for r in range(h) for c in range(w)
             if lv.at(c, r) == S.T_EMPTY]
    if len(cells) < n_arrows:
        return None, None
    occupied = set()
    intact = set()
    pending = set(lv.start_cracks)
    units = []
    placed = 0
    twin_left = twins
    link_id = 0
    for _ in range(n_arrows + 12):
        if placed >= n_arrows:
            break
        cand = _candidates(lv, occupied, intact, cells, pending, prefer_long)
        if not cand:
            break
        done = False
        if twin_left > 0 and (n_arrows - placed) >= 2:
            for _try in range(10):
                a = _pick(rng, cand)
                occ2 = occupied | {(a[1], a[2])}
                int2 = intact | ({a[6]} if a[6] else set())
                pend2 = pending - ({a[6]} if a[6] else set())
                cand2 = _candidates(lv, occ2, int2, cells, pend2, prefer_long)
                if not cand2:
                    continue
                b = _pick(rng, cand2)
                # 反向校验：b 也在场时 a 依旧成立
                keys = int2 | ({b[6]} if b[6] else set())
                res, _, end = lv.trace(occupied | {(b[1], b[2])}, keys,
                                       a[1], a[2], a[3])
                if res != a[4]:
                    continue
                if a[6] and not (end and (end[0], end[1]) == a[6]):
                    continue
                link_id += 1
                unit = []
                for x in (a, b):
                    if x[6] is not None:
                        intact.add(x[6])
                        pending.discard(x[6])
                    occupied.add((x[1], x[2]))
                    unit.append((x[1], x[2], x[3], link_id))
                units.append(unit)
                placed += 2
                twin_left -= 1
                done = True
                break
        if not done:
            x = _pick(rng, cand)
            if x[6] is not None:
                intact.add(x[6])
                pending.discard(x[6])
            occupied.add((x[1], x[2]))
            units.append([(x[1], x[2], x[3], 0)])
            placed += 1
    if placed < n_arrows:
        return None, None
    arrows = [(c, r, d, 0, 0, 0, link)
              for unit in units for (c, r, d, link) in unit]
    level = Level(w, h, rows, arrows)
    sol = [(u[0][0], u[0][1]) for u in reversed(units)]
    if not SV.verify(level, sol):
        return None, None
    return level, sol


# ====================================================================== 改造
def add_locks(rng, level, sol, count):
    """按已知解顺序安全地加序锁：走到第 i 步时恰好清掉了那么多支。"""
    if count <= 0:
        return level, sol
    idx = {}
    st = level.start_state()
    for (c, r) in sol:
        idx[(c, r)] = st[2]
        st, _ = level.apply(st, c, r)
    picks = [a for a in level.start_arrows
             if idx.get((a[0], a[1]), 0) >= 2 and not a[6]]
    rng.shuffle(picks)
    chosen = {(a[0], a[1]) for a in picks[:count]}
    arrows = []
    for a in level.start_arrows:
        if (a[0], a[1]) in chosen:
            i = idx[(a[0], a[1])]
            arrows.append((a[0], a[1], a[2], a[3],
                           rng.randint(max(1, i - 3), i), a[5], a[6]))
        else:
            arrows.append(a)
    nl = Level(level.w, level.h, level.rows_str(), arrows)
    return (nl, sol) if SV.verify(nl, sol) else (level, sol)


def mutate(rng, level, kind, count, node_cap=6000):
    """改造成步数箭 / 旋转箭，每改一支都要复核仍然可解。"""
    base = list(level.start_arrows)
    order = list(range(len(base)))
    rng.shuffle(order)
    done = 0
    for i in order:
        if done >= count:
            break
        a = base[i]
        if a[3] or a[5] or a[6]:
            continue
        trial = list(base)
        if kind == "step":
            trial[i] = (a[0], a[1], a[2], rng.randint(1, 3), a[4], a[5], a[6])
        else:
            trial[i] = (a[0], a[1], a[2], a[3], a[4], 1, a[6])
        nl = Level(level.w, level.h, level.rows_str(), trial)
        s, _, _ = SV.solve(nl, nl.start_state(), node_cap=node_cap)
        if s is not None:
            base = trial
            done += 1
    nl = Level(level.w, level.h, level.rows_str(), base)
    s, _, _ = SV.solve(nl, nl.start_state(), node_cap=node_cap * 2)
    if s is None:
        return None, None
    return nl, s


# ====================================================================== 成关
def gen_one(rng, spec):
    w, h = spec["w"], spec["h"]
    rows = make_terrain(rng, w, h,
                        rocks=spec.get("rocks", 0),
                        cracks=spec.get("cracks", 0),
                        mirrors=spec.get("mirrors", 0),
                        portals=spec.get("portals", 0),
                        holes=spec.get("holes", 0))
    level, sol = build_base(rng, w, h, rows, spec["arrows"],
                            prefer_long=spec.get("prefer_long", 2.0),
                            twins=spec.get("twins", 0))
    if level is None:
        return None, None
    if spec.get("locks"):
        level, sol = add_locks(rng, level, sol, spec["locks"])
    for kind, key in (("step", "steps"), ("spin", "spins")):
        if spec.get(key):
            nl, ns = mutate(rng, level, kind, spec[key],
                            node_cap=spec.get("mut_cap", 6000))
            if nl is not None:
                level, sol = nl, ns
    return level, sol


def analyze_flow(level, node_cap=6000, budget_s=1.2, trap_samples=6, move_samples=4):
    """读盘关的难度评分：自由率越低、出路越长越难。

    陷阱率只做**抽样**：在解上均匀取几个状态，每个状态再抽查几个合法走法。
    全量统计（每一步 × 每个走法各跑一次求解）在 9x9/40 箭的盘面上要几十秒，
    离线烘焙 80 关根本跑不完，而抽样对"排难度序"这个用途已经足够。
    """
    t0 = time.time()
    st0 = level.start_state()
    sol, _, to = SV.solve(level, st0, node_cap=node_cap * 3, deadline=t0 + budget_s * 2)
    if sol is None:
        return None
    conf = SV.is_confluent(level)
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
                    r2 = SV.solvable(level, nxt, node_cap=node_cap,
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


def gen_pool(rng, spec, size, analyze_budget=2.0, node_cap=15000):
    """造一批候选并评难度，按难度分升序返回 [(score, level, sol, stats)]。"""
    out = []
    tries = 0
    while len(out) < size and tries < size * 14:
        tries += 1
        level, sol = gen_one(rng, spec)
        if level is None:
            continue
        got = analyze_flow(level, node_cap=node_cap, budget_s=analyze_budget)
        if got is None:
            continue
        stats, real_sol = got
        if not SV.verify(level, real_sol):
            continue
        if len(level.start_arrows) < spec["arrows"] - 1:
            continue
        out.append((stats["score"], level, real_sol, stats))
    out.sort(key=lambda x: x[0])
    return out
