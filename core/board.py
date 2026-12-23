# -*- coding: utf-8 -*-
"""规则内核。

箭头 = (col, row, dir, step, lock, spin, link)
    step>0 步数箭 · lock>0 序锁箭 · spin=1 旋转箭 · link>0 双生箭(同号成对)


刻意把"静态部分"和"动态部分"分开：

    Level  —— 棋盘尺寸、地形（石块/裂墙/镜面/翻镜/传送门/陷坑），全程不变
    State  —— (箭头元组, 未碎裂墙集合, 已清除数, 已翻面的翻镜集合, 剩余拨转次数)，不可变

走法有两种，统一用元组表示：
    (c, r)      发射 (c, r) 上的箭
    (c, r, 1)   拨转：把 (c, r) 上的箭顺时针拧 90°，消耗一次拨转

不可变状态带来三个好处：撤销就是弹栈、求解器可以直接做记忆化、
录像与关卡校验都能无副作用地重放。
"""
from . import settings as S


# ====================================================================== 静态关卡
class Level:
    def __init__(self, w, h, rows, arrows, meta=None):
        self.w, self.h = w, h
        self.terrain = [list(row.ljust(w, S.T_EMPTY)[:w]) for row in rows]
        while len(self.terrain) < h:
            self.terrain.append([S.T_EMPTY] * w)
        self.meta = meta or {}
        # 箭头统一为 (c, r, dir, step, lock, spin, link)
        norm = []
        for a in arrows:
            a = tuple(a) + (0, 0, 0, 0)
            norm.append(a[:7])
        self.start_arrows = tuple(sorted(norm))
        cracks = set()
        portals = []
        for r in range(h):
            for c in range(w):
                t = self.terrain[r][c]
                if t == S.T_CRACK:
                    cracks.add((c, r))
                elif t == S.T_PORTAL:
                    portals.append((c, r))
        self.start_cracks = frozenset(cracks)
        self.turns = int(self.meta.get("turns", 0) or 0)
        # 传送门按出现顺序两两配对
        self.portals = {}
        for i in range(0, len(portals) - 1, 2):
            a, b = portals[i], portals[i + 1]
            self.portals[a] = b
            self.portals[b] = a

    # ------------------------------------------------------------------
    def start_state(self):
        return (self.start_arrows, self.start_cracks, 0, frozenset(), self.turns)

    def inside(self, c, r):
        return 0 <= c < self.w and 0 <= r < self.h

    def at(self, c, r):
        if not self.inside(c, r):
            return None
        return self.terrain[r][c]

    def rows_str(self):
        return ["".join(row) for row in self.terrain]

    # ------------------------------------------------------------------ 路径追踪
    def trace(self, occupied, cracks, c, r, d, steps=None, guard=400,
              flips=frozenset()):
        """从 (c, r) 沿 d 走，不含起点。

        occupied  当前有箭头的格子（不含出发格）
        steps     None=一直走到出界；整数=只走这么多"普通空格"
                  （镜面和传送门是白嫖的，不算步数）
        flips     已翻面的翻镜。箭飞过翻镜的瞬间它就翻面，
                  所以同一支箭绕回来第二次经过时，看到的已经是另一面

        返回 (result, path, end)
            result  exit  飞出棋盘
                    hole  掉进陷坑（也算清除）
                    crack 撞碎裂墙（箭与墙同时消失）
                    stop  步数走完，停在 end
                    blocked 撞到箭头或石块 —— 非法操作
                    loop  被镜面/传送门困成死循环 —— 非法操作
            path    依次经过的 (c, r, 进入该格后的方向)
            end     stop/crack/blocked 时的关键格
        """
        cc, cr, cd = c, r, d
        path = []
        seen = set()
        plain = 0
        for _ in range(guard):
            dx, dy = S.DELTA[cd]
            nc, nr = cc + dx, cr + dy
            if not self.inside(nc, nr):
                return "exit", path, None
            if (nc, nr) in occupied:
                return "blocked", path, (nc, nr, cd)
            t = self.terrain[nr][nc]
            if t == S.T_ROCK:
                return "blocked", path, (nc, nr, cd)
            if t == S.T_CRACK and (nc, nr) in cracks:
                path.append((nc, nr, cd))
                return "crack", path, (nc, nr, cd)
            if t == S.T_HOLE:
                path.append((nc, nr, cd))
                return "hole", path, (nc, nr, cd)
            if t == S.T_MIR_A:
                cd = S.MIRROR_A[cd]
                path.append((nc, nr, cd))
                cc, cr = nc, nr
            elif t == S.T_MIR_B:
                cd = S.MIRROR_B[cd]
                path.append((nc, nr, cd))
                cc, cr = nc, nr
            elif t in S.SWITCHES:
                side_a = (t == S.T_SW_A) != ((nc, nr) in flips)
                cd = (S.MIRROR_A if side_a else S.MIRROR_B)[cd]
                flips = flips ^ {(nc, nr)}
                path.append((nc, nr, cd))
                cc, cr = nc, nr
            elif t == S.T_PORTAL:
                path.append((nc, nr, cd))
                pc, pr = self.portals.get((nc, nr), (nc, nr))
                if (pc, pr) != (nc, nr):
                    path.append((pc, pr, cd))
                cc, cr = pc, pr
            else:
                path.append((nc, nr, cd))
                cc, cr = nc, nr
                plain += 1
                if steps is not None and plain >= steps:
                    return "stop", path, (nc, nr, cd)
            key = (cc, cr, cd, flips)
            if key in seen:
                return "loop", path, None
            seen.add(key)
        return "loop", path, None

    # ------------------------------------------------------------------ 走子
    @staticmethod
    def arrow_map(st):
        return {(a[0], a[1]): a for a in st[0]}

    def twin_of(self, st, a):
        if not a[6]:
            return None
        for b in st[0]:
            if b[6] == a[6] and (b[0], b[1]) != (a[0], a[1]):
                return b
        return None

    def _one(self, st, occupied, a):
        """单支箭的试算。occupied 是此刻全部箭的位置（可变集合，原样归还）。
        双生的另一半也在里面 —— 两支同时发射，彼此仍算占位。"""
        here = (a[0], a[1])
        occupied.discard(here)
        res, path, end = self.trace(occupied, st[1], a[0], a[1], a[2],
                                    a[3] if a[3] > 0 else None, flips=st[3])
        occupied.add(here)
        return {"ok": res in ("exit", "hole", "crack", "stop"), "res": res,
                "path": path, "end": end, "arrow": a}

    def probe(self, st, c, r):
        """试算某一步（不改状态），给 UI 做出路预览用。"""
        arrows = self.arrow_map(st)
        a = arrows.get((c, r))
        if a is None:
            return {"ok": False, "why": "empty", "path": [], "parts": []}
        return self._probe(st, set(arrows), a)

    def _probe(self, st, occupied, a):
        if a[4] > st[2]:
            return {"ok": False, "why": "locked", "path": [], "parts": [],
                    "need": a[4] - st[2]}
        tw = self.twin_of(st, a)
        if tw is None:
            info = self._one(st, occupied, a)
            info["why"] = info["res"]
            info["parts"] = [info]
            return info
        if tw[4] > st[2]:
            return {"ok": False, "why": "locked", "path": [], "parts": [],
                    "need": tw[4] - st[2]}
        ia = self._one(st, occupied, a)
        ib = self._one(st, occupied, tw)
        # 两支都撞同一面裂墙是不允许的（墙只碎一次）
        same_crack = (ia["res"] == "crack" and ib["res"] == "crack"
                      and ia["end"][:2] == ib["end"][:2])
        ok = ia["ok"] and ib["ok"] and not same_crack
        return {"ok": ok, "why": ia["res"] if not ia["ok"] else ib["res"],
                "res": "twin", "path": ia["path"], "end": ia["end"],
                "parts": [ia, ib]}

    def apply(self, st, c, r):
        """执行一步。返回 (新状态 或 None, 事件字典)。"""
        info = self.probe(st, c, r)
        if not info["ok"]:
            return None, info
        arrows = self.arrow_map(st)
        nxt = dict(arrows)
        cracks, cleared, flips = st[1], st[2], st[3]
        for part in info["parts"]:
            a = part["arrow"]
            res, end = part["res"], part["end"]
            for (pc, pr, _) in part["path"]:
                if self.terrain[pr][pc] in S.SWITCHES:
                    flips = flips ^ {(pc, pr)}
            nxt.pop((a[0], a[1]), None)
            if res in ("exit", "hole"):
                cleared += 1
            elif res == "crack":
                cracks = cracks - {(end[0], end[1])}
                cleared += 1
            elif res == "stop":
                nc, nr, nd = end
                nxt[(nc, nr)] = (nc, nr, nd, a[3], a[4], a[5], a[6])
        # 旋转箭：任何一步成功后顺时针 90°
        out = []
        for v in nxt.values():
            if v[5]:
                v = (v[0], v[1], S.CW[v[2]], v[3], v[4], v[5], v[6])
            out.append(v)
        return (tuple(sorted(out)), cracks, cleared, flips, st[4]), info

    def turn(self, st, c, r):
        """拨转一支箭（顺时针 90°）。不算发射，旋转箭不会因此转动。"""
        if st[4] <= 0:
            return None
        out, hit = [], False
        for a in st[0]:
            if (a[0], a[1]) == (c, r):
                a = (a[0], a[1], S.CW[a[2]]) + a[3:]
                hit = True
            out.append(a)
        if not hit:
            return None
        return (tuple(sorted(out)), st[1], st[2], st[3], st[4] - 1)

    def play(self, st, mv):
        """执行任意走法（发射或拨转），非法返回 None。"""
        if len(mv) == 3:
            return self.turn(st, mv[0], mv[1])
        return self.apply(st, mv[0], mv[1])[0]

    def all_moves(self, st):
        """全部走法：先发射，后拨转。"""
        out = self.legal_moves(st)
        if st[4] > 0:
            out.extend((a[0], a[1], 1) for a in st[0])
        return out

    def legal_moves(self, st):
        occupied = {(a[0], a[1]) for a in st[0]}
        return [(a[0], a[1]) for a in st[0]
                if self._probe(st, occupied, a)["ok"]]

    @staticmethod
    def is_win(st):
        return len(st[0]) == 0

    # ------------------------------------------------------------------ 序列化
    def to_dict(self):
        d = {"w": self.w, "h": self.h, "rows": self.rows_str(),
             "arrows": [list(a) for a in self.start_arrows]}
        d.update(self.meta)
        return d

    @staticmethod
    def from_dict(d):
        return Level(d["w"], d["h"], d["rows"], d["arrows"],
                     {k: v for k, v in d.items()
                      if k not in ("w", "h", "rows", "arrows")})

    def mechanics(self):
        """这一关实际用到了哪些机关，用于图鉴与关卡标签。"""
        got = set()
        flat = "".join(self.rows_str())
        if S.T_ROCK in flat:
            got.add(S.MECHANIC_ROCK)
        if S.T_CRACK in flat:
            got.add(S.MECHANIC_CRACK)
        if S.T_MIR_A in flat or S.T_MIR_B in flat:
            got.add(S.MECHANIC_MIRROR)
        if S.T_SW_A in flat or S.T_SW_B in flat:
            got.add(S.MECHANIC_SWITCH)
        if S.T_PORTAL in flat:
            got.add(S.MECHANIC_PORTAL)
        if self.turns:
            got.add(S.MECHANIC_TURN)
        for a in self.start_arrows:
            if a[3] > 0:
                got.add(S.MECHANIC_STEP)
            if a[4] > 0:
                got.add(S.MECHANIC_LOCK)
            if a[5]:
                got.add(S.MECHANIC_SPIN)
            if a[6]:
                got.add(S.MECHANIC_TWIN)
        if not got:
            got.add(S.MECHANIC_PLAIN)
        return got


