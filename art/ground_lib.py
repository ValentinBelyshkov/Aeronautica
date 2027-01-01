"""Mesh kit of the cars and the rover: implicit surfaces cut into panels, lathes, sweeps, a small glTF writer. Needs Blender only for decimation and letters."""
import json, struct, zlib
import numpy as np

A = lambda *a: np.array(a, float)
unit = lambda v: v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-12)


# ---------- curves and fields
def prof(pts, blur=0.0, n=3000):
    """Smooth curve y(x) through given points, corners rounded with a gaussian of `blur` metres"""
    p = np.array(sorted(pts), float)
    pad = blur * 4 + 0.05
    x = np.linspace(p[0, 0] - pad, p[-1, 0] + pad, n)
    s0 = (p[1, 1] - p[0, 1]) / (p[1, 0] - p[0, 0]); s1 = (p[-1, 1] - p[-2, 1]) / (p[-1, 0] - p[-2, 0])
    q = np.vstack([[x[0] - pad, p[0, 1] - s0 * (p[0, 0] - x[0] + pad)], p, [x[-1] + pad, p[-1, 1] + s1 * (x[-1] + pad - p[-1, 0])]])
    y = np.interp(x, q[:, 0], q[:, 1])
    if blur > 0:
        dx = x[1] - x[0]; m = int(blur * 3 / dx) + 1
        k = np.exp(-0.5 * (np.arange(-m, m + 1) * dx / blur) ** 2); k /= k.sum()
        e = np.concatenate([y[0] + (y[1] - y[0]) * np.arange(-m, 0), y, y[-1] + (y[-1] - y[-2]) * np.arange(1, m + 1)])
        y = np.convolve(e, k, "valid")
    return lambda t: np.interp(t, x, y)


def smax(a, b, k):
    h = np.clip(0.5 + 0.5 * (a - b) / k, 0, 1)
    return b + (a - b) * h + k * h * (1 - h)


def smin(a, b, k):
    return -smax(-a, -b, k)


