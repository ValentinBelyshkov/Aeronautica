"""Cars: sedan, crossover, van, and their wheels. Rebuild:  blender -b --factory-startup -P art/ground_cars.py [-- parts sedan suv van]
Writes sim/assets/models/ground_<name>.glb. Metres, X forward, Y left, Z up, wheels touch z = 0."""
import os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ground_lib import *
from ground_shell import skin, thin

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "sim", "assets", "models")
BLACK = dict(col=(0.012, 0.012, 0.013), rough=0.55); GLOSS = dict(col=(0.008, 0.008, 0.009), rough=0.12); PLASTIC = dict(col=(0.028, 0.029, 0.031), rough=0.7)
RUBBER = dict(col=(0.017, 0.017, 0.018), rough=0.86); CHROME = dict(col=(0.75, 0.76, 0.78), rough=0.12, metal=1.0); STEEL = dict(col=(0.36, 0.36, 0.37), rough=0.38, metal=1.0)
CLOTH = dict(col=(0.045, 0.046, 0.05), rough=0.95, dust=0.0); DASH = dict(col=(0.022, 0.022, 0.024), rough=0.8, dust=0.0); UNDER = dict(col=(0.014, 0.014, 0.015), rough=0.9, dust=0.45)
AXF, AXR = 1.38, -1.35


# ---------- wheels
def atlas():
    """1024 x 512: a quarter of the tread (rows 0..256), a quarter of the sidewall (256..448), plain below"""
    W, H = 1024, 512; h = np.zeros((H, W)); c = np.ones((H, W))
    X, Y = np.meshgrid(np.arange(W), np.arange(256)); v = Y / 256 - 0.5; pitch = W / 16
    side = np.abs(v) > 0.27; u = X + 112 * v
    sipe = np.where(side, (u % pitch) < 9, ((u + 25 * np.sin(v * 16)) % (pitch / 2)) < 3.2); fine = side & (((u + pitch / 2) % pitch) < 3)
    t = np.where(sipe | fine, 0.0, 1.0); h[:256] = t; c[:256] = 0.55 + 0.45 * t
    Y2, X2 = np.meshgrid(np.arange(192), np.arange(W), indexing="ij")
    s = 0.35 * (np.abs(Y2 - 30) < 3) + 0.35 * (np.abs(Y2 - 160) < 2) + 0.25 * ((Y2 > 165) & (X2 % 16 < 8))
    for txt, size, x, y in (("AERONAUTICA", 74, 300, 92), ("205/55 R16  91V", 40, 770, 78), ("TUBELESS  RADIAL", 20, 770, 118)):
        for P, N, U, C, R, T in text(txt, size, bold=0.012).v["trim"]: s = np.maximum(s, raster(P * [1, -1, 1] + [x, y, 0], T, W, 192))
    h[256:448] = s; c[256:448] = 1 + 0.35 * s; k = np.ones(3) / 3
    for a in (0, 1): h = np.apply_along_axis(lambda r: np.convolve(r, k, "same"), a, h)
    h[440:] = 0; h[:, 0] = h[:, 1]; h[:, -1] = h[:, -2]; n = normal_map(h, 1.1); n[446:] = (0.5, 0.5, 1.0); n[0] = n[1]; n[:, 0] = n[:, 1]; n[:, -1] = n[:, -2]
    c = np.clip(c / 1.35, 0, 1); c[446:] = 1.0
    g = np.stack([noise(512, 5, 1, 5), noise(512, 48, 2, 3), noise(512, 14, 3, 4)], 2)
    return {"ground_atlas": np.repeat(c[:, :, None], 3, 2), "ground_atlas_n": n, "ground_grime": np.clip((g - 0.5) * 1.7 + 0.5, 0, 1)}


def tyre(R, rim, w):
    """Outer side at +Z"""
    m = Mesh(); s = w / 2; g = 0.0075
    a = [(rim - 0.004, -s * 0.72), (rim + 0.008, -s * 0.86), (rim + 0.03, -s * 0.97), ((R + rim) / 2, -s * 1.03), (R - 0.035, -s * 0.99), (R - 0.016, -s * 0.90), (R - 0.006, -s * 0.80)]
    tr = [(R - 0.006, -s * 0.80)]
    for y in (-0.42, 0.0, 0.42):
        r = R - 0.012 * y * y; tr += [(r, (y - 0.057) * s), (r - g, (y - 0.045) * s), (r - g, (y + 0.045) * s), (r, (y + 0.057) * s)]
    tr += [(R - 0.006, s * 0.80)]
    for q in range(4):
        def ang(P, q=q):
            t = np.degrees(np.arctan2(P[:, 1], P[:, 0])) % 360 - q * 90; return np.where(t > 180, t - 360, t) / 90
        uvt = lambda P: np.stack([0.002 + 0.996 * ang(P), 0.004 + 0.49 * (P[:, 2] / s * 0.62 + 0.5)], 1)
        uvs = lambda P: np.stack([0.998 - 0.996 * ang(P), 0.5 + 0.371 * (0.985 - 0.97 * np.clip((np.hypot(P[:, 0], P[:, 1]) - rim) / (R - 0.012 - rim), 0, 1))], 1)
        arc = (q * 90, q * 90 + 90)
        m.add(lathe(tr, 18, 30, uvf=uvt, arc=arc, **RUBBER)); m.add(lathe(a, 18, 60, uvf=lambda P: uvs(P) * [-1, 1] + [1, 0], arc=arc, **RUBBER)); m.add(lathe([(r, -z) for r, z in a[::-1]], 18, 60, uvf=uvs, arc=arc, **RUBBER))
    return m


def disc(r, holes, H, rings, seg, bev, th, **k):
    """Pressed sheet z = H(r) with exact holes: rolled edge, then the wall"""
    from mathutils.geometry import delaunay_2d_cdt
    m = Mesh(); V, Ed, fs = [], [], []; slope = lambda q: (H(q + 1e-4) - H(q - 1e-4)) / 2e-4
    def up(p): q = np.hypot(p[:, 0], p[:, 1]); d = slope(q); return unit(np.stack([-d * p[:, 0] / np.maximum(q, 1e-6), -d * p[:, 1] / np.maximum(q, 1e-6), np.ones(len(p))], 1))
    lift = lambda p, dz=0.0: np.c_[p, H(np.hypot(p[:, 0], p[:, 1])) - dz]
    for q in holes:
        q = np.array(q, float); n = len(q); d = unit(np.roll(q, -1, 0) - np.roll(q, 1, 0)); o = np.stack([d[:, 1], -d[:, 0]], 1)          # counter-clockwise: o points into the sheet
        loops = [(q + o * bev, 0.0, 0.0), (q + o * bev * 0.35, bev * 0.3, 0.7), (q, bev, 1.4), (q, th, 1.57)]; j = len(V); V += loops[0][0].tolist(); Ed += [(j + i, j + (i + 1) % n) for i in range(n)]; fs.append(poly(loops[0][0]))
        P = np.concatenate([lift(p, dz) for p, dz, _ in loops]); N = np.concatenate([up(p) * np.cos(t) - np.c_[o, np.zeros(n)] * np.sin(t) for p, _, t in loops]); m.raw("trim", P, N, grid_tris(4, n, close_m=True), **k)
    inside = lambda p, e: np.min([f(p[:, 0], p[:, 1]) for f in fs], 0) > e
    for q in rings:
        a = np.arange(seg) * 2 * np.pi / seg; p = np.stack([q * np.cos(a), q * np.sin(a)], 1)
        if q == rings[-1]: Ed += [(len(V) + i, len(V) + (i + 1) % seg) for i in range(seg)]
        V += p[inside(p, 0.002)].tolist()
    res = delaunay_2d_cdt(V + [[0, 0]], Ed, [], 1, 1e-9); P = np.array([v[:] for v in res[0]]); T = np.array([t[:] for t in res[2]]); m.raw("trim", lift(P), up(P), T[inside(P[T].mean(1), 0)], **k); return fix(m)


