"""Containers, UWB anchor, pad light, windsock, shed, fence and grass -> sim/assets/models/world_*.glb
blender -b --factory-startup -P art/world_props.py -- MODELS_DIR [container props grass]      (normally started by art/world.py)
Vertex colour of the steel things: r ambient occlusion, g worn edge, b rust, a dirt. uv is in metres, uv2 the markings (-1 = none)."""
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
import numpy as np
from world_lib import Part, clear, export, unit

A = sys.argv[sys.argv.index("--") + 1:]
PAINT, STEEL, RUBBER, WOOD = 0, 1, 2, 3
MATS = ["paint", "zinc", "rubber", "wood"]
C = (1.0, 0.0, 0.1, 0.3)


def rot(axis, a):
    c, s = np.cos(a), np.sin(a)
    i, j = [(1, 2), (2, 0), (0, 1)][axis]
    m = np.eye(3); m[i, i] = c; m[j, j] = c; m[i, j] = -s; m[j, i] = s
    return m


# ---------------------------------------------------------------- container 6.1 x 2.44 x 2.6
LX, LY, LZ = 6.1, 2.44, 2.6


def wall(p, origin, along, up, out, w, h, pitch, depth, prof, dents, rows=9, uv2=None, rust=1.0):
    """Sheet with a trapezoid wave. prof: shares of the pitch (outer flat, slope, inner flat, slope)"""
    n = max(1, round(w / pitch)); pitch = w / n
    cs = np.cumsum(np.r_[0, prof])[:-1] / sum(prof)
    xs = np.r_[((np.arange(n)[:, None] + cs) * pitch).ravel(), w]
    dz = np.r_[np.tile([0, 0, -depth, -depth], n), 0.0]
    xs = np.r_[xs[0], np.repeat(xs[1:-1], 2), xs[-1]]; dz = np.r_[dz[0], np.repeat(dz[1:-1], 2), dz[-1]]      # doubled: sharp folds
    nr = np.zeros((len(xs), 2)); sl = np.diff(dz)[::2] / np.maximum(np.diff(xs)[::2], 1e-6)
    seg = unit(np.stack([-sl, np.ones_like(sl)], 1)); nr = np.repeat(seg, 2, 0)
    zs = np.linspace(0, h, rows + 1)
    X, Z = np.meshgrid(xs, zs, indexing="ij")
    push = np.zeros_like(X)
    for cx, cz, r, d in dents:
        push += d * np.exp(-(((X - cx * w) / r) ** 2 + ((Z - cz * h) / (r * 1.3)) ** 2) ** 1.4)
    P = origin + X[..., None] * along + Z[..., None] * up + (dz[:, None] - push)[..., None] * out
    gx, gz = np.gradient(-push, axis=1) / (h / rows), None
    N = nr[:, None, :1] * along + nr[:, None, 1:] * out - gx[..., None] * up * 0.8
    N = unit(np.broadcast_to(N, P.shape))
    deep = (dz < -1e-6).astype(float)
    ao = (1 - 0.45 * deep)[:, None] * (0.72 + 0.28 * np.clip(np.minimum(Z, h - Z) / 0.12, 0, 1))
    ru = rust * (0.10 + 0.55 * np.exp(-Z / 0.22) + 0.20 * np.exp(-(h - Z) / 0.08)) + push * 9
    col = np.stack([ao, np.broadcast_to(((1 - deep) * 0.35)[:, None], X.shape), np.clip(ru, 0, 1), np.clip(0.25 + 0.5 * np.exp(-Z / 0.35) + deep[:, None] * 0.25, 0, 1)], -1)
    uv = np.stack([X, h - Z], -1)
    u2 = None
    if uv2 is not None:
        x0, z0, sx, sz, u0, v0, u1, v1 = uv2        # rectangle on the wall, metres -> rectangle of the sheet
        u2 = np.stack([u0 + (X - x0) / sx * (u1 - u0), v0 + (z0 - Z) / sz * (v1 - v0)], -1)
        u2 = u2 * [1, 1]; u2[..., 1] = 1 - u2[..., 1]
    uv = uv * [1, -1]
    flip = np.dot(np.cross(along, up), out) < 0
    p.grid(P, uv, col, PAINT, N, u2, flip=flip)