def step(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def fillet(pts, r, n=6):
    """Closed polygon with rounded corners; r is one number or one per corner"""
    p = np.array(pts, float); m = len(p); r = np.broadcast_to(np.array(r, float), m)
    out = []
    for i in range(m):
        a, b, c = p[i - 1], p[i], p[(i + 1) % m]
        u, v = unit(a - b), unit(c - b)
        ang = np.arccos(np.clip(u @ v, -1, 1))
        if ang > 3.05 or r[i] <= 0:
            out.append(b); continue
        d = min(r[i] / np.tan(ang / 2), 0.48 * np.linalg.norm(a - b), 0.48 * np.linalg.norm(c - b))
        s, e = b + u * d, b + v * d
        for t in np.linspace(0, 1, n):
            out.append((1 - t) ** 2 * s + 2 * t * (1 - t) * b + t * t * e)
    return np.array(out)


def poly(pts, r=0.0, n=6):
    """Signed distance to a rounded polygon, negative inside"""
    P = fillet(pts, r, n); Q = np.roll(P, -1, 0)

    def f(u, v):
        shape = np.shape(u); u = np.ravel(u); v = np.ravel(v)
        d = np.full(len(u), 1e9); ins = np.zeros(len(u), bool)
        for a, b in zip(P, Q):
            e = b - a
            if e @ e < 1e-14: continue
            t = np.clip(((u - a[0]) * e[0] + (v - a[1]) * e[1]) / (e @ e), 0, 1)
            d = np.minimum(d, (u - a[0] - t * e[0]) ** 2 + (v - a[1] - t * e[1]) ** 2)
            c = (a[1] > v) != (b[1] > v)
            with np.errstate(divide="ignore", invalid="ignore"):
                ins ^= c & (u < (b[0] - a[0]) * (v - a[1]) / (b[1] - a[1]) + a[0])
        return (np.sqrt(d) * np.where(ins, -1, 1)).reshape(shape)
    return f


# ---------- implicit surface -> triangles
def grad(F, p, e=1.5e-3):
    g = np.empty_like(p)
    for i in range(3):
        d = np.zeros(3); d[i] = e
        g[:, i] = (F(p + d) - F(p - d)) / (2 * e)
    return g


def project(F, p, it=4):
    for _ in range(it):
        g = grad(F, p)
        p = p - np.clip(F(p) / np.maximum((g * g).sum(1), 0.05), -0.03, 0.03)[:, None] * g
    return p


def nets(F, lo, hi, h):
    """Surface nets on a grid; y starts at -h/2, so the mesh ends exactly on the mirror plane y = 0"""
    ax = [np.arange(lo[0], hi[0] + h, h), np.arange(-h / 2, hi[1] + h, h), np.arange(lo[2], hi[2] + h, h)]
    n = [len(a) for a in ax]
    V = np.empty(n)
    for i, x in enumerate(ax[0]):
        Y, Z = np.meshgrid(ax[1], ax[2], indexing="ij")
        V[i] = F(np.stack([np.full(Y.size, x), Y.ravel(), Z.ravel()], 1)).reshape(Y.shape)
    S = V < 0
    c = [k - 1 for k in n]
    acc = np.zeros(c + [3]); cnt = np.zeros(c)
    for a in range(3):
        b, d = [k for k in range(3) if k != a]
        for ob in (0, 1):
            for od in (0, 1):
                s0 = [None] * 3; s1 = [None] * 3
                s0[a] = slice(0, -1); s1[a] = slice(1, None)
                s0[b] = s1[b] = slice(ob, n[b] - 1 + ob); s0[d] = s1[d] = slice(od, n[d] - 1 + od)
                v0, v1 = V[tuple(s0)], V[tuple(s1)]
                x = (v0 < 0) != (v1 < 0)
                t = np.where(x, v0 / np.where(x, v0 - v1, 1), 0)
                acc[..., a] += t; acc[..., b] += x * ob; acc[..., d] += x * od; cnt += x
    act = cnt > 0
    idx = np.full(c, -1); idx[act] = np.arange(act.sum())
    ijk = np.argwhere(act)
    P = np.array([ax[0][0], ax[1][0], ax[2][0]]) + (ijk + acc[act] / cnt[act][:, None]) * h
    tri = []
    for a in range(3):
        b, d = (a + 1) % 3, (a + 2) % 3
        s0 = [slice(None)] * 3; s1 = [slice(None)] * 3
        s0[a] = slice(0, -1); s1[a] = slice(1, None)
        x = S[tuple(s0)] != S[tuple(s1)]
        e = np.argwhere(x)
        e = e[(e[:, b] > 0) & (e[:, d] > 0) & (e[:, b] < n[b] - 1) & (e[:, d] < n[d] - 1)]
        ins = S[tuple(s0)][tuple(e.T)]
        q = []
        for ob, od in ((-1, -1), (0, -1), (0, 0), (-1, 0)):
            k = e.copy(); k[:, b] += ob; k[:, d] += od
            q.append(idx[tuple(k.T)])
        q = np.stack(q, 1); q[~ins] = q[~ins][:, ::-1]
        tri += [q[:, [0, 1, 2]], q[:, [0, 2, 3]]]
    T = np.concatenate(tri)
    P[ijk[:, 1] == 0, 1] = 0.0
    return project(F, P), T


def decimate(P, T, ratio):
    import bpy
    me = bpy.data.meshes.new("d"); me.from_pydata(P.tolist(), [], T.tolist()); me.update()
    ob = bpy.data.objects.new("d", me); bpy.context.collection.objects.link(ob)
    m = ob.modifiers.new("d", "DECIMATE"); m.ratio = ratio
    ev = ob.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh()
    ev.calc_loop_triangles()
    V = np.empty(len(ev.vertices) * 3); ev.vertices.foreach_get("co", V)
    F = np.empty(len(ev.loop_triangles) * 3, np.int32); ev.loop_triangles.foreach_get("vertices", F)
    bpy.data.objects.remove(ob)
    return V.reshape(-1, 3), F.reshape(-1, 3).astype(int)


def edges(T):
    e = np.sort(np.concatenate([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]]), 1)
    key, inv = np.unique(e[:, 0] * (1 << 32) + e[:, 1], return_inverse=True)
    return np.stack([key >> 32, key & 0xffffffff], 1), inv.reshape(3, -1).T


def cut_edges(P, T, E, te, sel, t):
    """Splits the selected edges at t and re-triangulates without T-junctions"""
    new = np.full(len(E), -1); new[sel] = len(P) + np.arange(sel.sum())
    P = np.concatenate([P, P[E[sel, 0]] * (1 - t[sel, None]) + P[E[sel, 1]] * t[sel, None]])
    m = new[te]; c = (m >= 0); n = c.sum(1)
    out = [T[n == 0]]
    for k in range(3):              # rotate the triangle so that one pattern is enough
        r = [k, (k + 1) % 3, (k + 2) % 3]
        a, b, d = T[:, r].T; ab, bd, da = m[:, r].T
        s = (n == 1) & c[:, r[0]]
        out += [np.stack(q, 1)[s] for q in ((a, ab, d), (ab, b, d))]
        s = (n == 2) & ~c[:, r[1]]              # ab and da cut: corner a
        out += [np.stack(q, 1)[s] for q in ((a, ab, da), (ab, b, d), (ab, d, da))]
    s = n == 3
    a, b, d = T.T; ab, bd, da = m.T
    out += [np.stack(q, 1)[s] for q in ((a, ab, da), (ab, b, bd), (da, bd, d), (ab, bd, da))]
    return P, np.concatenate(out)


