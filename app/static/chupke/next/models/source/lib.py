"""Mesh helpers for bake.py. Units are metres, y up, people face +z."""
import json, numpy as np
rng = np.random.default_rng(7)
def load(src):
    V, G, g = [], {}, None
    for l in open(src + '/base.obj'):
        if l.startswith('v '): V.append([float(x) for x in l.split()[1:4]])
        elif l.startswith('g '): g = l.split()[1]
        elif l.startswith('f '): G.setdefault(g, []).append([int(a.split('/')[0]) - 1 for a in l.split()[1:]])
    return np.array(V), {k: np.array(f) for k, f in G.items()}
def smooth(a, b, x):
    t = np.clip((np.asarray(x, float) - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)
def unit(v): v = np.asarray(v, float); return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-12)
def hexc(h): return np.array([int(h[i:i + 2], 16) for i in (1, 3, 5)]) / 255.
def tris(F): F = np.asarray(F); return F if F.shape[1] == 3 else np.concatenate([F[:, [0, 1, 2]], F[:, [0, 2, 3]]])
def normals(V, F):
    T = tris(F); n = np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]]); N = np.zeros_like(V)
    for k in range(3): np.add.at(N, T[:, k], n)
    return unit(N)
def compact(F, *arr):
    u, inv = np.unique(F, return_inverse=True); return inv.reshape(F.shape), *[a[u] for a in arr], u
def edges(F): return np.unique(np.sort(np.concatenate([F[:, [i, (i + 1) % F.shape[1]]] for i in range(F.shape[1])]), 1), axis=0)
def laplace(V, F, k, amt=.5, mask=None, inflate=False):
    E = edges(F); V = V.copy(); n = np.zeros(len(V)); np.add.at(n, E[:, 0], 1); np.add.at(n, E[:, 1], 1)
    m = np.ones(len(V)) if mask is None else mask
    for i in range(k):
        for a in ((amt, -amt * 1.03) if inflate else (amt,)):
            s = np.zeros_like(V); np.add.at(s, E[:, 0], V[E[:, 1]]); np.add.at(s, E[:, 1], V[E[:, 0]])
            V += (a * m * (n > 0))[:, None] * (s / np.maximum(n, 1)[:, None] - V)
    return V
def subdiv(F, *arr):
    """One linear subdivision of quads; every array is averaged the same way."""
    E = edges(F); key = {tuple(e): i for i, e in enumerate(E)}; n = len(arr[0]); ne = len(E)
    out = [np.concatenate([a, (a[E[:, 0]] + a[E[:, 1]]) / 2, a[F].mean(1)]) for a in arr]; Q = []
    for fi, f in enumerate(F):
        e = [n + key[tuple(sorted((f[i], f[(i + 1) % 4])))] for i in range(4)]
        Q += [[f[i], e[i], n + ne + fi, e[i - 1]] for i in range(4)]
    return np.array(Q), *out
def grid(nu, nv, wrap):
    """Quads of a grid stored row by row (nv rows of nu points)."""
    a = np.arange(nu if wrap else nu - 1); b = (a + 1) % nu
    return np.concatenate([np.stack([j * nu + a, j * nu + b, (j + 1) * nu + b, (j + 1) * nu + a], 1) for j in range(nv - 1)])
def radial(p, q, n, sm=3, pct=100):
    """Outline of a 2D cloud as radius per angle (angle 0 along p, towards q)."""
    a = (np.arctan2(q, p) / (2 * np.pi) * n).round().astype(int) % n; r = np.hypot(p, q); o = np.full(n, np.nan)
    for i in range(n):
        s = r[a == i]
        if len(s): o[i] = np.percentile(s, pct)
    ok = np.where(~np.isnan(o))[0]; o = np.interp(np.arange(n), np.concatenate([ok - n, ok, ok + n]), np.tile(o[ok], 3))
    for _ in range(sm): o = (np.roll(o, 1) + 2 * o + np.roll(o, -1)) / 4
    return o
def frames(P, closed=False):
    P = np.asarray(P, float)
    T = unit(np.roll(P, -1, 0) - np.roll(P, 1, 0) if closed else np.gradient(P, axis=0))
    return T
def spline(pts, n):
    p = np.asarray(pts, float); p = np.vstack([2 * p[0] - p[1], p, 2 * p[-1] - p[-2]]); m = len(p) - 3
    t = np.linspace(0, m - 1e-9, n); i = t.astype(int); u = (t - i)[:, None]; a, b, c, d = p[i], p[i + 1], p[i + 2], p[i + 3]
    return .5 * (2 * b + (c - a) * u + (2 * a - 5 * b + 4 * c - d) * u ** 2 + (3 * b - a - 3 * c + d) * u ** 3)