def casting(p, x, y, z, sx, sy, sz):
    """Corner casting: a block with oval holes on its three outer sides"""
    s = np.array([0.178, 0.162, 0.118]); c = np.array([x, y, z]) - np.array([sx, sy, sz]) * s / 2
    for ax in range(3):
        sg = (sx, sy, sz)[ax]; u, w = (ax + 1) % 3, (ax + 2) % 3
        n = np.zeros(3); n[ax] = sg
        g = np.linspace(0, 2 * np.pi, 25)[:-1]
        hu, hw = s[u] / 2, s[w] / 2
        ou = np.clip(np.cos(g) * 1.6, -1, 1) * hu; ow = np.clip(np.sin(g) * 1.6, -1, 1) * hw
        iu = np.sign(np.cos(g)) * np.abs(np.cos(g)) ** 0.8 * hu * 0.56; iw = np.sign(np.sin(g)) * np.abs(np.sin(g)) ** 0.8 * hw * 0.52
        def ring(a, b, d):
            q = np.zeros((24, 3)); q[:, u] = a; q[:, w] = b; q[:, ax] = sg * (s[ax] / 2 - d); return q + c
        r0, r1, r2 = ring(ou, ow, 0), ring(iu, iw, 0), ring(iu, iw, 0.03)
        def band(a, b, na, nb, ca, cb):
            G = np.stack([np.r_[a, a[:1]], np.r_[b, b[:1]]]); N = np.stack([np.r_[na, na[:1]], np.r_[nb, nb[:1]]])
            col = np.zeros(G.shape[:2] + (4,)); col[0] = ca; col[1] = cb
            p.grid(G, G[..., [u, w]], col, PAINT, N, flip=sg > 0)
        N = np.repeat(n[None], 24, 0)
        band(r0, r1, N, N, (0.9, 0.9, 0.6, 0.5), (0.8, 1, 0.7, 0.6))
        inn = unit(c - r1); inn[:, ax] = 0
        band(r1, r2, inn, inn, (0.45, 0.3, 0.8, 0.8), (0.12, 0, 0.8, 1))
        p.add(r2, [tuple(range(24)) if sg > 0 else tuple(range(23, -1, -1))], r2[:, [u, w]], (0.04, 0, 0.6, 1), PAINT, N)


