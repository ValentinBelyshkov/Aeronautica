# Shared helpers for the living models: mesh builder, procedural noise, images, armature, clips, export.
import bpy, math, os
import numpy as np
from mathutils import Quaternion, Vector, Matrix

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "sim", "assets", "models")


def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.render.fps = 30


def smooth(a, b, x):
    t = np.clip((x - a) / (b - a + 1e-12), 0, 1)
    return t * t * (3 - 2 * t)


def curve(xs, ys, x):
    """Monotone cubic (Fritsch-Carlson) through control points"""
    xs = np.asarray(xs, float); ys = np.asarray(ys, float); x = np.asarray(x, float)
    h = np.diff(xs); d = np.diff(ys) / h
    m = np.zeros_like(ys); m[0] = d[0]; m[-1] = d[-1]
    for i in range(1, len(xs) - 1):
        if d[i - 1] * d[i] > 0:
            w1 = 2 * h[i] + h[i - 1]; w2 = h[i] + 2 * h[i - 1]
            m[i] = (w1 + w2) / (w1 / d[i - 1] + w2 / d[i])
    i = np.clip(np.searchsorted(xs, x) - 1, 0, len(xs) - 2)
    t = np.clip((x - xs[i]) / h[i], 0, 1)
    return ((1 + 2 * t) * (1 - t) ** 2 * ys[i] + t * (1 - t) ** 2 * h[i] * m[i]
            + t * t * (3 - 2 * t) * ys[i + 1] + t * t * (t - 1) * h[i] * m[i + 1])


def _hash(*k):
    h = np.zeros(np.broadcast(*k).shape, np.uint32)
    for i, a in enumerate(k):
        h = (h ^ (np.asarray(a).astype(np.int64).astype(np.uint32) * np.uint32([374761393, 668265263, 2147483647, 1274126177][i]))) * np.uint32(1103515245)
        h ^= h >> np.uint32(15)
    h = h * np.uint32(2654435761); h ^= h >> np.uint32(13)
    return h.astype(np.float64) / 4294967295.0


def noise(p, seed=0):
    """Value noise, p (..., 2 or 3), result about 0..1"""
    p = np.asarray(p, float)
    i = np.floor(p).astype(np.int64); f = p - i; f = f * f * (3 - 2 * f)
    n = p.shape[-1]; out = 0.0
    for c in range(1 << n):
        w = 1.0; k = []
        for a in range(n):
            b = (c >> a) & 1
            w = w * (f[..., a] if b else 1 - f[..., a]); k.append(i[..., a] + b)
        out = out + w * _hash(*k, np.full(k[0].shape, seed))
    return out


def fbm(p, octaves=4, seed=0):
    p = np.asarray(p, float); s = 0.0; a = 0.5; t = 0.0
    for o in range(octaves):
        s = s + a * noise(p * 2.0 ** o + 17.3 * o, seed + o); t += a; a *= 0.5
    return s / t


def shingles(U, V, seed=0, sharp=False):
    """Overlapping feather rows. U across (cell = 1), V along towards the tips (cell = 1).
    Returns height 0..1, random id, position along the feather 0..1, distance to the edge"""
    H = np.full(U.shape, -1.0); R = np.zeros(U.shape); T = np.zeros(U.shape); E = np.zeros(U.shape)
    r0 = np.floor(V)
    for dr in (-1, 0, 1):                       # later rows are covered by earlier (more forward) ones
        r = r0 - dr
        off = np.where(r.astype(np.int64) % 2 == 0, 0.0, 0.5)
        c = np.round(U - off)
        for dc in (-1, 0, 1):
            cc = c + dc
            q = _hash(cc, r, np.full(U.shape, seed)); q2 = _hash(cc, r, np.full(U.shape, seed + 9))
            t = (V - r + (q2 - 0.5) * 0.35) / 2.0
            x = (U - off - cc + (q - 0.5) * 0.25) / 0.78
            lim = np.where(t < 0.55, 1.0, np.sqrt(np.clip(1 - ((t - 0.55) / 0.45) ** 2, 0, 1)))
            if sharp: lim = np.where(t < .30, .8, .8 * np.clip(1 - (t - .30) / .70, 0, 1) ** .75)              # lanceolate
            e = np.minimum(lim - np.abs(x), (1 - t) * 1.6)
            h = 1.0 + t * 0.9 - 0.55 * r_rel(r, r0) - 0.18 * x * x + q * 0.12
            ok = (e > 0) & (t > 0) & (t < 1) & (h > H)
            H = np.where(ok, h, H); R = np.where(ok, q, R); T = np.where(ok, t, T); E = np.where(ok, e, E)
    return np.clip(H, 0, 2) * 0.5, R, T, E