def rim(kind, r, w):
    """Cast wheels: a barrel, a hub and solid spokes with bevelled edges; the van has a pressed steel disc with slots"""
    m = Mesh(); s = w / 2 * 0.86; cut = dict(col=(0.60, 0.61, 0.63), rough=0.24, metal=1.0, dust=0.6)
    body = {"sedan": dict(col=(0.10, 0.104, 0.112), rough=0.34, metal=0.6), "suv": dict(col=(0.045, 0.046, 0.05), rough=0.36, metal=0.5), "van": dict(col=(0.42, 0.425, 0.43), rough=0.40, metal=0.55)}[kind]; deep = {**body, "col": tuple(0.45 * np.array(body["col"]))}
    m.add(lathe([(r - 0.012, -s), (r + 0.004, -s), (r + 0.006, -s + 0.006), (r - 0.004, -s + 0.02), (r - 0.004, s - 0.02), (r + 0.007, s - 0.006), (r + 0.004, s + 0.001)], 48, 40, **deep))
    m.add(lathe([(r + 0.004, s + 0.001), (r + 0.001, s + 0.002), (r - 0.004, s), (r - 0.007, s - 0.006)], 72, 40, **(body if kind == "van" else cut))); m.add(lathe([(r - 0.007, s - 0.006), (r - 0.011, s - 0.014), (r - 0.017, s - 0.045), (r - 0.024, -s + 0.02), (r - 0.012, -s)], 60, 40, **body))
    pin = 0.050
    if kind == "van":
        H = prof([(0, .054), (.060, .054), (.078, .042), (.112, .041), (.132, .055), (.170, .057), (.184, .040), (.2, .034)], .005); hs = []
        for i in range(10):
            a = np.radians(36 * i); q = []
            for c, d0, rr in ((a + 0.085, 0, .156), (a - 0.085, 180, .156)):          # a slot bent along the circle
                mid = np.array([rr * np.cos(c), rr * np.sin(c)]); t = np.degrees(c) + np.linspace(0, 180, 9) + d0; q += [mid + 0.0095 * np.array([np.cos(np.radians(x)), np.sin(np.radians(x))]) for x in t]
            q = np.array(q); q = q[np.argsort(np.arctan2(*(q - q.mean(0)).T[::-1]))]; u = np.linspace(0, 1, 40, endpoint=False); ln = np.r_[0, np.cumsum(np.linalg.norm(np.diff(np.vstack([q, q[:1]]), axis=0), axis=1))]; qq = np.vstack([q, q[:1]])
            hs.append(np.stack([np.interp(u * ln[-1], ln, qq[:, j]) for j in (0, 1)], 1))
        m.add(disc(r - 0.014, hs, H, [.012, .030, .045, .060, .066, .072, .079, .095, .110, .118, .125, .132, .139, .172, .177, .182, r - .014], 60, 0.0028, 0.008, **body)); hz = 0.054
        m.add(lathe([(.031, hz - .002), (.031, hz + .012), (.028, hz + .016), (0, hz + .018)], 32, 30, **body))
    else:
        H = prof([(0, .046), (.05, .047), (.11, .054), (.16, .064), (.2, .078)], .02) if kind == "sedan" else prof([(0, .044), (.05, .046), (.12, .052), (.17, .064), (.215, .082)], .02); hz = 0.050 if kind == "sedan" else 0.048; rr = r - 0.0065
        n, arms, wd = (5, (-1, 1), .0225) if kind == "sedan" else (6, (0,), .050); t = np.linspace(0, 1, 9); sw = np.interp(t, [0, .15, .5, .85, 1], [1.12, 1.0, .80, .90, 1.15] if kind == "sedan" else [1.05, 1.0, .88, .90, 1.02])
        h = wd / 2; e = 0.0035; low = 0.034
        shape = [(-h * .8, -low), (h * .8, -low), (h, -e), (h - e, 0), (e - h, 0), (-h, -e)] if kind == "sedan" else [(-h * .85, -low), (h * .85, -low), (h, -e), (h - e, 0), (h - .0105, 0), (h - .0145, -.009), (.0145 - h, -.009), (.0105 - h, 0), (e - h, 0), (-h, -e)]
        for i in range(n):
            for sg in arms:
                a1 = np.radians(14.5) * sg; x = np.interp(t, [0, 1], [.030, rr * np.cos(a1)]); y = np.interp(t, [0, 1], [.0105 * sg, rr * np.sin(a1)]) ; p = np.stack([x, y, H(np.hypot(x, y))], 1); M = rot("z", 360 / n * i)
                q = sweep(p, shape, up=(0, 0, 1), crease=25, caps=False, taper=sw, **body)
                if kind == "sedan":             # the front face is turned bright; same surface, so it survives every level of detail
                    q.v["trim"] = [(P, N, U, np.tile([*cut["col"], cut["dust"]], (len(P), 1)), np.tile([cut["rough"], cut["metal"]], (len(P), 1)), T) if N[:, 2].min() > .8 else (P, N, U, C, R, T) for P, N, U, C, R, T in q.v["trim"]]
                m.add(q, M)
        m.add(lathe([(.060, .012), (.066, hz - .012), (.064, hz - .004), (.060, hz), (.034, hz + .0015), (.032, hz - .001), (0, hz - .001)], 48, 30, **body)); m.add(cyl(0.030, 0.004, 0.0015, 32, **GLOSS), pos=(0, 0, hz - .001)); m.add(ring(0.020, 0.0225, 0.0012, 0.0004, 28, **CHROME), pos=(0, 0, hz + .0028)); pin = 0.0485
    for i in range(5):
        a = np.radians(72 * i + 36); p = (pin * np.cos(a), pin * np.sin(a), hz - 0.001); m.add(ring(0.0088, 0.0118, 0.0022, 0.0006, 14, **BLACK), pos=p); m.add(nut(0.0085, 0.010, **STEEL), pos=p)
    return m


def far_wheel(kind, R, r, w):
    m = Mesh(); s = w / 2; face = {"sedan": (.16, .165, .17), "suv": (.05, .051, .055), "van": (.36, .365, .37)}[kind]
    m.add(lathe([(r, -s * .9), (R - .02, -s), (R - .003, -s * .7), (R - .003, s * .7), (R - .02, s), (r, s * .9)], 28, 50, **{**RUBBER, "col": (.024, .024, .025)})); m.add(lathe([(r, s * .9), (r - .015, s * .5), (.06, s * .42), (0, s * .5)], 20, 30, col=face, rough=.45, metal=.4)); return m


def hub():
    """Brake disc, caliper, dust shield: turns with the steering, does not spin"""
    m = Mesh(); cast = dict(col=(0.26, 0.265, 0.27), rough=0.5, metal=0.6)
    for z in (-0.012, 0.002): m.add(ring(0.085, 0.142, 0.008, 0.0008, 32, **STEEL), pos=(0, 0, z))
    m.add(cyl(0.088, 0.03, 0.004, 24, **{**STEEL, "rough": 0.6})); m.add(cyl(0.125, 0.004, 0.001, 20, **UNDER), pos=(0, 0, -0.03))
    cal = Mesh(); out = fillet([tuple(q) for q in arcpts((0, 0), 0.157, -26, 26, 7)] + [tuple(q) for q in arcpts((0, 0), 0.098, 22, -22, 6)], 0.008, 2)
    for z in (0.008, -0.04): cal.add(plate(out, 0.026, bev=0.004, **cast), pos=(0, 0, z))
    cal.add(rbox((0.022, 0.09, 0.07), 0.006, **cast), pos=(0.15, 0, -0.004))
    for y in (-0.03, 0.03): cal.add(cyl(0.013, 0.004, 0.001, 20, **STEEL), pos=(0.127, y, 0.033))
    m.add(cal, rot("z", 165)); m.add(cyl(0.045, 0.09, 0.01, 24, **UNDER), pos=(0, 0, -0.12)); return m


