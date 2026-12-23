# -*- coding: utf-8 -*-
"""离线生成读盘关（每章前四关）并写入 core/levels.py。谜局见 design_levels.py。

用法：
    python tools/gen_levels.py [seed] [--ch=1-10]    # 逐章生成，结果进缓存
    python tools/gen_levels.py [seed] --assemble     # 从缓存写入 core/levels.py

每章按八档难度生成，只取较易的前四档。

每一关都必须通过：
    1. 逆序构造 —— 可解性由构造保证
    2. 求解器复核 —— 真的能找到一条解，并逐步重放验证
    3. 难度评分 —— 与全局难度曲线上的目标值最接近的候选才入选
"""
import os
import random
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core import settings as S      # noqa: E402
from core import levelgen as LG     # noqa: E402
from core import solver as SV       # noqa: E402


def lerp(a, b, t):
    return a + (b - a) * t


def spec_for(chapter_id, t):
    """t 从 0 到 1 表示这一章内由易到难。"""
    def size(a, b):
        return int(round(lerp(a, b, t)))

    if chapter_id == 1:
        w = size(5, 7)
        return dict(w=w, h=w, arrows=size(6, 18))
    if chapter_id == 2:
        w = size(6, 7)
        return dict(w=w, h=w, arrows=size(10, 22), rocks=size(2, 6))
    if chapter_id == 3:
        w = size(6, 8)
        return dict(w=w, h=w, arrows=size(12, 26), cracks=size(2, 6),
                    rocks=size(1, 3))
    if chapter_id == 4:
        w = size(6, 8)
        return dict(w=w, h=w, arrows=size(12, 28), mirrors=size(3, 9),
                    rocks=size(0, 3))
    if chapter_id == 5:
        w = size(7, 8)
        return dict(w=w, h=w, arrows=size(14, 30), portals=size(1, 2),
                    mirrors=size(0, 4), rocks=size(1, 3))
    if chapter_id == 6:
        # 步数箭几乎总是可点，会把"自由率"抬高、难度分压低，
        # 所以这一章要靠更大的盘面和镜面把难度补回来，避免与第五章倒挂
        w = size(7, 8)
        return dict(w=w, h=w, arrows=size(18, 32), steps=size(2, 6),
                    rocks=size(1, 4), mirrors=size(0, 3))
    if chapter_id == 7:
        w = size(7, 8)
        return dict(w=w, h=w, arrows=size(14, 26), spins=size(2, 7),
                    mirrors=size(0, 3), rocks=size(1, 3))
    if chapter_id == 8:
        w = size(7, 8)
        return dict(w=w, h=w, arrows=size(14, 30), twins=size(2, 7),
                    rocks=size(1, 3))
    if chapter_id == 9:
        w = size(7, 9)
        return dict(w=w, h=w, arrows=size(16, 34), locks=size(3, 8),
                    mirrors=size(0, 3), cracks=size(0, 2), rocks=size(1, 3))
    # 第十章 万象归墟：全机关叠加，最后一关顶格
    w = size(8, 9)
    return dict(w=w, h=w, arrows=size(26, 44), rocks=size(3, 5),
                cracks=size(2, 4), mirrors=size(3, 7), portals=size(1, 2),
                holes=size(0, 1), twins=size(2, 5), steps=size(1, 3),
                spins=size(1, 4), locks=size(2, 5), prefer_long=2.4,
                mut_cap=2500)


def target_score(g, total):
    """全局难度曲线：从 11 分一路爬到 58 分左右。"""
    x = g / float(max(1, total - 1))
    return 11.0 + 47.0 * (x ** 1.28)