def r_rel(r, r0):
    return r - r0 + 1


def normal_from_height(h, su, sv, strength=1.0):
    """su, sv: metres per texel; h in metres. Array rows go up with v."""
    gx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) / (2 * su)
    gy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) / (2 * sv)
    n = np.stack([-gx * strength, -gy * strength, np.ones_like(h)], -1)
    return n / np.linalg.norm(n, axis=-1, keepdims=True) * 0.5 + 0.5


def image(name, arr, srgb=True, tmp=None):
    h, w = arr.shape[:2]
    im = bpy.data.images.new(name, w, h, alpha=False)
    im.colorspace_settings.name = "sRGB" if srgb else "Non-Color"
    a = np.ones((h, w, 4), np.float32); a[..., :3] = np.clip(arr, 0, 1)
    im.pixels.foreach_set(a.ravel()); im.update()
    im.pack()
    return im


def material(name, alb=None, nrm=None, rough=0.7, metal=0.0, color=(1, 1, 1), rough_img=None, double=False):
    m = bpy.data.materials.new(name); m.use_nodes = True
    m.use_backface_culling = not double
    nt = m.node_tree; b = nt.nodes.get("Principled BSDF")
    b.inputs["Roughness"].default_value = rough; b.inputs["Metallic"].default_value = metal
    b.inputs["Base Color"].default_value = (*color, 1)
    if alb:
        t = nt.nodes.new("ShaderNodeTexImage"); t.image = alb
        nt.links.new(t.outputs["Color"], b.inputs["Base Color"])
    if nrm:
        t = nt.nodes.new("ShaderNodeTexImage"); t.image = nrm
        n = nt.nodes.new("ShaderNodeNormalMap")
        nt.links.new(t.outputs["Color"], n.inputs["Color"]); nt.links.new(n.outputs["Normal"], b.inputs["Normal"])
    if rough_img:
        t = nt.nodes.new("ShaderNodeTexImage"); t.image = rough_img
        s = nt.nodes.new("ShaderNodeSeparateColor")
        nt.links.new(t.outputs["Color"], s.inputs["Color"]); nt.links.new(s.outputs["Green"], b.inputs["Roughness"])
    return m


class Mesh:
    """Collects verts with bone weights, faces with UVs and a material index"""
    def __init__(self):
        self.v = []; self.w = []; self.f = []; self.uv = []; self.m = []

    def vert(self, p, w):
        self.v.append((float(p[0]), float(p[1]), float(p[2]))); self.w.append(w); return len(self.v) - 1

    def face(self, idx, uvs, mat=0):
        self.f.append(tuple(idx)); self.uv.append(uvs); self.m.append(mat)

    def grid(self, P, W, UV, mat=0, close=False, flip=False):
        """P[i][j] points, W[i][j] weights, UV[i][j] (one more column than P when closed)"""
        ni = len(P); nj = len(P[0])
        ids = [[self.vert(P[i][j], W[i][j]) for j in range(nj)] for i in range(ni)]
        for i in range(ni - 1):
            for j in range(nj if close else nj - 1):
                k = (j + 1) % nj
                q = [ids[i][j], ids[i + 1][j], ids[i + 1][k], ids[i][k]]
                t = [UV[i][j], UV[i + 1][j], UV[i + 1][j + 1], UV[i][j + 1]]
                if flip: q.reverse(); t.reverse()
                self.face(q, t, mat)
        return ids

    def fan(self, ring, p, w, uvs, uvc, mat=0, flip=False):
        c = self.vert(p, w); n = len(ring)
        for j in range(n):
            k = (j + 1) % n
            q = [ring[j], ring[k], c]; t = [uvs[j], uvs[j + 1], uvc]
            if flip: q.reverse(); t.reverse()
            self.face(q, t, mat)

    def build(self, name, mats):
        me = bpy.data.meshes.new(name)
        me.from_pydata(self.v, [], self.f)
        l = me.uv_layers.new(name="UVMap")
        l.data.foreach_set("uv", np.array([c for f in self.uv for c in f], np.float32).ravel())
        for m in mats: me.materials.append(m)
        me.polygons.foreach_set("material_index", self.m)
        me.polygons.foreach_set("use_smooth", [True] * len(self.f))
        me.validate(); me.update()
        ob = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(ob)
        groups = {}
        for i, w in enumerate(self.w):
            s = sum(w.values())
            for b, x in w.items():
                if x > 1e-4:
                    if b not in groups: groups[b] = ob.vertex_groups.new(name=b)
                    groups[b].add([i], x / s, "REPLACE")
        return ob


