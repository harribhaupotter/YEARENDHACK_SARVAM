# Who they are and what they wear. Run by bake.py.
HAIRLINE = [(0, .054), (30, .051), (52, .034), (66, .016), (80, -.004), (92, .022), (106, .004), (125, -.045), (180, -.072)]

def thief():
    c = dict(skin='#c08355', iris='#5b3216', rosy='#a94a34', light='#dba06c')
    p = Person('thief', 1.62, RACE('male', 'young'), {'universal-male-young-averagemuscle-averageweight': .25, 'universal-male-young-averagemuscle-minweight': .75},
        {**pair('eyes/*-eye-scale-incr', .75), 'head/head-oval': .4, 'chin/chin-width-decr' if False else 'nose/nose-scale-horiz-decr': .3, 'mouth/mouth-scale-horiz-incr': .25}, 1.44, 1.2, c); J = p.J
    p.body(1.45, .06, beard=.16, blush=.22, lip='#94483a'); p.brows(thick=.0052, arch=.005, slant=.007)
    p.top(1.55, .005, .004, '#333a66', 1)
    arms(p, 1.5, .013, '#c9433c', .017)
    p.legs(.004, '#343866', 1, rings=.0014, puff=.005, slim=.88)
    w = J['spine'][1] + .035
    p.skirt(w, J['hips'][1] - .21, .21, 11, [(0, '#333a66', 1), (.84, '#c9433c', 1), (.93, '#e0a948', 1)], amp=.012, slit=(.30, 5))
    p.tag = 1; vest(p, '#6b2436', '#e0a948'); p.tag = 0
    for i, (y, o) in enumerate([(0, .012), (.026, .015), (-.024, .014)]): p.band([0, w - .01 + y, .0], [.05 * (i - 1), 1, .03 * (1 - i)], .021, o, col=['#d99a3a', '#e3a945', '#c98a30'][i], bulge=.009, ridge=.0022, turns=2, wob=.002)
    sash_tail(p, w, 1, '#e3a945', '#8f2a35')
    p.tag = 1; potli(p, -1, w)
    neck_wrap(p, '#c9332f', '#e2574a', .036, .027); tails(p, 'scarf', .034, .30, .055, '#c9332f', '#f0b54a', 3)
    p.tag = 0; p.scalp(HAIRLINE, .013); p.tag = 1; fringe(p); headband(p, '#c9332f', '#a82622')
    p.tag = 2; pagri(p, ['#e08a2c', '#efa53c', '#cf7520', '#e8982f'], plain=True); stole(p, '#efe3c6', '#2f7d5b', .074, .062, J['spine'][1] - .02, J['spine'][1] + .06, mat=1, off=.018); p.tag = 0
    p.shoes('#4a2a22', '#d9a441'); p.save()

def meera():
    c = dict(skin='#cb9163', iris='#4a2814', rosy='#c25a48', light='#e8b384')
    p = Person('partner', 1.55, RACE('female', 'young', .6, .18, .22), {'universal-female-young-averagemuscle-averageweight': .75, 'universal-female-young-averagemuscle-minweight': .25},
        {**pair('eyes/*-eye-scale-incr', .9), 'head/head-oval': .5, 'nose/nose-scale-horiz-decr': .3, 'nose/nose-point-up': .2, 'mouth/mouth-lowerlip-volume-incr': .3}, 1.44, 1.16, c); J = p.J
    p.body(1.4, .06, blush=.3, lip='#a83a40', kohl=1); p.brows(y=.0215, thick=.0036, arch=.0075, w=(.011, .038), slant=.005)
    teal = '#12857c'; gold = '#efb044'
    p.top(1.5, .009, .009, teal, 2, calm=12); arms(p, 1.45, .011, gold, .012, bangles=True)
    p.legs(.007, '#7c2150', 1, rings=.0022)
    w = J['spine'][1] + .05
    p.skirt(w, J['shinL'][1] + .045, .22, 13, [(0, teal, 2), (.80, gold, 1), (.835, '#a5285c', 3), (.93, gold, 1)], amp=.016, off=.013, slit=(.42, 4))
    yoke(p, '#a5285c', gold)
    p.band([0, w - .012, 0], [0, 1, .04], .012, .011, col=gold, mat=4, bulge=.004)
    drape(p, '#d8356b', gold); tails(p, 'dup', .075, .54, .085, '#d8356b', gold, 4, mat=3)
    p.scalp(HAIRLINE, .012, bump=lambda v, h: -.006 * np.exp(-(v[:, 0] / .0045) ** 2) * smooth(-.06, .03, v[:, 2])); braid(p)
    jewels(p, gold)
    p.shoes('#a5285c', gold); p.save()