# ---------- bodies
class Car:
    k_top, k_end, k_belt, k_roof = 0.075, 0.11, 0.035, 0.07
    crown, roof_crown, gap = 0.055, 0.06, 0.0027
    c_front, c_rear = 0.21, 0.10

    def slope(s, f, x): return np.sqrt(1 + ((f(x + 0.004) - f(x - 0.004)) / 0.008) ** 2)

    def arch(s, x, z, r=None):
        d = np.full(np.shape(x), 9.0)
        for c in (AXF, AXR): u = np.abs(x - c); d = np.minimum(d, np.where(z > s.R, np.hypot(u, z - s.R), u))
        return d - (s.ra if r is None else r)

    def F(s, p):
        x, y, z = p[:, 0], np.abs(p[:, 1]), p[:, 2]; d = s.arch(x, z, 0)
        hw = s.plan(x) + s.sect(z - s.crease(x)) + s.flare * (1 - step(s.ra + 0.01, s.ra + 0.24, d)) - s.scoop * np.exp(-((z - s.scoop_z) / 0.11) ** 2) * step(1.05, 0.7, np.abs(x + 0.06))
        side = (y - hw) * 0.98
        top = (z - s.hood(x) + s.crown * y * y - s.ridge * np.exp(-((y - s.ridge_y) / 0.07) ** 2) * step(0.9, 1.3, x)) / s.slope(s.hood, x)
        fr = (x - s.front(z) + s.c_front * (y / 0.85) ** 2.8) * 0.96 / s.slope(s.front, z); rr = (s.rear(z) - x + s.c_rear * (y / 0.85) ** 3) * 0.97 / s.slope(s.rear, z)
        L = smax(side, top, s.k_top); L = smax(L, fr, s.k_end); L = smax(L, rr, s.k_end * 0.7); L = smax(L, s.zb - z, 0.05)
        zz = np.maximum(z, s.belt(x)); g = (y - s.gw(x) + (zz - s.belt(x)) * s.tumble + 0.10 * (zz - s.belt(x)) ** 2) * 0.93
        xx = x + (0.20 * step(-0.2, 0.6, x) - s.back_curve * step(-0.4, -1.2, x)) * y * y
        U = smax(g, (z - s.roof(xx) + s.roof_crown * y * y) / s.slope(s.roof, xx), s.k_roof)
        if s.tailgate: U = smax(U, (s.rear(z) - x + s.c_rear * (y / 0.85) ** 3) / s.slope(s.rear, z), 0.06)
        U = smax(U, s.belt(x) - 0.28 - z, 0.03)
        return smin(L, U, s.k_belt)

    # feature fields: signed distances, positive far away where the projection does not hold
    def side(s, f): return lambda p: np.where(np.abs(p[:, 1]) > 0.45, f(p[:, 0], p[:, 2]), 0.3)
    def top(s, f): return lambda p: np.where(p[:, 2] > 0.62, f(p[:, 0], np.abs(p[:, 1])), 0.3)
    def fore(s, f, back=1.2, sl=0.0): return lambda p: np.maximum(np.where(p[:, 0] > 0.7, f(np.abs(p[:, 1]), p[:, 2]), 0.3), back + sl * (p[:, 2] - 0.7) - p[:, 0])
    def aft(s, f, lim=-1.2, sl=0.0): return lambda p: np.maximum(np.where(p[:, 0] < -0.9, f(np.abs(p[:, 1]), p[:, 2]), 0.3), p[:, 0] - lim - sl * (p[:, 2] - 0.8))

    def even(s, f):
        """The field measured along the surface: gaps keep one width on slopes too"""
        def q(p):
            v = f(p); i = np.abs(v) < 0.04
            if i.any(): n = unit(grad(s.F, p[i])); g = grad(f, p[i], 5e-4); g -= n * (g * n).sum(1)[:, None]; v = v.copy(); v[i] /= np.clip(np.linalg.norm(g, axis=1), 0.35, 1.3)
            return v
        return q

    def build(s):
        s.gaps, s.zones = [], []            # gaps: (field, mask); zones: (field, region dict)
        s.design(); s.zones = [z for z in s.zones if z[1]]; s.gaps = [(s.even(f), m) for f, m in s.gaps]; sh = s.sh = Shell(s.F, (-2.45, 0, 0.1), (2.45, 1.02, s.H + 0.06), 0.021, s.ratio)
        arch = lambda p: np.maximum(s.arch(p[:, 0], p[:, 2]), 0.5 - np.abs(p[:, 1])); zf = [z[0] for z in s.zones]
        near = lambda p: np.min([np.abs(arch(p))] + [np.abs(f(p)) for f in zf] + [np.where(m(p), np.abs(f(p)), 1) if m else np.abs(f(p)) for f, m in s.gaps], 0)
        sh.refine(near, 0.030, 5)
        for f in [arch] + zf: sh.cut(f)
        g = s.gap
        for f, r in s.zones:                # a thin dark line frames every lamp
            if r.pop("line", False): s.gaps.append((s.even(f), None))
        for f, m in s.gaps:
            for l in (-g, g, -g - 0.0035, g + 0.0035): sh.cut(f, l, m)
        sh.cut(lambda p: p[:, 2] - s.zb - 0.035); c = sh.P[sh.T].mean(1)
        regs = [dict(mat="paint"), dict(off=0.011, mat="trim", groove=True, wall=True, col=(0.003, 0.003, 0.003), rough=1.0, dust=0.0), dict(off=0.0, mat="trim", **UNDER), dict(off=0.045, kill=True), dict(mat="paint")] + [z[1] for z in s.zones]
        reg = np.zeros(len(c), int)
        for f, m in s.gaps:
            d = np.abs(f(c)); i = (d < g) & (np.abs(f(sh.P))[sh.T].max(1) < g + 0.0015)          # no spikes: a gap triangle lies in the gap with all its corners
            j = (d < g + 0.0035) & (reg != 1)
            if m: k = m(c); i &= k; j &= k
            reg[j] = 4; reg[i] = 1
        for i, (f, r) in enumerate(s.zones):
            j = f(c) < 0
            if r.pop("under_gap", False): j &= reg != 1
            reg[j] = 5 + i
        reg[c[:, 2] < s.zb + 0.035] = 2; reg[arch(c) < 0] = 3
        reg = thin(sh, reg); s.m = Mesh(); s.inn = Mesh(); s.out = Mesh(); s.m.both(skin(sh, reg, regs)); s.brake = Mesh(); print("skin", s.m.tris()); s.liners(); s.details(); print("all", s.m.tris(), "inner", s.inn.tris()); return s

    def far(s):
        """The same car for a distance: outline, windows, lamps and wheel arches, no gaps, lamp bowls or cabin"""
        m = Mesh(); big = [z for z in s.zones if z[1].get("layers") or z[1].get("mat") in ("glass", "trim")]; sh = Shell(s.F, (-2.45, 0, 0.1), (2.45, 1.02, s.H + 0.06), 0.03, 0.10)
        arch = lambda p: np.maximum(s.arch(p[:, 0], p[:, 2]), 0.5 - np.abs(p[:, 1])); sh.refine(lambda p: np.min([np.abs(arch(p))] + [np.abs(f(p)) for f, _ in big], 0), 0.07, 3)
        for f in [arch] + [z[0] for z in big]: sh.cut(f)
        c = sh.P[sh.T].mean(1); regs = [dict(mat="paint"), dict(kill=True)]; reg = np.zeros(len(c), int)
        for f, r in big:
            reg[f(c) < 0] = len(regs); q = {k: v for k, v in r.items() if k in ("mat", "col", "rough", "metal", "dust")}
            regs.append(q if not r.get("layers") else dict(mat="trim", dust=0.2, rough=0.15, metal=0.0, col=(0.20, 0.004, 0.004) if r["layers"][0][0] == "redlens" else (0.22, 0.23, 0.24)))
        reg[arch(c) < 0] = 1; reg = thin(sh, reg, 8, 16.0, 0.6, 0.004, 0.05, 4.0); m.both(skin(sh, reg, regs))
        for c in (AXF, AXR): m.both(fix(Mesh().add(lathe([(s.ra, 0.0), (s.ra, 0.32), (0.05, 0.33)][::-1], 9, 40, arc=(-4, 184), **UNDER), np.stack([A(-1, 0, 0), A(0, 0, 1), A(0, -1, 0)], 1), (c, 0.84, s.R))))
        m.add(s.out); print("far", m.tris()); return m

    # ---------- parts
    def liners(s):
        for c in (AXF, AXR):
            q = Mesh(); q.add(lathe([(s.ra + 0.012, 0.0), (s.ra + 0.012, 0.32), (0.05, 0.33)][::-1], 28, 40, arc=(-4, 184), **UNDER))
            s.m.both(fix(Mesh().add(fix(q), np.stack([A(-1, 0, 0), A(0, 0, 1), A(0, -1, 0)], 1), (c, 0.84, s.R))))
        s.m.add(rbox((AXF - AXR - 2 * s.ra - .02, 1.60, 0.02), 0.008, **UNDER), pos=(0.015, 0, s.zb + 0.005))
        for x, l in ((1.38, .78), (-1.42, .74)): s.m.add(rbox((l, 1.02, 0.02), 0.008, **UNDER), pos=(x, 0, s.zb + 0.02))
        pipe = {**STEEL, "col": (0.12, 0.10, 0.09), "rough": 0.75, "dust": 0.4}
        s.inn.add(tube(spline([(1.1, 0.12, s.zb - .015), (0.6, 0.05, s.zb - .02), (-0.9, 0.05, s.zb - .02), (-1.35, 0.25, s.zb + .02), (-1.8, 0.38, s.zb)], 6), 0.027, 10, **pipe)); s.inn.add(rbox((0.28, 0.44, 0.11), 0.05, **pipe), pos=(-1.80, 0.30, s.zb + 0.055))
        s.inn.add(tube([(AXR, -0.62, s.R - .03), (AXR, 0.62, s.R - .03)], 0.035, 12, **UNDER)); s.inn.add(tube([(AXF, -0.62, s.R - .04), (AXF, 0.62, s.R - .04)], 0.022, 12, **UNDER))

    def on(s, y, z, front=True, inset=0.0):
        """Points on the nose or the tail seen from the front or the back"""
        y, z = np.broadcast_arrays(np.atleast_1d(y).astype(float), np.atleast_1d(z).astype(float))
        p, n = s.sh.hit(np.stack([np.full(len(y), 3.2 if front else -3.2), y, z], 1), (-1 if front else 1, 0, 0)); return p + [(-inset if front else inset), 0, 0], n

    def flank(s, x, z):
        x, z = np.broadcast_arrays(np.atleast_1d(x).astype(float), np.atleast_1d(z).astype(float)); return s.sh.hit(np.stack([x, np.full(len(x), 1.6), z], 1), (0, -1, 0))

    def above(s, x, y=0.0):
        x, y = np.broadcast_arrays(np.atleast_1d(x).astype(float), np.atleast_1d(y).astype(float)); return s.sh.hit(np.stack([x, y, np.full(len(x), 3.0)], 1), (0, 0, -1))

    def bar(s, y, z, front, inset, w, h, mat, **k):
        """Strip following the nose or tail through (y, z) points"""
        q = spline(np.stack([np.asarray(y, float), np.asarray(z, float)], 1), 6); p, _ = s.on(q[:, 0], q[:, 1], front, inset); return sweep(p, rrect(w, h, min(w, h) * 0.45, 3), up=(0, 0, 1), mat=mat, **k)

    def projector(s, y, z, r):
        t = np.linspace(0, 2 * np.pi, 13); p, _ = s.on(y, z); p[0][0] = s.on(y + 1.3 * r * np.cos(t), z + 1.3 * r * np.sin(t))[0][:, 0].min() - 0.022;          # the whole ring stays behind the lens
        q = Mesh(); q.add(lathe([(r * 0.55, -0.012), (r * 0.95, 0.004), (r * 1.18, 0.016), (r * 1.25, 0.016), (r * 1.25, -0.015)][::-1], 22, 25, **{**CHROME, "rough": 0.2}))
        q.add(ball(r * 0.86, 14, half=True, col=(0.35, 0.4, 0.46), rough=0.03, metal=0.6, scale=(1, 1, 0.55)), pos=(0, 0, -0.006)); s.inn.both(q, frame((1, 0, 0)), p[0])

    def handle(s, x, z):
        p, n = s.flank(x, z); p, n = p[0], n[0]; u = A(1, 0, 0); u = unit(u - n * (u @ n)); M = np.stack([u, np.cross(n, u), n], 1)
        q = Mesh(); q.add(ball(1.0, 14, half=True, scale=(0.060, 0.023, 0.002), **GLOSS), pos=(0, 0, 0.0003))
        path = spline([(-0.098, 0, 0.002), (-0.088, 0, 0.018), (-0.05, 0, 0.028), (0.03, 0, 0.029), (0.078, 0, 0.020), (0.092, 0, 0.002)], 3); t = np.interp(np.arange(len(path)), [0, 2, 5, len(path) - 4, len(path) - 1], [0.75, 0.95, 1, 1, 0.7])
        q.add(sweep(path, circle(0.0062, 10, 2.1), up=(0, 0, 1), mat="paint", taper=t)); s.m.both(q, M, p)

    def mirror(s, x, z, sc=1.0, mat="paint"):
        p, _ = s.flank(x, z); o = p[0]; q = Mesh(); W = Mesh(); q.add(rbox((0.13, 0.215, 0.145), 0.062, 5, mat=mat, **({} if mat == "paint" else PLASTIC)))
        for m_, ps in q.v.items():             # narrower ahead, cut flat behind
            for i, (P, N, U, C, R, T) in enumerate(ps):
                P = P.copy(); t = (P[:, 0] + 0.065) / 0.13; P[:, 2] *= 1 - 0.28 * t ** 2; P[:, 1] = P[:, 1] * (1 - 0.18 * t ** 2); P[:, 0] = np.maximum(P[:, 0], -0.036) - 0.10 * P[:, 1] * t; ps[i] = (P, N, U, C, R, T)
        W.add(q); M = np.stack([A(0, -1, 0), A(0, 0, 1), A(-1, 0, 0)], 1)
        W.add(plate(rrect(0.198, 0.132, 0.042, 5), 0.002, bev=0.0008, **BLACK), M, (-0.0355, 0, 0)); W.add(plate(rrect(0.176, 0.112, 0.035, 5), 0.003, bev=0.001, **{**CHROME, "rough": 0.03, "dust": 0.2}), M, (-0.0365, 0, 0))
        W.add(rbox((0.052, 0.13, 0.03), 0.014, 4, **PLASTIC), rot("x", 18), (0.005, -0.10, -0.066)); W.add(rbox((0.012, 0.09, 0.012), 0.005, col=(0.8, 0.3, 0.03), rough=0.2), rot("z", -14), (0.058, 0.03, 0.005))
        s.out.both(rbox((0.11, 0.20, 0.135), 0.045, 1, mat=mat, **({} if mat == "paint" else PLASTIC)), rot("z", 6), (o[0], o[1] + 0.135 * sc, o[2] + 0.075 * sc), sc)          # s.out: what the distant version keeps
        s.m.both(fix(W), rot("z", 6), (o[0], o[1] + 0.135 * sc, o[2] + 0.075 * sc), sc); s.m.both(rbox((0.13, 0.03, 0.06), 0.014, 4, **GLOSS), pos=(o[0], o[1] - 0.004, o[2]))

    def number(s, z, front, code):
        p, n = s.on(0.0, z, front); sg = 1 if front else -1; n0 = unit(n[0] * [1, 0, 1]); M = np.stack([A(0, sg, 0), np.cross(n0, A(0, sg, 0)), n0], 1); y, _ = s.on([-.25, .25], z, front); x = max(p[0][0] * sg, y[0][0] * sg) * sg
        q = Mesh(); q.add(plate(rrect(0.535, 0.125, 0.012), 0.008, bev=0.002, **PLASTIC)); q.add(plate(rrect(0.515, 0.108, 0.008), 0.002, bev=0.0008, col=(0.72, 0.72, 0.70), rough=0.35), pos=(0, 0, 0.008))
        q.add(plate(rrect(0.036, 0.104, 0.005), 0.0005, bev=0.0002, col=(0.02, 0.11, 0.35), rough=0.35), pos=(-0.236, 0, 0.0101)); q.add(text(code, 0.108, 0.0112, bold=0.004, col=(0.01, 0.01, 0.012), rough=0.5), pos=(0.02, 0.0, 0)); q.add(text("SIM", 0.018, 0.0114, col=(0.8, 0.8, 0.8), rough=0.5), pos=(-0.236, -0.03, 0))
        for a in (-0.2, 0.2): q.add(screw(0.004, 0.002), pos=(a, 0.046, 0.010))
        s.m.add(q, M, (x + 0.002 * sg, 0, z)); s.out.add(rbox((0.535, 0.125, 0.02), 0.002, 1, col=(0.60, 0.60, 0.59), rough=0.4), M, (x + 0.002 * sg, 0, z))

    def seat(s, x, y, z=0.36, w=0.50):
        lite = {**CLOTH, "col": (0.075, 0.077, 0.082)}; q = Mesh(); q.add(rbox((0.50, w, 0.17), 0.07, 2, **CLOTH), rot("y", -7)); q.add(rbox((0.44, w * 0.56, 0.05), 0.024, 1, **lite), rot("y", -7), (0.02, 0, 0.075))
        b = Mesh(); b.add(rbox((0.15, w, 0.60), 0.07, 2, **CLOTH), pos=(0, 0, 0.30)); b.add(rbox((0.05, w * 0.54, 0.5), 0.024, 1, **lite), pos=(0.062, 0, 0.29)); b.add(rbox((0.10, 0.27, 0.18), 0.045, 2, **CLOTH), pos=(0.01, 0, 0.72))
        for d in (-0.06, 0.06): b.add(tube([(0, d, 0.55), (0, d, 0.68)], 0.006, 8, **STEEL))
        q.add(b, rot("y", -17), (-0.24, 0, 0.03)); s.inn.add(q, pos=(x, y, z))

    def cockpit(s, xd, zd, seats, zfloor=0.24):
        """Dashboard whose top front edge is at xd, zd"""
        q = Mesh(); q.add(rbox((0.50, 1.38, 0.22), 0.09, 3, **DASH), pos=(xd - 0.12, 0, zd - 0.13)); q.add(rbox((0.24, 0.40, 0.10), 0.045, 2, **DASH), pos=(xd - 0.26, 0.36, zd - 0.045))
        q.add(rbox((0.02, 0.26, 0.15), 0.008, 3, **{**GLOSS, "dust": 0}), rot("y", -10), (xd - 0.38, 0, zd - 0.02)); q.add(rbox((0.9, 0.22, 0.26), 0.05, 3, **DASH), pos=(xd - 0.70, 0, zfloor + 0.16))
        c = A(xd - 0.52, 0.36, zd - 0.10); t = np.linspace(0, 2 * np.pi, 41)[:-1]; w = Mesh(); w.add(sweep(np.stack([0.185 * np.cos(t), 0.185 * np.sin(t), 0 * t], 1), circle(0.015, 8), up=(0, 0, 1), closed=True, **DASH)); w.add(ball(0.065, 20, scale=(1, 1, 0.45), **DASH))
        for a in (0, 180, 270): w.add(rbox((0.13, 0.03, 0.014), 0.006, 2, **DASH), rot("z", a), tuple(0.11 * np.array([np.cos(np.radians(a)), np.sin(np.radians(a)), 0])))
        q.add(w, frame((-0.90, 0, 0.42)), c); q.add(tube([c, c + [0.3, 0, -0.14]], 0.025, 10, **DASH)); s.inn.add(q); s.inn.add(rbox((2.7, 1.40, 0.02), 0.008, **{**DASH, "rough": 1}), pos=(-0.40, 0, zfloor))
        z = s.above(xd - 0.42)[0][0][2]; s.inn.add(rbox((0.03, 0.22, 0.065), 0.014, 3, **{**GLOSS, "dust": 0}), rot("y", 8), (xd - 0.44, 0, z - 0.085)); s.inn.add(tube([(xd - 0.43, 0, z - 0.06), (xd - 0.40, 0, z - 0.012)], 0.008, 8, **BLACK))
        for x, y in seats: s.seat(x, y, zfloor + 0.17)

    def wiper(s, y0, x0, y1, x1):
        """Over the windscreen, points in plan"""
        t = np.linspace(0, 1, 12); p, n = s.above(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t); s.m.add(sweep(p[:9] + n[:9] * 0.022, rrect(0.012, 0.006, 0.0025), up=n[:9], **BLACK)); s.m.add(sweep(p[3:] + n[3:] * 0.006, rrect(0.007, 0.012, 0.002), up=n[3:], **RUBBER)); s.m.add(cyl(0.013, 0.02, 0.003, 14, **BLACK), frame(n[0]), p[0])

    def slats(s, y1, zs, inset, w=0.02, h=0.012, front=True, **k):
        for z in zs: p, _ = s.on(np.linspace(-y1, y1, 21), z, front, inset); s.inn.add(sweep(p, rrect(w, h, min(w, h) * 0.4, 2), up=(0, 0, 1), **(k or GLOSS)))

    def fin(s, x): s.m.add(ball(1.0, 24, half=True, mat="paint", scale=(0.085, 0.026, 0.05)), pos=(x, 0, s.above(x)[0][0][2] - 0.004))

    def trimline(s, pts, w, h, off=0.0, **k):
        """Strip on the flank through (x, z) points"""
        q = np.array(pts, float); p, n = s.flank(q[:, 0], q[:, 1]); s.m.both(sweep(p + n * off, rrect(w, h, min(w, h) * 0.4, 3), up=n, **k))

    def chmsl(s, z, w=.30): s.brake.add(rbox((.014, w, .016), .005, 2, mat="tail"), pos=(s.on(0.1, z, False)[0][0][0], 0, z))

    def bulbs(s, ys, z, r, amber):
        for y in ys: s.inn.both(ball(r, 10, half=True, **{**CHROME, "col": (.5, .25, .05) if amber(y) else (.7, .7, .7)}), frame((-1, 0, 0)), s.on(y, z, False, .03)[0][0])

    def sides(s, dlo, wins):
        s.zones.append((s.side(poly(*dlo)), dict(off=0.0035, mat="trim", wall=True, **GLOSS)))
        for p, r in wins: s.zones.append((s.side(poly(p, r)), dict(off=0.0075, mat="glass")))

    def screen(s, outer, inner, z, x):
        for q, o, k in ((outer, .002, dict(mat="trim", **GLOSS)), (inner, .0025, dict(mat="glass"))):
            f = poly(*q); s.zones.append((lambda p, f=f: np.where((p[:, 2] > z) & (p[:, 0] > x), f(p[:, 0] + .2 * p[:, 1] ** 2, np.abs(p[:, 1])), .3), dict(off=o, **k)))


