"""Scanned plants and things of Poly Haven (CC0) -> sim/assets/models/scan_*.glb
blender -b --factory-startup -P art/scan_props.py -- SCANS_DIR MODELS_DIR [grass shrubs rocks yard]      (normally started by art/world.py things)
Plants keep only uv and a vertex colour (r height 0..1, b dry, a flower) for grass.gdshader; the other things bring their own pictures."""
import glob
import math
import os
import random
import sys
import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector

A = sys.argv[sys.argv.index("--") + 1:]
SRC, OUT = os.path.join(A[0], "ph_model"), A[1]


def clear():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def load(name):
    """All meshes of a model with their transforms applied: short name -> object"""
    had = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=os.path.join(SRC, name, name + "_2k.gltf"))
    out = {}
    for o in [o for o in bpy.data.objects if o not in had]:
        if o.type == "MESH":
            m = o.matrix_world.copy(); o.parent = None; o.data = o.data.copy(); o.data.transform(m); o.matrix_world = Matrix()
            out[o.name.replace(name, "").strip("_").replace("_LOD0", "")] = o
        else:
            bpy.data.objects.remove(o)
    return out


def tris(o):
    o.data.calc_loop_triangles(); return len(o.data.loop_triangles)


def thin(o, n, seams=True):
    """Fewer triangles"""
    if tris(o) > n:
        if not seams:                # split points would stop it
            b = bmesh.new(); b.from_mesh(o.data); bmesh.ops.remove_doubles(b, verts=b.verts, dist=1e-5); b.to_mesh(o.data); b.free()
        m = o.modifiers.new("d", "DECIMATE"); m.ratio = n / tris(o); m.use_collapse_triangulate = True; m.delimit = {"UV"} if seams else set()
        bpy.context.view_layer.objects.active = o
        bpy.ops.object.modifier_apply(modifier="d")
    return o


def ground(o, sink=0.0):
    """Middle of the bottom to the origin"""
    v = np.array([v.co for v in o.data.vertices]); c = (v.min(0) + v.max(0)) / 2
    o.data.transform(Matrix.Translation((-c[0], -c[1], -v[:, 2].min() - sink)))
    return o


def join(list_, name):
    bpy.ops.object.select_all(action="DESELECT")
    for o in list_:
        o.select_set(True)
    bpy.context.view_layer.objects.active = list_[0]
    if len(list_) > 1:
        bpy.ops.object.join()
    o = bpy.context.view_layer.objects.active; o.name = name; o.data.name = name
    return o


def keep(names):
    for o in list(bpy.data.objects):
        if o.name not in names:
            bpy.data.objects.remove(o)


