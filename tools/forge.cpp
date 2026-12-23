// 奇局锻造机：专门找"必须想通一件事才能过"的关卡。
//
//   g++ -O2 -std=c++17 -o forge tools/forge.cpp
//   ./forge --need LOOP --w 7 --h 7 --n 8 --sw 1 --mir 3 --depth 5 --sec 50 --seed 1
//
// 普通难题靠搜索深度，奇局靠一个念头。做法是把"念头"写成走法上的一个标记（见 Bits），
// 然后要求：允许这种走法时有解，禁止这种走法时无解。于是抱着常规直觉的玩家必然失败，
// 想通了才能过 —— "哦，原来是这样"是被证明的，不是碰运气。
//
// 规则与 core/board.py 一致；成品最后一律再由 Python 内核复验（tools/verify.py）。
#include <algorithm>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <map>
#include <random>
#include <set>
#include <string>
#include <unordered_map>
#include <vector>
using namespace std;

enum { UP, RIGHT, DOWN, LEFT };
static const int DX[4] = {0, 1, 0, -1}, DY[4] = {-1, 0, 1, 0};
static const int MA[4] = {RIGHT, UP, LEFT, DOWN};  // "/"
static const int MB[4] = {LEFT, DOWN, RIGHT, UP};  // "\"

enum Bits {
    LOOP = 1,        // 同一支箭两次经过同一面翻镜：自己给自己扳道
    SELF = 2,        // 出路穿过自己原来站的格子
    TWINSW = 4,      // 双生箭同时过一面翻镜：翻两次等于没翻
    TURNFREE = 8,    // 拧一支本来就能飞的箭
    TURNROCK = 16,   // 拧完对着石头：得再拧一次
    TURNWALL = 32,   // 拧完对着裂墙：送它去撞
    STEPSW = 64,     // 步数箭借路过翻镜，人还留在盘上：扳道工
    SACRIFICE = 128, // 墙后面明明是活路，却偏要它去撞墙
    FIRSTLAST = 256, // 开局就能飞的箭，最后才走
    LAP = 512,       // 步数箭绕回自己的起点：空走一圈，等拍子
    STEPWALL = 1024, // 步数箭去撞墙
    TURNSPIN = 2048, // 拧旋转箭：改的是节拍
    HOLD = 4096,     // 有把锁开了、那支箭也飞得动，却先走别的：忍住
};
static const map<string, int> NAMES = {
    {"LOOP", LOOP}, {"SELF", SELF}, {"TWINSW", TWINSW}, {"TURNFREE", TURNFREE},
    {"TURNROCK", TURNROCK}, {"TURNWALL", TURNWALL}, {"STEPSW", STEPSW},
    {"SACRIFICE", SACRIFICE}, {"FIRSTLAST", FIRSTLAST}, {"LAP", LAP},
    {"STEPWALL", STEPWALL}, {"TURNSPIN", TURNSPIN}, {"HOLD", HOLD}};

struct Arrow { int pos, dir, step, lock, spin, link; };
struct Level {
    int w = 0, h = 0, turns = 0;
    vector<char> t;
    vector<Arrow> a;
    vector<int> partner, idx;      // 传送门配对；裂墙/翻镜编号
    int nc = 0, ns = 0;
    void prep() {
        partner.assign(w * h, -1); idx.assign(w * h, -1); nc = ns = 0;
        int last = -1;
        for (int i = 0; i < w * h; i++) {
            if (t[i] == 'x') idx[i] = nc++;
            if (t[i] == 's' || t[i] == 'z') idx[i] = ns++;
            if (t[i] == 'o') { if (last < 0) last = i; else { partner[i] = last; partner[last] = i; last = -1; } }
        }
    }
};
static const int DEAD = 127, MAXA = 14;
struct St {
    uint8_t pos[MAXA], dir[MAXA];
    uint16_t cracks, flips; uint8_t turns, left;
    bool operator==(const St& o) const { return !memcmp(this, &o, sizeof(St)); }
};
struct H { size_t operator()(const St& s) const {
    const uint8_t* p = (const uint8_t*)&s; uint64_t h = 1469598103934665603ULL;
    for (size_t i = 0; i < sizeof(St); i++) h = (h ^ p[i]) * 1099511628211ULL;
    return h ^ (h >> 29); } };