def guard():
    c = dict(skin='#a96c42', iris='#3d2010', rosy='#9c4030', light='#c68a58')
    p = Person('guard', 1.68, {**{k: v * .55 for k, v in RACE('male', 'young').items()}, **{k: v * .45 for k, v in RACE('male', 'old').items()}},
        {'universal-male-young-averagemuscle-maxweight': .25, 'universal-male-young-maxmuscle-averageweight': .3, 'universal-male-old-averagemuscle-maxweight': .2, 'universal-male-old-averagemuscle-averageweight': .25},
        {**pair('eyes/*-eye-scale-incr', .55), 'nose/nose-hump-incr': .5, 'nose/nose-scale-horiz-incr': .3, 'nose/nose-volume-incr': .4, 'head/head-square': .35}, 1.38, 1.2, c); J = p.J
    p.body(1.9, .05, beard=.28, blush=.25, lip='#8a4236'); p.brows(y=.0205, thick=.0068, arch=.004, w=(.007, .038))
    cream = '#dfcfaa'; red = '#b92a2b'; gold = '#d8a03a'
    p.top(1.86, .012, .014, cream, 1); arms(p, 1.84, .015, red, .02, trim=gold)
    p.legs(.005, '#6f2529', 1, rings=.0024, puff=.004)
    w = J['spine'][1] + .04
    p.skirt(w, J['shinL'][1] + .05, .24, 14, [(0, cream, 1), (.83, gold, 1), (.865, red, 3), (.95, gold, 1)], amp=.018, off=.010, slit=(.40, 4))
    angrakha(p, red, gold)
    for i, (y, o) in enumerate([(-.03, .014), (.0, .017), (.03, .014)]): p.band([0, w - .005 + y, 0], [.03 * (i - 1), 1, .04 * (1 - i)], .023, o, col=['#a32325', '#c23030', '#a92527'][i], bulge=.010, ridge=.002, turns=1)
    b = p.cloud(w)[:, 2].max(); s_ = ball([0, w, b + .034], [.036, .030, .009], 16, 7); p.add(s_[0], s_[1], gold, 4, 'spine'); s_ = ball([0, w, b + .043], [.018, .015, .006], 12, 6); p.add(s_[0], s_[1], '#8e1d20', 4, 'spine')
    sash_tail(p, w, -1, '#c23030', gold)
    cen = [-.015, J['chest'][1] + .055, .0]; nor = [-1, .86, -.02]
    p.band(cen, nor, .034, .013, col=red, bulge=.004, n=80, m=6); p.band(cen, nor, .005, .0185, col=gold, n=80, m=4, bulge=.002)
    for k in range(4): y = J['chest'][1] + .13 - k * .055; q = p.cloud(y, .012); q = q[np.abs(q[:, 0] - .045 + k * .012) < .02]; p.add(*ball([.045 - k * .012 + .024, y, q[:, 2].max() + .002], [.007, .007, .004], 8, 6)[:2], gold, 4)
    collar(p, cream, gold)
    p.scalp(HAIRLINE, .008, '#201715'); moustache(p); pagri(p); 
    p.add(*ball(p.on_face(0, p.E[1] + .040 * p.hs, .0005), np.array([.0045, .013, .002]) * p.hs, 8, 6)[:2], '#d8402a', 1, 'head', morph=None)
    p.shoes('#6e2f22', gold); p.save()

# ---- pieces --------------------------------------------------------------------------------------------------------
def arms(p, t, half, col, bulge, bangles=False, trim=None):
    """Cuffs at arm position t (1 elbow, 2 wrist)."""
    v, F, W, n, at = p.shellF; B = np.arange(13380)
    for q, sx in zip('LR', (1, -1)):
        a, b = p.J['fore' + q], p.J['hand' + q]; ax = unit(b - a); cen = a + (b - a) * (t - 1); side = np.sign(v[:, 0]) == sx; cl = v[side & (np.abs(at - t) < .5)]
        cl = np.vstack([cl, cl + ax * .02, cl + ax * .045])
        p.band(cen, ax, half * 1.2, .002, n=28, m=6, col=col, cloud=cl, bulge=.005, xhint=(0, 1, 0), sm=4)
        if trim: p.band(cen - ax * half * 1.5, ax, .004, .003, n=28, m=4, col=trim, mat=4, cloud=cl, bulge=.003, xhint=(0, 1, 0), sm=4)
        if bangles:
            sk = p.V[B][(np.sign(p.V[B, 0]) == sx) & (p.arm_t[B] > 1.3) & (p.arm_t[B] < 2.2)]
            for i, cc in enumerate(['#efb044', '#d8356b', '#efb044', '#12a094', '#efb044']):
                cen2 = a + (b - a) * (.78 + i * .035); d = sk - cen2; s_ = d[np.abs(d @ ax) < .012]; r = np.percentile(np.linalg.norm(s_ - np.outer(s_ @ ax, ax), axis=1), 95) + .0035
                x = unit(np.cross(ax, [0, 1, 0])); y = np.cross(ax, x); g = np.arange(20) / 20 * 6.2832; P = cen2 + np.outer(np.cos(g) * r, x) + np.outer(np.sin(g) * r, y); V, f, _ = sweep(P, ax, .0032, .0032, 6, True); p.add(V, f, cc, 4, 'twist' + q)

def shellpatch(p, keep, off, col, mat, edge=None, calm=2):
    """A second layer over the kurta: keep(v, t) picks it, edge paints its border faces."""
    v, F, W, n, t = p.shellF; k = keep(v, t); f = F[k[F].all(1)]; f, v2, W2, n2, u = compact(f, v, W, n); v2 = laplace(v2, f, calm) + n2 * off
    E = np.sort(np.concatenate([f[:, [i, (i + 1) % 4]] for i in range(4)]), 1); e, inv, cnt = np.unique(E, axis=0, return_inverse=True, return_counts=True); rim = np.zeros(len(v2), bool); rim[e[cnt == 1].reshape(-1)] = True
    re_ = e[cnt == 1]
    for _ in range(14):
        s_ = np.zeros_like(v2); c_ = np.zeros(len(v2))
        for a, b_ in (re_.T, re_.T[::-1]): np.add.at(s_, a, v2[b_]); np.add.at(c_, a, 1)
        v2[rim] = v2[rim] * .45 + .55 * s_[rim] / c_[rim][:, None]
    for _ in range(3): v2 = np.where(rim[:, None], v2, laplace(v2, f, 1, .5))
    v2[rim] -= n2[rim] * off * .3; fc = np.tile(hexc(col), (len(f), 1)); fm = np.full(len(f), mat)
    if edge: b = rim[f].sum(1) >= 1; fc[b] = hexc(edge); fm[b] = 1
    p.add(v2, f, fc, fm, W2, np.stack([np.arctan2(v2[:, 0], v2[:, 2]) * .16, v2[:, 1]], 1)); return v2