LAMP_IN = dict(col=(0.05, 0.052, 0.056), rough=0.3, metal=0.7, dust=0.0)
def headlamp(f, depth=0.075): return (f, dict(line=True, off=depth, mat="trim", wall=True, layers=[("lens", 0.001, {})], **LAMP_IN))
def taillamp(f, depth=0.045): return (f, dict(line=True, off=depth, mat="trim", wall=True, layers=[("redlens", 0.001, {})], col=(0.10, 0.004, 0.004), rough=0.35, metal=0.3, dust=0.0))
HOLE = lambda d: dict(off=d, mat="trim", wall=True, **BLACK)


class Sedan(Car):
    name, H, R, ra, zb, ratio = "sedan", 1.47, 0.33, 0.372, 0.19, 0.50
    flare, scoop, scoop_z, ridge, ridge_y, tumble, back_curve, tailgate = 0.020, 0.012, 0.50, 0.012, 0.56, 0.40, 0.16, False

    def design(s):
        s.plan = prof([(-2.4, .76), (-2.1, .82), (-1.6, .862), (-.8, .878), (.8, .878), (1.5, .862), (2.0, .82), (2.4, .74)], .15)
        s.sect = prof([(-.7, -.11), (-.52, -.04), (-.30, -.008), (-.10, -.012), (-.006, .004), (.03, -.006), (.12, -.022), (.4, -.12)], .010)
        s.crease = prof([(-2.3, .845), (-1, .82), (.5, .79), (1.6, .745), (2.3, .70)], .2)
        s.hood = prof([(-2.4, 1.02), (-2.18, 1.035), (-1.75, 1.03), (-1.4, .985), (-.6, .955), (.4, .945), (.95, .975), (1.15, .965), (1.6, .915), (1.95, .835), (2.15, .745), (2.35, .60)], .06)
        s.front = prof([(.1, 2.16), (.20, 2.20), (.28, 2.255), (.45, 2.285), (.58, 2.28), (.68, 2.25), (.78, 2.18), (.9, 2.05)], .025)
        s.rear = prof([(.1, -2.06), (.22, -2.12), (.34, -2.21), (.5, -2.245), (.62, -2.245), (.70, -2.215), (.92, -2.205), (1.02, -2.235), (1.1, -2.24)], .014)
        s.roof = prof([(2.3, -1.2), (1.6, .55), (1.03, .955), (.22, 1.385), (-.12, 1.448), (-.45, 1.462), (-.95, 1.405), (-1.62, 1.08), (-1.95, .88), (-2.15, 0), (-2.4, -1.2)], .07)
        s.belt = prof([(-2.2, .97), (-1, .95), (1, .93)], .1); s.gw = prof([(-2.3, .52), (-1.9, .66), (-1.4, .765), (-.8, .81), (.3, .815), (.8, .785), (1.1, .72), (1.6, .60)], .12)
        s.sides(([(.86, .965), (.60, 1.075), (.18, 1.292), (-.10, 1.345), (-.45, 1.360), (-.86, 1.320), (-1.10, 1.225), (-1.44, 1.045), (-1.30, 1.000), (-.3, .975)], [.03, .3, .25, .3, .4, .3, .3, .05, .05, 0]), [
            ([(.60, .995), (.565, 1.062), (.17, 1.265), (-.10, 1.320), (-.275, 1.330), (-.262, .992)], [.02, .03, .2, .2, .02, .02]),
            ([(-.36, .994), (-.373, 1.335), (-.50, 1.336), (-.84, 1.298), (-1.045, 1.215), (-1.06, 1.012)], [.02, .02, .2, .2, .04, .02]),
            ([(-1.10, 1.014), (-1.095, 1.185), (-1.36, 1.050), (-1.27, 1.018)], .015), ([(.79, .983), (.64, 1.04), (.645, .985)], .008)])
        d = s.side(poly([(.985, .30), (.99, .62), (.955, .90), (.90, .975), (.62, 1.095), (.18, 1.322), (-.10, 1.375), (-.45, 1.390), (-.87, 1.350), (-1.13, 1.235), (-1.47, 1.045), (-1.40, .90), (-1.16, .745), (-.985, .56), (-.93, .30)], [.05, .1, .1, .05, .2, .3, .3, .4, .3, .3, .05, .1, .25, .2, .05]))
        s.gaps += [(d, None), (s.side(lambda x, z: (x + .315) + .04 * (z - .9)), lambda p: d(p) < 0.0)]
        s.gaps.append((s.top(poly([(.985, -.9), (.985, .60), (1.0, .69), (1.07, .735), (1.45, .725), (1.80, .685), (2.0, .60), (2.115, .30), (2.13, 0), (2.1, -.9)], [0, .1, .04, .05, .3, .3, .2, .3, .3, 0])), lambda p: p[:, 0] > .8))
        boot = poly([(-.9, -1.735), (.55, -1.735), (.665, -1.83), (.665, -2.16), (.655, -2.28), (.60, -2.44), (.52, -2.615), (-.9, -2.615)], [0, .06, .05, .05, .1, .1, .06, 0])
        s.gaps.append((lambda p: np.where((p[:, 2] > .5) & (p[:, 0] < -.9), boot(np.abs(p[:, 1]), p[:, 0] + p[:, 2] - 1.02), .3), None))
        s.gaps.append((lambda p: p[:, 2] - .605 - .05 * (p[:, 0] - 1.75), lambda p: (np.abs(p[:, 1]) > .55) & (p[:, 0] > 1.70))); s.gaps.append((lambda p: p[:, 2] - .63, lambda p: (np.abs(p[:, 1]) > .55) & (p[:, 0] < -1.66)))
        s.screen(([(1.02, -.9), (1.02, .70), (.96, .715), (.24, .595), (.205, .55), (.185, -.9)], [0, .03, .03, .06, .06, 0]), ([(.945, -.9), (.945, .655), (.90, .660), (.285, .555), (.255, .50), (.245, -.9)], [0, .03, .03, .06, .06, 0]), .95, 0)
        rs = poly([(-1.03, -.9), (-1.045, .50), (-1.08, .545), (-1.60, .665), (-1.665, .62), (-1.685, -.9)], [0, .06, .06, .05, .05, 0]); rw = lambda p: np.where((p[:, 2] > .98) & (p[:, 0] < -.7), rs(p[:, 0] - .16 * p[:, 1] ** 2, np.abs(p[:, 1])), .3)
        s.zones += [(rw, dict(off=.002, mat="trim", **GLOSS)), (lambda p: rw(p) + .025, dict(off=.0025, mat="glass"))]
        s.zones.append(headlamp(s.fore(poly([(.50, .632), (.72, .640), (1.2, .665), (1.2, .775), (.80, .752), (.52, .690)], [.02, .1, 0, 0, .1, .02]), 1.86, .9)))
        s.zones.append(taillamp(s.aft(poly([(.42, .79), (.62, .775), (1.2, .775), (1.2, .925), (.62, .930), (.42, .905)], [.02, .1, 0, 0, .1, .02]), -1.93, -.5)))
        s.zones.append((s.fore(poly([(0, .700), (.36, .690), (.47, .655), (.42, .590), (.30, .565), (0, .560), (-.4, .56), (-.4, .70)], [0, .1, .02, .04, .04, 0, 0, 0]), 1.9), HOLE(.06)))
        s.zones.append((s.fore(poly([(-.4, .40), (.50, .40), (.60, .305), (.52, .268), (-.4, .268)], [0, .03, .03, .02, 0]), 1.9), HOLE(.07)))
        s.zones.append((s.fore(poly([(.655, .435), (.80, .47), (.82, .33), (.69, .30)], .02), 1.8), dict(off=.03, mat="trim", wall=True, **GLOSS)))
        s.zones.append((s.aft(poly([(-.5, .325), (.62, .325), (.68, .1), (-.5, .1)], [0, .04, 0, 0]), -1.9), dict(off=.004, mat="trim", **PLASTIC))); s.zones.append((s.aft(poly([(-.4, .745), (.30, .745), (.32, .585), (-.4, .585)], [0, .03, .03, 0]), -1.9), None))

    def details(s):
        s.cockpit(.78, .955, [(-.12, .36), (-.12, -.36), (-.98, .34), (-.98, -.34)]); s.inn.add(rbox((.45, 1.3, .03), .012, **CLOTH), pos=(-1.52, 0, .99))
        for y in (.605, .70): s.projector(y, .690 + (y - .6) * .25, .026)
        s.m.both(s.bar([.50, .60, .72, .80], [.650, .653, .662, .674], True, .014, .010, .008, "lamp")); s.slats(.40, [.590, .615, .640, .665], .012); s.slats(.50, [.29, .315, .34, .365], .02, **PLASTIC)
        s.m.add(s.bar([-.36, 0, .36], [.698, .704, .698], True, -.001, .010, .012, "trim", **CHROME)); s.m.both(s.bar([.67, .735, .80], [.375, .388, .40], True, .012, .008, .010, "lamp"))
        s.brake.both(s.bar([.46, .60, .75], [.895, .905, .900], False, .013, .010, .018, "tail")); s.brake.both(s.bar([.46, .60, .74], [.812, .806, .808], False, .013, .010, .014, "tail")); s.bulbs(np.linspace(.47, .74, 8), .857, .012, lambda y: y > .6)
        s.brake.add(rbox((.012, .26, .014), .004, mat="tail"), pos=(-1.10, 0, s.above(-1.09)[0][0][2] - .022)); s.handle(-.12, .815); s.handle(-.98, .835)
        s.mirror(.70, .985); s.number(.480, True, "AE 0731"); s.number(.665, False, "AE 0731"); s.wiper(.62, .955, -.02, .73); s.wiper(-.02, .985, -.60, .72); s.fin(-.92); s.m.both(ring(.030, .036, .09, .002, 28, **CHROME), frame((-1, 0, -.05)), (-2.065, .55, .262))
        s.trimline([(x, .238) for x in np.linspace(.96, -.92, 16)], .03, .018, .002, **PLASTIC); s.trimline([(.84, .962), (.55, .968), (0, .974), (-.5, .980), (-1.0, .990), (-1.30, 1.003), (-1.42, 1.036)], .008, .006, .001, **CHROME)