# ====================================================================== 可撤销棋盘
class Game:
    """游戏内的一局：状态栈 + 计数器。"""

    def __init__(self, level, hearts=None, limit=None):
        self.level = level
        self.stack = [level.start_state()]
        self.log = []           # 走过的每一步，与 stack 对齐
        self.mistakes = 0
        self.hints = 0
        self.undos = 0
        self.hearts = hearts if hearts is not None else S.HEARTS
        self.limit = limit or level.meta.get("limit") or 0

    @property
    def st(self):
        return self.stack[-1]

    @property
    def moves(self):
        return len(self.stack) - 1

    @property
    def total(self):
        return len(self.level.start_arrows)

    @property
    def left(self):
        return len(self.st[0])

    @property
    def turns_left(self):
        return self.st[4]

    def probe(self, c, r):
        return self.level.probe(self.st, c, r)

    def tap(self, c, r):
        new, info = self.level.apply(self.st, c, r)
        if new is None:
            self.mistakes += 1
            return False, info
        self.stack.append(new)
        self.log.append((c, r))
        return True, info

    def turn(self, c, r):
        new = self.level.turn(self.st, c, r)
        if new is None:
            return False
        self.stack.append(new)
        self.log.append((c, r, 1))
        return True

    def play(self, mv):
        return self.turn(mv[0], mv[1]) if len(mv) == 3 else self.tap(*mv)[0]

    def undo(self):
        if len(self.stack) <= 1:
            return False
        self.stack.pop()
        self.log.pop()
        self.undos += 1
        return True

    def rewind(self, index):
        """直接退回到第 index 步之后的局面。"""
        if not 0 <= index < len(self.stack) - 1:
            return False
        del self.stack[index + 1:]
        del self.log[index:]
        self.undos += 1
        return True

    @property
    def moves_left(self):
        return max(0, self.limit - self.moves) if self.limit else 999

    @property
    def hearts_left(self):
        return max(0, self.hearts - self.mistakes)

    def failed(self):
        """血量耗尽、步数用尽或无路可走。"""
        if self.won():
            return None
        if self.hearts_left <= 0:
            return "hearts"
        if self.limit and self.moves >= self.limit:
            return "moves"
        if self.dead():
            return "stuck"
        return None

    def won(self):
        return Level.is_win(self.st)

    def dead(self):
        """还有箭头，但既没有能发射的，也没有拨转可用。"""
        return (not self.won()) and self.st[4] <= 0 \
            and not self.level.legal_moves(self.st)

    def stars(self):
        for mm, hh, star in S.STAR_RULES:
            if self.mistakes <= mm and self.hints <= hh:
                return star
        return 1

    def flawless(self):
        """一气呵成：零误点、零提示、零撤销。只是荣誉标记，不影响星数。"""
        return not (self.mistakes or self.hints or self.undos)