def vest(p, col, edge):
    J = p.J; yb = J['spine'][1] + .0
    shellpatch(p, lambda v, t: (t < .06) & (v[:, 1] > yb) & ~((v[:, 2] > J['chest'][2] + .03) & (np.abs(v[:, 0]) < .030 + .16 * np.clip(v[:, 1] - J['chest'][1] - .10, 0, 1))), .008, col, 1, edge)
def yoke(p, col, edge):
    J = p.J; shellpatch(p, lambda v, t: (v[:, 2] > J['chest'][2]) & (np.abs(v[:, 0]) < .040) & (v[:, 1] > J['chest'][1] - .0) & (t < .1), .0035, col, 3, edge)
def angrakha(p, red, gold):
    """Crossed front with ties, like an angrakha."""
    J = p.J; y1 = J['neck'][1] - .015; y0 = J['chest'][1] - .10; c = p.shell[p.shell[:, 2] > J['chest'][2] + .02]
    P = spline([[.055, y1, 0], [.03, y1 - .09, 0], [-.045, y1 - .20, 0], [-.105, y0, 0]], 18)
    for i, q in enumerate(P): d = np.hypot(c[:, 0] - q[0], c[:, 1] - q[1]); P[i, 2] = c[np.argsort(d)[:5], 2].max() + .004
    P[:, 2] = np.convolve(np.pad(P[:, 2], 2, 'edge'), np.ones(5) / 5, 'valid'); V, F, uv = sweep(P, [0, 0, 1], .011, .004, 8); p.add(V, F, gold, 1, None, uv, near=np.unique(GROUPS['helper-tights']))
def collar(p, col, edge):
    neck = np.array([0, p.J['neck'][1] + .012, p.J['neck'][2]]); B = p.V[:13380]; cl = B[(np.abs(B[:, 0]) < .1) & (np.abs(B[:, 1] - neck[1]) < .09)]
    p.band(neck, [0, 1, .28], .022, .006, n=40, m=5, col=col, cloud=cl, bulge=.003, W='neck' and None, bone='neck'); p.band(neck + [0, .020, .006], [0, 1, .28], .005, .009, n=40, m=4, col=edge, mat=1, cloud=cl, bulge=.003, bone='neck')

def neck_wrap(p, c1, c2, a, b, mat=1, low=0):
    """Loose cloth looped twice round the neck."""
    J = p.J; o = np.array([0, J['neck'][1] + .018 - low, J['neck'][2] + .006]); B = p.V[:13380]; n = 48; g = np.arange(n) / n * 6.2832
    for i, (dy, tilt, k, cc) in enumerate([(-.004, .30, 1.10, c1), (.026, .16, .96, c2), (-.020, .46, 1.24, c1)]):
        nor = unit([.05 * (i - 1), 1, tilt]); x = unit(np.array([0, 0, 1.]) - nor[2] * nor); y = np.cross(nor, x); r = (.074 + .010 * np.cos(g)) * k * (p.hs / 1.2) ** .5; P = o + [0, dy, 0] + np.outer(np.cos(g) * r * 1.08, x) + np.outer(np.sin(g) * r * 1.1, y)
        P[:, 1] += .004 * np.sin(g * 3 + i); th = 1 + .14 * np.sin(g * 5 + i * 2); V, F, uv = sweep(P, nor, b * th * .82, a * .55 * th, 14, True, shape=lambda an, t: 1 + .09 * np.sin(an * 5 + t * 25)); uv = uv * [a * 4, .5]
        W = np.zeros((len(V), len(BONES))); h = smooth(o[1] - .035, o[1] + .05, V[:, 1])[:, None]; W[:, BONES.index('chest')] = 1; W = W * (1 - h * .85); W[:, BONES.index('neck')] = h[:, 0] * .85; p.add(V, F, cc, mat, W, uv)

def drape(p, col, border):
    """Dupatta: a deep U across the chest, both ends thrown back over the shoulders."""
    J = p.J; c = p.shell; m = 41; u = np.linspace(-1, 1, m); ny = J['neck'][1]
    for lay, (dep, off, w, cc) in enumerate([(.18, .009, .040, col), (.125, .016, .030, '#e2487a')]):
        x = np.sin(u * 1.45) * (.088 + .01 * lay); y = ny + .028 - dep * (1 - np.abs(u) ** 2.2); front = np.array([c[(np.abs(c[:, 0] - a) < .025) & (np.abs(c[:, 1] - b) < .03)][:, 2].max(initial=J['neck'][2] + .02) for a, b in zip(x, y)]); top_ = smooth(.62, 1, np.abs(u))
        z = front * (1 - top_) + (J['neck'][2] - .045) * top_ + off; y = y + .012 * top_ + off * .5 * top_; z = np.convolve(np.pad(z, 3, 'edge'), np.ones(7) / 7, 'valid'); P = np.stack([x, y, z], 1); nrm = np.stack([.25 * u, .25 + 1.1 * top_, 1.05 - top_], 1)
        V, F, uv = sweep(P, unit(nrm), w * (1 - .25 * (1 - np.abs(u))), .0075, 26, shape=lambda a, t: 1 + .22 * np.sin(np.cos(a) * 9 + t * 4) * np.abs(np.sin(a))); W = np.zeros((len(V), len(BONES))); W[:, BONES.index('chest')] = 1; p.add(V, F, cc, 1, W, np.stack([np.cos(uv[:, 0] * 6.2832) * w, uv[:, 1] * .62], 1))