enum Res { EXIT, CRACK, STOP, ROCKB, ARROWB, LOOPB, EMPTY };
struct Probe { Res r; int end, dir, flips; bool twice, self; uint32_t seen; };

struct Engine {
    const Level& L; int n; int8_t occ[81];
    vector<char> free0; vector<int> orig;
    explicit Engine(const Level& l) : L(l), n((int)l.a.size()) { memset(occ, -1, sizeof occ); }
    St start() {
        St s; memset(&s, 0, sizeof s);
        for (int i = 0; i < MAXA; i++) s.pos[i] = i < n ? L.a[i].pos : DEAD, s.dir[i] = i < n ? L.a[i].dir : 0;
        s.cracks = (1 << L.nc) - 1; s.turns = L.turns; s.left = n; return s;
    }
    void put(const St& s) { for (int i = 0; i < n; i++) if (s.pos[i] != DEAD) occ[s.pos[i]] = i; }
    void lift(const St& s) { for (int i = 0; i < n; i++) if (s.pos[i] != DEAD) occ[s.pos[i]] = -1; }
    // occ 已放好；自己不挡自己
    Probe trace(const St& s, int i, bool ghostCracks = false) {
        int me = s.pos[i], x = me % L.w, y = me / L.w, d = s.dir[i], plain = 0, step = L.a[i].step;
        Probe p{LOOPB, -1, d, s.flips, false, false, 0};
        for (int g = 0; g < 160; g++) {
            int nx = x + DX[d], ny = y + DY[d];
            if (nx < 0 || ny < 0 || nx >= L.w || ny >= L.h) { p.r = EXIT; return p; }
            int c = ny * L.w + nx; char t = L.t[c];
            if (occ[c] >= 0 && c != me) { p.r = ARROWB; p.end = c; return p; }
            if (t == '#') { p.r = ROCKB; p.end = c; return p; }
            if (t == 'x' && !ghostCracks && (s.cracks >> L.idx[c] & 1)) { p.r = CRACK; p.end = c; return p; }
            if (c == me) p.self = true;
            x = nx; y = ny;
            if (t == '/') d = MA[d];
            else if (t == '\\') d = MB[d];
            else if (t == 's' || t == 'z') {
                int b = 1 << L.idx[c]; bool a = (t == 's') != ((p.flips & b) != 0);
                d = a ? MA[d] : MB[d]; p.flips ^= b;
                if (p.seen & b) p.twice = true;
                p.seen |= b;
            } else if (t == 'o') { int q = L.partner[c]; if (q >= 0) { x = q % L.w; y = q / L.w; if (q == me) p.self = true; } }
            else if (++plain >= step && step > 0) { p.r = STOP; p.end = y * L.w + x; p.dir = d; return p; }
        }
        return p;
    }
    int twin(const St& s, int i) const {
        if (!L.a[i].link) return -1;
        for (int j = 0; j < n; j++) if (j != i && L.a[j].link == L.a[i].link && s.pos[j] != DEAD) return j;
        return -1;
    }
    bool sacrifice(const St& s, int i) { return trace(s, i, true).r == EXIT; }
    // 发射。非法返回 false
    bool launch(const St& s, int i, St& o, int& bits) {
        int cleared = n - s.left; bits = 0;
        if (L.a[i].lock > cleared) return false;
        int j = twin(s, i); if (j >= 0 && L.a[j].lock > cleared) return false;
        Probe p = trace(s, i); if (p.r > STOP) return false;
        Probe q; if (j >= 0) { q = trace(s, j); if (q.r > STOP) return false; if (p.r == CRACK && q.r == CRACK && p.end == q.end) return false; }
        o = s;
        auto fin = [&](int k, const Probe& u) {
            o.flips ^= (s.flips ^ u.flips);
            if (u.r == STOP) { o.pos[k] = u.end; o.dir[k] = u.dir; if (u.seen) bits |= STEPSW; if (u.end == L.a[k].pos) bits |= LAP; }
            else { o.pos[k] = DEAD; o.dir[k] = 0; o.left--; if (u.r == CRACK) { o.cracks &= ~(1 << L.idx[u.end]); if (L.a[k].step) bits |= STEPWALL; if (sacrifice(s, k)) bits |= SACRIFICE; } }
            if (u.twice) bits |= LOOP;
            if (u.self) bits |= SELF;
        };
        fin(i, p);
        if (j >= 0) { fin(j, q); if (p.seen & q.seen) bits |= TWINSW; }
        if (o.left == 0 && !free0.empty() && free0[i]) bits |= FIRSTLAST;
        for (int k = 0; k < n; k++) if (o.pos[k] != DEAD && L.a[k].spin) o.dir[k] = (o.dir[k] + 1) & 3;
        return true;
    }
    bool turn(const St& s, int i, St& o, int& bits) {
        bits = 0; if (!s.turns) return false;
        St tmp; int b; if (launch(s, i, tmp, b)) bits |= TURNFREE;
        o = s; o.dir[i] = (o.dir[i] + 1) & 3; o.turns--;
        Probe p = trace(o, i);
        if (p.r == ROCKB) bits |= TURNROCK;
        if (p.r == CRACK) bits |= TURNWALL;
        if (L.a[i].spin) bits |= TURNSPIN;
        return true;
    }
};

