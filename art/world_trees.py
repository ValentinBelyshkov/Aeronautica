"""Six trees: spruce, birch, oak and once more, 3 levels of detail each -> sim/assets/models/world_tree_N.glb
blender -b --factory-startup -P art/world_trees.py -- MODELS_DIR [N ...]      (normally started by art/world.py)
Any other tree works too if it follows the same contract (see sim/world/foliage.gd): objects L0, L1, L2 with materials
"bark" and "leaf"; vertex colour of the leaves: r flutter 0..1, g phase, b light inside the crown 0..1, a tint."""
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from world_lib import Part, clear, export, unit

A = sys.argv[sys.argv.index("--") + 1:]
CARD = {"spruce": (0.0, 0.5), "birch": (0.5, 0.5), "oak": (0.0, 0.0), "curtain": (0.5, 0.0)}      # squares of the twig sheet


def grow(rng, h, base, centre, radii, n, step, droop, wild, trunk):
    """Space colonisation: branches grow towards free places in the crown. Returns points and parents"""
    q = rng.normal(size=(n * 3, 3)); q = unit(q) * (rng.random((n * 3, 1)) ** 0.42)
    lump = 0.80 + 0.34 * np.sin(q[:, :1] * 4.1 + trunk) * np.cos(q[:, 1:2] * 3.7 + q[:, 2:] * 2.6 + trunk * 2)
    hole = unit(rng.normal(size=(9, 3))) * rng.uniform(0.55, 1.0, (9, 1))      # the sky shows through here
    free = (np.linalg.norm(q[:, None] - hole[None], axis=-1) > rng.uniform(0.22, 0.38, 9)).all(1)
    att = (q * lump)[free][:n] * radii + centre
    att = att[att[:, 2] > base * 0.85]
    P = [np.zeros(3)]; par = [-1]
    d = np.array([0, 0, 1.0]); lean = rng.normal(0, 0.05, 3) * [1, 1, 0]
    while P[-1][2] < base:
        d = unit(d + lean * 0.4 + rng.normal(0, 0.05 * wild, 3)); P.append(P[-1] + d * step); par.append(len(P) - 2)
    P = np.array(P); par = list(par); D = np.r_[[[0, 0, 1.0]], unit(np.diff(P, axis=0))]
    for it in range(140):
        dist = np.linalg.norm(att[:, None] - P[None], axis=-1)
        near = dist.argmin(1); dm = dist[np.arange(len(att)), near]
        alive = dm > step * 1.7
        att, near, dm = att[alive], near[alive], dm[alive]
        if not len(att):
            break
        ok = dm < max(1.6, step * 7) if it > 8 else dm < 99
        g = np.zeros_like(P); np.add.at(g, near[ok], unit(att[ok] - P[near[ok]]))
        idx = np.unique(near[ok])
        if not len(idx):
            break
        nd = unit(unit(g[idx]) + D[idx] * 0.55 + rng.normal(0, 0.16 * wild, (len(idx), 3)) + [0, 0, droop])
        new = P[idx] + nd * step
        keep = np.linalg.norm(new[:, None] - P[None], axis=-1).min(1) > step * 0.45
        if not keep.any():
            break
        P = np.r_[P, new[keep]]; D = np.r_[D, nd[keep]]; par += list(idx[keep])
    return P, np.array(par), D


def flare(p, g):
    k = np.exp(-np.maximum(p[:, 2], 0) / 0.30)[:, None]
    return 1 + k * (0.75 + 0.35 * np.cos(g * 5)[None] + 0.2 * np.cos(g * 3 + 1)[None])


def card(part, p, d, n, s, kind, light, phase, tint, centre, bend=0.18, wide=1.0, soft=0.65, cols=2):
    """A twig: root at p, grows along d, faces n. cols - 1 by 2 cells, bent"""
    d = unit(d); side = unit(np.cross(d, n)); n = np.cross(side, d)
    u = np.linspace(-0.5, 0.5, cols)[None, :]; v = np.linspace(0, 1, 3)[:, None]
    x, y = u * s * wide, v * s
    z = -bend * s * (v ** 2) - bend * 1.4 * s * np.abs(u) ** 1.5
    P = p + x[..., None] * side + (y * np.ones_like(u))[..., None] * d + (z * np.ones_like(x))[..., None] * n
    ox, oy = CARD[kind]
    uv = np.stack(np.broadcast_arrays(ox + 0.004 + (u + 0.5) * 0.492, oy + 0.004 + v * 0.492), -1)
    out = unit(P - centre)
    nn = unit(out * soft + (n if np.dot(n, unit(p - centre)) > -0.2 else -n) * (1 - soft))
    col = np.stack(np.broadcast_arrays((0.25 + 0.75 * v) * np.ones_like(u), phase, light, tint), -1)
    part.grid(P, uv, col, 1, nn)


