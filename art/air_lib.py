"""Mesh kit for the aircraft: solids with real bevels, lofts with panel gaps, plates, wires. Metres, X forward, Y left, Z up.
Vertex data read by the shader in sim/world/models_air.gd: UV tile coordinates, UV2 (material tile, +0.25 on worn edges; tint),
colour (rgb, occlusion baked by Cycles)."""
import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector, geometry

PAINT, CARBON, PLASTIC, METAL, COPPER, PCB, WEB, LIPO, SMART, DECAL, GLASS, LED, BOX, SEAT, TPU, GLOSS = range(16)
TILE = {PAINT: .25, CARBON: .024, PLASTIC: .05, METAL: .05, COPPER: .006, WEB: .02, SEAT: .3, TPU: .012, GLOSS: .1}
EDGE = .25
DARK = (.035, .036, .040)
GREY = (.12, .122, .128)
STEEL = (.50, .50, .52)
ALU = (.62, .63, .66)
BLACK = (.012, .012, .014)
TAU = 2 * np.pi


def V(*a):
    return np.array(a, float)


def unit(v):
    v = np.asarray(v, float)
    return v / max(np.linalg.norm(v), 1e-12)


def frame(z, x=None):
    """Rotation whose third axis is z"""
    z = unit(z)
    x = np.asarray(x if x is not None else ((1, 0, 0) if abs(z[0]) < .9 else (0, 1, 0)), float)
    x = unit(x - z * x.dot(z))
    return np.stack([x, np.cross(z, x), z], 1)


def rot(axis, deg):
    return np.array(Matrix.Rotation(np.radians(deg), 3, axis))