struct Edge { int to, bits; int16_t mv; };
struct Report {
    bool ok = false, big = false; int maxgone = 0, states = 0, depth = 0, solmoves = 0, okturns = 0;
    double p0 = 0, frac = 0; map<int, double> share; vector<pair<int,int>> sol; double tight = 0, choice = 0;
};

struct Graph {
    vector<vector<Edge>> e; vector<char> win, alive; vector<int> doom; vector<double> val;
    vector<St> node;
    bool build(Engine& g, int cap, int& maxgone) {
        unordered_map<St, int, H> id; id.reserve(cap);
        St s0 = g.start(); g.free0.assign(g.n, 0);
        g.put(s0); for (int i = 0; i < g.n; i++) { St o; int b; vector<char> keep; keep.swap(g.free0); if (g.launch(s0, i, o, b)) keep[i] = 1; g.free0.swap(keep); } g.lift(s0);
        node.push_back(s0); id[s0] = 0; e.emplace_back(); win.push_back(0);
        for (size_t q = 0; q < node.size(); q++) {
            St s = node[q]; maxgone = max(maxgone, g.n - s.left);
            if (!s.left) { win[q] = 1; continue; }
            g.put(s); vector<Edge> out;
            auto add = [&](const St& o, int bits, int mv) {
                auto it = id.find(o); int k;
                if (it == id.end()) { k = node.size(); id[o] = k; node.push_back(o); e.emplace_back(); win.push_back(0); } else k = it->second;
                out.push_back({k, bits, (int16_t)mv});
            };
            for (int i = 0; i < g.n; i++) if (s.pos[i] != DEAD) {
                int j = g.twin(s, i); St o; int b;
                if (!(j >= 0 && j < i) && g.launch(s, i, o, b)) add(o, b, i);
                if (g.turn(s, i, o, b)) add(o, b, i + 100);
            }
            g.lift(s);
            bool open = false; for (auto& x : out) open |= x.mv < 100 && g.L.a[x.mv].lock > 0;
            if (open) for (auto& x : out) if (x.mv >= 100 || !g.L.a[x.mv].lock) x.bits |= HOLD;
            e[q] = move(out);
            if ((int)node.size() > cap) return false;
        }
        return true;
    }
    void analyse() {
        int N = node.size(); vector<vector<int>> rev(N); vector<int> rem(N);
        for (int i = 0; i < N; i++) { rem[i] = e[i].size(); for (auto& x : e[i]) rev[x.to].push_back(i); }
        alive.assign(N, 0); vector<int> q;
        for (int i = 0; i < N; i++) if (win[i]) alive[i] = 1, q.push_back(i);
        for (size_t k = 0; k < q.size(); k++) for (int p : rev[q[k]]) if (!alive[p]) alive[p] = 1, q.push_back(p);
        doom.assign(N, 999); q.clear(); vector<int> best(N, -1);
        for (int i = 0; i < N; i++) if (!win[i] && e[i].empty()) doom[i] = 0, q.push_back(i);
        for (size_t k = 0; k < q.size(); k++) for (int p : rev[q[k]]) { best[p] = max(best[p], doom[q[k]]); if (--rem[p] == 0) doom[p] = best[p] + 1, q.push_back(p); }
    }
    // 会往前看 k 步的玩家的通关率；skip 里的走法视为想不到
    // 两种习惯取成绩好的：拨转随时用，或者全堵死了才用
    double lookahead(int k, int skip = 0) { double a = walk(k, skip, false); return node[0].turns ? max(a, walk(k, skip, true)) : a; }
    double walk(int k, int skip, bool last) {
        int N = node.size(); vector<double> v(N, 0); vector<int> ord(N);
        for (int i = 0; i < N; i++) { ord[i] = N - 1 - i; if (win[i]) v[i] = 1; }
        for (int it = 0; it < 60; it++) { double ch = 0;
            for (int i : ord) if (!win[i] && alive[i]) { double s = 0; int c = 0; bool fly = false; if (last) for (auto& x : e[i]) fly |= x.mv < 100 && doom[x.to] > k;
                for (auto& x : e[i]) { if (doom[x.to] <= k || (fly && x.mv >= 100)) continue; c++; if (!(x.bits & skip)) s += v[x.to]; }
                double nv = c ? s / c : 0; ch = max(ch, fabs(nv - v[i])); v[i] = nv; }
            if (ch < 1e-7) break; }
        return v[0];
    }
    bool reach(int skip) {
        vector<char> seen(node.size(), 0); vector<int> q{0}; seen[0] = 1;
        for (size_t k = 0; k < q.size(); k++) { if (win[q[k]]) return true; for (auto& x : e[q[k]]) if (!(x.bits & skip) && alive[x.to] && !seen[x.to]) seen[x.to] = 1, q.push_back(x.to); }
        return false;
    }
    vector<int> path(vector<int>& states) {   // 最短解
        vector<int> prev(node.size(), -2), pm(node.size()); vector<int> q{0}; prev[0] = -1; int goal = -1;
        for (size_t k = 0; k < q.size() && goal < 0; k++) { if (win[q[k]]) { goal = q[k]; break; } for (auto& x : e[q[k]]) if (alive[x.to] && prev[x.to] == -2) prev[x.to] = q[k], pm[x.to] = x.mv, q.push_back(x.to); }
        vector<int> out; for (int i = goal; prev[i] >= 0; i = prev[i]) out.push_back(pm[i]), states.push_back(prev[i]);
        reverse(out.begin(), out.end()); reverse(states.begin(), states.end()); return out;
    }
};