def container(v):
    p = Part(); rng = np.random.default_rng(40 + v)
    X, Y, Z = np.eye(3)
    hx, hy = LX / 2, LY / 2
    in_ = 0.012                     # sheets lie a little inside of the frame
    def dents(k):
        return [(rng.uniform(0.08, 0.92), rng.uniform(0.15, 0.85), rng.uniform(0.12, 0.45), rng.uniform(0.008, 0.035)) for _ in range(k)]
    w, h = LX - 0.25, LZ - 0.235
    prof = (72, 68, 70, 68)
    side = (0.35, h - 0.25, 2.55, 1.02, 0.0, 0.0, 0.5, 0.40)
    wall(p, np.array([-hx + 0.125, -hy + in_, 0.16]), X, Z, -Y, w, h, 0.278, 0.036, prof, dents(5), uv2=side)
    wall(p, np.array([hx - 0.125, hy - in_, 0.16]), -X, Z, Y, w, h, 0.278, 0.036, prof, dents(5), uv2=side)
    wall(p, np.array([-hx + in_, hy - 0.11, 0.16]), -Y, Z, -X, LY - 0.22, h, 0.25, 0.045, (110, 18, 104, 18), dents(3))
    wall(p, np.array([-hx + 0.10, -hy + 0.05, LZ - 0.030]), X, Y, Z, LX - 0.20, LY - 0.10, 0.209, 0.020, (91, 13, 91, 13), dents(6), rows=8, rust=0.8)
    e = (0.95, 0.9, 0.35, 0.35)
    for sy in (-1, 1):
        p.box([0, sy * (hy - 0.030), 0.095], [LX - 0.34, 0.06, 0.150], PAINT, (0.9, 0.8, 0.55, 0.8), bevel=0.006)
        p.box([0, sy * (hy - 0.030), LZ - 0.055], [LX - 0.34, 0.06, 0.075], PAINT, e, bevel=0.006)
        for x in (-1.03, 1.03):     # fork pockets
            p.box([x, sy * (hy + 0.0005), 0.095], [0.36, 0.003, 0.105], RUBBER, (0.15, 0, 0, 1))
        for sx in (-1, 1):
            p.box([sx * (hx - 0.075), sy * (hy - 0.06), LZ / 2], [0.13, 0.11, LZ - 0.22], PAINT, e, bevel=0.012)
            for sz in (0, 1):
                casting(p, sx * hx, sy * hy, sz * LZ, sx, sy, 1 if sz else -1)
    for sx in (-1, 1):
        p.box([sx * (hx - 0.06), 0, 0.085], [0.10, LY - 0.32, 0.130], PAINT, (0.9, 0.8, 0.6, 0.8), bevel=0.006)
        p.box([sx * (hx - 0.06), 0, LZ - 0.055], [0.10, LY - 0.32, 0.090], PAINT, e, bevel=0.006)
    p.box([0, 0, 0.13], [LX - 0.2, LY - 0.14, 0.03], WOOD, (0.4, 0, 0, 1))
    # doors at +X
    dw, dz0, dh = (LY - 0.26) / 2 - 0.008, 0.165, LZ - 0.275
    fx = hx - 0.052
    p.box([fx - 0.03, 0, dz0 + dh / 2], [0.02, LY - 0.24, dh + 0.02], RUBBER, (0.3, 0, 0, 1))
    for s in (-1, 1):
        cy = s * (dw / 2 + 0.008)
        y0 = cy - dw / 2 + 0.03
        u2 = (dw * 0.10, dh - 0.10, 1.0, 1.0 * 1.0, 0.52, 0.0, 1.0, 1.0) if s > 0 else None
        wall(p, np.array([fx, y0, dz0 + 0.03]), Y, Z, X, dw - 0.06, dh - 0.06, 0.40, 0.030, (120, 30, 150, 30), dents(2), uv2=u2)
        for o, sz in (([fx - 0.004, cy - dw / 2 + 0.028, dz0 + dh / 2], [0.045, 0.056, dh]), ([fx - 0.004, cy + dw / 2 - 0.028, dz0 + dh / 2], [0.045, 0.056, dh]),
                      ([fx - 0.004, cy, dz0 + 0.028], [0.045, dw, 0.056]), ([fx - 0.004, cy, dz0 + dh - 0.028], [0.045, dw, 0.056])):
            p.box(o, sz, PAINT, e, bevel=0.005)
        for k in (-0.27, 0.27):
            y = cy + k * dw * (1.0 if v == 0 else 0.94); xr = fx + 0.040
            zz = np.array([0.075, dz0 + 0.2, LZ / 2, LZ - 0.2, LZ - 0.045])
            p.tube(np.c_[np.full(5, xr), np.full(5, y), zz], 0.017, 12, (1, 1), np.tile([0.95, 0.6, 0.45, 0.4], (5, 13, 1)), STEEL, cap=True)
            for z in (0.33, 0.95, 1.65, 2.25):
                p.box([xr - 0.012, y, z], [0.050, 0.075, 0.055], STEEL, (0.85, 0.8, 0.5, 0.5), bevel=0.008)
                for b in (-0.028, 0.028):
                    p.tube(np.array([[xr + 0.010, y + b, z], [xr + 0.019, y + b, z]]), 0.008, 6, (1, 1), (0.9, 1, 0.4, 0.3), STEEL, cap=True)
            for z in (0.062, LZ - 0.052):
                p.box([xr, y, z], [0.030, 0.12, 0.062], STEEL, (0.85, 1, 0.6, 0.5), bevel=0.010)
                p.box([xr - 0.03, y, z + (0.0)], [0.045, 0.17, 0.085], PAINT, (0.7, 0.9, 0.6, 0.5), bevel=0.008)
            hz = 1.12 if k * s < 0 else 1.32
            d = -1 if k > 0 else 1
            p.box([xr + 0.024, y + d * 0.24, hz], [0.012, 0.50, 0.036], STEEL, (0.95, 1, 0.35, 0.3), bevel=0.004)
            p.box([xr + 0.008, y, hz], [0.045, 0.060, 0.075], STEEL, (0.8, 1, 0.5, 0.4), bevel=0.008)
            p.box([xr + 0.006, y + d * 0.40, hz - 0.004], [0.050, 0.075, 0.090], STEEL, (0.8, 1, 0.5, 0.4), bevel=0.008)
        for z in (0.36, 0.95, 1.65, 2.24):
            p.tube(np.array([[fx + 0.030, s * (hy - 0.115), z - 0.055], [fx + 0.030, s * (hy - 0.115), z + 0.055]]), 0.016, 10, (1, 1), (0.85, 1, 0.6, 0.4), PAINT, cap=True)
            p.box([fx + 0.018, s * (hy - 0.18), z], [0.012, 0.15, 0.07], PAINT, (0.85, 1, 0.5, 0.4), bevel=0.004)
    return p