class Suv(Car):
    name, H, R, ra, zb, ratio = "suv", 1.68, 0.35, 0.392, 0.235, 0.50
    flare, scoop, scoop_z, ridge, ridge_y, tumble, back_curve, tailgate = 0.024, 0.014, 0.58, 0.018, 0.52, 0.34, 0.12, True
    c_rear, roof_crown, k_belt = 0.13, 0.05, 0.065

    def design(s):
        s.plan = prof([(-2.3, .80), (-2.0, .85), (-1.5, .882), (-.8, .892), (.8, .892), (1.5, .880), (1.95, .85), (2.3, .78)], .13)
        s.sect = prof([(-.75, -.09), (-.60, -.03), (-.34, -.004), (-.10, -.012), (-.006, .006), (.03, -.006), (.12, -.022), (.4, -.12)], .010)
        s.crease = prof([(-2.3, .965), (-1, .93), (.5, .895), (1.6, .865), (2.3, .84)], .2)
        s.hood = prof([(-2.4, 1.07), (-1.4, 1.06), (-.6, 1.045), (.4, 1.035), (.98, 1.065), (1.2, 1.06), (1.7, 1.015), (1.98, .945), (2.12, .86), (2.3, .70)], .05)
        s.front = prof([(.1, 2.02), (.24, 2.08), (.34, 2.15), (.5, 2.185), (.68, 2.185), (.80, 2.165), (.90, 2.10), (1.0, 1.98)], .025)
        s.rear = prof([(.1, -1.98), (.28, -2.05), (.40, -2.125), (.6, -2.145), (.72, -2.12), (.86, -2.095), (1.08, -2.085), (1.13, -2.05), (1.54, -1.80), (1.60, -1.80), (1.75, -1.86)], .016)
        s.roof = prof([(2.2, -1.2), (1.65, .6), (1.10, 1.045), (.36, 1.52), (.0, 1.632), (-.45, 1.665), (-1.1, 1.645), (-1.75, 1.585), (-2.2, 1.53)], .075)
        s.belt = prof([(-2.2, 1.07), (-1, 1.045), (1, 1.02)], .1); s.gw = prof([(-2.3, .66), (-1.8, .775), (-1.3, .825), (-.8, .84), (.3, .842), (.8, .815), (1.1, .75), (1.6, .62)], .12)
        s.sides(([(.95, 1.06), (.66, 1.20), (.32, 1.415), (.05, 1.500), (-.45, 1.540), (-1.0, 1.525), (-1.52, 1.475), (-1.78, 1.34), (-1.66, 1.17), (-1.3, 1.10), (-.3, 1.07)], [.03, .3, .25, .3, .4, .3, .06, .06, .1, .1, 0]), [
            ([(.68, 1.090), (.635, 1.178), (.30, 1.390), (.04, 1.475), (-.275, 1.505), (-.262, 1.088)], [.02, .03, .2, .2, .02, .02]), ([(-.36, 1.092), (-.373, 1.510), (-.55, 1.512), (-1.00, 1.496), (-1.12, 1.482), (-1.14, 1.115)], [.02, .02, .3, .2, .03, .03]),
            ([(-1.20, 1.122), (-1.18, 1.480), (-1.50, 1.448), (-1.735, 1.330), (-1.62, 1.185), (-1.30, 1.128)], [.02, .02, .05, .05, .08, .05]), ([(.88, 1.080), (.72, 1.155), (.725, 1.083)], .008)])
        d = s.side(poly([(.99, .36), (.995, .72), (.975, 1.0), (.94, 1.065), (.67, 1.225), (.32, 1.448), (.05, 1.532), (-.45, 1.572), (-1.0, 1.557), (-1.165, 1.54), (-1.19, 1.12), (-1.17, .90), (-.99, .68), (-.93, .36)], [.05, .1, .1, .05, .2, .3, .3, .4, .3, .05, .2, .2, .2, .05]))
        s.gaps += [(d, None), (s.side(lambda x, z: (x + .315) + .035 * (z - .9)), lambda p: d(p) < 0.0)]
        s.gaps.append((s.top(poly([(1.04, -.9), (1.04, .62), (1.055, .72), (1.12, .765), (1.45, .755), (1.78, .72), (1.93, .64), (2.02, .30), (2.03, 0), (2.0, -.9)], [0, .1, .04, .05, .3, .2, .15, .3, .3, 0])), lambda p: (p[:, 0] > .8) & (p[:, 2] > .8)))
        s.gaps.append((s.aft(poly([(-.9, 1.60), (.58, 1.60), (.655, 1.48), (.69, 1.12), (.70, .90), (.69, .66), (.64, .60), (-.9, .60)], [0, .08, .1, .15, .1, .1, .05, 0]), -1.62), None))
        s.gaps.append((lambda p: p[:, 2] - .70 - .05 * (p[:, 0] - 1.77), lambda p: (np.abs(p[:, 1]) > .55) & (p[:, 0] > 1.72))); s.gaps.append((lambda p: p[:, 2] - .70, lambda p: (np.abs(p[:, 1]) > .695) & (p[:, 0] < -1.69)))
        s.screen(([(1.09, -.9), (1.09, .73), (1.03, .745), (.37, .645), (.325, .60), (.305, -.9)], [0, .03, .03, .06, .06, 0]), ([(1.005, -.9), (1.005, .685), (.96, .695), (.405, .605), (.375, .55), (.365, -.9)], [0, .03, .03, .06, .06, 0]), 1.03, .1)
        s.zones.append((s.aft(poly([(-.9, 1.545), (.56, 1.535), (.61, 1.47), (.665, 1.155), (.62, 1.115), (-.9, 1.10)], [0, .05, .05, .05, .04, 0]), -1.62), dict(off=.002, mat="trim", **GLOSS)))
        s.zones.append((s.aft(poly([(-.9, 1.505), (.53, 1.495), (.57, 1.45), (.625, 1.175), (.59, 1.150), (-.9, 1.135)], [0, .04, .04, .04, .04, 0]), -1.62), dict(off=.0025, mat="glass")))
        s.zones.append((lambda p: np.where(np.abs(p[:, 1]) > .5, np.minimum(s.arch(p[:, 0], p[:, 2], s.ra + .055), p[:, 2] - .355), .3), dict(off=0.0, mat="trim", under_gap=True, **PLASTIC)))
        s.zones.append(headlamp(s.fore(poly([(.52, .775), (.70, .765), (1.2, .775), (1.2, .905), (.80, .888), (.54, .850)], [.02, .1, 0, 0, .1, .02]), 1.80, .5)))
        s.zones.append(taillamp(s.aft(poly([(.50, .90), (.70, .87), (1.2, .87), (1.2, 1.06), (.70, 1.04), (.50, 1.0)], [.03, .1, 0, 0, .1, .03]), -1.86, -.3)))
        s.zones.append((s.fore(poly([(-.4, .835), (.40, .830), (.47, .79), (.42, .64), (.34, .595), (-.4, .595)], [0, .03, .03, .05, .04, 0]), 1.85), HOLE(.06)))
        s.zones.append((s.fore(poly([(-.4, .435), (.60, .435), (.70, .30), (.70, .1), (-.4, .1)], [0, .05, .05, 0, 0]), 1.85), dict(off=.006, mat="trim", **PLASTIC))); s.zones.append((s.fore(poly([(-.4, .415), (.46, .415), (.52, .345), (-.4, .345)], [0, .02, .02, 0]), 1.85), HOLE(.06)))
        s.zones.append((s.fore(poly([(.67, .60), (.79, .615), (.81, .50), (.70, .49)], .02), 1.75), dict(off=.03, mat="trim", wall=True, **GLOSS)))
        s.zones.append((s.aft(poly([(-.5, .50), (1.0, .50), (1.0, .1), (-.5, .1)], 0), -1.80), dict(off=.004, mat="trim", **PLASTIC))); s.zones.append((s.aft(poly([(-.4, .87), (.30, .87), (.32, .70), (-.4, .70)], [0, .03, .03, 0]), -1.9), None))

    def details(s):
        s.cockpit(.84, 1.055, [(-.10, .37), (-.10, -.37), (-.98, .35), (-.98, -.35)], .30)
        for y in (.615, .715): s.projector(y, .822 + (y - .6) * .12, .027)
        s.m.both(s.bar([.53, .62, .74, .82], [.862, .872, .884, .890], True, .013, .009, .009, "lamp")); s.m.both(s.bar([.53, .62, .74, .82], [.782, .778, .780, .784], True, .013, .009, .007, "lamp"))
        s.slats(.43, [.63, .675, .72, .765, .805], .010, .022, .016, **{**CHROME, "col": (.25, .25, .26), "rough": .25}); s.slats(.47, [.37, .392], .02, **PLASTIC); s.m.both(cyl(.038, .012, .003, 24, col=(.6, .62, .64), rough=.1, metal=.8), frame((1, .1, 0)), s.on(.74, .553, inset=.022)[0][0])
        s.brake.both(s.bar([.54, .66, .78], [.995, 1.015, 1.022], False, .013, .010, .020, "tail")); s.brake.both(s.bar([.54, .66, .78], [.915, .895, .890], False, .013, .010, .014, "tail")); s.bulbs(np.linspace(.56, .77, 6), .955, .014, lambda y: y > .66); s.chmsl(1.575)
        s.handle(-.12, .925); s.handle(-1.0, .945); s.mirror(.78, 1.08, 1.08); s.number(.515, True, "GR 4082"); s.number(.785, False, "GR 4082"); s.wiper(.64, 1.02, -.02, .80); s.wiper(-.02, 1.05, -.62, .79); s.fin(-1.45)
        skid = dict(col=(.45, .46, .47), rough=.4, metal=.8); s.m.add(s.bar([-.42, -.2, 0, .2, .42], [.312] * 5, True, .002, .012, .045, "trim", **skid)); s.m.add(s.bar([-.38, -.2, 0, .2, .38], [.355] * 5, False, .002, .012, .045, "trim", **skid))
        x = np.linspace(.02, -1.5, 18); p, n = s.above(x, np.interp(x, [-1.5, -.6, .02], [.575, .605, .585])); r = p + [0, 0, .045]; r = np.vstack([p[0] + [.06, 0, .0], p[0] + [.03, 0, .028], r[1:-1], p[-1] + [-.02, 0, .028], p[-1] + [-.05, 0, .0]])
        s.out.both(sweep(r[[0, 2, 7, 13, -3, -1]], circle(.012, 5, 1.3), up=(0, 0, 1), col=(.5, .51, .53), rough=.3, metal=.9))
        s.m.both(sweep(spline(r, 3), circle(.011, 10, 1.3), up=(0, 0, 1), col=(.5, .51, .53), rough=.3, metal=.9))
        for i in (6, 12): s.m.both(rbox((.06, .022, .05), .009, **GLOSS), pos=p[i] + [0, 0, .02])
        s.trimline([(x, .43) for x in np.linspace(.90, -.86, 16)], .035, .012, .001, **{**CHROME, "rough": .3, "col": (.4, .41, .42)})


