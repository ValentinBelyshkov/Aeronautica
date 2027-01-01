"""Mesh helpers shared by the world_*.py scripts that run in Blender: X forward, Y left, Z up, metres."""
import bpy
import numpy as np


def unit(a):
    a = np.asarray(a, float)
    return a / (np.linalg.norm(a, axis=-1, keepdims=True) + 1e-9)


class Part:
    """Vertices with uv, uv2, colour and (optional) own normals; one material slot for each face"""
    def __init__(self):
        self.v, self.uv, self.uv2, self.c, self.nr, self.f, self.m, self.n = [], [], [], [], [], [], [], 0

    def add(self, v, f, uv, col=(1, 1, 1, 1), mat=0, nr=None, uv2=None):
        """v [k,3], f list of tuples or [q,4], uv [k,2] for a vertex; nr NaN = computed by Blender"""
        k = len(v)
        self.v.append(np.asarray(v, float)); self.uv.append(np.broadcast_to(uv, (k, 2)))
        self.uv2.append(np.broadcast_to((-1.0, -1.0) if uv2 is None else uv2, (k, 2)))
        self.c.append(np.broadcast_to(col, (k, 4)))
        self.nr.append(np.full((k, 3), np.nan) if nr is None else np.asarray(nr, float))
        self.f += [tuple(int(i) + self.n for i in q) for q in f]
        self.m += [mat] * len(f)
        self.n += k

    def grid(self, p, uv, col=(1, 1, 1, 1), mat=0, nr=None, uv2=None, flip=False):
        nu, nv = p.shape[:2]
        i = np.arange(nu * nv).reshape(nu, nv)
        q = np.stack([i[:-1, :-1], i[1:, :-1], i[1:, 1:], i[:-1, 1:]], -1).reshape(-1, 4)
        def flat(a, w):
            return a if a is None or np.ndim(a) < 3 else np.asarray(a).reshape(-1, w)
        self.add(p.reshape(-1, 3), q[:, ::-1] if flip else q, flat(uv, 2), flat(col, 4), mat, flat(nr, 3), flat(uv2, 2))

    def tube(self, pts, rad, seg, tile=(1.0, 1.0), col=(1, 1, 1, 1), mat=0, flare=None, cap=False):
        """Round bar along pts; texture repeats a whole number of times around"""
        pts = np.asarray(pts, float); k = len(pts); rad = np.broadcast_to(rad, k)
        t = unit(np.gradient(pts, axis=0)) if k > 2 else np.repeat(unit(pts[-1:] - pts[:1]), k, 0)
        a = np.zeros((k, 3)); a[0] = unit(np.cross(t[0], [0.31, 0.95, 0.05] if abs(t[0][1]) < 0.9 else [1, 0, 0]))
        for i in range(1, k):        # no twist along the way
            a[i] = unit(a[i - 1] - t[i] * np.dot(a[i - 1], t[i]))
        b = np.cross(t, a)
        g = np.linspace(0, 2 * np.pi, seg + 1)
        r = np.repeat(rad[:, None], seg + 1, 1)
        if flare is not None:
            r = r * flare(pts, g)
        dirs = np.cos(g)[None, :, None] * a[:, None] + np.sin(g)[None, :, None] * b[:, None]
        n_u = max(1, round(2 * np.pi * rad.max() / tile[0]))
        v = np.r_[0, np.cumsum(np.linalg.norm(np.diff(pts, axis=0), axis=1))] / tile[1]
        uv = np.stack(np.broadcast_arrays(np.linspace(0, n_u, seg + 1)[None, :], v[:, None]), -1)
        self.grid(pts[:, None] + r[..., None] * dirs, uv, np.broadcast_to(col, (k, seg + 1, 4)) if np.ndim(col) < 3 else col, mat, dirs, flip=True)
        if cap:
            for e, s in ((0, -1), (k - 1, 1)):
                p = pts[e] + r[e][:, None] * dirs[e]
                o = range(seg) if s > 0 else range(seg - 1, -1, -1)
                self.add(p[:-1], [tuple(o)], uv[e][:-1], np.asarray(col).reshape(-1, 4)[0], mat, np.repeat(t[e:e + 1] * s, seg, 0))

    def box(self, c, size, mat=0, col=(1, 1, 1, 1), rot=None, bevel=0.0):
        """Box with bevelled edges; uv in metres"""
        h = np.asarray(size, float) / 2
        bv = min(bevel, h.min() * 0.9)
        rot = np.eye(3) if rot is None else np.asarray(rot, float)
        def put(p, n):
            p, n = np.asarray(p, float), np.asarray(n, float)
            ax = int(np.abs(n[0]).argmax()); uv = np.delete(p, ax, 1)
            nn = np.cross(p[1] - p[0], p[2] - p[0])
            f = (0, 1, 2, 3)[:len(p)] if np.dot(nn, n.mean(0)) > 0 else (0, 1, 2, 3)[:len(p)][::-1]
            self.add(p @ rot.T + c, [f], uv, col, mat, unit(n) @ rot.T)
        for ax in range(3):
            u, w = (ax + 1) % 3, (ax + 2) % 3
            for s in (-1, 1):
                n = np.zeros(3); n[ax] = s
                p = []
                for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
                    q = np.zeros(3); q[ax] = s * h[ax]; q[u] = a * (h[u] - bv); q[w] = b * (h[w] - bv); p.append(q)
                put(p, np.repeat(n[None], 4, 0))
                if bv > 0:           # the edge between faces ax and u
                    for a in (-1, 1):
                        m = np.zeros(3); m[u] = a
                        p = []
                        for (kx, ku), b in (((0, 1), -1), ((1, 0), -1), ((1, 0), 1), ((0, 1), 1)):
                            q = np.zeros(3); q[ax] = s * (h[ax] - bv * (1 - ku)); q[u] = a * (h[u] - bv * (1 - kx)); q[w] = b * (h[w] - bv); p.append(q)
                        put(p, [m, n, n, m] if False else np.array([n, m, m, n]))
        if bv > 0:
            for sx in (-1, 1):
                for sy in (-1, 1):
                    for sz in (-1, 1):
                        s = np.array([sx, sy, sz], float)
                        put([s * (h - bv * (1 - np.eye(3)[i])) for i in range(3)], np.eye(3) * s)

    def build(self, name, mats, sharp=None):
        me = bpy.data.meshes.new(name)
        me.from_pydata(np.concatenate(self.v).tolist(), [], self.f)
        me.update()
        li = np.empty(len(me.loops), int); me.loops.foreach_get("vertex_index", li)
        for i, u in enumerate((self.uv, self.uv2)):
            u = np.concatenate(u)
            if i == 0 or u.max() > -1:
                me.uv_layers.new(name="uv%d" % i).data.foreach_set("uv", u[li].astype(np.float32).ravel())
        a = me.color_attributes.new("Color", "FLOAT_COLOR", "POINT")
        a.data.foreach_set("color", np.concatenate(self.c).astype(np.float32).ravel())
        me.color_attributes.active_color = a
        for m in mats:
            me.materials.append(bpy.data.materials.get(m) or bpy.data.materials.new(m))
        me.polygons.foreach_set("material_index", np.array(self.m, np.int32))
        me.shade_smooth()
        if sharp:
            me.set_sharp_from_angle(angle=np.radians(sharp))
        nr = np.concatenate(self.nr)
        own = ~np.isnan(nr[:, 0])
        if own.any():
            cn = np.empty(len(me.loops) * 3, np.float32); me.corner_normals.foreach_get("vector", cn); cn = cn.reshape(-1, 3)
            m = own[li]; cn[m] = nr[li][m]
            me.normals_split_custom_set(cn.tolist())
        o = bpy.data.objects.new(name, me)
        bpy.context.collection.objects.link(o)
        return o


def clear():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def export(path):
    bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", export_yup=True, export_vertex_color="ACTIVE", export_materials="EXPORT",
                              export_image_format="NONE", export_animations=False, export_tangents=False)
    for o in bpy.data.objects:
        if o.type == "MESH":
            o.data.calc_loop_triangles(); print("%-22s %6d tris %6d verts" % (o.name, len(o.data.loop_triangles), len(o.data.vertices)))