def tails(p, name, x, length, width, col, border, nb, mat=1):
    """Two cloth ends hanging down the back on spring bones."""
    J = p.J; y = J['neck'][1] + .02; c = p.shell[(np.abs(p.shell[:, 0]) < .11)]
    back = lambda yy: min(c[np.abs(c[:, 1] - yy) < .03][:, 2].min() if (np.abs(c[:, 1] - yy) < .03).any() else 9, c[c[:, 1] > J['chest'][1]][:, 2].min() + .015) - .016
    for i, sx in enumerate((1, -1)):
        L = length * (1 - .16 * i); m = 6 + int(L * 26); ys = np.linspace(y, y - L, m); z = np.array([back(max(v, J['spine'][1])) for v in ys]); z[0] = J['neck'][2] - .062 * p.hs / 1.2; z[1] = min(z[1], z[0] - .012); z = np.minimum.accumulate(z); z = np.convolve(np.pad(z, 1, 'edge'), [.25, .5, .25], 'valid')
        P = np.stack([sx * x * (1 + .35 * np.linspace(0, 1, m)), ys, z - .006 * i], 1); k = np.linspace(0, m - 1, nb + 1).round().astype(int); names = p.chain(name + 'LR'[i], 'chest', P[k], stiff=9, damp=4.2, back=1)
        p.ribbon(P, width * (.55 + .45 * smooth(0, .5, np.linspace(0, 1, m))), [1, 0, 0], col, mat, lambda V, t: p.chain_w(names, t, 'chest', .16), n=11, fold=.011, folds=2.4, border=(2, border))

def sash_tail(p, w, sx, col, border):
    """The end of the waist cloth, hanging at one hip with a knot."""
    c = p.shell[np.abs(p.shell[:, 1] - w) < .03]; x = .085 * sx; z = c[np.abs(c[:, 0] - x) < .03][:, 2].max() + .026; s_ = ball([x, w - .004, z], [.024, .026, .017], 12, 8); p.add(s_[0], s_[1], col, 1, 'spine')
    for i, (dx, L) in enumerate([(-.012, .24), (.020, .19)]):
        m = 9; t = np.linspace(0, 1, m); ys = w - .01 - t * L; sv = p.skirtV.reshape(-1, 3); zz = np.array([sv[(np.abs(sv[:, 0] - x - dx) < .03) & (np.abs(sv[:, 1] - yy) < .03) & (sv[:, 2] > 0)][:, 2].max(initial=z - .02) for yy in ys]) + .012 + .006 * i; zz = np.maximum.accumulate(np.maximum(zz, z - .008)); P = np.stack([x + dx * sx * (1 + t), ys, zz], 1); b = BONES.index('hemF' + ('L' if sx > 0 else 'R'))
        def W(V, tt, b=b): o = np.zeros((len(V), len(BONES))); d = smooth(p.J['hips'][1] + .06, p.J['hips'][1] - .10, V[:, 1]); o[:, b] = d; o[:, 0] = (1 - d) * .6; o[:, 1] = (1 - d) * .4; return o
        p.ribbon(P, .016 + .018 * smooth(0, .6, t), [1, 0, 0], col, 1, W, n=7, fold=.005, folds=1.6, border=(1, border))

def potli(p, sx, w):
    """A little drawstring loot bag on the hip."""
    c = p.shell[np.abs(p.shell[:, 1] - w) < .03]; x = sx * (np.abs(c[:, 0]).max() + .034); o = np.array([x, w - .085, .012]); n = 20
    prof = [(0, -.055), (.028, -.052), (.045, -.03), (.047, -.005), (.034, .022), (.016, .036), (.014, .042), (.026, .058), (.024, .060)]; a = np.arange(n) / n * 6.2832
    V = np.concatenate([np.stack([np.cos(a) * r * (1 + .05 * np.sin(a * 5)) * .8, np.full(n, y), np.sin(a) * r * (1 + .05 * np.sin(a * 5))], 1) for r, y in prof]) + o; F = grid(n, len(prof), True)[:, ::-1]; fc = np.tile(hexc('#7a3f7d'), (len(F), 1)); fc[5 * n:6 * n] = hexc('#e0a948')
    W = np.zeros((len(V), len(BONES))); W[:, 0] = 1; p.add(V, F, fc, 2, W, np.stack([np.tile(a * .04, len(prof)), V[:, 1]], 1)); P = spline([o + [0, .045, 0], o + [-sx * .012, .075, 0], o + [-sx * .034, .10, 0]], 6); v, f, _ = sweep(P, [0, 0, 1], .004, .004, 6); p.add(v, f, '#e0a948', 1, 'hips')