struct Spec {
    int w = 7, h = 7, n = 8, sw = 0, mir = 0, rock = 0, crack = 0, portal = 0, step = 0, lock = 0, spin = 0, twin = 0, turns = 0;
    int op = -1, dmax = 99, depth = 5, cap = 30000, sec = 40, seed = 1, quota = 0, knots = 0, top = 8, maxsol = 0; vector<int> need; double sym = 1.0; Level tmpl;   // 骨架：里面的东西固定不动
};

static Report evaluate(const Level& L, const Spec& sp, bool full) {
    Report r; Engine g(L); Graph G; r.ok = G.build(g, full ? 400000 : sp.cap, r.maxgone); r.states = G.node.size();
    if (!r.ok) { r.big = true; return r; }
    G.analyse(); if (!G.alive[0]) { r.ok = false; return r; }
    r.p0 = G.lookahead(0); r.depth = 20;
    for (int k = 0; k <= 12; k++) if ((k ? G.lookahead(k) : r.p0) >= .5) { r.depth = k; break; }
    for (int b : sp.need) r.share[b] = G.reach(b) ? max(.02, G.lookahead(1, b) / max(1e-12, G.lookahead(1))) : 0;
    set<int> firstTurn; 
    // 所有解里第一次拨转拧的是谁
    for (size_t i = 0; i < G.node.size(); i++) if (G.alive[i] && G.node[i].turns == L.turns) for (auto& x : G.e[i]) if (x.mv >= 100 && G.alive[x.to]) firstTurn.insert(x.mv);
    r.okturns = firstTurn.size();
    vector<int> st; auto p = G.path(st); r.solmoves = p.size(); int tight = 0; double ch = 0;
    for (size_t i = 0; i < p.size(); i++) { const St& s = G.node[st[i]]; int k = p[i] % 100; r.sol.push_back({s.pos[k], p[i] >= 100});
        int good = 0, all = 0; for (auto& x : G.e[st[i]]) { all++; good += G.alive[x.to]; } tight += good * 2 <= all; ch += all; }
    r.tight = tight / (double)p.size(); r.choice = ch / p.size(); return r;
}