class Van(Car):
    name, H, R, ra, zb, ratio = "van", 1.90, 0.33, 0.375, 0.215, 0.50
    flare, scoop, scoop_z, ridge, ridge_y, tumble, back_curve, tailgate = 0.016, 0.016, 0.60, 0.014, 0.50, 0.115, 0.0, True
    c_rear, c_front, roof_crown, k_roof, k_belt, crown = 0.055, 0.24, 0.04, 0.09, 0.06, 0.07

    def design(s):
        s.plan = prof([(-2.3, .865), (-1.9, .885), (-1.2, .892), (.8, .892), (1.4, .882), (1.9, .85), (2.3, .78)], .13)
        s.sect = prof([(-.85, -.09), (-.70, -.03), (-.40, -.004), (-.10, -.010), (-.006, .005), (.03, -.004), (.12, -.014), (.5, -.06)], .010)
        s.crease = prof([(-2.3, 1.0), (-1, .99), (.5, .97), (1.6, .93), (2.3, .88)], .2)
        s.hood = prof([(-2.4, 1.15), (.8, 1.14), (1.25, 1.155), (1.5, 1.12), (1.8, 1.045), (2.02, .945), (2.14, .84), (2.3, .68)], .05)
        s.front = prof([(.1, 2.02), (.22, 2.08), (.32, 2.17), (.5, 2.205), (.66, 2.20), (.80, 2.165), (.90, 2.10), (1.0, 1.99)], .025)
        s.rear = prof([(.1, -2.10), (.28, -2.15), (.36, -2.20), (.52, -2.215), (.58, -2.175), (1.1, -2.165), (1.4, -2.145), (1.8, -2.09), (1.95, -2.06)], .014)
        s.roof = prof([(2.2, -1.2), (1.8, .75), (1.36, 1.135), (.66, 1.69), (.32, 1.825), (-.1, 1.872), (-1.0, 1.88), (-2.0, 1.855), (-2.4, 1.84)], .085)
        s.belt = prof([(-2.2, 1.14), (1, 1.12)], .1); s.gw = prof([(-2.3, .845), (-1.8, .862), (-.8, .868), (.5, .866), (.95, .845), (1.3, .79), (1.8, .66)], .12)
        s.sides(([(1.20, 1.115), (.92, 1.325), (.60, 1.560), (.44, 1.625), (.10, 1.645), (.08, 1.105)], [.03, .3, .2, .1, .03, .03]), [([(.885, 1.135), (.865, 1.325), (.58, 1.535), (.43, 1.600), (.135, 1.618), (.118, 1.130)], [.02, .03, .2, .1, .03, .03]), ([(1.12, 1.137), (.935, 1.275), (.945, 1.137)], .01)])
        fd = s.side(poly([(1.0, .33), (1.02, .75), (1.17, 1.02), (1.22, 1.13), (.93, 1.355), (.61, 1.592), (.44, 1.662), (.05, 1.685), (.02, .33)], [.05, .3, .1, .04, .3, .2, .1, .04, .04])); s.gaps.append((fd, None))
        s.gaps.append((s.side(poly([(.30, .33), (.30, 1.68), (-.92, 1.70), (-.92, .95), (-.935, .33)], [0, 0, .06, 0, .04])), lambda p: (fd(p) > -s.gap) & (p[:, 0] < .035)))          # its front edge is the gap of the front door
        s.gaps.append((s.top(poly([(1.42, -.9), (1.40, .66), (1.42, .745), (1.48, .775), (1.66, .765), (1.88, .70), (1.985, .60), (2.05, .30), (2.06, 0), (2.0, -.9)], [0, .1, .03, .04, .2, .2, .1, .3, .3, 0])), lambda p: (p[:, 0] > 1.1) & (p[:, 2] > .85)))
        r = s.aft(poly([(-.9, 1.765), (.655, 1.765), (.755, 1.62), (.795, 1.0), (.795, .60), (-.9, .60)], [0, .08, .3, .3, .04, 0]), -1.98); s.gaps += [(r, None), (lambda p: np.where(p[:, 0] < -1.9, p[:, 1] - .0045, .3), lambda p: r(p) < 0)]
        s.gaps.append((lambda p: p[:, 2] - .70 - .05 * (p[:, 0] - 1.77), lambda p: (np.abs(p[:, 1]) > .55) & (p[:, 0] > 1.70)))
        s.screen(([(1.375, -.9), (1.375, .77), (1.32, .785), (.66, .705), (.60, .66), (.575, -.9)], [0, .03, .03, .06, .06, 0]), ([(1.285, -.9), (1.285, .725), (1.24, .735), (.70, .665), (.665, .61), (.645, -.9)], [0, .03, .03, .06, .06, 0]), 1.1, .3)
        g = poly([(.075, 1.62), (.56, 1.61), (.64, 1.53), (.665, 1.20), (.62, 1.15), (.075, 1.15)], .04); s.zones.append((s.aft(g, -1.98), dict(off=.002, mat="trim", **GLOSS))); s.zones.append((s.aft(lambda y, z: g(y, z) + .03, -1.98), dict(off=.0025, mat="glass")))
        clad = lambda p: np.where(np.abs(p[:, 1]) > .5, np.minimum(np.abs(p[:, 2] - .55) - .045, np.maximum(p[:, 2] - .315, np.abs(p[:, 0]) - 1.1)), .3); s.zones.append((lambda p: np.maximum(clad(p), np.maximum(p[:, 0] - 1.72, -1.75 - p[:, 0])), dict(off=-.004, mat="trim", under_gap=True, **PLASTIC)))
        s.zones.append(headlamp(s.fore(poly([(.54, .735), (.72, .735), (1.2, .76), (1.2, 1.02), (.82, .955), (.60, .865)], [.03, .1, 0, 0, .1, .03]), 1.74, .55))); s.zones.append(taillamp(s.aft(poly([(.822, .72), (1.2, .72), (1.2, 1.16), (.815, 1.16)], [.02, 0, 0, .02]), -2.02, 0)))
        s.zones.append((s.fore(poly([(-.4, .845), (.38, .84), (.46, .80), (.42, .70), (-.4, .70)], [0, .04, .03, .04, 0]), 1.85), HOLE(.06))); s.zones.append((s.fore(lambda y, z: z - .64, 1.5), dict(off=0, mat="trim", **PLASTIC))); s.zones.append((s.fore(poly([(-.4, .435), (.52, .435), (.56, .30), (-.4, .30)], [0, .03, .03, 0]), 1.85), HOLE(.06)))
        s.zones.append((s.fore(poly([(.66, .47), (.79, .48), (.80, .36), (.68, .35)], .02), 1.75), dict(off=.03, mat="trim", wall=True, **GLOSS))); s.zones.append((s.aft(lambda y, z: z - .575, -1.5), dict(off=0, mat="trim", under_gap=True, **PLASTIC)))

    def details(s):
        s.cockpit(1.12, 1.135, [(.22, .38), (.22, -.38)], .33); s.inn.add(rbox((.03, 1.50, 1.25), .01, **{**CLOTH, "col": (.09, .09, .09)}), pos=(-.14, 0, .98)); s.projector(.70, .845, .038); s.projector(.625, .785, .022)
        s.m.both(s.bar([.61, .67, .73, .785], [.862, .886, .908, .926], True, .013, .009, .009, "lamp")); s.slats(.42, [.725, .765, .805], .008, .022, .016, **PLASTIC); s.slats(.52, [.33, .37, .41], .02, **PLASTIC); s.m.add(s.bar([-.41, 0, .41], [.782, .786, .782], True, -.004, .012, .014, "trim", **CHROME))
        s.m.both(cyl(.040, .012, .003, 24, col=(.6, .62, .64), rough=.1, metal=.8), frame((1, .1, 0)), s.on(.73, .415, inset=.022)[0][0])
        for z in (.80, 1.09): s.brake.both(rbox((.02, .052, .09 if z > 1 else .06), .008, mat="tail"), pos=s.on(.842, z, False, .024)[0][0])
        s.bulbs([.842], .90, .018, lambda y: False); s.bulbs([.842], .98, .018, lambda y: True); s.chmsl(1.80)
        s.handle(.14, 1.01); s.handle(-.78, 1.01); s.mirror(1.02, 1.12, 1.18, "trim"); s.number(.50, True, "VN 2260"); s.number(.665, False, "VN 2260"); s.m.add(rbox((.03, .04, .16), .012, **PLASTIC), pos=s.on(-.09, .98, False)[0][0] + [-.012, 0, 0])
        for z in (.78, 1.35): s.m.both(rbox((.022, .06, .05), .009, mat="paint"), pos=s.on(.79, z, False)[0][0] + [-.004, 0, 0])
        for y in (.36, -.36): p = s.on(y, 1.16, False)[0][0]; s.m.add(tube([p + [-.014, .0, 0], p + [-.004, .02, .30]], .006, 8, **BLACK))
        s.wiper(.68, 1.29, -.02, 1.02); s.wiper(-.02, 1.34, -.66, 1.02); p = s.above(.42)[0][0]; s.m.add(tube([p, p + [-.02, 0, .03], p + [-.20, 0, .20]], .003, 8, **BLACK)); s.m.add(cyl(.016, .012, .003, 16, **BLACK), pos=p)
        s.trimline([(x, 1.063) for x in np.linspace(-.965, -1.90, 12)], .026, .007, .001, **PLASTIC); s.trimline([(x, 1.063) for x in np.linspace(-.975, -1.89, 12)], .008, .003, .005, **STEEL); p, n = s.above(np.linspace(.30, -1.95, 20), .60); s.m.both(sweep(p + n * .001, rrect(.022, .008, .003), up=(0, 0, 1), **BLACK))