class M:
    """One mesh being built"""
    def __init__(s, k=1.0):
        s.v, s.f, s.uv, s.a, s.n, s.k = [], [], [], [], 0, k      # k: size of texture tiles

    def tl(s, m):
        return TILE.get(int(m), 1.0) * s.k

    def add(s, v, faces, mat, col=(1, 1, 1), tint=0, uv=None, fuv=None):
        """uv: per vertex, fuv: per face corner, else projected from the side the face looks to. mat may be a list of (mat, col, tint)"""
        v = np.asarray(v, float)
        per = isinstance(mat, list)
        for i, f in enumerate(faces):
            f = [int(x) for x in f]
            m, c, tn = mat[i] if per else (mat, col, tint)
            if fuv is not None:
                q = fuv[i]
            elif uv is not None:
                q = [uv[x] for x in f]
            else:
                q = proj(v[f], s.tl(m))
            s.f.append([x + s.n for x in f])
            s.uv.extend((float(x[0]), float(x[1])) for x in q)
            s.a.extend([(m, tn, *c)] * len(f))
        s.v.append(v)
        s.n += len(v)

    # --- solids
    def rbox(s, c, size, r, mat, col=(1, 1, 1), tint=0, R=None, seg=1, fit=0):
        """Box with rounded edges. fit 1: the tile covers every side once, 2: the ends stay plain"""
        h = np.asarray(size, float) / 2
        r = min(r, h.min() * .98)
        e = r * (np.tan(np.linspace(0, np.pi / 4, seg + 1)) if seg > 1 else np.array([0, 1.]))
        idx, vs, fs, ms = {}, [], [], []
        ax = [np.concatenate([-(x - r) - e[::-1], (x - r) + e]) for x in h]

        def vid(p):
            k = tuple(np.round(p, 7))
            if k not in idx:
                idx[k] = len(vs)
                core = np.clip(p, -(h - r), h - r)
                vs.append(core + unit(p - core) * r)
            return idx[k]
        for a in range(3):
            b, d = (a + 1) % 3, (a + 2) % 3
            for sg in (-1, 1):
                for i in range(len(ax[b]) - 1):
                    for j in range(len(ax[d]) - 1):
                        q = []
                        for (ii, jj) in ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)):
                            p = np.zeros(3)
                            p[a], p[b], p[d] = sg * h[a], ax[b][ii], ax[d][jj]
                            q.append(vid(p))
                        fs.append(q if sg > 0 else q[::-1])
                        ms.append((mat if i == seg and j == seg else mat + EDGE, col, tint))
        v = np.array(vs)
        fuv = [_fit(v[f] / h / 2 + .5, v[f], fit) for f in fs] if fit else [proj(v[f], s.tl(mat)) for f in fs]
        if R is not None:
            v = v @ np.asarray(R).T
        s.add(v + np.asarray(c), fs, ms, fuv=fuv)

    def lathe(s, prof, mat, col=(1, 1, 1), tint=0, o=(0, 0, 0), R=None, seg=24, a0=0.0):
        """Profile [(r, z)...] from the bottom up the outside; r = 0 closes it. A profile point may carry (mat, col, tint) for the ring above it"""
        vs, uv, rings, L = [], [], [], 0.0
        t = s.tl(mat)
        rm = max(p[0] for p in prof)
        nu = max(round(TAU * rm / t), 1)
        for i, p in enumerate(prof):
            r, z = p[0], p[1]
            if i:
                L += np.hypot(r - prof[i - 1][0], z - prof[i - 1][1])
            if r < 1e-9:
                rings.append([len(vs)] * (seg + 1))
                vs.append((0, 0, z)); uv.append((0, L / t))
            else:
                k = len(vs)
                rings.append([k + j % seg for j in range(seg + 1)])
                for j in range(seg):
                    a = a0 + TAU * j / seg
                    vs.append((r * np.cos(a), r * np.sin(a), z)); uv.append((0, L / t))
        fs, ms, fuv = [], [], []
        for i in range(len(prof) - 1):
            a, b = rings[i], rings[i + 1]
            m = prof[i][2] if len(prof[i]) > 2 else (mat, col, tint)
            dr, dz = abs(prof[i + 1][0] - prof[i][0]), abs(prof[i + 1][1] - prof[i][1])
            if min(dr, dz) > .35 * max(dr, dz) and np.hypot(dr, dz) < .16 * rm:
                m = (m[0] + EDGE, m[1], m[2])
            for j in range(seg):
                c = [(a[j], j), (a[j + 1], j + 1), (b[j + 1], j + 1), (b[j], j)]
                c = [x for n, x in enumerate(c) if x[0] != c[n - 1][0]]
                if len(c) > 2:
                    fs.append([x[0] for x in c]); ms.append(m)
                    fuv.append([(x[1] / seg * nu, uv[x[0]][1]) for x in c])
        v = np.array(vs, float)
        if R is not None:
            v = v @ np.asarray(R).T
        s.add(v + np.asarray(o), fs, ms, fuv=fuv)

    def cyl(s, a, b, r, mat, col=(1, 1, 1), tint=0, r2=None, ch=None, seg=16):
        a, b = np.asarray(a, float), np.asarray(b, float)
        L = np.linalg.norm(b - a)
        r2 = r if r2 is None else r2
        c = min(r, L) * .12 if ch is None else ch
        s.lathe([(0, 0), (r - c, 0), (r, c), (r2, L - c), (r2 - c, L), (0, L)], mat, col, tint, a, frame(b - a), seg)

    def tube(s, pts, r, mat, col=(1, 1, 1), tint=0, seg=10, cap=True, flat=1.0, wide=None):
        """Sweep of a circle (or an ellipse: wide along the given axis) along a path. r: number or one per point"""
        p = np.asarray(pts, float)
        n = len(p)
        r = np.broadcast_to(r, (n,))
        t = np.gradient(p, axis=0)
        t /= np.maximum(np.linalg.norm(t, axis=1)[:, None], 1e-12)
        x = unit(wide) if wide is not None else frame(t[0])[:, 0]
        L = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))])
        tl = s.tl(mat)
        nu = max(round(TAU * r.max() / tl), 1)
        vs = []
        a = np.arange(seg) / seg * TAU
        for i in range(n):
            x = unit(x - t[i] * x.dot(t[i]))
            y = np.cross(t[i], x)
            vs.extend(p[i] + r[i] * (np.cos(b) * x + np.sin(b) * y * flat) for b in a)
        fs, fuv = [], []
        for i in range(n - 1):
            for j in range(seg):
                k = (j + 1) % seg
                fs.append([i * seg + j, i * seg + k, (i + 1) * seg + k, (i + 1) * seg + j])
                fuv.append([(j / seg * nu, L[i] / tl), ((j + 1) / seg * nu, L[i] / tl), ((j + 1) / seg * nu, L[i + 1] / tl), (j / seg * nu, L[i + 1] / tl)])
        if cap:
            for i, f in ((0, list(range(seg))[::-1]), (n - 1, [(n - 1) * seg + j for j in range(seg)])):
                fs.append(f); fuv.append([(np.cos(b) * r[i] / tl, np.sin(b) * r[i] / tl) for b in a])
        s.add(vs, fs, mat, col, tint, fuv=fuv)

    def wire(s, pts, r, col=BLACK, n=5, seg=6):
        s.tube(spline(pts, n), r, GLOSS, col, seg=seg, cap=False)

    def plate(s, outline, holes, z, t, mat=CARBON, col=(1, 1, 1), tint=0, ch=.0004, T=None, side=.6):
        """Flat part with holes and broken edges. T: function points -> points; side: how dark the cut edge is"""
        loops = [ccw(outline)] + [ccw(h)[::-1] for h in holes]
        vs, fs, ms, tops, bots = [], [], [], [], []
        dk = tuple(np.multiply(col, side))
        cut = PLASTIC if mat == CARBON else mat
        cc = tuple(np.multiply(dk, .075)) if mat == CARBON else dk
        for lp in loops:
            n = len(lp)
            d1 = lp - np.roll(lp, 1, 0); d2 = np.roll(lp, -1, 0) - lp
            n1 = np.stack([-d1[:, 1], d1[:, 0]], 1) / np.maximum(np.linalg.norm(d1, axis=1)[:, None], 1e-12)
            n2 = np.stack([-d2[:, 1], d2[:, 0]], 1) / np.maximum(np.linalg.norm(d2, axis=1)[:, None], 1e-12)
            b = n1 + n2
            b = b / np.maximum((b * b).sum(1)[:, None] / 2, .4)
            ins = lp + b * ch
            o = len(vs)
            for q, zz in ((ins, z), (lp, z + ch), (lp, z + t - ch), (ins, z + t)):
                vs.extend((x, y, zz) for x, y in q)
            for k in range(3):
                for i in range(n):
                    j = (i + 1) % n
                    fs.append([o + k * n + i, o + k * n + j, o + (k + 1) * n + j, o + (k + 1) * n + i])
                    ms.append((cut, cc, tint) if k == 1 else (mat + EDGE, col, tint))
            bots.append(list(range(o, o + n))); tops.append(list(range(o + 3 * n, o + 4 * n)))
        for ids, up in ((tops, True), (bots, False)):
            flat = [i for l in ids for i in l]
            for a, b, c in geometry.tessellate_polygon([[Vector((vs[i][0], vs[i][1], 0)) for i in l] for l in ids]):
                a, b, c = flat[a], flat[b], flat[c]
                A = (vs[b][0] - vs[a][0]) * (vs[c][1] - vs[a][1]) - (vs[b][1] - vs[a][1]) * (vs[c][0] - vs[a][0])
                if abs(A) < 1e-14:
                    continue
                fs.append([a, b, c] if (A > 0) == up else [a, c, b]); ms.append((mat, col, tint))
        v = np.array(vs, float)
        fuv = [proj(v[f], s.tl(m[0])) for f, m in zip(fs, ms)]       # before the part is moved, so the weave follows it
        s.add(T(v) if T else v, fs, ms, fuv=fuv)

    def loft(s, P, us, vs, mat=PAINT, col=(1, 1, 1), tint=1, closed=True, caps=(True, True), gu=(), gv=(), w=.0011, d=.0014, flip=False):
        """Surface P(u, v) (arrays -> points). gu: gaps across (u, v from, v to), gv: gaps along (v, u from, u to).
        mat may be a function (u, v) -> (mat, col, tint)"""
        us, vs = list(us), list(vs)
        su, sv = _span(P, us, vs)
        wu, wv = w / su, w / sv
        us = _ins(us, [g[0] for g in gu], wu)
        vs = _ins(vs, [g[0] for g in gv], wv)
        U, W = np.meshgrid(us, vs, indexing="ij")
        p = P(U, W)
        k = np.zeros(U.shape)
        if gu or gv:
            nn = _normal(P, U, W, flip)
            for c, a, b in gu:
                k[(np.abs(U - c) < 1e-9) & (W >= a - wv * 1.01) & (W <= b + wv * 1.01)] = 1
            for c, a, b in gv:
                k[(np.abs(W - c) < 1e-9) & (U >= a - wu * 1.01) & (U <= b + wu * 1.01)] = 1
            p = p - nn * (k * d)[..., None]
        nu, nv = len(us), len(vs)
        v = p.reshape(-1, 3)
        k = k.ravel()
        fs, ms = [], []
        for i in range(nu - 1):
            for j in range(nv if closed else nv - 1):
                q = (j + 1) % nv
                f = [i * nv + j, (i + 1) * nv + j, (i + 1) * nv + q, i * nv + q]
                fs.append(f[::-1] if flip else f)
                m = (mat, col, tint) if not callable(mat) else mat((us[i] + us[i + 1]) / 2, (vs[j] + (vs[q] if q else 1.0)) / 2)
                if k[f].sum() >= 2:                      # dirt in the gap
                    m = (m[0], tuple(np.multiply(m[1], .30)), m[2])
                ms.append(m)
        for i, on in ((0, caps[0]), (nu - 1, caps[1])):
            if on and closed:
                f = [i * nv + j for j in range(nv)]
                fs.append(f if (i == 0) != flip else f[::-1]); ms.append(ms[0] if i == 0 else ms[-1])
        s.add(v, fs, ms)

    def patch(s, P, u, v, rect, col=(.02, .02, .025), tint=1, off=.0004, n=(10, 6), swap=False, fu=False, fv=False):
        """Print on a loft: rect (x0, y0, x1, y1) of the decal tile, y down, on a loft with u forward. The print runs along u (swap: along v), fu, fv turn it over"""
        U, W = np.meshgrid(np.linspace(*u, n[0]), np.linspace(*v, n[1]), indexing="ij")
        p = (P(U, W) + _normal(P, U, W, True) * off).reshape(-1, 3)
        a, b = np.meshgrid(np.linspace(0, 1, n[0]), np.linspace(0, 1, n[1]), indexing="ij")
        a, b = (1 - a if fu else a), (1 - b if fv else b)
        if swap:
            a, b = b, a
        x = rect[0] + (rect[2] - rect[0]) * a
        y = 1 - (rect[1] + (rect[3] - rect[1]) * b)
        turn = (u[1] > u[0]) == (v[1] > v[0])
        fs = []
        for i in range(n[0] - 1):
            for j in range(n[1] - 1):
                f = [i * n[1] + j, (i + 1) * n[1] + j, (i + 1) * n[1] + j + 1, i * n[1] + j + 1]
                fs.append(f[::-1] if turn else f)
        s.add(p, fs, DECAL, col, tint, uv=np.stack([x.ravel(), y.ravel()], 1))

    def quad(s, c, ex, ey, rect, mat=DECAL, col=(1, 1, 1), tint=0):
        """Flat print: centre, half sides (their cross product looks outside)"""
        c, ex, ey = V(*c), V(*ex), V(*ey)
        x0, y0, x1, y1 = rect
        s.add([c - ex - ey, c + ex - ey, c + ex + ey, c - ex + ey], [[0, 1, 2, 3]], mat, col, tint, uv=[(x0, 1 - y1), (x1, 1 - y1), (x1, 1 - y0), (x0, 1 - y0)])

    def screw(s, p, d, D=.0035, col=(.09, .09, .10), seg=10, mat=METAL):
        """Button head with a socket"""
        s.lathe([(D * .5, 0), (D * .5, D * .22), (D * .40, D * .42), (D * .24, D * .48), (D * .22, D * .16, (mat, BLACK, 0)), (0, D * .14)], mat, col, 0, p, frame(d), seg)

    def dome(s, p, d, r, h, mat, col=(1, 1, 1), tint=0, seg=14, n=5):
        s.lathe([(r * np.cos(a), h * np.sin(a)) for a in np.linspace(0, np.pi / 2, n)][:-1] + [(0, h)], mat, col, tint, p, frame(d), seg)

    def take(s, o, T):
        """Copy of another mesh through T: points -> points (must not mirror)"""
        s.f.extend([x + s.n for x in f] for f in o.f)
        s.uv.extend(o.uv); s.a.extend(o.a)
        v = np.concatenate(o.v)
        s.v.append(T(v)); s.n += len(v)

    def object(s, name, at=(0, 0, 0), R=None, parent=None, sharp=38):
        me = bpy.data.meshes.new(name)
        v = np.concatenate(s.v) - np.asarray(at)
        if R is not None:
            v = v @ np.asarray(R)
        me.from_pydata(v.tolist(), [], s.f)
        a = np.array(s.a, np.float32)
        me.uv_layers.new(name="UVMap").data.foreach_set("uv", np.array(s.uv, np.float32).ravel())
        me.uv_layers.new(name="UV2").data.foreach_set("uv", np.stack([a[:, 0], 1 - a[:, 1]], 1).ravel())     # glTF turns v over
        c = me.color_attributes.new("Col", "FLOAT_COLOR", "CORNER")
        c.data.foreach_set("color", np.concatenate([a[:, 2:5], np.ones((len(a), 1), np.float32)], 1).ravel())
        me.color_attributes.active_color = c
        me.shade_smooth()
        me.set_sharp_from_angle(angle=np.radians(sharp))
        me.materials.append(material())
        if me.validate():
            print("CHECK", name, "had bad faces")
        o = bpy.data.objects.new(name, me)
        bpy.context.collection.objects.link(o)
        w = Matrix.Translation(Vector(at)) @ (Matrix(np.asarray(R).tolist()).to_4x4() if R is not None else Matrix())
        if parent:
            o.parent = parent
            o.matrix_parent_inverse = Matrix()
            o.matrix_basis = parent.matrix_world.inverted() @ w
        else:
            o.matrix_world = w
        bpy.context.view_layer.update()
        return o