struct Maker {
    Spec sp; mt19937 rng; int op = 0, nfix = 0; vector<char> hold;   // 对称方式
    int R(int n) { return rng() % n; }
    double U() { return (rng() & 0xffffff) / 16777216.0; }
    int image(int c, int k) const {     // 对称群里的第 k 个像
        int x = c % sp.w, y = c / sp.w, X = sp.w - 1 - x, Y = sp.h - 1 - y;
        switch (op) {
            case 0: return k ? Y * sp.w + X : c;                         // 转半圈
            case 1: return k ? y * sp.w + X : c;                         // 左右镜像
            case 2: return k == 0 ? c : k == 1 ? x * sp.w + (sp.h - 1 - y) : k == 2 ? Y * sp.w + X : (sp.w - 1 - x) * sp.w + y;  // 转四分之一圈
            default: return k ? x * sp.w + y : c;                        // 对角
        }
    }
    int order() const { return op == 2 ? 4 : 2; }
    char mirrored(char t, int k) const {
        bool swap = (op == 1 && k) || (op == 2 && (k & 1));
        if (!swap) return t;
        switch (t) { case '/': return '\\'; case '\\': return '/'; case 's': return 'z'; case 'z': return 's'; }
        return t;
    }
    // 把 cnt 个同类地形按对称群放下去（除不尽时最后几个放在不动点或随便放）
    void place(Level& L, char kind, int cnt) {
        for (int tries = 0; cnt > 0 && tries < 400; tries++) {
            int c = R(sp.w * sp.h); set<int> orb; for (int k = 0; k < order(); k++) orb.insert(image(c, k));
            if ((int)orb.size() > cnt && tries < 300) continue;
            bool ok = true; for (int q : orb) if (L.t[q] != '.') ok = false;
            if (!ok) continue;
            char base = kind == 'M' ? (R(2) ? '/' : '\\') : kind == 'S' ? (R(2) ? 's' : 'z') : kind;
            for (int k = 0; k < order() && cnt > 0; k++) { int q = image(c, k); if (L.t[q] == '.') { L.t[q] = mirrored(base, k); cnt--; } }
        }
    }
    void terrain(Level& L) {
        L.t.assign(sp.w * sp.h, '.'); op = sp.op >= 0 ? sp.op : R(sp.w == sp.h ? 4 : 2);
        if (!sp.tmpl.t.empty()) L.t = sp.tmpl.t;
        for (auto& a : L.a) L.t[a.pos] = 'A';   // 先占住骨架里箭的位置
        place(L, 'S', sp.sw); place(L, 'M', sp.mir); place(L, 'o', sp.portal); place(L, 'x', sp.crack); place(L, '#', sp.rock);
        for (char& c : L.t) if (c == 'A') c = '.';
    }
    int freeCell(const Level& L) {
        for (int i = 0; i < 300; i++) { int c = R(sp.w * sp.h); if (L.t[c] != '.') continue; bool ok = true; for (auto& a : L.a) if (a.pos == c) ok = false; if (ok) return c; }
        return -1;
    }
    Level fresh() {
        Level L; L.w = sp.w; L.h = sp.h; L.turns = sp.turns; L.a = sp.tmpl.a; nfix = L.a.size(); terrain(L);
        for (int i = nfix; i < sp.n; i++) { int c = freeCell(L); if (c < 0) break; Arrow a{c, R(4), 0, 0, 0, 0};
            L.a.push_back(a); }
        int n = L.a.size(), k = nfix;
        for (int i = 0; i < sp.twin * 2 && k < n; i++, k++) L.a[k].link = i / 2 + 1;
        for (int i = 0; i < sp.step && k < n; i++, k++) L.a[k].step = 1 + R(3);
        for (int i = 0; i < sp.spin && k < n; i++, k++) L.a[k].spin = 1;
        for (int i = 0; i < sp.lock && k < n; i++, k++) L.a[k].lock = 1 + R(n - 1);
        L.prep(); return L;
    }
    Level mutate(Level L) {
        int m = 1 + (U() < .35);
        while (m--) {
            double u = U(); if ((int)L.a.size() <= nfix) break; int i = nfix + R(L.a.size() - nfix);
            if (sp.sym > 1 && U() < .3) {    // 往对称位上靠
                int keep = op; if (sp.op < 0) op = R(sp.w == sp.h ? 4 : 2);
                int c = image(L.a[R(L.a.size())].pos, 1 + R(order() - 1)); op = keep; bool ok = L.t[c] == '.'; for (auto& a : L.a) if (a.pos == c) ok = false; if (ok) L.a[i].pos = c; continue; }
            if (u < .40) { int c = freeCell(L); if (c >= 0) L.a[i].pos = c; }
            else if (u < .62) L.a[i].dir = R(4);
            else if (u < .70) { int x = L.a[i].pos % L.w + DX[L.a[i].dir], y = L.a[i].pos / L.w + DY[L.a[i].dir]; int c = y * L.w + x; bool ok = x >= 0 && y >= 0 && x < L.w && y < L.h && L.t[c] == '.'; for (auto& a : L.a) if (ok && a.pos == c) ok = false; if (ok) L.a[i].pos = c; }
            else if (u < .78) { if (L.a[i].step) L.a[i].step = 1 + R(3); else if (L.a[i].lock) L.a[i].lock = 1 + R(L.a.size() - 1); }
            else if (u < .84) { if (L.a.size() > 4 && (int)L.a.size() > sp.n - 2 && !L.a[i].link && !L.a[i].step && !L.a[i].spin) L.a.erase(L.a.begin() + i); }
            else if (u < .90) { int c = freeCell(L); if (c >= 0 && (int)L.a.size() < min(MAXA, sp.n + 1)) L.a.push_back({c, R(4), 0, 0, 0, 0}); }
            else {  // 换一组地形
                vector<char> keep = L.t; string kinds; auto fixed = [&](int q) { return !sp.tmpl.t.empty() && sp.tmpl.t[q] != '.'; };
                for (int q = 0; q < (int)L.t.size(); q++) if (L.t[q] != '.' && !fixed(q)) kinds += L.t[q];
                if (kinds.empty()) continue;
                char k = kinds[R(kinds.size())]; string fam = (k == '/' || k == '\\') ? "/\\" : (k == 's' || k == 'z') ? "sz" : string(1, k);
                int cnt = 0; for (int q = 0; q < (int)L.t.size(); q++) if (fam.find(L.t[q]) != string::npos && !fixed(q)) L.t[q] = '.', cnt++;
                for (auto& a : L.a) L.t[a.pos] = 'A';
                place(L, fam == "/\\" ? 'M' : fam == "sz" ? 'S' : k, cnt);
                for (auto& a : L.a) L.t[a.pos] = '.';
                int now = 0; for (int q = 0; q < (int)L.t.size(); q++) if (fam.find(L.t[q]) != string::npos && !fixed(q)) now++;
                if (now != cnt) L.t = keep;
            }
        }
        L.prep(); return L;
    }
    // 箭的摆位有多接近对称
    double beauty(const Level& L) {
        set<int> occ; for (auto& a : L.a) occ.insert(a.pos); double best = 0; int keep = op;
        for (int o = 0; o < (sp.w == sp.h ? 4 : 2); o++) { op = o; int hit = 0; for (int c : occ) { bool ok = true; for (int k = 1; k < order(); k++) if (!occ.count(image(c, k))) ok = false; hit += ok; } if (sp.op < 0 || o == sp.op) best = max(best, hit / (double)occ.size()); }
        op = keep; return best;
    }
    int deadEnds(const Level& L) {      // 墙全拆光也飞不出去的箭
        Level M = L; for (char& c : M.t) if (c == 'x') c = '.'; M.prep(); Engine g(M); St s = g.start(); int k = 0;
        for (int i = 0; i < g.n; i++) k += g.trace(s, i).r == ROCKB; return k;
    }
    double score(const Level& L, Report& r) {
        r = evaluate(L, sp, false);
        if (r.big) return -60;
        if (!r.ok) return -50 + 30.0 * r.maxgone / L.a.size();
        double s = 0;
        // 念头要绑得住，但随便走走就能过的不算数
        for (auto& kv : r.share) s += (kv.second == 0 ? 14 : 8 * (1 - kv.second)) * min(1.0, r.depth / 3.0);
        s -= 2.0 * max(0, r.depth - sp.dmax);
        s += 1.6 * min(r.depth, sp.depth) + min(6.0, -2.0 * log10(max(1e-6, r.p0)));
        s += sp.sym * 2.0 * beauty(L) + 1.2 * r.tight;
        s -= .5 * abs((int)L.a.size() - sp.n);
        // 点名要的锁、旋转、步数箭不许被删光
        int lk = 0, sn = 0, st = 0; for (auto& a : L.a) lk += a.lock > 0, sn += a.spin > 0, st += a.step > 0;
        s -= 4.0 * (max(0, sp.lock - lk) + max(0, sp.spin - sn) + max(0, sp.step - st));
        if (sp.quota) { int d = abs(deadEnds(L) - sp.crack); s += d ? -2.5 * d : 6; }
        if (sp.knots && L.turns) s += r.okturns == 1 ? 6 : -r.okturns * .6;
        return s;
    }
};