def headband(p, col, dark):
    """Folded cloth tied round the brow, knot at the back."""
    hs = p.hs; o = np.array([0, p.E[1] + .052 * hs, p.J['head'][2] + .012]); H = p.V[p.head_i]; H = H[H[:, 1] > p.E[1] + .02]
    for i, (dy, c, off) in enumerate([(0, col, .0185), (.015 * hs, dark, .0195)]): p.band(o + [0, dy, 0], [.03 * (1 - 2 * i), 1, -.20], (.0105 * hs), off, n=48, m=6, col=c, cloud=H, bulge=.006 * hs, ridge=.0012, turns=2, bone='head', sm=6)
    k = H[np.abs(H[:, 1] - o[1] + .015) < .03][:, 2].min() - .012; s_ = ball([0, o[1] - .022 * hs, k], np.array([.018, .015, .013]) * hs, 12, 8); p.add(s_[0], s_[1], col, 1, 'head')
    for i, sx in enumerate((1, -1)):
        m = 8; t = np.linspace(0, 1, m); P = np.stack([sx * (.008 + .022 * t), o[1] - .022 * hs - t * .13 * (1 - .15 * i), k - .006 - .03 * np.sin(t * 1.8)], 1); names = p.chain('band' + 'LR'[i], 'head', P[[0, 3, 7]], stiff=10, damp=3.6, back=1); p.ribbon(P, .008 + .014 * t, [1, 0, .2 * sx], col, 1, lambda V, tt: p.chain_w(names, tt), n=6, fold=.003, folds=1.2)

def fringe(p):
    """Loose locks falling over the brow band."""
    hs = p.hs; r = np.random.default_rng(3); C = np.array([0, p.E[1], p.J['head'][2] + .01])
    for i in range(15):
        u = (i + .5) / 15 * 2 - 1; az = u * 1.15 + r.normal() * .05; top = p.E[1] + (.098 + r.random() * .012) * hs; L = (.032 + .018 * r.random()) * hs; R = lambda y: .062 * hs * np.interp((y - p.E[1]) / hs, [.03, .07, .1, .13], [1.28, 1.24, 1.08, .55])
        P = [];
        for k, t in enumerate(np.linspace(0, 1, 7)): y = top - L * t; a = az + .16 * t * np.sign(u + .2); rr = R(y) + (.016 + .012 * np.sin(t * 3)) * hs; P.append([np.sin(a) * rr * .92, y, C[2] + np.cos(a) * rr * 1.12])
        V, F, _ = sweep(P, [np.sin(az), .3, np.cos(az)], np.array([.010, .013, .013, .012, .009, .006, .001]) * hs, np.array([.006, .008, .008, .007, .005, .003, .001]) * hs, 7); p.add(V, F, hexc('#17100f') * (1 + .5 * r.random()), 5, 'head')
    for i in range(34):                                    # crown tufts
        a = r.random() * 6.28; q = r.random() ** .5 * .062 * hs; b = np.array([np.sin(a) * q, p.crown + (.006 - (q / hs) ** 2 * 6) , C[2] + np.cos(a) * q * 1.2 - .004]); d = unit([np.sin(a) * .9, .55, np.cos(a) * .7 + .35]); P = spline([b - d * .012, b + d * .012 * hs, b + (d + [0, -.35, 0]) * .046 * hs], 6); V, F, _ = sweep(P, [0, 1, 0], np.array([.012, .013, .011, .008, .005, .001]) * hs, np.array([.006, .007, .006, .004, .003, .001]) * hs, 6); p.add(V, F, hexc('#17100f') * (1 + .5 * r.random()), 5, 'head')

def braid(p):
    J, hs = p.J, p.hs; c = p.shell[np.abs(p.shell[:, 0]) < .06]; zb = c[c[:, 1] > J['spine'][1]][:, 2].min(); hv = p.V[p.head_i]; y0 = p.E[1] - .040 * hs; z0 = hv[(np.abs(hv[:, 1] - y0) < .012)][:, 2].min() - .008
    s_ = ball([0, y0 + .008, z0 + .006], np.array([.034, .030, .022]) * hs, 14, 9); p.add(s_[0], s_[1], '#17100f', 5, 'head'); L = [[0, y0, z0], [0, J['neck'][1] - .01, min(z0 - .02, zb - .035)], [0, J['chest'][1] + .10, zb - .042], [0, J['spine'][1] + .06, zb - .036], [0, J['hips'][1] + .02, zb - .036], [0, J['hips'][1] - .10, zb - .036]]
    P = spline(L, 200); names = p.chain('braid', 'head', [L[i] for i in range(6)], stiff=5, damp=3.4, back=1); m = 17; D = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]); D /= D[-1]; key = np.linspace(0, 1, 6); kt = [np.linalg.norm(P - np.array(q), axis=1).argmin() for q in L]
    tt = lambda V: np.interp(np.abs(V[:, None, 1] - P[None, :, 1]).argmin(1), kt, key)
    for i in range(m):
        t = i / m * .86; o = np.array([np.interp(t, D, P[:, k]) for k in range(3)]); sx = 1 if i % 2 else -1; r = (.0235 - .009 * t) * hs / 1.2
        V, F, _ = ball(o + [sx * r * .52, 0, 0], [r * .82, r * 1.55, r * .80], 10, 8, axis=[-sx * .62, 1, .12]); p.add(V, F, hexc('#1b1211') * (1.25 if i % 3 == 0 else 1), 5, p.chain_w(names, tt(V)))
    for f, cc, rr in ((.2, '#efb044', .023), (.88, '#efb044', .02)):
        o = np.array([np.interp(f, D, P[:, k]) for k in range(3)]); V, F, _ = ball(o, [rr, .010, rr], 12, 6); p.add(V, F, cc, 4, p.chain_w(names, tt(V)))
    o = np.array([np.interp(.90, D, P[:, k]) for k in range(3)])
    for i in range(7):
        a = i / 7 * 6.2832; Q = spline([o, o + [np.cos(a) * .012, -.03, np.sin(a) * .012], o + [np.cos(a) * .018, -.085, np.sin(a) * .016]], 6); V, F, _ = sweep(Q, [np.cos(a), 0, np.sin(a) + .01], [.004, .008, .009, .009, .008, .006], .006, 6); p.add(V, F, '#d8356b', 1, p.chain_w(names, tt(V)))