class Shell:
    """Closed implicit body (half, y >= 0), cut along feature lines"""

    def __init__(s, F, lo, hi, h, ratio):
        s.F = F
        s.P, s.T = nets(F, lo, hi, h)
        n0 = len(s.T)
        s.P, s.T = decimate(s.P, s.T, ratio)
        E, te = edges(s.T)
        b = np.bincount(te.ravel(), minlength=len(E)) == 1
        s.P[np.unique(E[b]), 1] = 0.0
        s.P = project(F, s.P, 3)
        print("shell", n0, "->", len(s.T))

    def refine(s, near, L, it=3):
        """Edges close to a feature (near(p) small) become shorter than L"""
        for _ in range(it):
            E, te = edges(s.T)
            a, b = s.P[E[:, 0]], s.P[E[:, 1]]
            ln = np.linalg.norm(a - b, axis=1)
            sel = ln > L * 1.5
            i = np.where(sel)[0]
            if len(i): sel[i] = near((a[i] + b[i]) / 2) < ln[i] * 0.42
            if not sel.any(): break
            s.P, s.T = cut_edges(s.P, s.T, E, te, sel, np.full(len(E), 0.5))
            s.P = project(s.F, s.P, 2)

    def cut(s, f, level=0.0, mask=None):
        v = f(s.P) - level
        v[np.abs(v) < 2.5e-4] = 0.0
        E, te = edges(s.T)
        a, b = v[E[:, 0]], v[E[:, 1]]
        sel = a * b < 0
        if mask is not None: sel &= mask((s.P[E[:, 0]] + s.P[E[:, 1]]) / 2)
        t = np.where(sel, a / np.where(sel, a - b, 1), 0.5)
        A0, B0, lo, hi, va = s.P[E[sel, 0]], s.P[E[sel, 1]], np.zeros(sel.sum()), np.ones(sel.sum()), a[sel]; x = t[sel]
        for k in range(7):              # the true crossing on the curved surface, not the straight-line guess
            q = f(project(s.F, A0 + (B0 - A0) * x[:, None], 2)) - level; same = q * va > 0
            lo = np.where(same, x, lo); hi = np.where(same, hi, x); x = (lo + hi) / 2 if k else np.clip(np.where(same, x + 0.06, x - 0.06), lo, hi)
        t[sel] = x
        n = len(s.P)
        s.P, s.T = cut_edges(s.P, s.T, E, te, sel, t)
        s.P[n:] = project(s.F, s.P[n:], 2)

    def hit(s, o, d, far=5.0):
        """First point of the surface along rays"""
        o = np.atleast_2d(np.array(o, float)); d = unit(np.broadcast_to(np.array(d, float), o.shape))
        t = np.zeros(len(o)); prev = t.copy(); done = np.zeros(len(o), bool)
        for x in np.arange(0, far, 0.01):
            i = ~done & (s.F(o + d * x) < 0); t[i] = x; done |= i
        lo, hi = t - 0.01, t.copy()
        for _ in range(12):
            m = (lo + hi) / 2; ins = s.F(o + d * m[:, None]) < 0
            hi = np.where(ins, m, hi); lo = np.where(ins, lo, m)
        p = o + d * hi[:, None]
        return p, unit(grad(s.F, p))


# ---------- triangle soup with attributes
class Mesh:
    """Vertices: position, normal, uv, colour (linear rgb + dust), roughness/metal. Faces are grouped by material."""

    def __init__(s):
        s.v = {}

    def raw(s, mat, P, N, T, col=(0.5, 0.5, 0.5), rough=0.5, metal=0.0, uv=None, dust=1.0):
        P = np.asarray(P, float); N = unit(np.asarray(N, float)); T = np.asarray(T, int)
        if len(T) == 0: return s
        u, T = np.unique(T, return_inverse=True); T = T.reshape(-1, 3)
        if len(u) < len(P):
            pick = lambda a: a if a is None or np.ndim(a) == 0 or len(np.atleast_1d(a)) != len(P) else np.asarray(a)[u]
            uv, rough, metal, dust = pick(uv), pick(rough), pick(metal), pick(dust); P, N = P[u], N[u]
        if uv is None:              # small box projection inside the plain tile of the atlas
            a = np.abs(N).argmax(1); o = np.array([[1, 2], [0, 2], [0, 1]])[a]
            uv = A(0.97, 0.945) + A(0.01, 0.015) * np.clip(np.stack([P[np.arange(len(P)), o[:, 0]], P[np.arange(len(P)), o[:, 1]]], 1), -2.4, 2.4)
        C = np.concatenate([np.broadcast_to(np.asarray(col, float), (len(P), 3)), np.broadcast_to(np.asarray(dust, float), (len(P),))[:, None]], 1)
        R = np.stack([np.broadcast_to(rough, len(P)), np.broadcast_to(metal, len(P))], 1).astype(float)
        s.v.setdefault(mat, []).append((P, N, np.asarray(uv, float), C, R, T))
        return s

    def add(s, o, rot=np.eye(3), pos=(0, 0, 0), scale=1.0, mirror=False):
        rot = np.asarray(rot, float); sc = np.broadcast_to(np.asarray(scale, float), 3)
        for mat, ps in o.v.items():
            for P, N, U, C, R, T in ps:
                P2 = (P * sc) @ rot.T + np.asarray(pos, float); N2 = unit((N / sc) @ rot.T)
                if mirror:
                    P2 = P2 * [1, -1, 1]; N2 = N2 * [1, -1, 1]; T = T[:, ::-1]
                s.v.setdefault(mat, []).append((P2, N2, U, C, R, T))
        return s

    def both(s, o, rot=np.eye(3), pos=(0, 0, 0), scale=1.0):
        s.add(o, rot, pos, scale); return s.add(o, rot, pos, scale, True)

    def tris(s):
        return sum(len(p[5]) for ps in s.v.values() for p in ps)

    def merged(s):
        for mat, ps in s.v.items():
            o = np.cumsum([0] + [len(p[0]) for p in ps])
            r = [np.concatenate([p[i] for p in ps]) for i in range(5)] + [np.concatenate([p[5] + k for p, k in zip(ps, o)])]
            q = np.concatenate([np.round(r[0], 5), np.round(r[1], 2), np.round(r[2], 4), np.round(r[3], 3), np.round(r[4], 2)], 1)
            _, i, j = np.unique(q, axis=0, return_index=True, return_inverse=True)
            T = j.reshape(-1)[r[5]]
            T = T[(T[:, 0] != T[:, 1]) & (T[:, 1] != T[:, 2]) & (T[:, 0] != T[:, 2])]
            yield mat, [a[i] for a in r[:5]], T