def armature(name, bones):
    """bones: list of (name, parent, head, tail)"""
    a = bpy.data.armatures.new(name); ob = bpy.data.objects.new(name, a)
    bpy.context.scene.collection.objects.link(ob)
    bpy.context.view_layer.objects.active = ob; ob.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    for n, p, h, t in bones:
        b = a.edit_bones.new(n); b.head = h; b.tail = t
        if p: b.parent = a.edit_bones[p]
    bpy.ops.object.mode_set(mode="OBJECT")
    for pb in ob.pose.bones: pb.rotation_mode = "QUATERNION"
    return ob


def skin(ob, arm):
    ob.parent = arm
    m = ob.modifiers.new("Armature", "ARMATURE"); m.object = arm


def rot(axis, deg):
    return Quaternion(Vector(axis), math.radians(deg))


def clip(arm, name, seconds, fn, frames):
    """fn(t 0..1) -> {bone: Quaternion in rest armature axes, or (Quaternion, offset)}"""
    act = bpy.data.actions.new(name); ad = arm.animation_data_create(); ad.action = act
    fps = bpy.context.scene.render.fps; last = {}
    for k in range(frames + 1):
        pose = fn(k / frames)
        for pb in arm.pose.bones:
            q = pose.get(pb.name, Quaternion()); off = None
            if isinstance(q, tuple): q, off = q
            r = pb.bone.matrix_local.to_quaternion()
            b = r.conjugated() @ q @ r
            if pb.name in last and last[pb.name].dot(b) < 0: b.negate()
            last[pb.name] = b.copy()
            pb.rotation_quaternion = b
            pb.keyframe_insert("rotation_quaternion", frame=k / frames * seconds * fps)
            if off is not None:
                pb.location = r.conjugated() @ Vector(off)
                pb.keyframe_insert("location", frame=k / frames * seconds * fps)
    tr = ad.nla_tracks.new(); tr.name = name; st = tr.strips.new(name, 0, act); st.name = name
    ad.action = None
    for pb in arm.pose.bones: pb.rotation_quaternion = Quaternion(); pb.location = (0, 0, 0)


def export(name, quality=88):
    os.makedirs(OUT, exist_ok=True)
    bpy.ops.object.select_all(action="SELECT")
    p = os.path.join(OUT, name + ".glb")
    bpy.ops.export_scene.gltf(filepath=p, export_format="GLB", export_yup=True, export_apply=False, export_tangents=True,
                              export_image_format="JPEG", export_image_quality=quality, export_animations=True, export_animation_mode="NLA_TRACKS",
                              export_force_sampling=True, export_optimize_animation_size=False, export_skins=True, export_all_influences=False, export_materials="EXPORT")
    tri = sum(sum(len(f.vertices) - 2 for f in o.data.polygons) for o in bpy.data.objects if o.type == "MESH")
    print("EXPORT %s: %d triangles, %.2f MB" % (name, tri, os.path.getsize(p) / 1e6))