CACHE = "/tmp/levelcache"


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    seed = int(args[0]) if args else 20260726
    only = None
    for a in sys.argv[1:]:
        if a.startswith("--ch="):
            lo, _, hi = a[5:].partition("-")
            only = range(int(lo), int(hi or lo) + 1)
    assemble = "--assemble" in sys.argv
    os.makedirs(CACHE, exist_ok=True)
    if assemble:
        return do_assemble(seed)
    rng = random.Random(seed)
    t_start = time.time()
    total = S.TOTAL_LEVELS
    g = 0
    for ch in S.CHAPTERS:
        if only is not None and ch["id"] not in only:
            g += ch["levels"]
            continue
        out = []
        got = []
        for i in range(ch["levels"]):
            t = i / float(ch["levels"] - 1)
            spec = spec_for(ch["id"], t)
            heavy = bool(spec.get("steps") or spec.get("spins")
                         or spec.get("cracks"))
            pool = LG.gen_pool(rng, spec, size=9 if heavy else 12,
                               analyze_budget=1.4 if heavy else 0.8,
                               node_cap=9000)
            if not pool:
                print("  !! 第%d章第%d关生成失败，放宽参数重试" % (ch["id"], i + 1))
                spec["arrows"] = max(5, spec["arrows"] - 4)
                pool = LG.gen_pool(rng, spec, size=6, analyze_budget=1.0)
                if not pool:
                    raise SystemExit("生成彻底失败：%s" % spec)
            tgt = target_score(g + i, total)
            best = min(pool, key=lambda x: abs(x[0] - tgt))
            got.append(best)
        got.sort(key=lambda x: x[0])          # 章内也保证由易到难
        base_g = g
        for i, (score, level, sol, stats) in enumerate(got):
            g += 1
            d = level.to_dict()
            d["id"] = g
            d["chapter"] = ch["id"]
            d["index"] = i + 1
            d["par"] = len(sol)
            d["limit"] = len(sol) + ch["slack"]
            d["hearts"] = ch["hearts"]
            d["sol"] = [list(x) for x in sol]
            d["stats"] = stats
            d["mech"] = sorted(level.mechanics())
            d["score"] = score
            out.append(d)
            print("  Lv%-3d ch%-2d %dx%-2d 箭%-3d 解%-3d 上限%-3d 自由率%.2f "
                  "路径%.1f 陷阱%.2f 难度%.1f %s"
                  % (g, ch["id"], level.w, level.h, len(level.start_arrows),
                     len(sol), d["limit"], stats["free_ratio"],
                     stats["avg_path"], stats["trap_ratio"], score,
                     ",".join(d["mech"])))
        import json
        with open(os.path.join(CACHE, "ch%02d.json" % ch["id"]), "w",
                  encoding="utf-8") as f:
            json.dump(out, f)
        print("-- 第%d章 %s 完成 (%.0fs)" % (ch["id"], ch["name"][0],
                                            time.time() - t_start))
    return 0


def do_assemble(seed):
    import json
    from core.board import Level
    out = []
    for ch in S.CHAPTERS:
        fn = os.path.join(CACHE, "ch%02d.json" % ch["id"])
        if not os.path.exists(fn):
            raise SystemExit("缺少 %s，请先生成该章" % fn)
        with open(fn, encoding="utf-8") as f:
            out.extend(json.load(f))
    out.sort(key=lambda d: (d["chapter"], d["index"]))
    for i, d in enumerate(out):
        d["id"] = i + 1
        # 只有步数箭能让人白白浪费步数；其余关卡合法步必然是进展，
        # 挂一个永远够用的步数上限只会误导玩家，直接取消。
        if S.MECHANIC_STEP not in d["mech"]:
            d["limit"] = 0
    out = [d for d in out if d["index"] <= S.FLOW_PER_CHAPTER]
    path = os.path.join(os.path.dirname(os.path.dirname(
        os.path.abspath(__file__))), "core", "levels.py")
    with open(path, encoding="utf-8") as f:
        src = f.read()
    head = src[:src.index("SEED = ")]
    tail = src[src.index("]\n\nLEVELS = "):]
    with open(path, "w", encoding="utf-8") as f:
        f.write(head + "SEED = %d\n\nFLOW = [\n" % seed)
        for d in out:
            f.write("    %r,\n" % (d,))
        f.write(tail)
    print("\n写入 %s，共 %d 关读盘" % (path, len(out)))
    bad = 0
    for d in out:
        lv = Level.from_dict(d)
        if not SV.verify(lv, [tuple(x) for x in d["sol"]]):
            print("!! Lv%d 解重放失败" % d["id"])
            bad += 1
    print("验收：%d/%d 关的解可重放通关" % (len(out) - bad, len(out)))
    return 0 if bad == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