def rot(axis, deg):
    a = np.radians(deg); c, s = np.cos(a), np.sin(a)
    return {"x": A([1, 0, 0], [0, c, -s], [0, s, c]), "y": A([c, 0, s], [0, 1, 0], [-s, 0, c]), "z": A([c, -s, 0], [s, c, 0], [0, 0, 1])}[axis]


def frame(z, up=(0, 0, 1)):
    """Rotation whose Z column looks along z"""
    z = unit(A(*z)); u = A(*up)
    if abs(z @ unit(u)) > 0.99: u = A(1, 0, 0)
    x = unit(np.cross(u, z)); return np.stack([x, np.cross(z, x), z], 1)


def grid_tris(n, m, close_n=False, close_m=False):
    """Triangles of an n x m vertex grid"""
    i, j = np.meshgrid(np.arange(n if close_n else n - 1), np.arange(m if close_m else m - 1), indexing="ij")
    i, j = i.ravel(), j.ravel(); i2, j2 = (i + 1) % n, (j + 1) % m
    a, b, c, d = i * m + j, i2 * m + j, i2 * m + j2, i * m + j2
    return np.concatenate([np.stack([a, b, c], 1), np.stack([a, c, d], 1)])


def _corners(L, crease):
    """Profile polyline -> points and normals, sharp corners doubled"""
    L = np.asarray(L, float); d = unit(np.diff(L, axis=0)); n = np.stack([d[:, 1], -d[:, 0]], 1)
    seg = []
    cur_p, cur_n = [L[0]], [n[0]]
    for i in range(1, len(L) - 1):
        if d[i - 1] @ d[i] < np.cos(np.radians(crease)):
            cur_p.append(L[i]); cur_n.append(n[i - 1]); seg.append((np.array(cur_p), np.array(cur_n)))
            cur_p, cur_n = [L[i]], [n[i]]
        else:
            cur_p.append(L[i]); cur_n.append(unit(n[i - 1] + n[i]))
    cur_p.append(L[-1]); cur_n.append(n[-1]); seg.append((np.array(cur_p), np.array(cur_n)))
    return seg


def lathe(profile, seg=48, crease=35, mat="trim", uvf=None, arc=(0, 360), **k):
    """Profile of (radius, height) going round Z; outside is to the right of the direction of travel (go up along the outside)"""
    m = Mesh(); full = abs(arc[1] - arc[0]) >= 360
    a = np.radians(np.linspace(arc[0], arc[1], seg + 1)); ca, sa = np.cos(a)[:, None], np.sin(a)[:, None]
    for p, n in _corners(profile, crease):
        P = np.stack([ca * p[:, 0], sa * p[:, 0], np.broadcast_to(p[:, 1], (seg + 1, len(p)))], 2).reshape(-1, 3)
        N = np.stack([ca * n[:, 0], sa * n[:, 0], np.broadcast_to(n[:, 1], (seg + 1, len(p)))], 2).reshape(-1, 3)
        m.raw(mat, P, N, grid_tris(seg + 1, len(p)), uv=uvf(P) if uvf else None, **k)
    return m


def arcpts(c, r, a0, a1, n):
    t = np.radians(np.linspace(a0, a1, n)); return [(c[0] + r * np.cos(x), c[1] + r * np.sin(x)) for x in t]


def cyl(r, h, bev=None, seg=32, r2=None, mat="trim", **k):
    """Solid cylinder along Z from 0 to h with rounded edges"""
    b = min(r, h) * 0.12 if bev is None else bev; r2 = r if r2 is None else r2
    k_ = 2 if r < 0.012 else 3
    p = [(0, 0)] + arcpts((r - b, b), b, -90, 0, k_) + arcpts((r2 - b, h - b), b, 0, 90, k_) + [(0, h)]
    return lathe(p, seg, 50, mat, **k)