def leafy(v, rng):
    birch = v % 3 == 1
    if birch:
        h, base = (12.0, 2.6) if v < 3 else (10.5, 1.9)
        centre, radii = np.array([0, 0, h * 0.60]), np.array([2.1, 2.1, h * 0.42])
        P, par, D = grow(rng, h, base, centre, radii, 1500, 0.25, 0.05, 0.7, v)
        r0, rt, kind, tile = 0.0065, 0.135 if v < 3 else 0.115, "birch", (0.42, 0.8)
    else:
        h, base = (10.5, 2.3) if v < 3 else (9.0, 1.7)
        centre, radii = np.array([0, 0, h * 0.62]), np.array([3.9, 3.9, h * 0.40]) if v < 3 else np.array([3.2, 3.3, h * 0.42])
        P, par, D = grow(rng, h, base, centre, radii, 1700, 0.29, 0.0, 1.5, v)
        r0, rt, kind, tile = 0.008, 0.27 if v < 3 else 0.21, "oak", (0.6, 1.0)
    k = len(P); kids = [[] for _ in range(k)]
    for i in range(1, k):
        kids[par[i]].append(i)
    r = np.zeros(k); e = 2.25
    for i in range(k - 1, -1, -1):
        r[i] = (sum(r[j] ** e for j in kids[i]) or r0 ** e) ** (1 / e)
        r[i] += 0.0004
    r = r0 + (r - r0) * (rt - r0) / (r[0] - r0)
    deep = np.zeros(k, int)
    for i in range(k - 1, 0, -1):
        deep[par[i]] = max(deep[par[i]], deep[i] + 1)
    chains, todo = [], [(0, None)]
    while todo:
        i, frm = todo.pop()
        c = [frm, i] if frm is not None else [i]
        while kids[c[-1]]:
            ks = sorted(kids[c[-1]], key=lambda j: -r[j])
            todo += [(j, c[-1]) for j in ks[1:]]
            c.append(ks[0])
        chains.append(c)
    low = centre - [0, 0, radii[2] * 0.45]
    tips = [i for i in range(k) if deep[i] <= (4 if birch else 3) and P[i][2] > base * 0.9]
    size = (0.62, 0.85) if birch else (0.68, 0.95)
    cards, hang = [], []
    def light_at(p):
        f = np.linalg.norm((p - centre) / radii)
        return np.clip(0.25 + 0.75 * step01(0.35, 1.0, f), 0, 1) * (0.72 + 0.28 * np.clip((p[2] - base) / (h - base), 0, 1))
    for i in tips:
        for _ in range(2 if deep[i] == 0 else 1):
            out = unit((P[i] - low) * [1, 1, 0.8])
            d = unit(D[i] + out * 0.4 + rng.normal(0, 0.55, 3) + ([0, 0, -0.5] if birch else [0, 0, 0.1]))
            n = unit(out * 0.5 + [0, 0, 0.6] + rng.normal(0, 0.6, 3))
            cards.append((P[i] - d * 0.08, d, n, rng.uniform(*size), light_at(P[i]), rng.random(), rng.random(), 1.0))
        if birch and deep[i] <= 1 and rng.random() < 0.5:         # thin branches that hang down
            out = unit((P[i] - low) * [1, 1, 0]); ll = rng.uniform(0.7, 1.7) * (0.6 if P[i][2] > h * 0.85 else 1)
            ll = min(ll, P[i][2] - 1.3)
            if ll < 0.5:
                continue
            t = np.linspace(0, 1, 5)[:, None]
            pts = P[i] + out * 0.45 * ll * (1 - (1 - t) ** 2) + np.array([0, 0, 0.15 * ll]) * np.sin(t * 2.2) - np.array([0, 0, ll]) * t ** 1.6
            hang.append(pts)
            m = max(2, int(ll / 0.28)); ph = rng.random()
            for j in range(m):
                f = (j + 0.3) / m; p = np.array([np.interp(f, t[:, 0], pts[:, c]) for c in range(3)])
                e = np.array([np.interp(min(f + 0.25, 1), t[:, 0], pts[:, c]) for c in range(3)])
                d = unit(e - p + [0, 0, -0.02] + rng.normal(0, 0.05, 3))
                cards.append((p, d, unit(out + rng.normal(0, 0.8, 3)), rng.uniform(0.42, 0.62), light_at(p), ph, rng.random(), 0.72))
    order = rng.permutation(len(cards))
    out = []
    for lod, (share, grow_, rmin, segs) in enumerate(((1.0, 1.0, 0.0, (12, 7, 4, 3)), (0.45, 1.42, 0.016, (7, 4, 3, 3)), (0.17, 2.1, 0.05, (5, 3, 3, 3)))):
        p = Part()
        for c in chains:
            c = [j for j in c if r[j] >= rmin or lod == 0]
            rr = r[c].copy()
            if len(c) > 1 and c[0] != 0:
                rr[0] = min(rr[0], rr[1] * 1.25)
            if len(c) < 2:
                continue
            big = rr.max()
            seg = segs[0] if big > 0.09 else segs[1] if big > 0.035 else segs[2] if big > 0.014 else segs[3]
            skip = 1 if big > 0.05 and lod == 0 else 2 + lod
            sel = sorted(set(range(0, len(c), skip)) | {len(c) - 1})
            pts = P[[c[j] for j in sel]]; rs = rr[sel]
            if c[0] == 0:            # more rings where the roots spread
                extra = np.array([0.0, 0.12, 0.28]) if lod == 0 else np.array([0.0])
                pts = np.r_[pts[0] + np.outer(extra, [0, 0, 1]) - [0, 0, 0.12], pts[1:]]; rs = np.r_[np.full(len(extra), rs[0]), rs[1:]]
            ao = np.clip(0.55 + 0.45 * step01(0.5, 1.1, np.linalg.norm((pts - centre) / radii, axis=1)), 0, 1)
            col = np.zeros((len(pts), seg + 1, 4)); col[..., 1] = rng.random(); col[..., 2] = ao[:, None]; col[..., 3] = 0.5
            p.tube(pts, rs, seg, tile, col, 0, flare if c[0] == 0 else None)
        if lod == 0:
            for pts in hang:
                col = np.zeros((len(pts), 4, 4)); col[..., 0] = 0.2; col[..., 1] = 0.5; col[..., 2] = 0.8; col[..., 3] = 0.1
                p.tube(pts, np.linspace(0.006, 0.002, len(pts)), 3, tile, col, 0)
        for j in order[:int(len(order) * share)]:
            q, d, n, s, li, ph, ti, wide = cards[j]
            card(p, q, d, n, s * grow_, kind, li, ph, ti, low, 0.22 if birch else 0.14, wide, 0.5)
        out.append(p)
    return out