# ---------------------------------------------------------------- small things
def mast_lib():
    g = (1, 0.3, 0.0, 0.2)
    p = Part()                       # tripod, top at 0.9 m
    p.tube(np.array([[0, 0, 0.22], [0, 0, 0.92]]), 0.021, 16, (1, 1), g, STEEL, cap=True)
    for z in (0.74, 0.40):
        p.tube(np.array([[0, 0, z - 0.035], [0, 0, z + 0.035]]), 0.033, 16, (1, 1), g, RUBBER, cap=True)
    p.tube(np.array([[0.02, 0, 0.88], [0.075, 0, 0.88]]), 0.007, 8, (1, 1), g, STEEL, cap=True)
    p.tube(np.array([[0.075, -0.022, 0.88], [0.075, 0.022, 0.88]]), 0.006, 8, (1, 1), g, RUBBER, cap=True)
    for i in range(3):
        a = i * 2 * np.pi / 3; o = np.array([np.cos(a), np.sin(a), 0]); t = np.array([-o[1], o[0], 0])
        for s in (-1, 1):            # flat double legs
            p.tube(np.array([o * 0.035 + t * s * 0.014 + [0, 0, 0.74], o * 0.46 + t * s * 0.014 + [0, 0, 0.035]]), 0.0065, 8, (1, 1), g, STEEL, cap=True)
            p.tube(np.array([o * 0.035 + t * s * 0.010 + [0, 0, 0.40], o * 0.25 + t * s * 0.010 + [0, 0, 0.39]]), 0.0045, 8, (1, 1), g, STEEL, cap=True)
        p.box(o * 0.46 + [0, 0, 0.03], [0.05, 0.042, 0.03], RUBBER, g, rot(2, a), 0.008)
        p.box(o * 0.045 + [0, 0, 0.74], [0.03, 0.04, 0.05], RUBBER, g, rot(2, a), 0.006)
        p.tube(np.array([o * 0.47 + [0, 0, 0.03], o * 0.51 + [0, 0, -0.06]]), 0.004, 6, (1, 1), g, STEEL)
    p.box([0.0, 0.0, 0.035 + 0.05], [0.17, 0.11, 0.10], RUBBER, g, bevel=0.012)      # battery on the ground between the legs
    p.box([0.0, 0.0, 0.137], [0.06, 0.012, 0.012], RUBBER, g, bevel=0.004)
    p.build("tripod", MATS)
    p = Part()                       # mast 1 m, stretched to the height
    p.tube(np.array([[0, 0, 0], [0, 0, 1.0]]), 0.0165, 16, (1, 1), g, STEEL)
    p.build("mast", MATS)
    p = Part()                       # head: box, patch antenna under a dome, cable
    p.tube(np.array([[0, 0, -0.16], [0, 0, 0.0]]), 0.020, 16, (1, 1), g, RUBBER, cap=True)
    p.box([0, 0, 0.055], [0.052, 0.098, 0.128], PAINT, (1, 0, 0, 0), bevel=0.010)
    p.box([0.0275, 0, 0.062], [0.004, 0.074, 0.088], RUBBER, (1, 0, 0, 0), bevel=0.0015)
    for y in (-0.036, 0.036):
        for z in (0.006, 0.104):
            p.tube(np.array([[0.026, y * 1.12, z], [0.0285, y * 1.12, z]]), 0.0035, 8, (1, 1), g, STEEL, cap=True)
    zz = np.linspace(0, 1, 7); p.tube(np.c_[zz * 0, zz * 0, 0.119 + zz * 0.055], 0.017 * np.sqrt(np.clip(1.0 - (zz * 0.98) ** 6, 0, 1)), 16, (1, 1), (1, 0, 0, 0), RUBBER)
    t = np.linspace(0, 1, 9)[:, None]
    p.tube(np.array([0, 0.03, -0.01]) + np.c_[np.sin(t * 3.1) * 0.03, 0.02 * np.sin(t * 6), -t * 0.35], 0.0028, 6, (1, 1), g, RUBBER)
    p.build("head", MATS)
    p = Part()
    p.tube(np.array([[0.029, 0.026, 0.010], [0.0305, 0.026, 0.010]]), 0.0045, 10, (1, 1), g, PAINT, cap=True)
    p.build("led", MATS)
    p = Part()                       # pad edge light
    p.tube(np.array([[0, 0, 0.0], [0, 0, 0.018], [0, 0, 0.022]]), np.array([0.085, 0.085, 0.075]), 24, (1, 1), (0.9, 0.7, 0.2, 0.6), PAINT, cap=True)
    p.tube(np.array([[0, 0, 0.02], [0, 0, 0.05]]), 0.045, 20, (1, 1), (0.8, 0.6, 0.1, 0.4), STEEL, cap=True)
    for i in range(4):
        a = i * np.pi / 2 + 0.78
        p.tube(np.array([[np.cos(a) * 0.066, np.sin(a) * 0.066, 0.02], [np.cos(a) * 0.066, np.sin(a) * 0.066, 0.028]]), 0.006, 6, (1, 1), g, STEEL, cap=True)
    p.build("light", MATS)
    p = Part()
    zz = np.linspace(0, 1, 9); p.tube(np.c_[zz * 0, zz * 0, 0.05 + zz * 0.055], 0.034 * np.sqrt(np.clip(1 - (zz * 0.995) ** 3, 0, 1)), 20, (1, 1), (1, 0, 0, 0), PAINT)
    p.build("lens", MATS)
    # windsock: pole 6 m, swivel ring, cloth in 6 rings
    p = Part()
    p.tube(np.array([[0, 0, 0], [0, 0, 3.0], [0, 0, 6.05]]), np.array([0.055, 0.048, 0.036]), 18, (0.4, 1), (0.95, 0.4, 0.15, 0.3), PAINT, cap=True)
    p.box([0, 0, 0.03], [0.42, 0.42, 0.06], PAINT, (0.8, 0.7, 0.4, 0.8), bevel=0.01)
    for s in ((1, 1), (1, -1), (-1, 1), (-1, -1)):
        p.tube(np.array([[s[0] * 0.16, s[1] * 0.16, 0.05], [s[0] * 0.16, s[1] * 0.16, 0.10]]), 0.013, 6, (1, 1), g, STEEL, cap=True)
    p.build("pole", MATS)
    p = Part()
    g2 = np.linspace(0, 2 * np.pi, 25)
    p.tube(np.array([[0, 0, 5.78], [0, 0, 5.98]]), 0.05, 16, (1, 1), g, STEEL, cap=True)
    p.tube(np.c_[np.full(25, 0.38), np.cos(g2) * 0.29, 5.88 + np.sin(g2) * 0.29], 0.009, 8, (1, 1), g, STEEL)
    for z in (-0.09, 0.09):
        p.tube(np.array([[0, 0, 5.88 + z], [0.38, 0, 5.88 + z * 3.2]]), 0.008, 8, (1, 1), g, STEEL)
    p.build("ring", MATS)
    L, n = 2.4, 6
    for i in range(n):               # each piece starts at its own origin, 0.4 m long, slightly overlapping
        p = Part(); x = np.linspace(0, L / n + 0.012, 4); q = np.linspace(0, 2 * np.pi, 33)
        r = np.interp(i * L / n + x, [0, L], [0.29, 0.155])[:, None]
        wob = 1 + 0.035 * np.sin(q * 3 + i)[None] * np.sin(x / (L / n) * np.pi)[:, None]
        P = np.stack([np.broadcast_to(x[:, None], (4, 33)), r * wob * np.cos(q), r * wob * np.sin(q)], -1)
        N = np.stack([np.zeros((4, 33)), np.broadcast_to(np.cos(q), (4, 33)), np.broadcast_to(np.sin(q), (4, 33))], -1)
        uv = np.stack(np.broadcast_arrays(q[None] / 6.283, (i + x[:, None] / 0.4) / n), -1)
        p.grid(P, uv, (1, 0, 0, float(i % 2)), PAINT, N, flip=False); p.build("sock%d" % i, MATS)