static string json(const Level& L) {
    string s = "{\"w\":" + to_string(L.w) + ",\"h\":" + to_string(L.h) + ",\"rows\":[";
    for (int y = 0; y < L.h; y++) { s += y ? ",\"" : "\""; for (int x = 0; x < L.w; x++) { char c = L.t[y * L.w + x]; if (c == '\\') s += "\\\\"; else s += c; } s += "\""; }
    s += "],\"arrows\":["; vector<Arrow> v = L.a; bool f = true;
    for (auto& a : v) { char b[96]; snprintf(b, 96, "%s[%d,%d,%d,%d,%d,%d,%d]", f ? "" : ",", a.pos % L.w, a.pos / L.w, a.dir, a.step, a.lock, a.spin, a.link); s += b; f = false; }
    s += "]"; if (L.turns) s += ",\"turns\":" + to_string(L.turns); return s + "}";
}

// 纯数字格式："w h 箭数 拨转数"，h 行地形，再每支箭一行 "列 行 方向 步 锁 旋 双生"
static bool readLevel(FILE* f, Level& L) {
    int n; char b[64]; L = Level(); if (fscanf(f, "%d %d %d %d", &L.w, &L.h, &n, &L.turns) != 4) return false;
    for (int y = 0; y < L.h; y++) { if (fscanf(f, "%63s", b) != 1) return false; L.t.insert(L.t.end(), b, b + L.w); }
    for (int i = 0; i < n; i++) { Arrow a; int x, y; if (fscanf(f, "%d %d %d %d %d %d %d", &x, &y, &a.dir, &a.step, &a.lock, &a.spin, &a.link) != 7) return false; a.pos = y * L.w + x; L.a.push_back(a); }
    L.prep(); return true;
}