def ring(r_in, r_out, h, bev=0.001, seg=32, mat="trim", **k):
    b = bev
    p = [(r_in, b), (r_in + b, 0), (r_out - b, 0), (r_out, b), (r_out, h - b), (r_out - b, h), (r_in + b, h), (r_in, h - b), (r_in, b)]
    return lathe(p, seg, 20, mat, **k)


def ball(r, seg=24, mat="trim", scale=(1, 1, 1), half=False, **k):
    m = Mesh(); return m.add(lathe([(max(x, 0), y) for x, y in arcpts((0, 0), r, 0 if half else -90, 90, seg // 2 + 1)], seg, 60, mat, **k), scale=scale)


def rbox(size, r=0.01, k=2, mat="trim", **kw):
    """Box with round edges, centred"""
    s = np.asarray(size, float) / 2; r = min(r, s.min() * 0.999)
    if s.max() < 0.016 and r < 0.0025: k = 1
    t = np.tan(np.radians(np.linspace(0, 45, k + 1)))
    m = Mesh()
    for a in range(3):
        b, c = (a + 1) % 3, (a + 2) % 3
        g = [np.concatenate([-(s[i] - r) - r * t[::-1], (s[i] - r) + r * t]) for i in (b, c)]
        U, W = np.meshgrid(*g, indexing="ij")
        for sg in (1, -1):
            p = np.empty((U.size, 3)); p[:, a] = sg * s[a]; p[:, b] = U.ravel(); p[:, c] = W.ravel()
            q = np.clip(p, -(s - r), s - r); n = unit(p - q)
            T = grid_tris(len(g[0]), len(g[1]))
            m.raw(mat, q + n * r, n, T if sg > 0 else T[:, ::-1], **kw)
    return m


def spline(pts, n=8, closed=False):
    """Catmull-Rom through points"""
    p = np.array(pts, float); m = len(p)
    out = []
    for i in range(m if closed else m - 1):
        a, b, c, d = [p[j % m] if closed else p[min(max(j, 0), m - 1)] for j in (i - 1, i, i + 1, i + 2)]
        t = np.linspace(0, 1, n, endpoint=False)[:, None]
        out.append(0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t ** 2 + (3 * b - a - 3 * c + d) * t ** 3))
    if not closed: out.append(p[-1:])
    return np.concatenate(out)


def sweep(path, shape, up=None, closed=False, crease=35, caps=True, mat="trim", taper=None, **k):
    """Closed 2D outline (counter-clockwise: side, up) carried along a path. up fixes the frame, else it is parallel transported"""
    p = np.array(path, float); n = len(p)
    d = unit(np.roll(p, -1, 0) - np.roll(p, 1, 0)) if closed else unit(np.gradient(p, axis=0))
    X = np.empty((n, 3)); Y = np.empty((n, 3))
    if up is None:
        x = frame(d[0])[:, 0]
        for i in range(n):
            x = unit(x - d[i] * (x @ d[i])); X[i] = x; Y[i] = np.cross(d[i], x)
    else:
        u = np.broadcast_to(np.asarray(up, float), (n, 3))
        X = unit(np.cross(d, u)); Y = np.cross(X, d)
    s = np.array(shape, float); s = np.vstack([s, s[:1]])
    flip = np.linalg.det(np.stack([X[0], Y[0], d[0]])) < 0
    t = np.ones(n) if taper is None else np.asarray(taper, float)
    dd = unit(np.diff(s, axis=0))
    if unit(s[1] - s[0]) @ dd[-1] >= np.cos(np.radians(crease)):       # smooth start: move the seam, keep normals continuous
        segs = _corners(s, crease); nn = unit(segs[0][1][0] + segs[-1][1][-1]); segs[0][1][0] = nn; segs[-1][1][-1] = nn
    else:
        segs = _corners(s, crease)
    m = Mesh()
    for q, nq in segs:
        P = p[:, None] + (X[:, None] * q[None, :, :1] + Y[:, None] * q[None, :, 1:]) * t[:, None, None]
        N = X[:, None] * nq[None, :, :1] + Y[:, None] * nq[None, :, 1:]
        T = grid_tris(n, len(q), close_n=closed)
        m.raw(mat, P.reshape(-1, 3), N.reshape(-1, 3), T if flip else T[:, ::-1], **k)
    if caps and not closed:
        q = s[:-1]; c = q.mean(0); j = np.arange(len(q)); T = np.stack([np.full(len(q), len(q)), j, (j + 1) % len(q)], 1)
        for i, sg in ((0, -1), (n - 1, 1)):
            P = p[i] + (X[i] * np.vstack([q, c])[:, :1] + Y[i] * np.vstack([q, c])[:, 1:]) * t[i]
            m.raw(mat, P, np.broadcast_to(d[i] * sg, P.shape), T if (sg > 0) != flip else T[:, ::-1], **k)
    return fix(m)


def fix(m):
    """Makes the winding agree with the normals"""
    for mat, ps in m.v.items():
        for i, (P, N, U, C, R, T) in enumerate(ps):
            g = np.cross(P[T[:, 1]] - P[T[:, 0]], P[T[:, 2]] - P[T[:, 0]])
            bad = (g * N[T].sum(1)).sum(1) < 0
            T = T.copy(); T[bad] = T[bad][:, ::-1]; ps[i] = (P, N, U, C, R, T)
    return m


def circle(r, n=10, sx=1.0):
    t = np.arange(n) * 2 * np.pi / n; return np.stack([r * sx * np.cos(t), r * np.sin(t)], 1)


def tube(path, r, n=10, **k):
    return sweep(path, circle(r, n), **k)


def rrect(w, h, r, n=4):
    return fillet([(-w / 2, -h / 2), (w / 2, -h / 2), (w / 2, h / 2), (-w / 2, h / 2)], r, n)


def plate(outline, th, holes=(), bev=0.0008, mat="trim", **k):
    """Flat sheet cut from a polygon with holes, thickness along +Z, small bevels"""
    from mathutils.geometry import delaunay_2d_cdt
    m = Mesh(); V, Ed, fs = [], [], []
    for i, q in enumerate([outline] + list(holes)):
        q = np.array(q, float); q = q[np.linalg.norm(q - np.roll(q, 1, 0), axis=1) > 1e-6]; n = len(q); fs.append(poly(q))
        area = (q[:, 0] * np.roll(q[:, 1], -1) - q[:, 1] * np.roll(q[:, 0], -1)).sum()
        if (area < 0) == (i == 0): q = q[::-1]                  # material on the left
        d = unit(np.roll(q, -1, 0) - q); e = np.stack([d[:, 1], -d[:, 0]], 1); f = unit(e + np.roll(e, 1, 0)); mit = 1 / np.clip((f * e).sum(1), 0.5, 1)
        inn = q - f * (bev * mit)[:, None]; o = len(V); V += inn.tolist(); Ed += [(o + a, o + (a + 1) % n) for a in range(n)]
        smooth = (e * np.roll(e, 1, 0)).sum(1) > 0.75           # round corners shade smoothly, sharp ones do not
        for a in range(n):
            b = (a + 1) % n; na = f[a] if smooth[a] else e[a]; nb = f[b] if smooth[b] else e[a]
            z3 = lambda p, z: [p[0], p[1], z]
            P = [z3(q[a], bev), z3(q[b], bev), z3(q[b], th - bev), z3(q[a], th - bev)]; N = [z3(na, 0), z3(nb, 0), z3(nb, 0), z3(na, 0)]; T = [[0, 1, 2], [0, 2, 3]]
            for z0, z1, s in ((th - bev, th, 1), (bev, 0, -1)):
                c = len(P); P += [z3(q[a], z0), z3(q[b], z0), z3(inn[b], z1), z3(inn[a], z1)]; N += [z3(na, s * .7), z3(nb, s * .7), z3(nb, s * .9), z3(na, s * .9)]; T += [[c, c + 1, c + 2], [c, c + 2, c + 3]]
            m.raw(mat, P, N, T, **k)
    r = delaunay_2d_cdt(V, Ed, [], 1, 1e-9); P = np.array([v[:] for v in r[0]]); T = np.array([t[:] for t in r[2]])
    c = P[T].mean(1); T = T[np.max([fs[0](c[:, 0], c[:, 1])] + [-g(c[:, 0], c[:, 1]) for g in fs[1:]], 0) < 0]
    for z, s in ((th, 1), (0, -1)): m.raw(mat, np.c_[P, np.full(len(P), z)], np.tile(A(0, 0, s), (len(P), 1)), T, **k)
    return fix(m)


def screw(r=0.003, h=0.002, **k):
    """Button head with a hex socket, along Z"""
    k = {**dict(col=(0.35, 0.36, 0.38), rough=0.35, metal=1.0), **k}
    m = lathe([(r, 0), (r, h * 0.4), (r * 0.8, h * 0.9), (r * 0.5, h)], 12, 40, **k)
    return m.add(lathe([(r * 0.5, h), (r * 0.45, h * 0.35), (0, h * 0.35)], 6, 5, **{**k, "col": (0.03, 0.03, 0.03)}))


def nut(r, h, **k):
    k = {**dict(col=(0.4, 0.41, 0.43), rough=0.35, metal=1.0), **k}
    return lathe([(r, 0), (r, h * 0.85), (r * 0.88, h), (0, h)], 6, 5, **k)


def spring(r, wire, h, turns, n=16, side=7, **k):
    t = np.linspace(0, 1, int(turns * n) + 1); a = t * turns * 2 * np.pi
    z = h * np.clip((t - 0.06) / 0.88, 0, 1)
    return tube(np.stack([r * np.cos(a), r * np.sin(a), z], 1), wire, side, up=None, **k)


def warp(m, f, e=1e-5):
    """Bends a mesh with a smooth map f(points) -> points, normals follow"""
    for mat, ps in m.v.items():
        for i, (P, N, U, C, R, T) in enumerate(ps):
            t = np.cross(N, np.where(np.abs(N[:, :1]) < 0.7, A([1, 0, 0]), A([0, 1, 0]))); t = unit(t); b = np.cross(N, t); q = f(P)
            n = np.cross((f(P + t * e) - q) / e, (f(P + b * e) - q) / e); s = np.sign((np.cross((f(P + [e, 0, 0]) - q), (f(P + [0, e, 0]) - q)) * (f(P + [0, 0, e]) - q)).sum(1, keepdims=True)); ps[i] = (q, unit(n * s), U, C, R, T)
    return fix(m)


# ---------- letters
def text(s, size, z=0.0, mat="trim", bold=0.0, **k):
    """Flat letters in the XY plane, centred, height about size"""
    import bpy
    cu = bpy.data.curves.new("t", "FONT"); cu.body = s; cu.size = size; cu.align_x = "CENTER"; cu.align_y = "CENTER"; cu.offset = bold * size; cu.resolution_u = 3
    ob = bpy.data.objects.new("t", cu); bpy.context.collection.objects.link(ob)
    me = ob.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh(); me.calc_loop_triangles()
    P = np.array([v.co[:] for v in me.vertices]).reshape(-1, 3); T = np.array([t.vertices[:] for t in me.loop_triangles]).reshape(-1, 3)
    bpy.data.objects.remove(ob)
    P[:, 2] = z
    return fix(Mesh().raw(mat, P, np.tile(A(0, 0, 1), (len(P), 1)), T, **k))


def raster(P, T, w, h):
    """Filled triangles (pixels) -> 0..1 image"""
    im = np.zeros((h, w))
    for a, b, c in P[T][:, :, :2]:
        x0, y0 = np.floor(np.min([a, b, c], 0)).astype(int); x1, y1 = np.ceil(np.max([a, b, c], 0)).astype(int) + 1
        x0, y0, x1, y1 = max(x0, 0), max(y0, 0), min(x1, w), min(y1, h)
        if x1 <= x0 or y1 <= y0: continue
        X, Y = np.meshgrid(np.arange(x0, x1) + 0.5, np.arange(y0, y1) + 0.5)
        e = lambda p, q: (q[0] - p[0]) * (Y - p[1]) - (q[1] - p[1]) * (X - p[0])
        u, v, t = e(a, b), e(b, c), e(c, a)
        im[y0:y1, x0:x1] = np.maximum(im[y0:y1, x0:x1], ((u >= 0) & (v >= 0) & (t >= 0)) | ((u <= 0) & (v <= 0) & (t <= 0)))
    return im


# ---------- images
def noise(n, cells, seed, octaves=4):
    """Tiling value noise 0..1"""
    r = np.random.default_rng(seed); out = np.zeros((n, n)); amp = 1.0; tot = 0
    for _ in range(octaves):
        g = r.random((cells, cells)); t = np.arange(n) * cells / n; i = t.astype(int); f = t - i; f = f * f * (3 - 2 * f); j = (i + 1) % cells
        a = g[i][:, i] * (1 - f) + g[i][:, j] * f; b = g[j][:, i] * (1 - f) + g[j][:, j] * f
        out += amp * (a * (1 - f[:, None]) + b * f[:, None]); tot += amp; amp *= 0.55; cells = min(cells * 2, n)
    return out / tot


def normal_map(h, strength):
    dx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * strength; dy = (np.roll(h, 1, 0) - np.roll(h, -1, 0)) * strength
    n = unit(np.stack([-dx, -dy, np.ones_like(h)], 2)); return n * 0.5 + 0.5


def png(im):
    im = np.clip(np.asarray(im) * 255 + 0.5, 0, 255).astype(np.uint8)
    if im.ndim == 2: im = im[:, :, None]
    h, w, c = im.shape
    ch = lambda t, d: struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d))
    d = np.diff(im.astype(np.int16), axis=1, prepend=np.zeros((h, 1, c), np.int16)).astype(np.uint8)      # filter "sub"
    raw = np.concatenate([np.ones((h, 1), np.uint8), d.reshape(h, -1)], 1).tobytes()
    return b"\x89PNG\r\n\x1a\n" + ch(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, {1: 0, 3: 2, 4: 6}[c], 0, 0, 0)) + ch(b"IDAT", zlib.compress(raw, 9)) + ch(b"IEND", b"")