def pictures(n):
    for im in bpy.data.images:
        if im.size[0] > n:
            im.scale(n, n * im.size[1] // im.size[0])


def export(name, images=True):
    for m in bpy.data.materials:                            # the program cuts the net itself
        if "wire" in m.name:
            m.name = "wire"; m.node_tree.nodes.clear()
    for o in bpy.data.objects:
        print("%-22s %6d tris" % (o.name, tris(o)), [round(x, 2) for x in o.dimensions])
    p = os.path.join(OUT, name + ".glb")
    bpy.ops.export_scene.gltf(filepath=p, export_format="GLB", export_yup=True, export_vertex_color="ACTIVE", export_materials="EXPORT", export_animations=False,
                              export_tangents=images, export_image_format="JPEG" if images else "NONE", export_image_quality=86)
    print("EXPORT %s %.2f MB" % (name, os.path.getsize(p) / 1e6))


# ---------------------------------------------------------------- grass
# photographed tufts in the picture of grass_medium_01: x0, y0, x1, y1 in 1/450 of its side, from the top
TUFTS = [(90, 340, 228, 398), (262, 340, 358, 386), (12, 394, 86, 443), (108, 396, 224, 443), (268, 391, 356, 446)]


def card(rng, w, pos, tall=1.0):
    """A tuft on two bent planes that cross"""
    x0, y0, x1, y1 = [q / 450 for q in TUFTS[rng.randrange(len(TUFTS))]]
    h = w * (y1 - y0) / (x1 - x0) * tall
    v, f, uv = [], [], []
    a0 = rng.random() * math.pi
    for k in range(2):
        a = a0 + k * 1.45 + rng.uniform(-0.2, 0.2); d = Vector((math.cos(a), math.sin(a), 0)); n = Vector((-d.y, d.x, 0)); lean = rng.uniform(-0.25, 0.25)
        b = len(v)
        for z in (0.0, 1.0):
            for s in (-0.5, 0.5):
                v.append(Vector(pos) + d * (s * w) + n * (lean * h * z) + Vector((0, 0, h * z - 0.012)))
        f.append((b, b + 1, b + 3, b + 2)); uv += [(x0, 1 - y1), (x1, 1 - y1), (x1, 1 - y0), (x0, 1 - y0)]
    me = bpy.data.meshes.new("card"); me.from_pydata(v, [], f)
    me.uv_layers.new(name="UVMap").data.foreach_set("uv", np.array(uv, np.float32).ravel())
    o = bpy.data.objects.new("card", me); bpy.context.collection.objects.link(o)
    return o


def clump(src, picks, rng, spread, size, limit):
    out = []
    for p in picks:
        o = src[p].copy(); o.data = src[p].data.copy(); bpy.context.collection.objects.link(o)
        ground(o); thin(o, limit)
        a = rng.random() * 6.283; r = spread * math.sqrt(rng.random())
        o.data.transform(Matrix.Translation((math.cos(a) * r, math.sin(a) * r, -0.006)) @ Matrix.Rotation(rng.random() * 6.283, 4, "Z") @ Matrix.Scale(rng.uniform(*size), 4))
        out.append(o)
    return out


def plant(list_, name, mat):
    """Joined, with soft normals that look up and the height in the colour"""
    o = join(list_, name); me = o.data
    me.materials.clear(); me.materials.append(bpy.data.materials.get(mat) or bpy.data.materials.new(mat))
    me.polygons.foreach_set("material_index", [0] * len(me.polygons))
    while len(me.uv_layers) > 1:
        me.uv_layers.remove(me.uv_layers[-1])
    me.uv_layers[0].name = "UVMap"
    for a in list(me.color_attributes):
        me.color_attributes.remove(a)
    v = np.empty(len(me.vertices) * 3, np.float32); me.vertices.foreach_get("co", v); v = v.reshape(-1, 3)
    c = np.zeros((len(v), 4), np.float32); c[:, 0] = np.clip(v[:, 2] / max(v[:, 2].max(), 0.01), 0, 1); c[:, 1] = 0.5
    a = me.color_attributes.new("Color", "FLOAT_COLOR", "POINT"); a.data.foreach_set("color", c.ravel()); me.color_attributes.active_color = a
    n = v * [1, 1, 0]; n = n / (np.linalg.norm(n, axis=1, keepdims=True) + 0.05) * 0.5 + [0, 0, 0.85]; n /= np.linalg.norm(n, axis=1, keepdims=True)
    me.normals_split_custom_set_from_vertices(n.tolist())
    return o


def grass():
    g, r2, d = load("grass_medium_01"), load("grass_medium_02"), load("dandelion_01")
    ce, ne = load("celandine_01"), load("nettle_plant")
    print(sorted(g), sorted(r2), sorted(d), sorted(ce), sorted(ne), sep="\n")
    pick = lambda src, *words: [k for k in sorted(src) if any(w in k for w in words)]
    names = []
    def make(name, mat, parts):
        plant(parts, name, mat); names.append(name)
    def cards(seed, n, spread, w, tall=1.0):
        r = random.Random(seed); out = []
        for _ in range(n):
            a = r.random() * 6.283; q = spread * math.sqrt(r.random())
            out.append(card(r, r.uniform(*w), (math.cos(a) * q, math.sin(a) * q, 0), tall))
        return out
    R = random.Random(3)
    small = pick(g, "small", "mid")
    make("lawn0", "one", cards(1, 12, 0.42, (0.16, 0.30)) + clump(g, [small[0], small[2]], R, 0.28, (0.8, 1.1), 130))
    make("lawn1", "one", cards(1, 9, 0.42, (0.20, 0.34)))
    make("tuft0", "two", clump(r2, pick(r2, "d", "e"), R, 0.06, (0.9, 1.15), 420))
    make("tuft1", "two", clump(r2, pick(r2, "c"), random.Random(3), 0.05, (1.2, 1.4), 90))
    make("dry0", "one", clump(g, pick(g, "tall") , R, 0.16, (1.2, 1.7), 170) + cards(5, 3, 0.16, (0.2, 0.3), 1.3))
    make("dry1", "one", cards(5, 3, 0.16, (0.25, 0.35), 1.5))
    make("bloom0", "dandelion", clump(d, pick(d, "c", "d", "e"), R, 0.22, (0.9, 1.2), 420))
    make("bloom1", "dandelion", clump(d, pick(d, "d"), random.Random(5), 0.1, (1.2, 1.3), 160))
    make("yarrow0", "celandine", clump(ce, pick(ce, "a", "b", "e"), R, 0.18, (0.7, 0.95), 330))
    make("yarrow1", "celandine", clump(ce, pick(ce, "e"), random.Random(6), 0.1, (1.0, 1.1), 110))
    make("nettle0", "nettle", clump(ne, pick(ne, "tall", "medium"), R, 0.28, (2.6, 3.8), 650))
    make("nettle1", "nettle", clump(ne, pick(ne, "tall_a", "tall_b"), random.Random(8), 0.2, (3.2, 3.8), 170))
    keep(names)
    export("scan_grass", False)


def shrubs():
    s = load("shrub_02")
    names = []
    for i, k in enumerate(sorted(s)[:4]):
        o = ground(s[k], 0.03)
        if tris(o) < 8000:           # a thicker bush: a second one, turned, in the same place
            c = o.copy(); c.data = o.data.copy(); bpy.context.collection.objects.link(c)
            c.data.transform(Matrix.Rotation(2.1, 4, "Z") @ Matrix.Scale(0.82, 4)); o = join([o, c], "x")
        o.name = o.data.name = "shrub%d" % i; names.append(o.name)
        for m in o.data.materials:
            m.name = "shrub"
    keep(names)
    export("scan_shrubs", False)


def rocks():
    m, t = load("rock_moss_set_01"), load("tree_stump_01")
    names = []
    def put(o, n, name, sink):
        ground(thin(thin(o, n), n, False), sink); o.name = o.data.name = name; names.append(name)
    for i, k in enumerate([k for k in sorted(m) if k.endswith(("rock01", "rock03", "rock04", "rock06"))]):
        put(m[k], 5000, "rock%d" % i, 0.25)
    put(list(t.values())[0], 7000, "stump", 0.04)
    keep(names); pictures(1024)
    export("scan_rocks")


def yard():
    names = []
    def put(parts, n, name):
        o = join(parts, name); ground(thin(o, n)); names.append(name)
    for src, n, name in (("Barrel_01", 2700, "barrel0"), ("barrel_03", 1500, "barrel1"), ("concrete_road_barrier_02", 2600, "barrier"), ("covered_car", 12600, "covered"),
                         ("wooden_crate_02", 2600, "crate"), ("portable_generator", 9000, "generator"), ("metal_toolbox", 5000, "toolbox")):
        d = load(src)
        put(list(d.values()), n, name)
    f = load("modular_chainlink_fence"); print(sorted(f))
    net = ground(f[next(k for k in f if k.endswith("double"))]); post = ground(f[next(k for k in f if "post_middle" in k)])
    ax = 0 if net.dimensions.x > net.dimensions.y else 1
    move = Vector((0, 0, 0)); move[ax] = net.dimensions[ax] / 2
    post.data.transform(Matrix.Translation(move)); thin(post, 1200)
    net = join([net, post], "fence"); names.append("fence")
    if ax == 1:
        net.data.transform(Matrix.Rotation(math.pi / 2, 4, "Z"))
    keep(names); pictures(1024)
    export("scan_yard")


for job in A[2:] or ("grass", "shrubs", "rocks", "yard"):
    clear()
    {"grass": grass, "shrubs": shrubs, "rocks": rocks, "yard": yard}[job]()