int main(int argc, char** argv) {
    Spec sp; map<string, int*> opt = {{"w", &sp.w}, {"h", &sp.h}, {"n", &sp.n}, {"sw", &sp.sw}, {"mir", &sp.mir}, {"rock", &sp.rock}, {"crack", &sp.crack}, {"portal", &sp.portal}, {"step", &sp.step}, {"lock", &sp.lock}, {"spin", &sp.spin}, {"twin", &sp.twin}, {"turns", &sp.turns}, {"depth", &sp.depth}, {"op", &sp.op}, {"dmax", &sp.dmax}, {"cap", &sp.cap}, {"sec", &sp.sec}, {"seed", &sp.seed}, {"quota", &sp.quota}, {"knots", &sp.knots}, {"top", &sp.top}};
    int checkOnly = 0; opt["check"] = &checkOnly;
    for (int i = 1; i + 1 < argc; i += 2) { string k = argv[i] + 2; if (k == "need") { string v = argv[i + 1]; size_t p = 0; while (p != string::npos) { size_t q = v.find('+', p); sp.need.push_back(NAMES.at(v.substr(p, q == string::npos ? q : q - p))); p = q == string::npos ? q : q + 1; } } else if (k == "sym") sp.sym = atof(argv[i + 1]); else if (k == "tmpl") { FILE* f = fopen(argv[i + 1], "r"); if (!f || !readLevel(f, sp.tmpl)) { fprintf(stderr, "骨架读不出来\n"); return 2; } sp.w = sp.tmpl.w; sp.h = sp.tmpl.h; sp.turns = sp.tmpl.turns; } else if (opt.count(k)) *opt[k] = atoi(argv[i + 1]); else { fprintf(stderr, "未知参数 %s\n", k.c_str()); return 2; } }
    if (checkOnly) {   // 从标准输入读关卡，打印分析，用来和 Python 内核对照
        Level L; while (readLevel(stdin, L)) { Spec q; for (auto& k : NAMES) q.need.push_back(k.second); Report r = evaluate(L, q, true); printf("%d %d %.4f %d", r.ok, r.states, r.p0, r.depth); for (auto& k : NAMES) printf(" %s", r.ok && r.share[k.second] == 0 ? k.first.c_str() : "-"); printf("\n"); fflush(stdout); } return 0; }
    Maker mk; mk.sp = sp; mk.rng.seed(sp.seed * 7919 + 13);
    auto t0 = chrono::steady_clock::now(); auto now = [&] { return chrono::duration<double>(chrono::steady_clock::now() - t0).count(); };
    vector<tuple<double, string, Level, Report>> pool; set<string> seen;
    while (now() < sp.sec) {
        Report r; Level cur = mk.fresh(); double s = mk.score(cur, r); Level best = cur; double bs = s; Report br = r; double b0 = now(), len = max(4.0, sp.sec / 6.0); int stale = 0;
        while (now() < sp.sec && now() - b0 < len && stale < 2500) {
            double T = 2.2 * (1 - (now() - b0) / len) + .05; Level c = mk.mutate(cur); Report q; double v = mk.score(c, q);
            if (v >= s || mk.U() < exp((v - s) / T)) { cur = c; s = v; if (v > bs + 1e-9) { best = c; bs = v; br = q; stale = 0; } }
            stale++;
        }
        // 剪掉凑数的
        for (bool again = true; again;) { again = false;
            for (size_t i = mk.nfix; i < best.a.size(); i++) { if (best.a[i].link || best.a.size() <= 4) continue; Level c = best; c.a.erase(c.a.begin() + i); c.prep(); Report q; double v = mk.score(c, q); if (v >= bs - .2) { best = c; bs = v; br = q; again = true; break; } }
            for (int i = 0; !again && i < sp.w * sp.h; i++) if (strchr("#/\\xsz", best.t[i]) && best.t[i] && (sp.tmpl.t.empty() || sp.tmpl.t[i] == '.')) { Level c = best; c.t[i] = '.'; c.prep(); Report q; double v = mk.score(c, q); if (v >= bs - .05) { best = c; bs = v; br = q; again = true; } }
        }
        if (br.ok) { string j = json(best); if (seen.insert(j).second) pool.push_back({bs, j, best, br}); }
    }
    sort(pool.begin(), pool.end(), [](auto& a, auto& b) { return get<0>(a) > get<0>(b); });
    for (int i = 0; i < (int)pool.size() && i < sp.top; i++) {
        auto& [s, j, L, r] = pool[i]; string sol = "["; for (size_t k = 0; k < r.sol.size(); k++) { char b[32]; snprintf(b, 32, "%s[%d,%d%s]", k ? "," : "", r.sol[k].first % L.w, r.sol[k].first / L.w, r.sol[k].second ? ",1" : ""); sol += b; }
        double bound = 1; for (auto& kv : r.share) if (kv.second != 0) bound = 0;
        printf("[%.2f,%s,{\"arrows\":%d,\"sol_len\":%d,\"random\":%.4f,\"tight\":%.2f,\"depth\":%d,\"bound\":%d,\"choice\":%.1f,\"bots\":0},%s]]\n", s, j.c_str(), (int)L.a.size(), r.solmoves, r.p0, r.tight, r.depth, (int)bound, r.choice, sol.c_str());
    }
}