def jewels(p, gold):
    hs = p.hs; f = p.on_face(0, p.E[1] + .030 * hs, .0008); p.add(*ball(f, np.array([.0044, .0044, .0016]) * hs, 10, 6)[:2], '#d0203a', 1, 'head')
    H = np.vstack([q['V'] for q in p.parts if q['M'][0] in (0, 5)]); z = lambda y: H[(np.abs(H[:, 0]) < .012) & (np.abs(H[:, 1] - y) < .008)][:, 2].max(); ys = np.linspace(p.E[1] + .058 * hs, p.crown + .004, 9); P = np.stack([0 * ys, ys, [z(min(y, p.crown - .004)) + .003 for y in ys]], 1); V, F, _ = sweep(P, [0, .3, 1], .0022, .0022, 6); p.add(V, F, gold, 4, 'head'); p.add(*ball(P[0] + [0, 0, .001], np.array([.0085, .0100, .003]) * hs, 12, 6)[:2], gold, 4, 'head'); p.add(*ball(P[0] + [0, 0, .004], np.array([.004, .005, .002]) * hs, 8, 5)[:2], '#d0203a', 4, 'head')
    B = p.V[p.head_i]
    for i, sx in enumerate((1, -1)):                       # jhumkas swing from the ear lobes
        e = B[(B[:, 0] * sx > .05 * hs) & (np.abs(B[:, 1] - (p.E[1] - .030 * hs)) < .010 * hs)]; e = e[(e[:, 0] * sx).argmax()] + [sx * .001, 0, .002]; p.add(*ball(e, .0055 * hs, 10, 7)[:2], gold, 4, 'head'); n = p.chain('ear' + 'LR'[i], 'head', [e, e - [0, .036, 0]], stiff=14, damp=2.2, back=0); a = np.arange(14) / 14 * 6.2832; prof = [(.003, -.004), (.009, -.010), (.0125, -.017), (.0135, -.022), (.0125, -.0225)]
        V = np.concatenate([np.stack([np.sin(a) * r, np.full(14, y), np.cos(a) * r], 1) for r, y in prof]) * hs + e; p.add(V, grid(14, 5, True)[:, ::-1], gold, 4, n[0])
        for g in np.arange(7) / 7 * 6.2832: p.add(*ball(e + np.array([np.sin(g) * .0125, -.0255, np.cos(g) * .0125]) * hs, .0025 * hs, 6, 5)[:2], '#f5e6c8', 6, n[0])
    x = p.nose[0] + .0135 * hs; y = p.nose[1] - .001 * hs; p.add(*ball(p.on_face(x, y, .0006), .0024 * hs, 8, 6)[:2], gold, 4, 'head', morph=None)

def stole(p, col, border, x, width, y0, y1, mat=3, n=11, off=.013):
    """A shawl laid over both shoulders, open in front."""
    J = p.J; c = p.shell; top = J['neck'][1] - .004
    for sx in (1, -1):
        q = c[np.abs(c[:, 0] - sx * (x + .02)) < .035]; near = lambda yy, k: q[np.abs(q[:, 1] - yy) < .03][:, 2]; pts = []; peak = q[:, 1].max()
        for yy in np.linspace(y0, peak - .035, 9): pts.append([x + .022 * (1 - (yy - y0) / (peak - y0)), yy, near(yy, 1).max() + off])
        zc = q[q[:, 1] > peak - .03][:, 2].mean(); pts.append([x, peak + off * .9, zc + .022]); pts.append([x - .004, peak + off * 1.1, zc - .02])
        for yy in np.linspace(peak - .035, y1, 9): pts.append([x - .012, yy, near(yy, 0).min() - off * .8])
        P = spline(np.array(pts) * [sx, 1, 1], 30); P[:, 2] = np.convolve(np.pad(P[:, 2], 2, 'edge'), np.ones(5) / 5, 'valid')
        def W(V, t): w = np.zeros((len(V), len(BONES))); h = smooth(J['spine'][1] - .02, J['chest'][1] + .02, V[:, 1]); w[:, BONES.index('chest')] = h; w[:, BONES.index('spine')] = 1 - h; return w
        p.ribbon(P, width, [1, 0, .0], col, mat, W, n=n, fold=.0055, folds=2.6, border=(2, border))
        q_ = p.parts[-1]; V = q_['V']; out = (V[:, 0] * sx - x) / width; low = smooth(peak + .01, peak - .07, V[:, 1]); fr = np.where(V[:, 2] > zc, 1, -1); V[:, 2] -= fr * low * (.012 + .016 * out) * np.maximum(out + .4, 0); V[:, 1] -= (1 - low) * np.maximum(out, 0) * .022
