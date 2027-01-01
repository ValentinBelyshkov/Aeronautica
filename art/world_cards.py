"""Twigs with leaves and needles, and a patch of meadow from above, modelled leaf by leaf and rendered flat.
blender -b --factory-startup -P art/world_cards.py -- OUT_DIR [cards|meadow]   (normally started by art/world.py)
Writes cards_{color,normal}.png (2048: spruce, birch / oak, spruce side) and meadow_{color,normal}.png (1024, tiles)."""
import sys
import bpy
import numpy as np

OUT = sys.argv[sys.argv.index("--") + 1]
rng = np.random.default_rng(7)


class Soup:
    """Triangles and quads with a colour per vertex"""
    def __init__(self):
        self.v, self.f, self.c, self.n = [], [], [], 0

    def grid(self, p, col):          # p, col: [nu, nv, 3]
        nu, nv = p.shape[:2]
        i = np.arange(nu * nv).reshape(nu, nv)
        q = np.stack([i[:-1, :-1], i[1:, :-1], i[1:, 1:], i[:-1, 1:]], -1).reshape(-1, 4)
        self.v.append(p.reshape(-1, 3)); self.c.append(np.broadcast_to(col, p.shape).reshape(-1, 3)); self.f.append(q + self.n)
        self.n += nu * nv

    def quads(self, p, c):           # p: [k, 4, 3], c: [k, 4, 3]
        k = len(p)
        self.v.append(p.reshape(-1, 3)); self.c.append(c.reshape(-1, 3)); self.f.append(np.arange(k * 4).reshape(k, 4) + self.n)
        self.n += k * 4

    def build(self, name):
        v, f, c = np.concatenate(self.v), np.concatenate(self.f), np.concatenate(self.c)
        me = bpy.data.meshes.new(name)
        me.from_pydata(v.tolist(), [], f.tolist())
        a = me.color_attributes.new("col", "FLOAT_COLOR", "POINT")
        a.data.foreach_set("color", np.c_[np.clip(c, 0, 1), np.ones(len(c))].astype(np.float32).ravel())
        me.shade_smooth()
        o = bpy.data.objects.new(name, me)
        bpy.context.collection.objects.link(o)
        return o


def unit(a):
    a = np.asarray(a, float)
    return a / (np.linalg.norm(a, axis=-1, keepdims=True) + 1e-9)


def leaf(s, root, d, up, ln, kind, col):
    """One leaf: outline by kind, folded along the midrib, curled, with veins"""
    nu, nv = (20, 7) if kind == "birch" else (34, 9)
    t = np.linspace(0, 1, nu)[:, None]
    v = np.linspace(-1, 1, nv)[None, :]
    av = np.abs(v)
    if kind == "birch":
        w = 0.35 * np.sin(np.pi * np.clip(t, 0, 1) ** 0.62) ** 0.85 * (1 + 0.06 * np.sign(np.sin(t * 75)) * (av > 0.9))
        sweep = 0.10
        nvein = 8
    else:                            # oak: round lobes
        env = 0.31 * np.sin(np.pi * np.clip(t * 0.97 + 0.015, 0, 1) ** 1.35) ** 0.7
        w = env * (0.52 + 0.56 * np.abs(np.cos(np.pi * (t * 4.7 + 0.15))) ** 0.55)
        sweep = 0.08
        nvein = 5
    x = v * w * ln
    y = (t + sweep * av * np.sin(np.pi * t)) * ln
    curl, fold = rng.uniform(-0.25, 0.45), rng.uniform(0.1, 0.45)
    z = fold * np.abs(x) - curl * ln * (t - 0.3) ** 2 + 0.012 * ln * np.sin(t * nvein * 6.28 - av * 5) * av
    d, up = unit(d), np.asarray(up, float)
    side = unit(np.cross(d, up)); nn = np.cross(side, d)
    p = root + x[..., None] * side + (y * np.ones_like(v))[..., None] * d + z[..., None] * nn
    vein = np.exp(-(av / 0.07) ** 2) + 0.55 * np.exp(-((((t * nvein - av * 1.1) % 1.0) - 0.5) / 0.09) ** 2) * (1 - av * 0.6)
    tone = 0.92 + 0.16 * rng.random() - 0.10 * av ** 4
    c = col * (tone * np.ones_like(x))[..., None] * (1 + 0.30 * np.clip(vein, 0, 1)[..., None] * np.array([1.0, 0.85, 0.7]))
    s.grid(p, c)


def rod(s, pts, r0, r1, col, seg=6):
    pts = np.asarray(pts, float)
    k = len(pts)
    t = unit(np.gradient(pts, axis=0))
    a = unit(np.cross(t, np.array([0.001, 0.001, 1.0]))); b = np.cross(t, a)
    ang = np.linspace(0, 2 * np.pi, seg + 1)
    r = np.linspace(r0, r1, k)[:, None, None]
    s.grid(pts[:, None] + r * (np.cos(ang)[None, :, None] * a[:, None] + np.sin(ang)[None, :, None] * b[:, None]), np.asarray(col, float))