# ---------- glTF
MATS = {"paint": dict(c=[0.6, 0.6, 0.62, 1], r=0.3, m=0.3), "trim": dict(c=[1, 1, 1, 1], r=0.5, m=0.0), "glass": dict(c=[0.03, 0.04, 0.045, 0.45], r=0.03, m=0.0),
        "lens": dict(c=[0.9, 0.93, 0.95, 0.16], r=0.03, m=0.0), "redlens": dict(c=[0.35, 0.005, 0.005, 0.6], r=0.05, m=0.0),
        "lamp": dict(c=[1, 1, 1, 1], r=0.3, m=0.0, e=[1, 0.95, 0.85]), "tail": dict(c=[0.6, 0.01, 0.01, 1], r=0.3, m=0.0, e=[0.6, 0.01, 0.01]),
        "led": dict(c=[0.05, 0.6, 0.15, 1], r=0.3, m=0.0, e=[0.1, 1.0, 0.3])}


def save(path, nodes, images=None, tex=None):
    """nodes: list of (name, mesh or None, position, parent name or None). X forward, Y left, Z up on input, Y up in the file.
    images: name -> array or JPEG bytes; tex: material -> {base, normal, orm or occlusion}: image names.
    A material with "orm" is fully textured and carries no vertex colours"""
    tex = tex or {}
    import os
    bin_ = bytearray(); views = []; acc = []; meshes = []; mats = []; mi = {}; done = {}
    yup = lambda p: np.stack([p[:, 0], p[:, 2], -p[:, 1]], 1)

    def view(b, target=None):
        while len(bin_) % 4: bin_.append(0)
        v = {"buffer": 0, "byteOffset": len(bin_), "byteLength": len(b)}
        if target: v["target"] = target
        bin_.extend(b); views.append(v); return len(views) - 1

    def accessor(a, ct, ty, norm=False, idx=False):
        d = {"bufferView": view(a.tobytes(), 34963 if idx else 34962), "componentType": ct, "count": len(a) if not idx else a.size, "type": ty}
        if norm: d["normalized"] = True
        if ty == "VEC3" and ct == 5126 and not norm: d["min"] = a.min(0).tolist(); d["max"] = a.max(0).tolist()
        acc.append(d); return len(acc) - 1

    js = {"asset": {"version": "2.0", "generator": "Aeronautica art/ground"}, "scene": 0}
    if images:
        js["images"] = [{"name": k, "mimeType": "image/jpeg" if isinstance(v, bytes) else "image/png", "bufferView": view(v if isinstance(v, bytes) else png(v))} for k, v in images.items()]
        js["textures"] = [{"source": i} for i in range(len(images))]
    names = list(images) if images else []

    def material(n):
        if n not in mi:
            d = MATS[n]; mi[n] = len(mats)
            m = {"name": n, "pbrMetallicRoughness": {"baseColorFactor": d["c"], "roughnessFactor": d["r"], "metallicFactor": d["m"]}}
            if d["c"][3] < 1: m["alphaMode"] = "BLEND"
            if "e" in d: m["emissiveFactor"] = d["e"]
            if n in tex:
                t = {k: {"index": names.index(v)} for k, v in tex[n].items()}
                m["pbrMetallicRoughness"]["baseColorTexture"] = t["base"]; m["normalTexture"] = t["normal"]
                m["occlusionTexture"] = t.get("orm", t.get("occlusion"))
                if "orm" in t: m["pbrMetallicRoughness"].update(baseColorFactor=[1, 1, 1, 1], roughnessFactor=1.0, metallicFactor=1.0, metallicRoughnessTexture=t["orm"])
            mats.append(m)
        return mi[n]
    out = []; order = {n[0]: i for i, n in enumerate(nodes)}; total = 0
    for name, m, pos, parent in nodes:
        d = {"name": name, "translation": [float(pos[0]), float(pos[2]), float(-pos[1])]}
        if m is not None:
            if id(m) not in done:
                pr = []
                for mat, (P, N, U, C, R), T in m.merged():
                    at = {"POSITION": accessor(yup(P).astype("<f4"), 5126, "VEC3"), "NORMAL": accessor(yup(N).astype("<f4"), 5126, "VEC3"),
                          "TEXCOORD_0": accessor(U.astype("<f4"), 5126, "VEC2")}
                    if mat == "trim" and "orm" not in tex.get(mat, {}):
                        at["TEXCOORD_1"] = accessor(R.astype("<f4"), 5126, "VEC2")
                        at["COLOR_0"] = accessor((np.clip(C, 0, 1) * 65535).astype("<u2"), 5123, "VEC4", True)
                    pr.append({"attributes": at, "indices": accessor(T.ravel().astype("<u4"), 5125, "SCALAR", idx=True), "material": material(mat)})
                done[id(m)] = len(meshes); meshes.append({"name": name, "primitives": pr})
            d["mesh"] = done[id(m)]; total += m.tris()
        kids = [order[n[0]] for n in nodes if n[3] == name]
        if kids: d["children"] = kids
        out.append(d)
    js.update(nodes=out, scenes=[{"nodes": [order[n[0]] for n in nodes if n[3] is None]}], meshes=meshes, materials=mats, accessors=acc, bufferViews=views, buffers=[{"byteLength": len(bin_)}])
    j = json.dumps(js, separators=(",", ":")).encode(); j += b" " * (-len(j) % 4); bin_ += b"\0" * (-len(bin_) % 4)
    with open(path, "wb") as f:
        f.write(struct.pack("<4sII", b"glTF", 2, 28 + len(j) + len(bin_)) + struct.pack("<I4s", len(j), b"JSON") + j + struct.pack("<I4s", len(bin_), b"BIN\0") + bytes(bin_))
    print("%s: %d triangles, %.2f MB" % (os.path.basename(path), total, os.path.getsize(path) / 1e6))
