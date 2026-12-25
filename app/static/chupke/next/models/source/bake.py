"""Bakes the three Chupke people from MakeHuman's CC0 base mesh, targets, rig and weights.
usage: python -I bake.py <makehuman-files> <out-dir>   (see LICENSES.txt for the sources)"""
import sys, os, json, struct, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lib import *
SRC, OUT = sys.argv[1:3]
BASE, GROUPS = load(SRC)
RIG = json.load(open(SRC + '/default.mhskel')); WEI = json.load(open(SRC + '/default_weights.mhw'))['weights']
NV = len(BASE); _t = {}
def target(p):
    if p not in _t:
        d = np.zeros((NV, 3))
        for l in open(f'{SRC}/t/{p}.target'):
            if l.strip() and l[0] != '#': a = l.split(); d[int(a[0])] = [float(x) for x in a[1:4]]
        _t[p] = d
    return _t[p]
pair = lambda n, k: {n.replace('*', s): k for s in 'lr'}

SIDES = 'LR'
BONES = ['hips', 'spine', 'chest', 'neck', 'head'] + [b + s for s in SIDES for b in
    ('eye', 'clav', 'arm', 'fore', 'twist', 'hand', 'fing', 'tips', 'thumb', 'thigh', 'shin', 'foot', 'toe', 'hemF', 'hemB')]
PARENT = dict(hips=None, spine='hips', chest='spine', neck='chest', head='neck')
for s in SIDES: PARENT.update({b + s: p + ('' if p in ('hips', 'chest', 'head') else s) for b, p in dict(eye='head', clav='chest', arm='clav', fore='arm', twist='fore', hand='fore', fing='hand', tips='fing', thumb='hand', thigh='hips', shin='thigh', foot='shin', toe='foot', hemF='hips', hemB='hips').items()})
def rig_map(n):
    s = n[-1] if n[-2:] in ('.L', '.R') else ''; b = n[:-2] if s else n
    if b in ('root', 'pelvis'): return [('hips', 1)]
    if b == 'spine05': return [('hips', .55), ('spine', .45)]
    if b in ('spine04', 'spine03'): return [('spine', 1)]
    if b in ('spine02', 'spine01', 'breast'): return [('chest', 1)]
    if b in ('neck01', 'neck02'): return [('neck', 1)]
    for k, v in dict(clavicle='clav', shoulder01='clav', upperarm='arm', lowerarm01='fore', lowerarm02='twist', wrist='hand', metacarpal='hand', upperleg='thigh', lowerleg='shin', foot='foot', toe='toe').items():
        if b.startswith(k): return [(v + s, 1)]
    if b.startswith('finger1'): return [('thumb' + s, 1)]
    if b.startswith('finger'): return [(('fing' if b.endswith('-1') else 'tips') + s, 1)]
    return [('head', 1)]
W0 = np.zeros((NV, len(BONES)))
for n, l in WEI.items():
    for b, k in rig_map(n):
        for i, w in l: W0[i, BONES.index(b)] += w * k
W0 /= np.maximum(W0.sum(1, keepdims=True), 1e-9)
ix = lambda *names: [BONES.index(n + s) if n + s in BONES else BONES.index(n) for n in names for s in (SIDES if n + 'L' in BONES else ' ')]
MORPHS = dict(blink=['eye-left-closure', 'eye-right-closure'], wide=['eye-left-opened-up', 'eye-right-opened-up'], up=['eyebrows-left-up', 'eyebrows-right-up'],
    down=['eyebrows-left-down', 'eyebrows-right-down'], sad=['eyebrows-left-inner-up', 'eyebrows-right-inner-up'], open=['mouth-open'], smile=['mouth-corner-puller'], purse=['mouth-pursing'])