def shed():
    """Site cabin 4 x 2.4 m: profiled steel, door, window, eaves"""
    p = Part(); X, Y, Z = np.eye(3); lx, ly, h = 4.0, 2.4, 2.35
    d = [(0.3, 0.3, 0.3, 0.006)]
    pr = (60, 12, 60, 12)
    door, win = (0.55, 0.90), (2.25, 1.1)
    def sheet(o, al, out, x0, x1, z0, z1):
        wall(p, o + al * x0 + Z * z0, al, Z, out, x1 - x0, z1 - z0, 0.145, 0.018, pr, [], rows=3, rust=0.35)
    f, b = np.array([-lx / 2, -ly / 2, 0.14]), np.array([lx / 2, ly / 2, 0.14])
    sheet(b, -X, Y, 0, lx, 0, h)
    sheet(np.array([lx / 2, -ly / 2, 0.14]), Y, X, 0, ly, 0, h); sheet(np.array([-lx / 2, ly / 2, 0.14]), -Y, -X, 0, ly, 0, h)
    for x0, x1, z0, z1 in ((0, door[0], 0, h), (door[0] + door[1], win[0], 0, h), (win[0] + win[1], lx, 0, h), (door[0], door[0] + door[1], 2.02, h),
                           (win[0], win[0] + win[1], 0, 0.95), (win[0], win[0] + win[1], 1.85, h)):
        sheet(f, X, -Y, x0, x1, z0, z1)
    e = (0.95, 0.8, 0.25, 0.4)
    for sx in (-1, 1):
        for sy in (-1, 1):
            p.box([sx * lx / 2, sy * ly / 2, 0.14 + h / 2], [0.10, 0.10, h], PAINT, e, bevel=0.012)
    p.box([0, 0, 0.08], [lx + 0.1, ly + 0.1, 0.13], STEEL, (0.8, 0.7, 0.5, 0.9), bevel=0.01)
    for sx in (-1.7, 0, 1.7):
        for sy in (-1, 1):
            p.box([sx, sy * 0.95, 0.0], [0.4, 0.2, 0.10], WOOD, (0.7, 0, 0, 1), bevel=0.01)
    slope = np.array([0, np.cos(0.05), np.sin(0.05)])
    wall(p, np.array([-lx / 2 - 0.18, -ly / 2 - 0.22, h + 0.20]), X, slope, np.cross(X, slope), lx + 0.36, ly + 0.44, 0.20, 0.03, (40, 20, 120, 20), [], rows=3, rust=0.6)
    p.box([0, 0, h + 0.16], [lx + 0.34, ly + 0.40, 0.05], STEEL, (0.7, 0.5, 0.2, 0.5), rot(0, 0.05), 0.01)
    x = -lx / 2 + door[0] + door[1] / 2
    p.box([x, -ly / 2 + 0.01, 0.14 + 1.01], [door[1] - 0.05, 0.05, 1.98], PAINT, (0.95, 0.4, 0.12, 0.35), bevel=0.006)
    for dx in (-1, 1):
        p.box([x + dx * door[1] / 2, -ly / 2 - 0.005, 0.14 + 1.02], [0.05, 0.07, 2.06], STEEL, e, bevel=0.006)
    p.box([x, -ly / 2 - 0.005, 0.14 + 2.04], [door[1] + 0.05, 0.07, 0.05], STEEL, e, bevel=0.006)
    p.box([x + 0.34, -ly / 2 - 0.03, 1.15], [0.045, 0.012, 0.20], STEEL, C, bevel=0.004)
    p.tube(np.array([[x + 0.34, -ly / 2 - 0.03, 1.19], [x + 0.34, -ly / 2 - 0.085, 1.19], [x + 0.22, -ly / 2 - 0.09, 1.19]]), 0.010, 10, (1, 1), C, STEEL, cap=True)
    for z in (0.45, 1.85):
        p.tube(np.array([[x - 0.43, -ly / 2 - 0.022, z - 0.05], [x - 0.43, -ly / 2 - 0.022, z + 0.05]]), 0.012, 8, (1, 1), C, STEEL, cap=True)
    p.box([x, -ly / 2 - 0.32, 0.07], [0.9, 0.5, 0.05], STEEL, (0.8, 0.8, 0.4, 0.8), bevel=0.006)
    wx = -lx / 2 + win[0] + win[1] / 2; wz = 0.14 + 1.40
    for dx, dz, sx, sz in ((-0.53, 0, 0.06, 0.94), (0.53, 0, 0.06, 0.94), (0, -0.44, 1.12, 0.06), (0, 0.44, 1.12, 0.06), (0, 0, 0.04, 0.88)):
        p.box([wx + dx, -ly / 2 - 0.005, wz + dz], [sx, 0.08, sz], STEEL, (0.95, 0.2, 0, 0.2), bevel=0.006)
    p.box([wx, -ly / 2 - 0.05, wz - 0.485], [1.2, 0.12, 0.02], STEEL, C, bevel=0.004)
    p.box([1.2, ly / 2 + 0.17, 1.9], [0.80, 0.30, 0.56], STEEL, (0.9, 0.5, 0.15, 0.5), bevel=0.02)      # air conditioner
    p.box([1.05, ly / 2 + 0.322, 1.9], [0.44, 0.004, 0.44], RUBBER, (0.4, 0, 0, 0.6))
    p.build("shed", MATS)
    q = Part(); q.box([wx, -ly / 2 + 0.02, wz], [1.04, 0.012, 0.86], 0); q.build("glass", ["glass"])
    p = Part()                       # fence: a post with 3 m of wires
    p.box([0, 0, 0.62], [0.09, 0.09, 1.34], WOOD, (0.9, 0, 0, 0.5), bevel=0.014)
    p.build("post", MATS)
    p = Part()
    for z in (0.45, 0.80, 1.15):
        t = np.linspace(0, 1, 7); p.tube(np.c_[t * 3.0, np.full(7, 0.048), z - 0.05 * np.sin(np.pi * t)], 0.0035, 4, (1, 1), C, STEEL)
    p.build("wire", MATS)