def noble():
    """The richest man in the room: brocade achkan, great turban, pearls and a shawl."""
    c = dict(skin='#b67a4c', iris='#3d2010', rosy='#a8483a', light='#d29a66')
    p = Person('noble', 1.66, {**{k: v * .35 for k, v in RACE('male', 'young', .62, .14, .24).items()}, **{k: v * .65 for k, v in RACE('male', 'old', .62, .14, .24).items()}},
        {'universal-male-old-averagemuscle-maxweight': .62, 'universal-male-young-averagemuscle-maxweight': .28, 'universal-male-old-averagemuscle-averageweight': .10},
        {**pair('eyes/*-eye-scale-incr', .6), 'nose/nose-scale-horiz-incr': .25, 'nose/nose-volume-incr': .2, 'head/head-round': .5, **pair('cheek/*-cheek-volume-incr', .7)}, 1.38, 1.2, c); J = p.J
    p.body(1.9, .05, beard=.05, blush=.34, lip='#974a3e'); p.brows(y=.0205, thick=.0060, arch=.007, w=(.009, .038), col='#2b2320')
    robe = '#4f2285'; gold = '#e3a836'; rose = '#a3204f'
    p.top(1.86, .013, .012, robe, 9); arms(p, 1.82, .020, gold, .013); p.legs(.006, '#efe2c4', 1, rings=.0022)
    w = J['spine'][1] + .02
    p.skirt(w, J['shinL'][1] - .02, .24, 12, [(0, robe, 9), (.80, gold, 1), (.825, rose, 3), (.925, gold, 1)], amp=.014, off=.012, slit=(.42, 4))
    placket(p, gold, w); collar(p, robe, gold)
    for i, (y, o) in enumerate([(-.022, .015), (.022, .015)]): p.band([0, w + y, 0], [0, 1, .05], .026, o, col=[rose, '#b92c5c'][i], bulge=.010, ridge=.002, turns=1)
    b = p.cloud(w)[:, 2].max(); p.add(*ball([0, w, b + .034], [.040, .034, .009], 16, 7)[:2], gold, 4, 'spine'); p.add(*ball([0, w, b + .043], [.020, .017, .007], 12, 6)[:2], '#1f9a63', 6, 'spine')
    stole(p, '#f0e2c2', rose, .098, .058, J['spine'][1] + .03, J['spine'][1] + .07)
    pearls(p, gold)
    p.scalp(HAIRLINE, .008, '#3a322e'); moustache(p); pagri(p, ['#e9a62f', '#f3bd4c', '#d98f22', '#eeb13d'], big=1.16, tail=rose); sarpech(p, rose, gold)
    p.shoes(gold, rose); p.share = .50; p.save()
def placket(p, gold, w):
    """Gold front edge with jewelled buttons."""
    J = p.J; y1 = J['neck'][1] - .02; ys = np.linspace(y1, w + .03, 14); c = p.shell[np.abs(p.shell[:, 0]) < .03]; P = np.stack([0 * ys, ys, [c[np.abs(c[:, 1] - y) < .03][:, 2].max() + .003 for y in ys]], 1); V, F, uv = sweep(P, [0, 0, 1], .013, .004, 8); p.add(V, F, gold, 1, None, uv, near=np.unique(GROUPS['helper-tights']))
    for q in P[1:-1:2]: p.add(*ball(q + [0, 0, .005], [.0085, .0085, .006], 8, 6)[:2], '#f6ead2', 6)
def pearls(p, gold):
    """Three strings of pearls resting on the chest, the longest with a pendant."""
    J = p.J; c = p.shell[p.shell[:, 2] > J['neck'][2]]; W = lambda V: np.tile(np.eye(len(BONES))[BONES.index('chest')], (len(V), 1))
    for dep, r, x in ((.075, .0066, .074), (.125, .0070, .082), (.185, .0076, .088)):
        n = int((dep * 2 + x * 2) / (r * 2.05)); u = np.linspace(-1, 1, 200); X = np.sin(u * 1.5) * x; Y = J['neck'][1] + .012 - (dep + .02) * (1 - np.abs(u) ** 2.4); Z = np.array([c[np.argsort((c[:, 0] - a) ** 2 + (c[:, 1] - min(b, J['neck'][1] - .02)) ** 2)[:6], 2].max() for a, b in zip(X, Y)]); Z = np.convolve(np.pad(Z, 12, 'edge'), np.ones(25) / 25, 'valid') + .024
        P = np.stack([X, Y, Z], 1); L = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]); at = np.arange(0, L[-1], r * 1.96)
        for q in at: o = [np.interp(q, L, P[:, k]) for k in range(3)]; V, F, _ = ball(o, r, 6, 5); p.add(V, F, '#f7eedd', 6, W(V))
    o = P[100] + [0, -.020, .002]; V, F, _ = ball(o, [.017, .021, .007], 12, 7); p.add(V, F, gold, 4, W(V)); V, F, _ = ball(o + [0, 0, .006], [.009, .012, .005], 10, 6); p.add(V, F, '#c01f45', 6, W(V))
def sarpech(p, rose, gold):
    """Pearl string and second jewel across the turban."""
    hs = p.hs; C = np.array([0, p.E[1], p.J['head'][2] + .014]); R = np.vstack([q['V'] for q in p.parts if q['W'][0, BONES.index('head')] == 1 and q['V'][:, 1].min() > p.E[1] + .025 * hs and len(q['V']) > 300])
    for a in np.linspace(-1.35, 1.35, 34):
        y = C[1] + (.078 + .030 * np.cos(a * 1.1) * -1 + .02) * hs; d = R - [C[0], y, C[2]]; m = (np.abs(d[:, 1]) < .012) & (np.abs(np.arctan2(d[:, 0], d[:, 2]) - a) < .14)
        if m.any(): r = np.hypot(d[m, 0], d[m, 2]).max() + .008; V, F, _ = ball([np.sin(a) * r, y, C[2] + np.cos(a) * r], .0058 * hs / 1.2, 6, 5); p.add(V, F, '#f7eedd', 6, 'head')