def proj(p, t, q=None):
    """Texture coordinates of a face from the axis it looks along"""
    q = p if q is None else q
    n = np.abs(np.cross(q[1] - q[0], q[2] - q[0]) + (np.cross(q[2] - q[0], q[-1] - q[0]) if len(q) > 3 else 0))
    return p[:, [(1, 2), (0, 2), (0, 1)][int(np.argmax(n * (1, 1, 1.01)))]] / t


def _fit(p, q, mode):
    n = np.cross(q[1] - q[0], q[2] - q[0]) + (np.cross(q[2] - q[0], q[-1] - q[0]) if len(q) > 3 else 0)
    a = int(np.argmax(np.abs(n) * (1, 1, 1.01)))
    uv = p[:, [(1, 2), (0, 2), (0, 1)][a]]
    if (a == 1 and n[1] > 0) or (a == 0 and n[0] < 0):       # print reads the right way from outside
        uv = uv * (-1, 1) + (1, 0)
    if a == 0 and mode == 2:
        uv = uv * (1, .15) + (0, .80)
    return uv


def _normal(P, U, W, flip):
    e = 1e-4
    nn = np.cross(P(U + e, W) - P(U - e, W), P(U, W + e) - P(U, W - e))
    nn /= np.maximum(np.linalg.norm(nn, axis=-1)[..., None], 1e-15)
    return -nn if flip else nn