def curve(p, d, ln, n, bend, wob=0.08):
    out = [np.array(p, float)]
    d = unit(d)
    for _ in range(n):
        d = unit(d + np.asarray(bend) / n + rng.normal(0, wob, 3) * np.array([1, 1, 0.4]))
        out.append(out[-1] + d * ln / n)
    return np.array(out)


def turned(d, a, z):
    return np.array([d[0] * np.cos(a) - d[1] * np.sin(a), d[0] * np.sin(a) + d[1] * np.cos(a), z])


def along(tw, u):
    k = u * (len(tw) - 1); i = min(int(k), len(tw) - 2)
    return tw[i] + (tw[i + 1] - tw[i]) * (k - i), unit(tw[i + 1] - tw[i])


def broad(s, ox, oy, kind):
    """A leafy twig in a square of 1 x 1 (0.7 to 0.9 m), root in the middle of the lower side. Leaves in life size, sky between them"""
    birch = kind == "birch"
    bark = [0.22, 0.17, 0.13] if birch else [0.26, 0.23, 0.18]
    base = np.array([0.290, 0.352, 0.185]) if birch else np.array([0.250, 0.315, 0.165])
    ln = (0.058, 0.085) if birch else (0.105, 0.150)
    main = curve([ox + 0.5, oy + 0.02, 0.0], [rng.normal(0, 0.1), 1, 0], 0.90, 16, [0.15, 0, 0], 0.10)
    rod(s, main, 0.006, 0.0016, bark)
    twigs = [(main, 0.25)]
    n = 13 if birch else 9
    for i in range(n):
        u = 0.10 + 0.80 * (i + rng.uniform(-0.3, 0.3)) / (n - 1)
        side = 1 if i % 2 else -1
        l2 = np.interp(u, [0, 0.3, 1], [0.26, 0.42, 0.14]) * rng.uniform(0.55, 1.1)
        p, d0 = along(main, np.clip(u, 0.05, 0.95))
        tw = curve(p, turned(d0, -side * rng.uniform(0.6, 1.2), rng.uniform(-0.3, 0.3)), l2, 8, [0, -0.15 if birch else 0.3, 0], 0.13)
        rod(s, tw, 0.0032, 0.0011, bark, 5)
        twigs.append((tw, 0.12))
    for tw, start in twigs:
        size = np.linalg.norm(np.diff(tw, axis=0), axis=1).sum()
        nl = max(3, int(size * (1 - start) / (0.031 if birch else 0.040)))
        for j in range(nl):
            f = (j + 0.6) / nl
            p, d0 = along(tw, start + (1 - start) * (f if birch else f ** 0.6))      # oak: bunches at the ends
            a = rng.uniform(0.5, 1.25) * (1 if j % 2 else -1) if j < nl - 1 else rng.normal(0, 0.2)
            d = turned(d0, a, rng.uniform(-0.7, 0.4))
            up = unit([rng.normal(0, 0.55), rng.normal(0, 0.55), 1])
            l = rng.uniform(*ln) * (0.75 if f > 0.9 and birch else 1)
            q = p + unit(d) * (0.022 if birch else 0.006) + np.array([0, 0, rng.uniform(-0.04, 0.04)])
            tip = q + unit(d) * l
            if not (ox + 0.03 < min(tip[0], q[0]) and max(tip[0], q[0]) < ox + 0.97 and oy + 0.02 < min(tip[1], q[1]) and tip[1] < oy + 0.975):
                continue
            rod(s, [p, (p + q) / 2, q], 0.0009, 0.0007, base * 1.1, 4)
            hue = np.array([rng.uniform(0.90, 1.14), rng.uniform(0.94, 1.05), rng.uniform(0.85, 1.15)]) * rng.uniform(0.80, 1.14)
            if rng.random() < 0.03:
                hue = hue * [1.3, 1.05, 0.9]
            leaf(s, q, d, up, l, kind, base * hue)