# ---------------------------------------------------------------- grass: r height along the blade 0..1, g tone, b dry, a 1 = flower
def blades(p, rng, k, spread, hgt, wid, lean, dry, seg, tight=0.0, curl=0.5):
    for _ in range(k):
        a = rng.random() * 6.283; rr = spread * np.sqrt(rng.random())
        o = np.array([np.cos(a) * rr, np.sin(a) * rr, 0]) * (1 - tight)
        d = a + rng.normal(0, 0.8) if tight else rng.random() * 6.283
        f = np.array([np.cos(d), np.sin(d), 0]); s = np.array([-f[1], f[0], 0])
        h = rng.uniform(*hgt); w = rng.uniform(*wid); le = rng.uniform(*lean) * h
        t = np.linspace(0, 1, seg + 1)
        ctr = o + f * (le * t ** (1.6 + curl))[:, None] + np.array([0, 0, 1.0]) * (h * (t - 0.28 * curl * (le / h) * t ** 3))[:, None]
        ww = w * np.interp(t, [0, 0.25, 0.7, 1.0], [0.6, 1.0, 0.75, 0.0])
        tone, dr = rng.random(), float(rng.random() < dry)
        tan = unit(np.gradient(ctr, axis=0)); n = unit(np.cross(tan, s))
        n = np.where((n[:, 2] < 0)[:, None], -n, n)
        n = unit(n * 0.45 + [0, 0, 0.75])
        v, c, nn = [], [], []
        for i in range(seg):
            for q in (-1, 1):
                v.append(ctr[i] + s * ww[i] * q); c.append([t[i], tone, dr, 0]); nn.append(unit(n[i] + s * q * 0.35))
        v.append(ctr[-1]); c.append([1, tone, dr, 0]); nn.append(n[-1])
        fc = []
        for i in range(seg - 1):
            fc += [(2 * i, 2 * i + 1, 2 * i + 3), (2 * i, 2 * i + 3, 2 * i + 2)]
        fc.append((2 * seg - 2, 2 * seg - 1, 2 * seg))
        p.add(v, fc, np.zeros((len(v), 2)), c, 0, nn)