def moustache(p):
    hs = p.hs; y0 = p.nose[1] * .40 + p.mouth[1] * .60; r = np.random.default_rng(5)
    for sx in (1, -1):
        for k in range(5):
            q = k / 4 - .5; X = np.array([.001, .012, .026, .040, .052, .057, .050]) * hs; Y = y0 + (np.array([.001, -.0015, -.006, -.004, .008, .021, .029]) + q * np.array([.008, .010, .009, .006, .003, .001, 0])) * hs; s_ = p.surf(X[:4] * sx, Y[:4]); s_ = np.where(np.isnan(s_), s_[0], s_); zz = np.concatenate([s_ + np.array([.0035, .0045, .005, .009]) * hs, s_[3] + np.array([.003, .000, .001]) * hs])
            P = spline(np.stack([X * sx, Y, zz], 1), 17); t = np.linspace(0, 1, 17); R = np.interp(t, [0, .25, .5, .8, 1], [.0052, .0066, .0056, .0032, .0006]) * hs; V, F, _ = sweep(P, [0, 1, .2], R * .9, R, 8, shape=lambda a, u: 1 + .1 * np.sin(a * 3)); p.add(V, F if sx > 0 else F[:, ::-1], hexc('#1b1210') * (1 + .5 * r.random()), 5, 'head', morph={m: d * .8 for m, d in p.face_morph(np.where(np.arange(len(V))[:, None] < 1e9, P[np.clip(np.arange(len(V)) // 8, 0, 9)], 0), ['smile', 'purse', 'open']).items()})

def crown(p, C, g, big):
    """Gold band, jewel and plume of a turban."""
    hs = p.hs
    nor = unit([-.26, 1, -.16]); x = unit(np.array([0, 0, 1.]) - nor[2] * nor); yv = np.cross(nor, x); r = .0735 * hs * 1.33 * big + .0215 * hs * big; P = C + [0, (.066 + .034 * big) * hs, 0] + np.outer(np.cos(g) * r * 1.10, x) + np.outer(np.sin(g) * r, yv); V, F, _ = sweep(P, nor, .003 * hs, .0065 * hs, 8, True); p.add(V, F, '#e2ae48', 4, 'head')
    f = C + np.array([.012, .066 + .036 * big, .0]) * hs + [0, 0, r * 1.10 + .004]; p.add(*ball(f, np.array([.015, .019, .007]) * hs, 14, 8)[:2], '#e2ae48', 4, 'head'); p.add(*ball(f + [0, 0, .006 * hs], np.array([.008, .011, .005]) * hs, 10, 6)[:2], '#2f8f6b', 6, 'head')
    for i in range(5):                                      # kalgi plume
        a = (i - 2) * .26; b = f + [0, .014 * hs, 0]; P = spline([b, b + np.array([np.sin(a) * .03, .036, -.002]) * hs, b + np.array([np.sin(a) * .062, .064 - abs(a) * .02, -.012]) * hs], 8); V, F, _ = sweep(P, [0, 0, 1], np.array([.002, .004, .006, .0075, .008, .007, .005, .001]) * hs, .0018 * hs, 6); p.add(V, F, '#f7ead0' if i % 2 == 0 else '#e2ae48', 1, 'head')

def pagri(p, cols=('#c42f2c', '#d9493a', '#b02528', '#cf3b33'), plain=False, big=1, tail=None):
    """Rajasthani turban: rolled cords of cloth wound at alternating tilts, a fan on one side and a tail."""
    hs = p.hs; C = np.array([0, p.E[1], p.J['head'][2] + .014]); n = 60; g = np.arange(n) / n * 6.2832; cols = list(cols)
    rows = [(.066, 1.12, .0195), (.082, 1.26, .0215), (.098, 1.33, .0225), (.114, 1.31, .0225), (.130, 1.20, .0215), (.143, 1.02, .021), (.153, .78, .020), (.159, .50, .020), (.161, .20, .021)]
    for i, (y, k, th) in enumerate(rows):
        sg = 1 if i % 2 else -1; ti = .22 * (1 - i / 11); nor = unit([sg * ti, 1, -.16]); x = unit(np.array([0, 0, 1.]) - nor[2] * nor); yv = np.cross(nor, x); r = .0735 * hs * k * (1 + (big - 1) * smooth(.06, .1, y)); P = C + [0, (.066 + (y - .066) * big) * hs, 0] + np.outer(np.cos(g) * r * 1.13, x) + np.outer(np.sin(g) * r, yv); V, F, uv = sweep(P, nor, th * big * hs, th * .74 * big * hs, 10, True, shape=lambda a, t: 1 + .10 * np.sin(a * 4 - t * 6.2832 * 9), twist=0); p.add(V, F, cols[i % 4], (1 if plain else 3) if i % 3 == 1 else 1, 'head', uv * [.12, .6])
    s_ = ball(C + [0, (.066 + .084 * big) * hs, 0], np.array([.05, .026, .055]) * hs * big, 16, 8); p.add(s_[0], s_[1], cols[0], 1, 'head')
    if not plain: crown(p, C, g, big)
    m = 13; t = np.linspace(0, 1, m); P = np.stack([-.02 - .02 * t, C[1] + .085 * hs - .36 * t, C[2] - (.095 + .035 * np.sin(np.minimum(1, t * 1.6) * 1.57)) * hs], 1); names = p.chain('tail', 'head', P[[0, 4, 8, 12]], stiff=8, damp=3.6, back=1); p.ribbon(P, .022 + .034 * smooth(0, .5, t), [1, 0, 0], cols[0], 1 if plain else 3, lambda V, tt: p.chain_w(names, tt), n=11, fold=.010, folds=2.2, border=(2, tail or '#e2ae48'))

for f in (thief, meera, guard, noble):
    if len(sys.argv) < 4 or f.__name__ in sys.argv[3:]: f()