def needles(s, tw, dens, nl):
    """Needles all around a twig"""
    seg = np.linalg.norm(np.diff(tw, axis=0), axis=1)
    total = seg.sum()
    k = int(total * dens)
    u = np.sort(rng.random(k)) * total
    cs = np.r_[0, np.cumsum(seg)]
    i = np.clip(np.searchsorted(cs, u) - 1, 0, len(seg) - 1)
    f = ((u - cs[i]) / seg[i])[:, None]
    p = tw[i] * (1 - f) + tw[i + 1] * f
    t = unit(tw[i + 1] - tw[i])
    a = rng.uniform(0, 2 * np.pi, k)[:, None]
    x = unit(np.cross(t, [0, 0, 1.0])); z = np.cross(x, t)
    d = unit(np.cos(a) * x * 1.25 + np.sin(a) * z * 0.8 + t * rng.uniform(0.55, 1.1, (k, 1)))
    l = nl * rng.uniform(0.75, 1.15, (k, 1)) * np.clip((total - u) / 0.02 + 0.5, 0.5, 1)[:, None]
    w = unit(np.cross(d, [0, 0, 1.0]) + 1e-6) * 0.0014
    c = np.array([0.175, 0.240, 0.150]) * rng.uniform(0.7, 1.25, (k, 1)) + (u / total)[:, None] ** 3 * np.array([0.07, 0.085, 0.03])
    s.quads(np.stack([p - w, p + w, p + d * l + w * 0.45, p + d * l - w * 0.45], 1), np.stack([c * 0.75, c * 0.75, c * 1.15, c * 1.15], 1))


def spruce(s, ox, oy, hanging):
    """Needle twigs of different length with gaps between them, not a closed fan"""
    bark = [0.24, 0.17, 0.12]
    main = curve([ox + 0.5, oy + 0.01, 0.0], [0, 1, 0], 0.945, 18, [0, 0, 0], 0.06)
    rod(s, main, 0.008, 0.002, bark)
    needles(s, main, 760, 0.027)
    n = 15 if hanging else 19
    for i in range(n):
        u = 0.04 + 0.88 * (i + rng.uniform(-0.35, 0.35)) / n
        side = 1 if i % 2 else -1
        env = min(1.0, 0.55 + u * 2.2) * (1 - u) ** 0.7
        l2 = (0.08 + (0.34 if hanging else 0.50) * env) * rng.uniform(0.45, 1.12)
        p, _ = along(main, np.clip(u, 0.02, 0.97))
        d = [side, rng.uniform(0.5, 1.1), rng.uniform(-0.4, 0.2)] if not hanging else [side * 0.7, rng.uniform(0.5, 1.2), rng.uniform(-0.3, 0.3)]
        l2 = min(l2, 0.44 / abs(unit(d)[0]), 0.95 * (oy + 0.99 - p[1]))
        tw = curve(p, d, l2, 9, [0, 0.5 if not hanging else 0.7, 0], 0.08)
        rod(s, tw, 0.0032, 0.0012, bark, 5)
        needles(s, tw, 680, 0.025)
        m = int(l2 / 0.095)
        for j in range(m):
            v = 0.15 + 0.72 * (j + rng.random() * 0.8) / max(m, 1)
            p3, t = along(tw, v)
            d3 = turned(t, (1 if j % 2 else -1) * rng.uniform(0.55, 1.0), rng.uniform(-0.35, 0.15))
            l3 = (0.12 * (1 - v) + 0.035) * rng.uniform(0.5, 1.4)
            end = p3 + unit(d3) * l3
            if abs(end[0] - ox - 0.5) > 0.46 or not oy + 0.03 < end[1] < oy + 0.96:
                continue
            needles(s, curve(p3, d3, l3, 4, [0, 0.1, 0], 0.05), 680, 0.022)


def meadow(s):
    """2 x 2 m of cut meadow, wraps around"""
    k = 30000
    p = rng.random((k, 2)) * 2
    clump = np.sin(p[:, 0] * np.pi * 3 + np.sin(p[:, 1] * np.pi * 2) * 2) * np.sin(p[:, 1] * np.pi * 4 + 1.3)
    a = rng.random(k) * 2 * np.pi + clump
    l = rng.uniform(0.05, 0.14, k) * (1 + 0.25 * clump)
    h = rng.uniform(0.02, 0.09, k) * (1 + 0.5 * clump)
    w = rng.uniform(0.0022, 0.0045, k)
    d = np.stack([np.cos(a), np.sin(a)], 1); n = np.stack([-d[:, 1], d[:, 0]], 1)
    dry = (rng.random(k) < 0.20)[:, None]
    c = np.where(dry, np.array([0.46, 0.42, 0.28]), np.array([0.285, 0.345, 0.185])) * rng.uniform(0.7, 1.2, (k, 1))
    c = c * np.stack([rng.uniform(0.85, 1.2, k), np.ones(k), rng.uniform(0.8, 1.1, k)], 1)

    def at(u, side, zz):
        return np.c_[p + d * (l * u)[:, None] + n * (side * w * (1 - u * 0.75))[:, None], zz]
    for u0, u1, za, zb, f0, f1 in [(0, 0.5, h * 0, h, 0.55, 0.95), (0.5, 1.0, h, h * 0.75, 0.95, 1.15)]:
        q = np.stack([at(u0, -1, za), at(u0, 1, za), at(u1, 1, zb), at(u1, -1, zb)], 1)
        cc = np.stack([c * f0, c * f0, c * f1, c * f1], 1)
        for ox in (-2, 0, 2):
            for oy in (-2, 0, 2):
                m = (np.abs(q[:, 0, 0] + ox - 1) < 1.2) & (np.abs(q[:, 0, 1] + oy - 1) < 1.2)
                if m.any():
                    s.quads(q[m] + np.array([ox, oy, 0]), cc[m])
    for _ in range(260):             # clover
        c0 = rng.random(2) * 2; hh = rng.uniform(0.03, 0.08); r = rng.uniform(0.008, 0.014); a0 = rng.random() * 6.28
        tone = np.array([0.25, 0.40, 0.17]) * rng.uniform(0.85, 1.15)
        for j in range(3):
            aa = a0 + j * 2.094
            t = np.linspace(0, 2 * np.pi, 9)[None, :]; rr = np.linspace(0, 1, 3)[:, None]
            g = np.stack([c0[0] + np.cos(aa) * r + rr * np.cos(t) * r, c0[1] + np.sin(aa) * r + rr * np.sin(t) * r, hh + rr * 0.004 * np.ones_like(t)], -1)
            for ox in (-2, 0, 2):
                for oy in (-2, 0, 2):
                    if abs(c0[0] + ox - 1) < 1.1 and abs(c0[1] + oy - 1) < 1.1:
                        s.grid(g + np.array([ox, oy, 0]), tone)
    g = np.stack(list(np.meshgrid([-0.5, 2.5], [-0.5, 2.5], indexing="ij")) + [np.zeros((2, 2))], -1)
    s.grid(g, np.array([0.21, 0.19, 0.115]))