def heads(p, rng, k, spread, hgt, kind, simple):
    """Stalks with a head: 'seed' dry ears, 'daisy', 'yarrow'"""
    for _ in range(k):
        a = rng.random() * 6.283; o = np.array([np.cos(a), np.sin(a), 0]) * spread * np.sqrt(rng.random())
        h = rng.uniform(*hgt); f = np.array([rng.normal(0, 0.12), rng.normal(0, 0.12), 1.0]); top = o + f * h
        s = unit(np.cross(f, [np.cos(a * 3), np.sin(a * 3), 0])); tone = rng.random(); dr = 1.0 if kind == "seed" else 0.0
        w = 0.0022 if not simple else 0.0035
        mid = o + f * h * 0.55 + s * 0.01
        p.add([o - s * w, o + s * w, mid + s * w * 0.8, mid - s * w * 0.8, top], [(0, 1, 2, 3), (3, 2, 4)], np.zeros((5, 2)),
              [[0, tone, dr, 0], [0, tone, dr, 0], [0.55, tone, dr, 0], [0.55, tone, dr, 0], [1, tone, dr, 0]], 0, np.tile([0, 0, 1.0], (5, 1)))
        u = unit(f)
        if kind == "seed":
            L = rng.uniform(0.07, 0.12)
            for q in range(1 if simple else 3):
                b = np.cross(u, s) if q % 2 else s; r = 0.007 if not simple else 0.010
                b = unit(b * np.cos(q) + np.cross(u, b) * np.sin(q))
                p.add([top - u * L * 0.3, top + b * r + u * L * 0.2, top + u * L * 0.8, top - b * r + u * L * 0.2], [(0, 1, 2, 3)], np.zeros((4, 2)),
                      np.tile([1.0, tone, 1.0, 0], (4, 1)), 0, np.tile([0, 0, 1.0], (4, 1)))
        elif kind == "daisy":
            e1 = unit(np.cross(u, [1, 0.2, 0])); e2 = np.cross(u, e1); m = 5 if simple else 11
            for q in range(m):
                g = q * 6.283 / m; r = e1 * np.cos(g) + e2 * np.sin(g); t = np.cross(u, r); wd = 0.0045 * 11 / m
                p.add([top + r * 0.004, top + r * 0.012 - t * wd, top + r * 0.019 + u * 0.002, top + r * 0.012 + t * wd], [(0, 1, 2, 3)], np.zeros((4, 2)),
                      np.tile([1.0, tone, 0.0, 1.0], (4, 1)), 0, np.tile(u, (4, 1)))
            if not simple:
                g = np.linspace(0, 6.283, 7)[:-1]
                p.add(np.r_[[top + u * 0.004], top + (np.cos(g)[:, None] * e1 + np.sin(g)[:, None] * e2) * 0.0055 + u * 0.001], [(0, i + 1, (i + 1) % 6 + 1) for i in range(6)],
                      np.zeros((7, 2)), np.tile([1.0, tone, 1.0, 1.0], (7, 1)), 0, np.tile(u, (7, 1)))
        else:
            for q in range(3 if simple else 11):
                c = top + np.array([rng.normal(0, 0.016), rng.normal(0, 0.016), rng.normal(0, 0.003)]); r = 0.005 if not simple else 0.012
                p.add([c + [r, 0, 0], c + [0, r, 0.001], c - [r, 0, 0], c - [0, r, 0.001]], [(0, 1, 2, 3)], np.zeros((4, 2)), np.tile([1.0, tone, 0.0, 1.0], (4, 1)), 0, np.tile([0, 0, 1.0], (4, 1)))