class Person:
    def __init__(s, name, height, race, body, face, head=1.2, hand=1.12, colors=None):
        V = BASE.copy(); s.name = name; s.c = colors
        for d in (race, body): 
            for p, k in d.items(): V += target('macrodetails/' + p) * k
        for p, k in face.items(): V += target(p) * k
        jo = lambda b, end='head': V[RIG['joints'][RIG['bones'][b][end]]].mean(0)
        body_v = np.unique(GROUPS['body']); k = height / (V[body_v, 1].max() - V[body_v, 1].min()); y0 = V[body_v, 1].min()
        def grow(piv, amt, w): V[:] = piv + (V - piv) * (1 + (amt - 1) * w[:, None])
        hw = np.clip(W0[:, ix('head', 'eye')].sum(1) + .5 * W0[:, ix('neck')].sum(1), 0, 1); piv = jo('head'); grow(piv, head, hw)
        s.dm = k * (1 + (head - 1) * hw)[:, None]           # target deltas -> metres, per vertex
        for q in SIDES:
            w = W0[:, [BONES.index(b + q) for b in ('hand', 'fing', 'tips', 'thumb')]].sum(1); grow(jo('wrist.' + q), hand, w)
        fix = lambda p: (np.asarray(p) - [0, y0, 0]) * k
        J = {'hips': (jo('upperleg01.L') + jo('upperleg01.R')) / 2, 'spine': jo('spine04'), 'chest': jo('spine02'), 'neck': jo('neck01'), 'head': jo('head')}
        for q in SIDES:
            f = lambda n: np.mean([jo(f'finger{i}-{n}.{q}') for i in (2, 3, 4, 5)], 0); d = '.' + q
            J.update({'clav' + q: jo('clavicle' + d), 'arm' + q: jo('upperarm01' + d), 'fore' + q: jo('lowerarm01' + d), 'twist' + q: jo('lowerarm02' + d), 'hand' + q: jo('wrist' + d), 'fing' + q: f(1), 'tips' + q: f(2),
                'thumb' + q: jo('finger1-1' + d), 'thigh' + q: jo('upperleg01' + d), 'shin' + q: jo('lowerleg01' + d), 'foot' + q: jo('foot' + d), 'toe' + q: jo('toe3-1' + d), 'eye' + q: V[np.unique(GROUPS[f'helper-{q.lower()}-eye'])].mean(0)})
            J['_tip' + q] = f(3); J['_f1' + q] = jo('finger2-1' + d); J['_f5' + q] = jo('finger5-1' + d)
        s.J = J = {n: fix(p) for n, p in J.items()}; s.V = V = fix(V); s.k = k
        for q in SIDES:
            J['hemF' + q] = J['hemB' + q] = J['thigh' + q]
        # Bind frames: the A-pose as seen from "arms straight down, facing +z".
        s.R = {b: np.eye(3) for b in BONES}
        for q, sx in zip(SIDES, (1, -1)):
            u = unit(J['fore' + q] - J['arm' + q]); f = unit(J['hand' + q] - J['fore' + q]); h = unit(J['fing' + q] - J['hand' + q])
            z = unit(f - f.dot(u) * u); x = np.cross(-u, z); s.R['arm' + q] = np.stack([x, -u, z], 1)
            z2 = np.cross(x, -f); s.R['fore' + q] = np.stack([x, -f, z2], 1)
            t = J['_f1' + q] - J['_f5' + q]; z = unit(t - t.dot(h) * h); s.R['hand' + q] = s.R['fing' + q] = s.R['tips' + q] = s.R['thumb' + q] = np.stack([np.cross(-h, z), -h, z], 1)
            # half of the forearm-to-hand twist sits in the twist bone
            H = s.R['fore' + q].T @ s.R['hand' + q]; ang = np.arctan2(H[0, 2] - H[2, 0], H[0, 0] + H[2, 2]); print(name, q, 'wrist twist', round(np.degrees(ang)))
            s.R['twist' + q] = s.R['fore' + q]
            th = unit(J['shin' + q] - J['thigh' + q]); x = unit(np.cross(-th, [0, 0, 1.])); s.R['thigh' + q] = np.stack([x, -th, np.cross(x, -th)], 1)
            sh = unit(J['foot' + q] - J['shin' + q]); x = unit(np.cross(-sh, [0, 0, 1.])); s.R['shin' + q] = np.stack([x, -sh, np.cross(x, -sh)], 1)
        s.N = normals(V, GROUPS['body']); s.parts = []; s.tag = 0; s.share = .6; s.chains = []; s.bones = list(BONES); s.parent = dict(PARENT)
        s.morph = {m: sum(target('expression/units/caucasian/' + t) for t in l) * s.dm for m, l in MORPHS.items()}
        s.bw = lambda i, *n: s_w[i][:, ix(*n)].sum(1); s_w = W0
        E = s.E = (J['eyeL'] + J['eyeR']) / 2; s.hs = head * k / .1
        b = np.unique(GROUPS['body']); s.head_i = b[W0[b, BONES.index('head')] > .5]
        s.HF = tris(GROUPS['body'][np.isin(GROUPS['body'], s.head_i).all(1)])
        lip = lambda n: np.abs(target(f'mouth/mouth-{n}lip-volume-incr')).sum(1)
        s.lipU, s.lipL = lip('upper'), lip('lower'); s.mouth = (V * (s.lipU + s.lipL)[:, None]).sum(0) / (s.lipU + s.lipL).sum()
        front = s.head_i[(np.abs(V[s.head_i, 0]) < .012 * s.hs) & (V[s.head_i, 1] < E[1]) & (V[s.head_i, 1] > s.mouth[1])]; s.nose = V[front[V[front, 2].argmax()]]
        s.chinY = V[s.head_i[np.abs(V[s.head_i, 0]) < .01], 1].min(); s.crown = V[b, 1].max()
        print(name, 'eye', E.round(3), 'mouth', s.mouth.round(3), 'nose', s.nose.round(3), 'top', s.crown.round(3), 'head', J['head'].round(3), 'hips', J['hips'].round(3), 'shoulder', J['armL'].round(3))

    # ---- helpers -------------------------------------------------------------------------------------------------
    def add(s, V, F, color, mat, W=None, uv=None, morph=None, near=None, N=None, hard=None, wrap=0):
        """W: weights (n x bones), a bone name, or None to copy from the nearest body vertices."""
        V = np.asarray(V, float); F = np.asarray(F); n = len(V)
        if F.shape[1] == 3: F = np.concatenate([F, F[:, 2:]], 1)
        if isinstance(W, str): b = s.bones.index(W); W = np.zeros((n, len(s.bones))); W[:, b] = 1
        if W is None: W = s.near(V, near)
        if W.shape[1] < len(s.bones): W = np.pad(W, ((0, 0), (0, len(s.bones) - W.shape[1])))
        N = normals(V, F) if N is None else N
        color = hexc(color) if isinstance(color, str) else np.asarray(color, float); uv = np.zeros((n, 2)) if uv is None else np.asarray(uv, float)
        if wrap:                                             # patterns run on across the seam of a closed surface
            u4 = uv[F][:, :, 0]; low = (u4.max(1) - u4.min(1) > wrap / 2)[:, None] & (u4 < u4.max(1)[:, None] - wrap / 2)
            u, inv = np.unique(np.stack([F.reshape(-1), low.reshape(-1)], 1), axis=0, return_inverse=True); src = u[:, 0]; F = inv.reshape(F.shape)
            V, N, W, uv = V[src], N[src], W[src], uv[src] + np.stack([u[:, 1] * wrap, 0 * u[:, 1]], 1); n = len(V)
            if color.ndim == 2 and len(color) == len(low.reshape(-1)) // 4 and len(color) != u.max() + 1: pass
            elif color.ndim == 2: color = color[src]
            if morph: morph = {m: d[src] for m, d in morph.items()}
        mat = np.broadcast_to(mat, len(F)); fc = None
        if color.ndim == 1: color = np.tile(color, (n, 1))
        elif len(color) == len(F) and len(F) != n or hard: fc = color
        mo = {m: (morph[m] if morph and m in morph else np.zeros((n, 3))) for m in MORPHS}
        if fc is not None or len(np.unique(mat)) > 1:       # crisp borders: split vertices between differently painted faces
            key = np.unique(np.concatenate([(fc if fc is not None else np.zeros((len(F), 3))).round(4), mat[:, None]], 1), axis=0, return_inverse=True)[1].reshape(-1)
            u, inv = np.unique(np.stack([F.reshape(-1), np.repeat(key, 4)], 1), axis=0, return_inverse=True); src = u[:, 0]
            if fc is not None: c2 = np.zeros((len(u), 3)); c2[inv.reshape(-1)] = np.repeat(fc, 4, 0)
            else: c2 = color[src]
            F = inv.reshape(F.shape); V, N, W, uv, color = V[src], N[src], W[src], uv[src], c2; mo = {m: d[src] for m, d in mo.items()}
        vm = np.zeros(len(V)); vm[F.reshape(-1)] = np.repeat(mat, 4)
        T = tris(F); T = T[(T[:, 0] != T[:, 1]) & (T[:, 1] != T[:, 2]) & (T[:, 0] != T[:, 2])]
        s.parts.append(dict(V=V, F=T, N=N, W=W, C=color, M=vm, uv=uv, mo=mo, tag=s.tag))
    def near(s, V, pool=None, k=4, what=None):
        pool = np.unique(GROUPS['body']) if pool is None else pool; src = W0 if what is None else what; out = []
        for c in np.array_split(np.asarray(V), max(1, len(V) // 800)):
            d = ((c[:, None] - s.V[pool][None]) ** 2).sum(-1); i = np.argpartition(d, k, 1)[:, :k]; w = 1 / (np.take_along_axis(d, i, 1) + 1e-6); w /= w.sum(1, keepdims=True)
            out.append((src[pool[i]] * w[..., None]).sum(1))
        return np.concatenate(out)
    def face_morph(s, V, only=None):
        return {m: s.near(V, s.head_i, 4, s.morph[m]) for m in (only or MORPHS)}
    def surf(s, x, y):
        """Front of the face at (x, y)."""
        a, b, c = (s.V[s.HF[:, i]] for i in range(3)); d = (b[:, 0] - a[:, 0]) * (c[:, 1] - a[:, 1]) - (c[:, 0] - a[:, 0]) * (b[:, 1] - a[:, 1]); d = np.where(abs(d) < 1e-12, 1e-12, d)
        o = []
        for X, Y in zip(np.atleast_1d(x), np.atleast_1d(y)):
            u = ((X - a[:, 0]) * (c[:, 1] - a[:, 1]) - (c[:, 0] - a[:, 0]) * (Y - a[:, 1])) / d; v = ((b[:, 0] - a[:, 0]) * (Y - a[:, 1]) - (X - a[:, 0]) * (b[:, 1] - a[:, 1])) / d
            k = (u >= -1e-6) & (v >= -1e-6) & (u + v <= 1 + 1e-6); o.append((a[:, 2] + u * (b[:, 2] - a[:, 2]) + v * (c[:, 2] - a[:, 2]))[k].max() if k.any() else np.nan)
        return np.array(o)
    def on_face(s, x, y, off=0): return np.array([x, y, s.surf(x, y)[0] + off])
    def chain(s, name, parent, pts, **spring):
        """Bones hanging along pts (rest offsets straight from the points)."""
        names = []
        for i, p in enumerate(pts[:-1]):
            n = f'{name}{i + 1}'; s.bones.append(n); s.parent[n] = parent if i == 0 else names[-1]; s.J[n] = np.asarray(p, float); s.R[n] = np.eye(3); names.append(n)
        s.chains.append(dict(bones=names, end=(np.asarray(pts[-1]) - pts[-2]).round(4).tolist(), **spring)); return names
    def chain_w(s, names, t, root=None, blend=0.0):
        """Weights along a chain; t 0..1 from first to last point. blend: share of root at the top."""
        t = np.clip(t, 0, .9999) * len(names); W = np.zeros((len(t), len(s.bones))); i = t.astype(int); f = t - i
        lo = np.clip(np.where(f < .5, i - 1, i), 0, None); hi = np.clip(np.where(f < .5, i, i + 1), None, len(names) - 1); a = np.where(f < .5, f + .5, f - .5)
        b = np.array([s.bones.index(n) for n in names]); r = np.arange(len(t)); W[r, b[lo]] += 1 - a; W[r, b[hi]] += a
        if root is not None:
            k = 1 - smooth(0, max(blend, 1e-3), t / len(names)); W = W * (1 - k[:, None]); W[:, s.bones.index(root)] += k
        return W

    # ---- body ----------------------------------------------------------------------------------------------------
    def body(s, sleeve, neck_drop=.05, beard=0, blush=.25, lip=None, kohl=0):
        V, c, hs = s.V, s.c, s.hs; B = GROUPS['body']; w = lambda *n: W0[:, ix(*n)].sum(1)
        s.arm_t = np.full(NV, -1.)
        for q in SIDES:
            m = w('arm', 'fore', 'twist', 'hand', 'fing', 'tips', 'thumb') > .3; m &= (V[:, 0] > 0) == (q == 'L'); a, b, d = (s.J[n + q] for n in ('arm', 'fore', 'hand'))
            t1 = (V - a) @ unit(b - a) / np.linalg.norm(b - a); t2 = (V - b) @ unit(d - b) / np.linalg.norm(d - b); s.arm_t = np.where(m, np.where(t1 < 1, t1, 1 + np.maximum(t2, 0)), s.arm_t)
        keep = (w('head', 'neck') > .4) & (V[:, 1] > s.J['neck'][1] - neck_drop) | (s.arm_t > sleeve - .12) | (V[:, 1] > s.J['neck'][1] - neck_drop) & (np.abs(V[:, 0]) < .1)
        hc = np.array([0, s.E[1], s.J['head'][2] + .01]); hd = (V - hc) / hs; haz = np.degrees(np.arctan2(np.abs(hd[:, 0]), hd[:, 2])); under = (hd[:, 1] - np.interp(haz, *zip(*HAIRLINE)) > .022) & (W0[:, BONES.index('head')] > .5); keep &= ~under
        F = B[keep[B].all(1)]
        skin = hexc(c['skin']); C = np.tile(skin, (NV, 1)); E = s.E; P = V
        def spot(p, r, col, k):
            d = np.linalg.norm((P - p) / np.asarray(r), axis=1); a = (k * np.exp(-d * d))[:, None]; C[:] = C * (1 - a) + hexc(col) * a
        rosy = c.get('rosy', '#b4543c')
        for sx in (1, -1):
            e = s.J['eyeL'] * [sx, 1, 1]
            spot(e + np.array([sx * .012, -.036, .012]) * hs, np.array([.021, .015, .03]) * hs, rosy, blush)                       # cheeks
            spot(e + np.array([0, -.014, .01]) * hs, np.array([.018, .006, .02]) * hs, '#5a2f26', .28)                             # under the eyes
            spot(e + np.array([0, .011, .01]) * hs, np.array([.021, .006, .02]) * hs, '#4a231c', .3 + kohl * .3)                    # lids
            spot(np.array([sx * .078 * hs, E[1] - .012, s.J['head'][2]]), np.array([.02, .035, .04]) * hs, rosy, .3)              # ears
        spot(s.nose, np.array([.014, .012, .02]) * hs, rosy, .3)
        spot([0, E[1] + .055 * hs, E[2]], np.array([.05, .022, .06]) * hs, c.get('light', '#f0bd8c'), .25)
        if beard:
            jaw = np.exp(-(((P[:, 1] - (s.mouth[1] - .012 * hs)) / (.03 * hs)) ** 2)) * smooth(-.02, .06, P[:, 2] - s.J['head'][2]) * (w('head') > .5)
            a = (beard * jaw)[:, None]; C = C * (1 - a) + hexc('#3b3130') * a
        lm = np.clip(np.maximum(s.lipU / s.lipU.max(), s.lipL / s.lipL.max()) * 2.4, 0, 1); lm = lm * (np.abs(P[:, 0]) < .034 * hs); a = (smooth(.15, .7, lm) * .8)[:, None]; C = C * (1 - a) + hexc(lip or '#9a4a3c') * a
        inside = (P[:, 2] < s.surf(0, s.mouth[1])[0] - .014 * hs) & (np.abs(P[:, 1] - s.mouth[1]) < .02 * hs) & (np.abs(P[:, 0]) < .026 * hs) & (P[:, 2] > s.J['head'][2] + .01); C[inside] = hexc('#4a1518')
        for q in SIDES:                                                                                                          # knuckles, nails, palms
            k = np.exp(-((np.linalg.norm(P - s.J['tips' + q], axis=1) / .02) ** 2))[:, None] * .16; C = C * (1 - k) + hexc('#7a3c2a') * k
        F2, V2, N2, W2, C2, u = compact(F, V, s.N, W0, C)
        s.add(V2, F2, C2, 0, W2, morph={m: d[u] for m, d in s.morph.items()}, N=N2, hard=False)
        for q in SIDES:
            l = q.lower(); g = np.unique(GROUPS[f'helper-{l}-eye']); r = (V[g, 1].max() - V[g, 1].min()) / 2 * 1.0; o = s.J['eye' + q]
            ring = np.radians([0, 9, 13, 14, 24, 30, 31.5, 36, 60, 90, 120]); nu = 20; a = np.arange(nu) / nu * 2 * np.pi
            X = np.concatenate([np.stack([np.sin(t) * np.cos(a), np.sin(t) * np.sin(a), np.full(nu, np.cos(t))], 1) for t in ring])
            col = ['#0b0605', '#0b0605', '#241008', c['iris'], c['iris'], '#2a1409', '#a89a90', '#f4ece4', '#efe0d6', '#d9b8ac', '#d9b8ac']; C3 = np.repeat([hexc(x) for x in col], nu, 0)
            s.add(o + X * r, grid(nu, len(ring), True), C3, 6, 'eye' + q, hard=False)
            h = o + unit([.30, .34, .9]) * r * 1.004; HV, HF, _ = ball(h, r * np.array([.13, .13, .03]), 8, 5); s.add(HV, HF, '#ffffff', 8, 'eye' + q)
            for i in (1, 2):
                f = GROUPS[f'helper-{l}-eyelashes-{i}']; f, v3, w3, u3 = compact(f, V, W0); s.add(v3, f, '#120a0a', 5, 'head', morph={m: d[u3] for m, d in s.morph.items()})
        for t in ('upper', 'lower'):
            f, v3, w3, u3 = compact(GROUPS[f'helper-{t}-teeth'], V, W0); v3 = (v3 - s.mouth) * [.80, .8, .9] + s.mouth - [0, 0, .0135 * hs]; s.add(v3, f, '#efe6d8', 6, 'head', morph={m: d[u3] for m, d in s.morph.items()})
    def brows(s, y=.021, thick=.0042, arch=.006, w=(.010, .036), slant=0, col='#17100e'):
        hs = s.hs; e = s.J['eyeL']
        for sx in (1, -1):
            t = np.linspace(0, 1, 11); x = (w[0] + (w[1] - w[0]) * t) * hs + (e[0] - .0225 * hs); yy = e[1] + (y + arch * np.sin(np.minimum(1, t * 1.25) * np.pi * .75) - .004 * t ** 3 + slant * (t - .5)) * hs
            P = np.stack([x * sx, yy, s.surf(x * sx, yy) + .0005], 1); V, F, _ = sweep(P, [0, .3, 1], thick * .7 * hs * (1 - t ** 3 * .8), thick * hs * (1.05 - t ** 2 * .8) * smooth(-.25, .15, t), 8)
            s.add(V, F if sx > 0 else F[:, ::-1], col, 5, 'head', morph=s.face_morph(V))
    def scalp(s, line, thick=.012, col='#17100f', bump=None):
        """Hair as a shell that sinks into the skin along the hairline. line: (azimuth degrees, height above the eyes)."""
        V, hs = s.V, s.hs; C = np.array([0, s.E[1], s.J['head'][2] + .01]); d = (V - C) / hs; az = np.degrees(np.arctan2(np.abs(d[:, 0]), d[:, 2])); h = d[:, 1] - np.interp(az, *zip(*line))
        ok = np.zeros(NV, bool); ok[s.head_i] = True; ok &= (h > -.012); F = GROUPS['body'][ok[GROUPS['body']].all(1)]
        F, v, n, h, u = compact(F, V, s.N, h); F, v, n, h = subdiv(F, v, n, h); n = unit(laplace(n, F, 3)); az = np.arctan2(v[:, 0], v[:, 2] - C[2])
        o = (smooth(-.002, .02, h) * thick - .0035) * hs * (1 + .12 * np.sin(az * 34 + 3 * np.sin(v[:, 1] * 60))); 
        if bump is not None: o = o + bump(v, h) * hs
        v = v + n * o[:, None]; col3 = hexc(col) * (1 + .25 * np.sin(az * 57 + v[:, 1] * 30))[:, None]; s.add(v, F, col3, 5, 'head', hard=False)
    # ---- clothes -------------------------------------------------------------------------------------------------
    def top(s, sleeve, off, puff, col, mat, neck=.012, calm=9, cuff=None):
        """Kurta top cut from the clothing helper, with looser, creased sleeves."""
        V, J = s.V, s.J; w = lambda *n: W0[:, ix(*n)].sum(1)
        ok = (V[:, 1] > J['hips'][1] - .06) & (s.arm_t < sleeve) & (w('thigh', 'shin', 'foot', 'toe') < .75) & (V[:, 1] < J['neck'][1] + neck + np.abs(V[:, 0]) * .1) & (w('head') < .3)
        F = GROUPS['helper-tights']; F, v, W, t, u = compact(F[ok[F].all(1)], V, W0, s.arm_t); arm = smooth(.05, .5, t)
        F, v, W, t, arm = subdiv(F, v, W, t[:, None], arm[:, None]); t, arm = t[:, 0], arm[:, 0]
        v = laplace(v, F, calm, .5, 1 - arm * .9); n = unit(laplace(normals(v, F), F, 2)); a = np.arctan2(n[:, 2], n[:, 0] * np.sign(v[:, 0] + 1e-9)); 
        el = np.exp(-((t - 1) / .28) ** 2); cr = arm * (.0025 * np.sin(t * 34 + 2.2 * np.sin(a * 2)) + el * .0045 * np.sin(t * 46 + 1.5 * np.sin(a + 1)))
        dr = (1 - arm) * .003 * np.sin(np.arctan2(v[:, 0], v[:, 2]) * 11 + v[:, 1] * 9) * smooth(J['chest'][1] + .12, J['spine'][1], v[:, 1])
        v = v + n * (off * (1 - .35 * smooth(sleeve - .3, sleeve, t)) + arm * puff * (1 - .8 * smooth(sleeve - .45, sleeve, t)) + cr + dr)[:, None]
        for q, sx in zip(SIDES, (1, -1)):                      # sleeves narrow towards the cuff
            a_, b_, d_ = (J[n_ + q] for n_ in ('arm', 'fore', 'hand')); ax = np.where((t < 1)[:, None], a_ + (b_ - a_) * t[:, None], b_ + (d_ - b_) * (t[:, None] - 1)); m_ = (arm > .5) & (v[:, 0] * sx > 0)
            v = np.where(m_[:, None], ax + (v - ax) * (1 - .24 * smooth(sleeve - .6, sleeve, t))[:, None], v)
        s.shell = v[t < .12]; s.shell_all = v; s.shellF = (v, F, W, n, t)
        N = normals(v, F); isarm = (arm[F] > .3).all(1); s.add(v, F[isarm], col, mat, W, np.stack([a * .053476, t * .27], 1), N=N, wrap=.336); s.add(v, F[~isarm], col, mat, W, np.stack([np.arctan2(v[:, 0], v[:, 2]) * .160428, v[:, 1]], 1), N=N, wrap=1.008)
        return v, F, W, n, t
    def legs(s, off, col, mat=1, rings=0, puff=0, end=.028, slim=1):
        V, J = s.V, s.J; w = lambda *n: W0[:, ix(*n)].sum(1); ok = (w('hips', 'thigh', 'shin', 'foot') > .5) & (V[:, 1] < J['hips'][1] + .06) & (V[:, 1] > end) & (s.arm_t < 0) & ((V[:, 1] > .075) | (V[:, 2] < J['footL'][2] + .032))
        F = GROUPS['helper-tights']; F, v, W, u = compact(F[ok[F].all(1)], V, W0); F, v, W = subdiv(F, v, W) if rings and end > 1 else (F, v, W); v = laplace(v, F, 1)
        for q, sx in zip(SIDES, (1, -1)):
            y_ = v[:, 1]; ax = np.stack([np.interp(y_, [J['foot' + q][1], J['shin' + q][1], J['thigh' + q][1]], [J[c + q][i] for c in ('foot', 'shin', 'thigh')]) for i in (0, 2)], 1); k_ = (1 - (1 - slim) * smooth(J['thigh' + q][1], J['thigh' + q][1] - .12, y_))[:, None]; v[:, [0, 2]] = np.where((v[:, 0] * sx > 0)[:, None], ax + (v[:, [0, 2]] - ax) * k_, v[:, [0, 2]])
        n = normals(v, F); y = v[:, 1] / J['shin' + 'L'][1]
        o = off + puff * smooth(.15, .75, y) * smooth(2.1, 1.2, y) + rings * smooth(.75, .2, y) * (np.sin(v[:, 1] * 300 + 2 * np.sin(np.arctan2(v[:, 2] - J['footL'][2], np.abs(v[:, 0]) - J['footL'][0]) * 2)) + .4) + puff * .22 * np.sin(np.arctan2(n[:, 2], n[:, 0]) * 7 + v[:, 1] * 12)
        s.add(v + n * o[:, None], F, col, mat, W, np.stack([n[:, 0] * .1, v[:, 1]], 1))
    def cloud(s, y, h=.02):
        c = s.shell; i = np.abs(c[:, 1] - y) < h; return c[i]
    def skirt(s, top, hem, flare, folds, cols, off=.006, amp=.016, n=96, m=16, slit=None, mat=1, z0=None):
        """cols: (from fraction, colour, material) bands from waist to hem."""
        J = s.J; z0 = s.cloud(top)[:, 2].mean() if z0 is None else z0; leg = s.V[np.unique(GROUPS['helper-tights'])]; leg = leg[(leg[:, 1] < J['hips'][1] + .02) & (np.abs(leg[:, 0]) < .24)]
        ys = top + (hem - top) * np.linspace(0, 1, m) ** .92; a = np.arange(n) / n * 2 * np.pi; prev = None; P = []; r3 = np.random.default_rng(len(s.name)); ph = np.cumsum(.6 + r3.random(n) * .8); ph = ph / ph[-1] * 2 * np.pi * folds
        for j, y in enumerate(ys):
            c = np.vstack([s.shell[np.abs(s.shell[:, 1] - y) < .025], leg[np.abs(leg[:, 1] - y) < .025]]); r = radial(c[:, 2] - z0, c[:, 0], n, 8) + .003 + (off - .003) * smooth(0, .09, top - y)
            if prev is not None: r = np.maximum(r, prev + flare * (ys[j - 1] - y) * (1 + .15 * np.cos(2 * a)))
            prev = r; f = smooth(0, .75, (top - y) / (top - hem)); rr = r + amp * f * (np.sin(ph) + .35 * np.sin(ph * .5 + 1)) + amp * f * .6
            yy = y + 0 * a + .012 * f * np.sin(ph + .5)
            P.append(np.stack([np.sin(a) * rr, yy, z0 + np.cos(a) * rr], 1))
        V = np.concatenate(P); F = grid(n, m, True); t = np.repeat(np.linspace(0, 1, m), n)
        d = smooth(J['hips'][1] + .06, J['hips'][1] - .10, V[:, 1]); A = np.tile(a, m); R = smooth(-.4, .4, np.sin(A)); Fw = smooth(-.16, .16, np.cos(A))
        near = s.near(V, np.unique(GROUPS['helper-tights'][(W0[GROUPS['helper-tights']][:, :, ix('hips', 'spine')].sum(2) > .3).all(1)])); near[:, ix('thigh')] = 0; near /= near.sum(1, keepdims=True); W = near * (1 - d)[:, None]
        for nme, k in dict(hemFL=R * Fw, hemFR=(1 - R) * Fw, hemBL=R * (1 - Fw), hemBR=(1 - R) * (1 - Fw)).items(): W[:, BONES.index(nme)] += d * k
        ft = np.repeat((np.arange(m - 1) + .5) / (m - 1), n); fc = np.zeros((len(F), 3)); fm = np.zeros(len(F))
        for fr, cc, mm in cols: fc[ft >= fr] = hexc(cc); fm[ft >= fr] = mm
        if slit: # side slits: drop faces near +-90 degrees below a height
            fa = np.tile(np.arange(n) + .5, m - 1) / n * 360; keep = ~((np.minimum(abs(fa - 90), abs(fa - 270)) < slit[1]) & (ft > slit[0])); F, fc, fm = F[keep], fc[keep], fm[keep]
        s.add(V, F, fc, fm, W, np.stack([A * .187166, V[:, 1]], 1), wrap=1.176)
        s.skirtV = V.reshape(m, n, 3)
    def band(s, cen, nor, half, off, n=64, m=7, col='#fff', mat=1, cloud=None, bulge=.008, ridge=0, turns=0, W=None, sm=5, xhint=(0, 0, 1.), rng_=None, bone=None, wob=0, uvs=1):
        """A strip wrapped round a cloud, in the plane through cen with normal nor."""
        cloud = s.shell if cloud is None else cloud; nor = unit(nor); cen = np.asarray(cen, float); x = unit(np.asarray(xhint) - np.dot(xhint, nor) * nor); y = np.cross(nor, x); d = cloud - cen; h = d @ nor; a = np.arange(n) / n * 2 * np.pi; P = []
        v = np.linspace(-1, 1, m); hh = half if np.isscalar(half) else None
        base = [radial((d @ x)[np.abs(h - q * (hh or max(half))) < .018], (d @ y)[np.abs(h - q * (hh or max(half))) < .018], n, sm) for q in v]
        for j, q in enumerate(v):
            b = (1 - q * q) ** .5 if abs(q) < 1 else 0; r = base[j] + off + bulge * b + ridge * np.sin(q * np.pi * 2.5 + turns * a) * (b > 0); H = half if hh else np.asarray(half)
            z = q * H + wob * np.sin(a * 2 + 1)
            P.append(cen + np.outer(np.cos(a) * r, x) + np.outer(np.sin(a) * r, y) + (np.outer(np.broadcast_to(z, n), nor)))
        V = np.concatenate(P); F = grid(n, m, True); F = F if np.dot(np.cross(x, y), nor) > 0 else F[:, ::-1]
        uv = np.stack([np.tile(a, m) * base[m // 2].mean() * uvs, np.repeat(v, n) * (hh or max(half))], 1); s.add(V, F, col, mat, bone or W, uv, near=np.unique(GROUPS['helper-tights']) if bone is None and W is None else None); return V.reshape(m, n, 3)
    def ribbon(s, P, width, across, col, mat, W, n=9, fold=.008, folds=2.0, thick=0, border=None, uv0=0):
        """Cloth strip along P; width may vary; folds run along it."""
        P = np.asarray(P, float); m = len(P); T = frames(P); u = np.linspace(-1, 1, n); width = np.broadcast_to(width, m); fold = np.broadcast_to(fold, m); ac = np.broadcast_to(np.asarray(across, float), P.shape); V = []
        for j in range(m):
            b = unit(ac[j] - ac[j].dot(T[j]) * T[j]); nn = np.cross(T[j], b); V.append(P[j] + np.outer(u * width[j], b) + np.outer(np.sin(u * np.pi * folds + .6) * fold[j], nn))
        V = np.concatenate(V); F = grid(n, m, False); L = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]); uv = np.stack([np.tile(u, m) * np.repeat(width, n), np.repeat(L, n) + uv0], 1)
        fc = np.tile(hexc(col), (len(F), 1)); fm = np.full(len(F), mat)
        if border:
            k, bc = border; row = np.repeat(np.arange(m - 1), n - 1); cc = np.tile(np.arange(n - 1), m - 1); e = (row >= m - 1 - k) | (cc == 0) | (cc == n - 2); fc[e] = hexc(bc); fm[e] = 1
        s.add(V, F, fc, fm, W(V, np.repeat(np.linspace(0, 1, m), n)) if callable(W) else W, uv)
    def shoes(s, col, trim, curl=.03):
        for q, sx in zip(SIDES, (1, -1)):
            i = np.where(W0[:13380][:, [BONES.index('foot' + q), BONES.index('toe' + q)]].sum(1) > .6)[0]; f = s.V[i]; z0, z1 = f[:, 2].min(), f[:, 2].max(); n = 16; t = np.linspace(0, 1, 15); V = []
            for k in t:
                z = z0 + (z1 - z0) * k; c = f[np.abs(f[:, 2] - z) < .014]; cx = (c[:, 0].min() + c[:, 0].max()) / 2; hw = (c[:, 0].max() - c[:, 0].min()) / 2 * 1.06 + .004
                H = np.interp(k, [0, .12, .3, .5, .75, .93, 1], [.052, .068, .066, .062, .046, .036, .024]) * (z1 - z0) / .25; hw *= np.interp(k, [0, .06, .9, 1], [.72, 1, .86, .42]); a = np.arange(n) / n * 2 * np.pi
                ca, sa = np.cos(a), np.sin(a); y = np.where(sa > 0, np.abs(sa) ** .8 * H, 0 * a); V.append(np.stack([cx + np.sign(ca) * np.abs(ca) ** (.75) * hw * np.where(sa > .2, 1 - .15 * sa, 1), y + .001 + smooth(.86, 1, k) * .012, np.full(n, z + (.012 if k == 1 else -.008 if k == 0 else 0))], 1))
            V = np.concatenate(V); F = grid(n, len(t), True); F = np.concatenate([F, [[j, j + 1, (n - j - 1) % n, (n - j) % n] for j in range(n // 2)]]); W = np.zeros((len(V), len(BONES))); tz = s.J['toe' + q][2]; k = smooth(tz - .03, tz + .03, V[:, 2]); W[:, BONES.index('foot' + q)] = 1 - k; W[:, BONES.index('toe' + q)] = k
            fy = V[F][:, :, 1].mean(1); fc = np.where((fy < .009)[:, None], hexc('#3a2418'), hexc(col)); fz = V[F][:, :, 2].mean(1); fx = V[F][:, :, 0].mean(1); mid = np.interp(fz, V[:, 2].reshape(len(t), n)[:, 0], V[:, 0].reshape(len(t), n).mean(1)); fc[(np.abs(fx - mid) < .017) & (fy > .03) & (fz > z0 + .10)] = hexc(trim); s.add(V, F[:, ::-1], fc, 7, W)
            tip = V[-n:].mean(0); P = spline([tip + [0, .004, -.012], tip + [0, .014, .012], tip + [0, .034, .016], tip + [0, .042, .002]], 9); R = np.linspace(.013, .003, 9); vv, ff, _ = sweep(P, [1, 0, 0], R, R * 1.2, 7); s.add(vv, ff, trim, 7, 'toe' + q)
    # ---- output --------------------------------------------------------------------------------------------------
    def save(s):
        nb = len(s.bones); off = 0; before = sum(len(p['F']) for p in s.parts); tag = []
        for p in s.parts:
            if len(p['F']) > 60:
                face = sum(np.linalg.norm(d, axis=1) for d in p['mo'].values()); p['F'] = simplify(p['V'], p['F'], p['N'], p['C'], s.share, 1 + np.minimum(face / .002, 6) ** 2 * 4)
                u, inv = np.unique(p['F'], return_inverse=True); p['F'] = inv.reshape(-1, 3)
                for k in ('V', 'N', 'W', 'C', 'M', 'uv'): p[k] = p[k][u]
                p['mo'] = {m: d[u] for m, d in p['mo'].items()}
            tag.append(np.full(len(p['V']), p['tag']))
        print(s.name, before, 'triangles before'); A = {k: [] for k in 'VNWCMFu'}; mo = {m: [] for m in MORPHS}
        for p in s.parts:
            W = np.pad(p['W'], ((0, 0), (0, nb - p['W'].shape[1]))); A['V'].append(p['V']); A['N'].append(p['N']); A['W'].append(W); A['C'].append(p['C']); A['M'].append(p['M']); A['u'].append(p['uv']); A['F'].append(p['F'] + off); off += len(p['V'])
            for m in MORPHS: mo[m].append(p['mo'][m])
        A = {k: np.concatenate(v) for k, v in A.items()}; n = len(A['V']); assert n < 65536, n; assert np.isfinite(A['V']).all()
        k = np.argsort(-A['W'], 1)[:, :4]; w = np.take_along_axis(A['W'], k, 1); w[w < .01] = 0; w /= w.sum(1, keepdims=True); wq = np.floor(w * 255 + .5).astype(int); wq[:, 0] += 255 - wq.sum(1); k[wq == 0] = 0
        lo, hi = A['V'].min(0), A['V'].max(0); q = lambda a, l, h, t, m: np.round((a - l) / (h - l) * m).astype(t); buf = b''; head = dict(name=s.name, verts=n, lo=lo.tolist(), hi=hi.tolist(), parts={}); 
        def put(name, a, comp):
            nonlocal buf; buf += b'\0' * (-len(buf) % 4); head['parts'][name] = [len(buf), a.size, str(a.dtype), comp]; buf += a.tobytes()
        ulo, uhi = A['u'].min(), A['u'].max(); head['uv'] = [float(ulo), float(uhi)]
        put('position', q(A['V'], lo, hi, '<u2', 65535), 3); put('normal', np.round(unit(A['N']) * 127).astype('i1'), 3); put('color', np.round(np.clip(A['C'], 0, 1) * 255).astype('u1'), 3); put('mat', A['M'].astype('u1'), 1)
        put('uv', q(A['u'], ulo, uhi, '<u2', 65535), 2); put('skinIndex', k.astype('u1'), 4); put('skinWeight', wq.astype('u1'), 4); tag = np.concatenate(tag); ft = tag[A['F'][:, 0]]; A['F'] = A['F'][np.argsort(np.array([1, 0, 2])[ft], kind='stable')]; head['order'] = [int((ft == k).sum()) * 3 for k in (1, 0, 2)]
        put('index', A['F'].astype('<u2').reshape(-1), 3); head['morphs'] = {}
        for m in MORPHS:
            d = np.concatenate(mo[m]); i = np.where(np.abs(d).max(1) > 2e-4)[0]; r = float(np.abs(d).max()) or 1; put('mi_' + m, i.astype('<u2'), 1); put('md_' + m, np.round(d[i] / r * 32767).astype('<i2'), 3); head['morphs'][m] = r
        R, J = s.R, s.J; head['bones'] = [[b, s.bones.index(s.parent[b]) if s.parent[b] else -1, np.round((R[s.parent[b]].T @ (J[b] - J[s.parent[b]])) if s.parent[b] else J[b], 5).tolist(), np.round(J[b], 5).tolist(), np.round(R[b].T.reshape(-1), 5).tolist()] for b in s.bones]
        head['chains'] = s.chains; head['mark'] = dict(eye=s.E.tolist(), mouth=s.on_face(0, s.mouth[1]).tolist(), top=float(s.crown), chin=float(s.chinY), tip={q: (R['hand' + q].T @ (J['_tip' + q] - J['hand' + q])).tolist() for q in SIDES}, knuckle={q: (R['hand' + q].T @ (J['fing' + q] - J['hand' + q])).tolist() for q in SIDES})
        js = json.dumps(head, separators=(',', ':')).encode(); js += b' ' * (-len(js) % 4); os.makedirs(OUT, exist_ok=True); path = f'{OUT}/{s.name}.bin'
        open(path, 'wb').write(b'CHP1' + struct.pack('<I', len(js)) + js + buf); print(s.name, n, 'verts', len(A['F']), 'tris', len(s.bones), 'bones', os.path.getsize(path) // 1024, 'KB')

HAIRLINE = [(0, .054), (30, .051), (52, .034), (66, .016), (80, -.004), (92, .022), (106, .004), (125, -.045), (180, -.072)]
RACE = lambda g, a, c=.55, f=.22, e=.23: {f'{r}-{g}-{a}': k for r, k in (('caucasian', c), ('african', f), ('asian', e))}
exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'people.py')).read())