def step01(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def spruce(v, rng):
    h = 15.0 if v == 0 else 12.5
    rt = 0.19 if v == 0 else 0.16
    reach = 2.7 if v == 0 else 2.5
    zs = [0.9 if v else 1.5]
    while zs[-1] < h - 0.55:
        zs.append(zs[-1] + (0.24 + 0.20 * (1 - zs[-1] / h)) * rng.uniform(0.6, 1.4))
    lob = rng.uniform(0, 6.28, 3)
    limbs, cards = [], []
    for i, z in enumerate(zs):
        u = (z - zs[0]) / (h - zs[0])
        L = reach * (1 - u) ** 0.80 * (0.72 + 0.28 * step01(0, 0.12, u)) + 0.22
        n = 6 if u < 0.75 else 5
        for j in range(n):
            a = (j + rng.uniform(-0.3, 0.3)) * 2 * np.pi / n + i * 2.4
            l = L * rng.uniform(0.62, 1.16) * (1 + 0.13 * np.sin(a + lob[0] + z * 0.5) + 0.08 * np.sin(2 * a + lob[1] - z * 0.9))
            if rng.random() < 0.06 and u < 0.9:       # lost branches
                continue
            o = np.array([np.cos(a), np.sin(a), 0])
            t = np.linspace(0, 1, 7)[:, None]
            sag = np.interp(u, [0, 0.5, 1], [-0.34, -0.10, 0.75])
            pts = np.array([0, 0, z]) + o * l * t + np.array([0, 0, 1.0]) * l * (sag * t + 0.20 * t ** 3)
            pts += np.cross(o, [0, 0, 1]) * (rng.normal(0, 0.06) * l * t ** 2)
            limbs.append((pts, 0.012 + 0.012 * l))
            m = max(1, int(round(l / 0.36)))
            for q in range(m):
                f = 0.02 + (q + 0.25) / m * max(1 - 0.58 / max(l, 0.6), 0.02) if m > 1 else 0.0
                p = np.array([np.interp(f, t[:, 0], pts[:, c]) for c in range(3)])
                d0 = unit(np.array([np.interp(min(f + 0.3, 1), t[:, 0], pts[:, c]) for c in range(3)]) - np.array([np.interp(max(f - 0.1, 0), t[:, 0], pts[:, c]) for c in range(3)]))
                yaw = (0.55 * (1 if q % 2 else -1) if q < m - 1 else 0) + rng.normal(0, 0.16)
                sd = np.cross([0, 0, 1], d0)
                d = unit(d0 * np.cos(yaw) + sd * np.sin(yaw) + [0, 0, rng.normal(-0.05, 0.14)])
                nn = unit(np.array([0, 0, 1.0]) + sd * rng.normal(0, 0.55) + o * 0.1)
                s = min(0.86, max(l * 1.02, 0.42)) * rng.uniform(0.8, 1.12)
                light = np.clip(0.30 + 0.70 * (f + 0.45), 0, 1) * (0.72 + 0.28 * u)
                cards.append((p, d, nn, s, "spruce", light, rng.random(), rng.random(), 0.12, 0.95))
                if l > 0.7 and rng.random() < 0.9:      # twigs that hang under the limb
                    dd = unit(d * 0.9 + [0, 0, -0.75] + sd * rng.normal(0, 0.4))
                    cards.append((p + d * 0.15, dd, unit(np.cross(dd, o + sd * 0.8) + 0.01), s * rng.uniform(0.6, 0.95), "curtain", light * 0.72, rng.random(), rng.random(), 0.06, 0.9))
    for j in range(4):
        a = j * np.pi / 4
        cards.append((np.array([0, 0, h - 1.05]), np.array([0, 0, 1.0]), np.array([np.cos(a), np.sin(a), 0]), 1.05, "spruce", 1.0, 0.3, 0.5, 0.0, 0.42))
    order = np.r_[rng.permutation(len(cards) - 4), np.arange(len(cards) - 4, len(cards))]
    out = []
    tz = np.linspace(0, 1, 13)[:, None]
    trunk = np.c_[0.05 * np.sin(tz * 5), 0.05 * np.cos(tz * 4) - 0.05, tz * h - 0.1]
    for lod, (share, big, seg) in enumerate(((1.0, 1.0, 10), (0.45, 1.40, 6), (0.17, 2.0, 4))):
        p = Part()
        pt = trunk if lod == 0 else trunk[::2] if lod == 1 else trunk[::4]
        if lod == 0:
            pt = np.r_[pt[:1], pt[:1] + [[0, 0, 0.2]], pt[:1] + [[0, 0, 0.45]], pt[1:]]
        c = np.zeros((len(pt), seg + 1, 4)); c[..., 1] = 0.5; c[..., 2] = 0.55; c[..., 3] = 0.5
        p.tube(pt, rt * (1 - 0.94 * np.clip(pt[:, 2] / h, 0, 1)), seg, (0.42, 0.8), c, 0, flare)
        if lod < 2:
            for pts, r in limbs[::1 if lod == 0 else 3]:
                c = np.zeros((4 if lod == 0 else 2, 4, 4)); c[..., 1] = 0.5; c[..., 2] = 0.4; c[..., 3] = 0.5
                sel = pts[::2] if lod == 0 else pts[[0, 5]]
                p.tube(sel, np.linspace(r, 0.006, len(sel)), 3, (0.42, 0.8), c, 0)
        m = len(order) - 4
        for j in list(order[:int(m * share)]) + list(order[m:]):
            q, d, n, s, kind, li, ph, ti, bend, wide = cards[j]
            k = big if j < m else 1.0
            z = np.array([0, 0, q[2] - 1.2])
            card(p, q, d, n, s * k, kind, li, ph, ti, z, bend, wide, 0.5, 3 if lod == 0 and kind == "spruce" else 2)
        out.append(p)
    return out


for v in [int(x) for x in A[1:]] or range(6):
    clear()
    rng = np.random.default_rng(300 + v)
    for i, p in enumerate(spruce(v, rng) if v % 3 == 0 else leafy(v, rng)):
        p.build("L%d" % i, ["bark", "leaf"])
    export(f"{A[0]}/world_tree_{v}.glb")