def sweep(P, up, ra, rb, ns=10, closed=False, shape=None, twist=0, caps=True):
    """Tube along P. ra: half width across (T x up), rb: half thickness along up; both may vary."""
    P = np.asarray(P, float); n = len(P); T = frames(P, closed); up = np.broadcast_to(np.asarray(up, float), P.shape)
    B = unit(np.cross(T, up)); U = np.cross(B, T); ra = np.broadcast_to(ra, n); rb = np.broadcast_to(rb, n)
    a = np.arange(ns) / ns * 2 * np.pi; V = []
    for i in range(n):
        tw = twist * i / n * 2 * np.pi; k = 1 if shape is None else shape(a + tw, i / n)
        V.append(P[i] + np.outer(np.cos(a) * ra[i] * k, B[i]) + np.outer(np.sin(a) * rb[i] * k, U[i]))
    V = np.concatenate(V); F = grid(ns, n, True)
    if closed: k = np.arange(ns); F = np.concatenate([F, np.stack([(n - 1) * ns + k, (n - 1) * ns + (k + 1) % ns, (k + 1) % ns, k], 1)])
    uv = np.stack([np.tile(a / (2 * np.pi), n), np.repeat(np.arange(n) / n, ns)], 1)
    if not closed and caps:
        V = np.vstack([V, P[0], P[-1]]); uv = np.vstack([uv, [.5, 0], [.5, 1]]); k = np.arange(ns); c = np.full(ns, n * ns)
        F = np.concatenate([F, np.stack([c, (k + 1) % ns, k, k], 1), np.stack([c + 1, (n - 1) * ns + k, (n - 1) * ns + (k + 1) % ns, (n - 1) * ns + (k + 1) % ns], 1)])
    return V, F, uv
def ball(c, r, nu=14, nv=9, axis=None):
    a = np.arange(nu) / nu * 2 * np.pi; b = np.linspace(0, np.pi, nv)
    V = np.concatenate([np.stack([np.sin(t) * np.sin(a), np.full(nu, np.cos(t)), np.sin(t) * np.cos(a)], 1) for t in b]) * np.broadcast_to(r, 3)
    if axis is not None:
        y = unit(axis); x = unit(np.cross([0, 0, 1.] if abs(y[2]) < .9 else [1., 0, 0], y)); V = V @ np.stack([x, y, np.cross(x, y)])
    F = grid(nu, nv, True)[:, ::-1]; return V + c, F, np.stack([np.tile(a / 6.2832, nv), np.repeat(b / np.pi, nu)], 1)
def simplify(V, F, N, C, share, keep=None):
    """Quadric edge collapse onto existing vertices, so weights, colours and morphs stay exact. Open edges are left alone. keep: extra cost per vertex."""
    import heapq
    goal = int(len(F) * share); _, w = np.unique(V.round(6), axis=0, return_inverse=True); w = w.reshape(-1)
    E = np.sort(np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]), 1); e, c = np.unique(E, axis=0, return_counts=True); lock = np.zeros(len(V), bool); lock[e[c != 2].reshape(-1)] = True
    lock |= np.bincount(w)[w] > 1
    n = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]]); ar = np.linalg.norm(n, axis=1); n = n / np.maximum(ar, 1e-14)[:, None]; pl = np.concatenate([n, -(n * V[F[:, 0]]).sum(1)[:, None]], 1); q = np.einsum('ij,ik->ijk', pl, pl) * ar[:, None, None]; Q = np.zeros((len(V), 4, 4))
    for k in range(3): np.add.at(Q, F[:, k], q)
    H = np.concatenate([V, np.ones((len(V), 1))], 1); keep = np.ones(len(V)) if keep is None else keep; P = V.tolist(); NL = N.tolist(); CL = C.tolist()
    fs = [set() for _ in V]; T = [list(map(int, f)) for f in F]; live = [True] * len(T); ver = [0] * len(V); left = len(T)
    for i, f in enumerate(T):
        for v in f: fs[v].add(i)
    def cost(a, b):                                                                    # a moves onto b
        h = H[b]; d = float(h @ (Q[a] + Q[b]) @ h); l = sum((x - y) ** 2 for x, y in zip(P[a], P[b])); nd = 1 - sum(x * y for x, y in zip(NL[a], NL[b])); cd = sum((x - y) ** 2 for x, y in zip(CL[a], CL[b]))
        return (d + l * l * .02 + l * l * nd * .5 + l * l * cd * 6) * keep[a]
    heap = []
    def push(a, b):
        if not lock[a]: heapq.heappush(heap, (cost(a, b), a, b, ver[a], ver[b]))
    for a, b in e.tolist(): push(a, b); push(b, a)
    sub = lambda a, b: (a[0] - b[0], a[1] - b[1], a[2] - b[2]); cr = lambda a, b: (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])
    while left > goal and heap:
        _, a, b, va, vb = heapq.heappop(heap)
        if ver[a] != va or ver[b] != vb: continue
        both = fs[a] & fs[b]
        na = {v for i in fs[a] for v in T[i]}; nb = {v for i in fs[b] for v in T[i]}
        if len(both) != 2 or len(na & nb) != 4: continue
        bad = False
        for i in fs[a] - both:
            x, y, z = (P[v] for v in T[i]); o = cr(sub(y, x), sub(z, x)); x, y, z = (P[b if v == a else v] for v in T[i]); m = cr(sub(y, x), sub(z, x)); d = sum(p * q_ for p, q_ in zip(o, m)); lo = sum(p * p for p in o) ** .5; lm = sum(p * p for p in m) ** .5
            if d < .35 * lo * lm or lm < 1e-10: bad = True; break
        if bad: continue
        for i in both:
            live[i] = False; left -= 1
            for v in T[i]: fs[v].discard(i)
        for i in list(fs[a]): T[i] = [b if v == a else v for v in T[i]]; fs[b].add(i)
        fs[a] = set(); ver[a] = -1; Q[b] += Q[a]; ver[b] += 1
        for v in {v for i in fs[b] for v in T[i]} - {b}: push(v, b); push(b, v)
    return np.array([t for t, l in zip(T, live) if l])