def main():
    want = (sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []) or ["parts", "sedan", "suv", "van"]
    if "parts" in want:
        im = atlas(); M = np.stack([A(1, 0, 0), A(0, 0, -1), A(0, 1, 0)], 1); nodes = []       # axis Z -> Y, outer side to the left
        for i, (k, R, r, w) in enumerate((("sedan", .33, .205, .205), ("suv", .35, .218, .225), ("van", .33, .200, .200))):
            m = Mesh(); m.add(tyre(R, r, w), M); m.add(rim(k, r, w), M); nodes.append(("wheel_" + k, m, (i, 0, 0), None)); q = Mesh(); q.add(far_wheel(k, R, r, w), M); nodes.append(("wheel_%s_far" % k, q, (i, 0, 1), None)); print(k, "wheel", m.tris())
        h = Mesh(); h.add(hub(), M); nodes.append(("hub", h, (3, 0, 0), None)); print("hub", h.tris())
        save(os.path.join(OUT, "ground_parts.glb"), nodes, im, {"trim": dict(base="ground_atlas", normal="ground_atlas_n", occlusion="ground_grime")})
    for c in (Sedan, Suv, Van):
        if c.name in want:
            s = c().build(); save(os.path.join(OUT, "ground_%s.glb" % c.name), [("body", s.m, (0, 0, 0), None), ("inner", s.inn, (0, 0, 0), "body"), ("brake", s.brake, (0, 0, 0), "body"), ("body_far", s.far(), (0, 0, 0), "body")])


if __name__ == "__main__":
    main()