def _span(P, us, vs):
    U = np.linspace(us[0], us[-1], 60); W = np.linspace(vs[0], vs[-1], 60)
    a = P(U, np.full(60, vs[len(vs) // 4])); b = P(np.full(60, us[len(us) // 2]), W)
    return (np.linalg.norm(np.diff(a, axis=0), axis=1).sum() / max(us[-1] - us[0], 1e-9), np.linalg.norm(np.diff(b, axis=0), axis=1).sum() / max(vs[-1] - vs[0], 1e-9))


def _ins(xs, cs, w):
    for c in cs:
        xs = [x for x in xs if abs(x - c) > w * 1.6 or x in (xs[0], xs[-1])] + [c - w, c, c + w]
    return sorted(set(xs))


# --- 2D outlines

def ccw(p):
    p = np.asarray(p, float)
    a = np.sum(p[:, 0] * np.roll(p[:, 1], -1) - p[:, 1] * np.roll(p[:, 0], -1))
    return p if a > 0 else p[::-1]


def circle(x, y, r, n=12):
    a = np.arange(n) / n * TAU
    return np.stack([x + r * np.cos(a), y + r * np.sin(a)], 1)


def slot(a, b, r, n=5):
    a, b = V(*a), V(*b)
    t = np.arctan2(*(b - a)[::-1])
    q = np.linspace(-np.pi / 2, np.pi / 2, n)
    return np.concatenate([np.stack([b[0] + r * np.cos(t + q), b[1] + r * np.sin(t + q)], 1), np.stack([a[0] - r * np.cos(t + q), a[1] - r * np.sin(t + q)], 1)])


def fillet(pts, r, n=4):
    """Polygon with rounded corners; a point may carry its own radius as the third number"""
    out, m = [], len(pts)
    for i in range(m):
        p, a, b = V(*pts[i][:2]), V(*pts[i - 1][:2]), V(*pts[(i + 1) % m][:2])
        R = pts[i][2] if len(pts[i]) > 2 else r
        u, w = unit(a - p), unit(b - p)
        ang = np.arccos(np.clip(u.dot(w), -1, 1))
        if R <= 0 or ang > 3.1:
            out.append(p); continue
        d = min(R / np.tan(ang / 2), np.linalg.norm(a - p) * .48, np.linalg.norm(b - p) * .48)
        for t in np.linspace(0, 1, n + 1):
            out.append((1 - t) ** 2 * (p + u * d) + 2 * t * (1 - t) * p + t * t * (p + w * d))
    return np.array(out)


def sym(half):
    """Outline from its left half (x falling), mirrored over the X axis"""
    return list(half) + [(p[0], -p[1], *p[2:]) for p in half[::-1]]


def spline(pts, n=6):
    p = np.asarray(pts, float)
    q = np.concatenate([[2 * p[0] - p[1]], p, [2 * p[-1] - p[-2]]])
    out = []
    for i in range(1, len(q) - 2):
        for t in np.arange(n) / n:
            a, b, c, d = q[i - 1:i + 3]
            out.append(.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3))
    return np.array(out + [p[-1]])


def interp(xs, ys, x):
    """Smooth monotone curve through points"""
    xs, ys = np.asarray(xs, float), np.asarray(ys, float)
    h, d = np.diff(xs), np.diff(ys) / np.diff(xs)
    m = np.concatenate([[d[0]], np.where(d[:-1] * d[1:] > 0, 2 * d[:-1] * d[1:] / np.where(np.abs(d[:-1] + d[1:]) < 1e-12, 1, d[:-1] + d[1:]), 0), [d[-1]]])
    x = np.clip(x, xs[0], xs[-1])
    i = np.clip(np.searchsorted(xs, x, side="right") - 1, 0, len(xs) - 2)
    t = (x - xs[i]) / h[i]
    return (1 + 2 * t) * (1 - t) ** 2 * ys[i] + t * (1 - t) ** 2 * h[i] * m[i] + t * t * (3 - 2 * t) * ys[i + 1] + t * t * (t - 1) * h[i] * m[i + 1]


def sup(v, e):
    """Point of a superellipse: v 0..1 around, from +y over +z"""
    a = np.asarray(v) * TAU
    c, s = np.cos(a), np.sin(a)
    return np.sign(c) * np.abs(c) ** (2 / e), np.sign(s) * np.abs(s) ** (2 / e)


# --- scene

def material():
    return bpy.data.materials.get("air") or bpy.data.materials.new("air")


def mark(name, at):
    """Named point for the program"""
    o = bpy.data.objects.new(name, None)
    bpy.context.collection.objects.link(o)
    o.location = at
    return o


def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.samples = 48
    sc.cycles.device = "CPU"
    sc.world = bpy.data.worlds.new("w")


def _prints(o):
    """Vertices of the prints of an object"""
    me = o.data
    u = np.empty(len(me.loops) * 2, np.float32); me.uv_layers["UV2"].data.foreach_get("uv", u)
    li = np.empty(len(me.loops), np.int32); me.loops.foreach_get("vertex_index", li)
    k = np.zeros(len(me.vertices), bool)
    k[li[np.floor(u[::2] + .01) == DECAL]] = True
    return k


def bake(objs, dist, extra=()):
    """Occlusion of these objects by each other -> alpha of the vertex colour. A print lies a hair above its
    surface: it must not shade it, so it is taken away for the bake and gets the value of what is under it"""
    sc = bpy.context.scene
    was = {}
    for o in [*objs, *extra]:
        if o.type != "MESH" or "UV2" not in o.data.uv_layers:
            continue
        k = _prints(o)
        if k.any() and not k.all():
            co = np.empty(len(k) * 3, np.float32); o.data.vertices.foreach_get("co", co)
            no = np.empty(len(k) * 3, np.float32); o.data.vertices.foreach_get("normal", no)
            was[o] = (k, co.copy(), no.reshape(-1, 3))
            co.reshape(-1, 3)[k] = co.reshape(-1, 3)[k] * .01 + (0, 0, -500)
            o.data.vertices.foreach_set("co", co); o.data.update()
    sc.world.light_settings.distance = dist
    for o in sc.objects:
        o.hide_render = o.type == "MESH" and o not in objs and o not in extra
    for o in objs:
        me = o.data
        me.color_attributes.active_color = me.color_attributes.new("ao", "FLOAT_COLOR", "CORNER")
        for x in sc.objects:
            x.select_set(x is o)
        bpy.context.view_layer.objects.active = o
        bpy.ops.object.bake(type="AO", target="VERTEX_COLORS")
        me = o.data
        n = len(me.loops)
        q = np.empty(n * 4, np.float32); me.color_attributes["ao"].data.foreach_get("color", q)
        c = np.empty(n * 4, np.float32); me.color_attributes["Col"].data.foreach_get("color", c)
        li = np.empty(n, np.int32); me.loops.foreach_get("vertex_index", li)
        s = np.zeros(len(me.vertices)); w = np.zeros(len(me.vertices))      # one value per vertex keeps the vertex count low
        np.add.at(s, li, q[::4]); np.add.at(w, li, 1)
        s /= np.maximum(w, 1)
        if o in was:
            k, co, no = was[o]
            co = co.reshape(-1, 3)
            hull = np.flatnonzero(~k)
            for i in np.flatnonzero(k):
                d = ((co[hull] - co[i]) ** 2).sum(1) + 1e-9
                d[no[hull] @ no[i] < .5] += 1.0                  # not the far side of a plate
                j = np.argpartition(d, 4)[:4]
                s[i] = (s[hull[j]] / d[j]).sum() / (1 / d[j]).sum()
        c[3::4] = np.clip(.22 + .78 * s[li], 0, 1)
        me.color_attributes["Col"].data.foreach_set("color", c)
        me.color_attributes.remove(me.color_attributes["ao"])
        me.color_attributes.active_color = me.color_attributes["Col"]
    for o, (k, co, no) in was.items():
        o.data.vertices.foreach_set("co", co); o.data.update()


def reduce(o, name, target, drop, sharp=48):
    """Copy of an object with about `target` triangles: loose pieces smaller than `drop` metres go, the rest collapses"""
    me = o.data.copy()
    bm = bmesh.new(); bm.from_mesh(me)
    seen, gone, big = set(), [], []
    for v in bm.verts:
        if v.index in seen:
            continue
        st, sh = [v], []
        seen.add(v.index)
        while st:
            x = st.pop(); sh.append(x)
            for e in x.link_edges:
                y = e.other_vert(x)
                if y.index not in seen:
                    seen.add(y.index); st.append(y)
        q = np.array([x.co for x in sh])
        big.append((np.linalg.norm(np.ptp(q, axis=0)), sh))
    top = max(b[0] for b in big)
    for d, sh in big:
        if d < min(drop, top * .5):
            gone.extend(sh)
    bmesh.ops.delete(bm, geom=gone, context="VERTS")
    bmesh.ops.triangulate(bm, faces=bm.faces)
    bm.to_mesh(me); bm.free()
    n = len(me.polygons)
    r = o.copy(); r.data = me; r.name = me.name = name
    bpy.context.collection.objects.link(r)
    if n > target:
        # tile, tint and colour must not become blends: every look is a material slot of its own, faces keep theirs in a collapse
        first = np.empty(n, np.int32); me.polygons.foreach_get("loop_start", first)
        u2 = np.empty(len(me.loops) * 2, np.float32); me.uv_layers["UV2"].data.foreach_get("uv", u2); u2 = u2.reshape(-1, 2)
        c = np.empty(len(me.loops) * 4, np.float32); me.color_attributes["Col"].data.foreach_get("color", c); c = c.reshape(-1, 4)
        looks, ix = np.unique(np.round(np.hstack([u2, c[:, :3]])[first], 4), axis=0, return_inverse=True)
        ix = ix.ravel().astype(np.int32)
        for i in range(len(looks) - len(me.materials)):
            me.materials.append(None)
        me.polygons.foreach_set("material_index", ix)
        # borders of the painted bands stay where they are
        tint = looks[:, 1][ix]
        lo, hi = np.full(len(me.vertices), 9.), np.full(len(me.vertices), -9.)
        vi = np.empty(len(me.loops), np.int32); me.loops.foreach_get("vertex_index", vi)
        t = np.repeat(tint, 3)
        np.minimum.at(lo, vi, t); np.maximum.at(hi, vi, t)
        edge = np.flatnonzero(hi - lo > .5)
        md = r.modifiers.new("d", "DECIMATE"); md.ratio = target / n
        if len(edge) and not name.endswith("__shd"):
            g = r.vertex_groups.new(name="keep"); g.add(edge.tolist(), 1.0, "REPLACE")
            md.vertex_group = "keep"; md.invert_vertex_group = True; md.vertex_group_factor = 2.0
        for x in bpy.context.scene.objects:
            x.select_set(x is r)
        bpy.context.view_layer.objects.active = r
        bpy.ops.object.modifier_apply(modifier="d")
        me = r.data
        ix = np.empty(len(me.polygons), np.int32); me.polygons.foreach_get("material_index", ix)
        look = np.repeat(looks[ix], 3, axis=0)
        c = np.empty(len(me.loops) * 4, np.float32); me.color_attributes["Col"].data.foreach_get("color", c); c = c.reshape(-1, 4)
        c[:, :3] = look[:, 2:]
        me.uv_layers["UV2"].data.foreach_set("uv", look[:, :2].astype(np.float32).ravel())
        me.color_attributes["Col"].data.foreach_set("color", c.ravel())
        me.polygons.foreach_set("material_index", np.zeros(len(me.polygons), np.int32))
        r.vertex_groups.clear()
        while len(me.materials) > 1:
            me.materials.pop()
    r.data.shade_smooth()
    r.data.set_sharp_from_angle(angle=np.radians(sharp))
    return r


def lighten(size):
    """Every mesh gets four lighter levels and a caster of its shadow: <name>__1 .. __4, __shd. size: scale of the vehicle"""
    for o in [o for o in bpy.context.scene.objects if o.type == "MESH"]:
        n = sum(len(p.vertices) - 2 for p in o.data.polygons)
        big = n > 20000
        if o.name == "sitter":                   # a caster only
            n *= 60
        cut = 0 if o.name.startswith(("prop_", "fold_", "sitter")) else size
        for i, (k, d) in enumerate(((.50, .002), (.25, .005), (.14, .012), (.09 if big else .05, .030))):
            reduce(o, "%s__%d" % (o.name, i + 1), max(n * k, 60), d * cut)
        r = reduce(o, o.name + "__shd", max(n * (.05 if big else .018), 24), .050 * cut)
        if big:                                  # a little inside the surface, so that it does not shade the vehicle it belongs to
            r.data.update()
            co = np.empty(len(r.data.vertices) * 3, np.float32); r.data.vertices.foreach_get("co", co)
            no = np.empty(len(co), np.float32); r.data.vertices.foreach_get("normal", no)
            r.data.vertices.foreach_set("co", co - no * {True: .004, False: .0006}[size > 1.5])


def export(path):
    import os
    bpy.context.view_layer.update()
    for o in bpy.context.scene.objects:
        o.hide_render = False
    bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", export_yup=True, export_normals=True, export_tangents=False, export_texcoords=True,
                              export_vertex_color="NAME", export_vertex_color_name="Col", export_all_vertex_colors=False, export_animations=False, export_image_format="AUTO")
    tri = {}
    for o in bpy.context.scene.objects:
        if o.type == "MESH":
            k, _, l = o.name.partition("__")
            tri.setdefault(k, {})[l or "full"] = sum(len(p.vertices) - 2 for p in o.data.polygons)
    print("FILE", os.path.basename(path), "full", sum(t["full"] for t in tri.values()), "triangles;", "; ".join("%s %s" % (k, "/".join(str(x) for x in t.values())) for k, t in tri.items()))