def material(normal, ao_dist):
    m = bpy.data.materials.new("m"); m.use_nodes = True
    nt = m.node_tree; nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial"); em = nt.nodes.new("ShaderNodeEmission")
    nt.links.new(em.outputs[0], out.inputs[0])
    if normal:
        g = nt.nodes.new("ShaderNodeNewGeometry")
        mad = nt.nodes.new("ShaderNodeVectorMath"); mad.operation = "MULTIPLY_ADD"
        mad.inputs[1].default_value = (0.5,) * 3; mad.inputs[2].default_value = (0.5,) * 3
        nt.links.new(g.outputs["Normal"], mad.inputs[0]); nt.links.new(mad.outputs[0], em.inputs[0])
    else:
        a = nt.nodes.new("ShaderNodeVertexColor"); a.layer_name = "col"
        ao = nt.nodes.new("ShaderNodeAmbientOcclusion"); ao.samples = 8; ao.inputs["Distance"].default_value = ao_dist
        mr = nt.nodes.new("ShaderNodeMapRange"); mr.inputs[3].default_value = 0.35; mr.inputs[4].default_value = 1.05
        mx = nt.nodes.new("ShaderNodeVectorMath"); mx.operation = "SCALE"
        nt.links.new(ao.outputs["AO"], mr.inputs[0]); nt.links.new(a.outputs[0], mx.inputs[0]); nt.links.new(mr.outputs[0], mx.inputs["Scale"])
        nt.links.new(mx.outputs[0], em.inputs[0])
    return m


def shoot(name, size, res, clear, ao, spp):
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"; sc.cycles.device = "CPU"; sc.cycles.samples = spp; sc.cycles.use_denoising = False
    sc.cycles.pixel_filter_type = "BOX"; sc.render.threads_mode = "FIXED"; sc.render.threads = 8
    sc.render.resolution_x = sc.render.resolution_y = res; sc.render.film_transparent = clear
    sc.view_settings.view_transform = "Raw"
    sc.render.image_settings.file_format = "PNG"; sc.render.image_settings.color_mode = "RGBA" if clear else "RGB"
    cd = bpy.data.cameras.new("c"); cd.type = "ORTHO"; cd.ortho_scale = size
    co = bpy.data.objects.new("c", cd); co.location = (size / 2, size / 2, 5); bpy.context.collection.objects.link(co); sc.camera = co
    for part in ("color", "normal"):
        m = material(part == "normal", ao)
        for o in bpy.data.objects:
            if o.type == "MESH":
                o.data.materials.clear(); o.data.materials.append(m)
        sc.render.filepath = f"{OUT}/{name}_{part}.png"
        bpy.ops.render.render(write_still=True)


for job in sys.argv[sys.argv.index("--") + 2:] or ("cards", "meadow"):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s = Soup()
    if job == "cards":
        spruce(s, 0, 1, False); broad(s, 1, 1, "birch"); broad(s, 0, 0, "oak"); spruce(s, 1, 0, True)
        s.build("cards"); shoot(job, 2.0, 2048, True, 0.10, 24)
    else:
        meadow(s); s.build("meadow"); shoot(job, 2.0, 1024, False, 0.06, 32)