def rosette(p, rng, k, simple):
    for j in range(k):               # plantain leaves lying on the ground
        a = j * 2.4 + rng.normal(0, 0.2); f = np.array([np.cos(a), np.sin(a), 0]); s = np.array([-f[1], f[0], 0]); L = rng.uniform(0.07, 0.13); tone = rng.random()
        t = np.array([0, 0.35, 0.7, 1.0]) if not simple else np.array([0, 0.5, 1.0])
        w = np.interp(t, [0, 0.4, 0.75, 1], [0.12, 1, 0.75, 0.05]) * L * 0.24
        ctr = f * (L * t)[:, None] + np.array([0, 0, 1.0]) * (L * 0.75 * np.sin(t * 2.2))[:, None]
        P = np.stack([ctr - s * w[:, None] + [0, 0, 0.006], ctr, ctr + s * w[:, None] + [0, 0, 0.006]], 1)
        c = np.zeros((len(t), 3, 4)); c[..., 0] = 0.35 + 0.4 * t[:, None]; c[..., 1] = tone
        p.grid(P, np.zeros((len(t), 3, 2)), c, 0, np.broadcast_to([0, 0, 1.0], P.shape))


def grass():
    for name, seed, fn in (
        ("lawn", 1, lambda p, r, s: blades(p, r, 14 if s else 34, 0.36, (0.07, 0.21), (0.005, 0.008) if s else (0.0022, 0.0040), (0.2, 0.9), 0.16, 2 if s else 4)),
        ("tuft", 2, lambda p, r, s: blades(p, r, 14 if s else 44, 0.10, (0.18, 0.42), (0.006, 0.010) if s else (0.0024, 0.0044), (0.25, 0.85), 0.22, 2 if s else 5, 0.35)),
        ("dry", 3, lambda p, r, s: (heads(p, r, 5 if s else 9, 0.16, (0.38, 0.72), "seed", s), blades(p, r, 5 if s else 14, 0.12, (0.12, 0.3), (0.004, 0.006) if s else (0.002, 0.0035), (0.2, 0.8), 0.7, 2 if s else 4))),
        ("bloom", 4, lambda p, r, s: (heads(p, r, 5, 0.30, (0.12, 0.26), "daisy", s), rosette(p, r, 6, s))),
        ("yarrow", 5, lambda p, r, s: (heads(p, r, 4, 0.20, (0.25, 0.48), "yarrow", s), blades(p, r, 3 if s else 9, 0.15, (0.08, 0.2), (0.003, 0.005), (0.2, 0.7), 0.1, 2 if s else 3)))):
        for lod in (0, 1):
            p = Part(); fn(p, np.random.default_rng(seed), bool(lod)); p.build(f"{name}{lod}", ["grass"])


for job in A[1:] or ("container", "props", "grass"):
    clear()
    if job == "container":
        for v in (0, 1):
            container(v).build("container%d" % v, MATS)
    elif job == "props":
        mast_lib(); shed()
    else:
        grass()
    export(f"{A[0]}/world_{job}.glb")
