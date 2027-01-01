"""Bakes worn PBR materials of many meshes into one atlas (Cycles): base colour, occlusion/roughness/metal, normals.
The mesh kit gives every vertex a colour, roughness and metal; the name of its material picks the kind of wear."""
import os, tempfile
import numpy as np
import bpy
from ground_lib import Mesh, unit

KINDS = {   # edge wear, dust, scratches, bump height mm, bump scale, brushed
    "alu": dict(wear=0.25, dust=0.55, scr=0.7, bump=0.012, scale=900, brush=1.0),
    "steel": dict(wear=0.35, dust=0.7, scr=0.5, bump=0.02, scale=700, brush=0.3),
    "coat": dict(wear=0.45, dust=0.75, scr=0.5, bump=0.045, scale=420, brush=0.0),
    "paint": dict(wear=0.30, dust=0.75, scr=0.6, bump=0.035, scale=360, brush=0.0),
    "plastic": dict(wear=0.35, dust=0.8, scr=0.4, bump=0.05, scale=800, brush=0.0),
    "rubber": dict(wear=0.15, dust=1.35, scr=0.0, bump=0.09, scale=380, brush=0.0),
    "gloss": dict(wear=0.0, dust=0.35, scr=0.35, bump=0.0, scale=100, brush=0.0)}


def to_object(name, m, pos=(0, 0, 0)):
    """Welded Blender object with the kit's normals and attributes on corners"""
    mats = list(m.v); P, N, C, R, T, M = [], [], [], [], [], []; o = 0
    for i, k in enumerate(mats):
        for p, n, _, c, r, t in m.v[k]:
            P.append(p); N.append(n); C.append(c); R.append(r); T.append(t + o); M.append(np.full(len(t), i)); o += len(p)
    P, N, C, R, T, M = [np.concatenate(x) for x in (P, N, C, R, T, M)]
    _, first, inv = np.unique(np.round(P, 5), axis=0, return_index=True, return_inverse=True); W = inv.reshape(-1)[T]
    ok = (W[:, 0] != W[:, 1]) & (W[:, 1] != W[:, 2]) & (W[:, 0] != W[:, 2])
    _, u = np.unique(np.sort(W, 1), axis=0, return_index=True); k = np.zeros(len(W), bool); k[u] = True; ok &= k
    W, T, M = W[ok], T[ok], M[ok]
    me = bpy.data.meshes.new(name); me.from_pydata(P[first].tolist(), [], W.tolist())
    for k in mats: me.materials.append(bpy.data.materials[k])
    me.polygons.foreach_set("material_index", M.astype(np.int32)); me.polygons.foreach_set("use_smooth", np.ones(len(W), bool))
    a = me.attributes.new("kit_col", "FLOAT_COLOR", "CORNER"); a.data.foreach_set("color", C[T.ravel()].astype(np.float32).ravel())
    a = me.attributes.new("kit_rm", "FLOAT_VECTOR", "CORNER"); a.data.foreach_set("vector", np.c_[R, np.zeros(len(R))][T.ravel()].astype(np.float32).ravel())
    me.normals_split_custom_set(N[T.ravel()].astype(np.float32).tolist()); me.update()
    ob = bpy.data.objects.new(name, me); ob.location = pos; bpy.context.collection.objects.link(ob)
    return ob


def from_object(ob, surface):
    """Back to the kit with the baked UVs; surface: Blender material -> material in the file"""
    me = ob.data; me.calc_loop_triangles(); n = len(me.loop_triangles)
    g = lambda col, at, k, d=np.float32: (lambda a: (col.foreach_get(at, a), a)[1])(np.empty(len(col) * k, d))
    L = g(me.loop_triangles, "loops", 3, np.int32); mi = g(me.loop_triangles, "material_index", 1, np.int32)
    V = g(me.vertices, "co", 3).reshape(-1, 3); lv = g(me.loops, "vertex_index", 1, np.int32); N = g(me.corner_normals, "vector", 3).reshape(-1, 3)
    U = g(me.uv_layers.active.uv, "vector", 2).reshape(-1, 2) * [1, -1] + [0, 1]
    out = Mesh()
    for s in sorted(set(surface.values())):
        sel = np.isin(mi, [i for i, mt in enumerate(me.materials) if surface[mt.name] == s]); l = L.reshape(n, 3)[sel].ravel()
        out.raw(s, V[lv[l]], N[l], np.arange(len(l)).reshape(-1, 3), uv=U[l])
    return out


class Graph:
    def __init__(s, mat):
        mat.use_nodes = True; s.t = mat.node_tree; s.t.nodes.clear()

    def n(s, kind, props=None, **inputs):
        x = s.t.nodes.new(kind)
        for k, v in (props or {}).items(): setattr(x, k, v)
        for k, v in inputs.items():
            i = x.inputs[int(k[1:]) if k[0] == "_" and k[1:].isdigit() else k]
            if isinstance(v, bpy.types.NodeSocket): s.t.links.new(v, i)
            else: i.default_value = v
        return x

    def m(s, op, a, b=0.0, c=0.0, clamp=False): return s.n("ShaderNodeMath", dict(operation=op, use_clamp=clamp), _0=a, _1=b, _2=c).outputs[0]
    def ramp(s, v, a, b, c=0.0, d=1.0): return s.n("ShaderNodeMapRange", dict(interpolation_type="SMOOTHSTEP"), _0=v, _1=a, _2=b, _3=c, _4=d).outputs[0]
    def noise(s, co, scale, detail=4.0, rough=0.55): return s.n("ShaderNodeTexNoise", None, Vector=co, Scale=scale, Detail=detail, Roughness=rough).outputs[0]
    def mix(s, f, a, b):
        x = s.t.nodes.new("ShaderNodeMix"); x.data_type = "RGBA"
        i = [q for q in x.inputs if q.enabled]
        for q, v in zip((i[0], i[1], i[2]), (f, a, b)):
            if isinstance(v, bpy.types.NodeSocket): s.t.links.new(v, q)
            else: q.default_value = v
        return [o for o in x.outputs if o.enabled][0]


def material(name, k, dust_rgb, zlow, zhigh):
    """Everything that a real used surface has, as nodes; the result is baked"""
    mat = bpy.data.materials.new(name); g = Graph(mat); V = "ShaderNodeVectorMath"
    geo = g.n("ShaderNodeNewGeometry"); pos = geo.outputs["Position"]
    col = g.n("ShaderNodeAttribute", dict(attribute_name="kit_col")); rm = g.n("ShaderNodeSeparateXYZ", None, _0=g.n("ShaderNodeAttribute", dict(attribute_name="kit_rm")).outputs["Vector"])
    base, dusty = col.outputs["Color"], col.outputs["Alpha"]; rough, metal = rm.outputs[0], rm.outputs[1]
    xyz = g.n("ShaderNodeSeparateXYZ", None, _0=pos); nz = g.n("ShaderNodeSeparateXYZ", None, _0=geo.outputs["Normal"]).outputs[2]
    ao = g.n("ShaderNodeAmbientOcclusion", dict(samples=12), Distance=0.05).outputs["AO"]
    bev = g.n("ShaderNodeBevel", dict(samples=16), Radius=0.0011).outputs[0]
    edge = g.m("SUBTRACT", 1.0, g.n(V, dict(operation="DOT_PRODUCT"), _0=bev, _1=geo.outputs["Normal"]).outputs["Value"])
    n1, n2, n3 = g.noise(pos, 22.0), g.noise(pos, 130.0, 6.0, 0.65), g.noise(pos, 6.0, 3.0)
    # chips and rubbed edges
    wear = g.m("MULTIPLY", g.ramp(edge, 0.02, 0.22), g.ramp(g.m("ADD", n2, g.m("MULTIPLY", n1, 0.6)), 1.02 - 0.34 * k["wear"], 1.10 - 0.34 * k["wear"]))
    chips = g.ramp(g.m("ADD", g.noise(pos, 210.0, 3.0), g.m("MULTIPLY", n3, 0.35)), 0.95 - 0.05 * k["wear"], 0.97 - 0.05 * k["wear"])
    wear = g.m("MULTIPLY", g.m("MAXIMUM", wear, chips), 1.0 if k["wear"] > 0 else 0.0, clamp=True)
    # hairline scratches: very stretched noise in three directions
    scr = None
    for i, r in enumerate(((0.3, 0.2, 0.5), (1.1, 0.4, 2.0), (0.2, 1.3, 1.1))):
        q = g.n("ShaderNodeMapping", None, Vector=pos, Rotation=r, Scale=(14.0, 900.0, 900.0)).outputs[0]
        a = g.m("MULTIPLY", g.ramp(g.noise(q, 1.0, 1.0), 0.70, 0.76), g.ramp(g.noise(pos, 17.0 + 5 * i, 2.0), 0.48, 0.62)); scr = a if scr is None else g.m("MAXIMUM", scr, a)
    scr = g.m("MULTIPLY", scr, k["scr"])
    brush = g.noise(g.n("ShaderNodeMapping", None, Vector=pos, Scale=(12.0, 1500.0, 1500.0)).outputs[0], 1.0, 3.0)
    # dust settles in corners, on tops and near the ground; streaks and drop marks run through it
    low = g.ramp(xyz.outputs[2], zhigh, zlow); cav = g.ramp(ao, 0.95, 0.35); up = g.ramp(nz, 0.35, 1.0)
    d = g.m("ADD", g.m("ADD", g.m("MULTIPLY", cav, 0.75), g.m("MULTIPLY", up, 0.42)), g.m("MULTIPLY", low, 0.62))
    d = g.m("MULTIPLY", d, g.ramp(g.m("ADD", g.m("MULTIPLY", n1, 0.65), g.m("MULTIPLY", n2, 0.45)), 0.34, 0.74))
    cell = g.n("ShaderNodeTexVoronoi", dict(feature="F1"), Vector=pos, Scale=85.0).outputs["Distance"]
    drop = g.m("MULTIPLY", g.m("MULTIPLY", g.ramp(cell, 0.22, 0.29), g.ramp(cell, 0.37, 0.30)), g.m("MULTIPLY", up, g.ramp(n3, 0.45, 0.62)))
    d = g.m("ADD", d, g.m("MULTIPLY", drop, 0.35)); film = 0.05
    d = g.m("MULTIPLY", g.m("MULTIPLY", g.m("ADD", d, film), k["dust"]), dusty, clamp=True); d = g.m("MINIMUM", d, 0.93)
    var = g.ramp(g.m("ADD", g.m("MULTIPLY", n3, 0.6), g.m("MULTIPLY", n1, 0.4)), 0.3, 0.7, 0.86, 1.08)
    c = g.n(V, dict(operation="SCALE"), _0=base, Scale=var).outputs[0]
    under = {"paint": (0.30, 0.30, 0.31, 1), "coat": (0.28, 0.285, 0.30, 1), "plastic": (0.09, 0.09, 0.09, 1), "rubber": (0.05, 0.048, 0.045, 1)}.get(name, (0.62, 0.63, 0.65, 1))
    bare = name in ("paint", "coat")
    c = g.mix(wear, c, under); c = g.mix(g.m("MULTIPLY", scr, 0.35), c, under)
    dc = g.mix(n2, tuple(0.72 * x for x in dust_rgb) + (1,), tuple(1.2 * x for x in dust_rgb) + (1,))
    clean = g.m("SUBTRACT", 1.0, d)
    albedo = g.mix(d, c, dc)
    r = g.m("ADD", rough, g.m("MULTIPLY", g.m("SUBTRACT", n1, 0.5), 0.34)); r = g.m("ADD", r, g.m("MULTIPLY", g.m("SUBTRACT", brush, 0.5), 0.35 * k["brush"])); r = g.m("ADD", r, g.m("MULTIPLY", scr, 0.18))
    if bare: r = g.m("ADD", g.m("MULTIPLY", r, g.m("SUBTRACT", 1.0, wear)), g.m("MULTIPLY", wear, 0.42))
    r = g.m("ADD", g.m("MULTIPLY", r, clean), g.m("MULTIPLY", d, 0.93), clamp=True); r = g.m("MAXIMUM", r, 0.05)
    mt = g.m("MAXIMUM", metal, wear) if bare else metal
    mt = g.m("MULTIPLY", mt, clean)
    if name == "paint": mt = g.m("MULTIPLY", g.m("SUBTRACT", 1.0, wear), clean)          # here: how much of the tint is left
    aoo = g.ramp(g.n("ShaderNodeAmbientOcclusion", dict(samples=16), Distance=0.12).outputs["AO"], 0.0, 0.95)
    orm = g.n("ShaderNodeCombineXYZ", None, _0=aoo, _1=r, _2=mt).outputs[0]
    h = g.m("ADD", g.m("MULTIPLY", g.noise(pos, float(k["scale"]), 3.0), k["bump"]), g.m("MULTIPLY", g.m("ADD", wear, g.m("MULTIPLY", scr, 0.5)), -0.05))
    h = g.m("ADD", h, g.m("MULTIPLY", g.m("MULTIPLY", d, n2), 0.10)); h = g.m("ADD", h, g.m("MULTIPLY", brush, 0.02 * k["brush"]))
    bump = g.n("ShaderNodeBump", None, Height=h, Normal=bev, Distance=0.001, Strength=1.0)
    bsdf = g.n("ShaderNodeBsdfPrincipled", None, Normal=bump.outputs[0]); em = g.n("ShaderNodeEmission"); out = g.n("ShaderNodeOutputMaterial"); img = g.n("ShaderNodeTexImage")
    mat["io"] = [x.name for x in (bsdf, em, out, img)]; mat["src"] = [albedo.node.name, orm.node.name]
    return mat


def pack(obs, gap):
    """Skyline packing of all islands into the unit square; faces that look down get half the density"""
    from bpy_extras.mesh_utils import mesh_linked_uv_islands
    isl = []; uv = {}
    for o in obs:
        me = o.data; u = np.empty(len(me.loops) * 2, np.float32); me.uv_layers.active.uv.foreach_get("vector", u); u = uv[o.name] = u.reshape(-1, 2).astype(float)
        co = np.empty(len(me.vertices) * 3); me.vertices.foreach_get("co", co); co = co.reshape(-1, 3); vi = np.empty(len(me.loops), np.int32); me.loops.foreach_get("vertex_index", vi)
        for f in mesh_linked_uv_islands(me):
            l = np.concatenate([me.polygons[i].loop_indices for i in f]); q, p = u[l].reshape(-1, 3, 2), co[vi[l]].reshape(-1, 3, 3)
            a, b = q[:, 1] - q[:, 0], q[:, 2] - q[:, 0]; n = np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0]); au = np.abs(a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0]).sum(); ap = np.linalg.norm(n, axis=1).sum()
            k = np.sqrt(ap / max(au, 1e-14)) * (0.5 if o.get("down", 0) and n[:, 2].sum() < -0.6 * ap else 1.0)
            c = u[l] * k; best = None
            for d in np.radians(np.arange(0, 90, 7.5)):
                w = c @ np.array([[np.cos(d), -np.sin(d)], [np.sin(d), np.cos(d)]]); e = np.ptp(w, 0)
                if best is None or e.prod() < best[0] * 0.98: best = (e.prod(), w, e)
            _, w, e = best
            if e[1] > e[0]: w, e = np.stack([w[:, 1], -w[:, 0]], 1), e[::-1]
            isl.append((o.name, l, w - w.min(0), e))
    isl.sort(key=lambda i: -i[3][1]); E = np.array([i[3] for i in isl]); lo, hi = 0.0, 1.0 / E.max(); best = None

    def fit(s):
        sky = [[0.0, 0.0, 1.0]]; at = []                     # x, height, width
        for w, h in E * s + gap:
            pick = None
            for i, (x, _, _) in enumerate(sky):
                if x + w > 1: break
                y = 0.0; left = w; j = i
                while left > 1e-12 and j < len(sky): y = max(y, sky[j][1]); left -= sky[j][2]; j += 1
                if y + h <= 1 and (pick is None or y < pick[0] - 1e-12): pick = (y, i, x)
            if pick is None: return None
            y, i, x = pick; at.append((x, y)); new = [x, y + h, w]; rest = []; end = x + w
            for q in sky:
                if q[0] + q[2] <= x + 1e-12 or q[0] >= end - 1e-12: rest.append(q); continue
                if q[0] + q[2] > end: rest.append([end, q[1], q[0] + q[2] - end])
            rest.append(new); rest.sort(); sky = []
            for q in rest:
                if sky and abs(sky[-1][1] - q[1]) < 1e-9: sky[-1][2] += q[2]
                else: sky.append(q)
        return at
    for _ in range(9):
        s = (lo + hi) / 2; a = fit(s)
        if a: best, lo = (s, a), s
        else: hi = s
    s, at = best; print("atlas: %d islands, %.0f px per metre at 2048, filled %.0f%%" % (len(isl), s * 2048, 100 * (E * s).prod(1).sum()))
    for (o, l, w, _), p in zip(isl, at): uv[o][l] = w * s + np.array(p) + gap / 2
    for o in obs: o.data.uv_layers.active.uv.foreach_set("vector", uv[o.name].astype(np.float32).ravel()); o.data.update()


def bake(obs, size, out_dir, prefix, samples=24):
    """Common unwrap, then the maps as JPEG bytes: {prefix_albedo, prefix_orm, prefix_normal}"""
    sc = bpy.context.scene; sc.render.engine = "CYCLES"; sc.cycles.samples = samples
    try:
        pr = bpy.context.preferences.addons["cycles"].preferences; pr.compute_device_type = "OPTIX"; pr.refresh_devices()
        for d in pr.devices: d.use = d.type == "OPTIX"
        sc.cycles.device = "GPU" if any(d.use for d in pr.devices) else "CPU"
    except Exception as e: print("CPU bake:", e)
    bpy.ops.object.select_all(action="DESELECT")
    for o in obs: o.select_set(True)
    bpy.context.view_layer.objects.active = obs[0]
    for o in obs:
        if not o.data.uv_layers: o.data.uv_layers.new(name="uv")
    bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=1.05, island_margin=0.0, area_weight=0.6); bpy.ops.uv.select_all(action="SELECT")
    bpy.ops.uv.average_islands_scale()
    bpy.ops.object.mode_set(mode="OBJECT"); pack(obs, 3.0 / size)
    sc.render.bake.margin = 6; sc.render.bake.use_clear = True; res = {}
    ims = sc.render.image_settings; ims.file_format = "JPEG"; ims.quality = 91; ims.color_mode = "RGB"; sc.view_settings.view_transform = "Raw"
    mats = {s.material for o in obs for s in o.material_slots}
    for what in ("albedo", "orm", "normal"):
        im = bpy.data.images.new(what, size, size, float_buffer=True, is_data=True)
        for m in mats:
            t = m.node_tree; b, e, o, i = [t.nodes[x] for x in m["io"]]; i.image = im; t.nodes.active = i
            for l in list(o.inputs[0].links): t.links.remove(l)
            if what == "normal": t.links.new(b.outputs[0], o.inputs[0])
            else:
                src = t.nodes[m["src"][0 if what == "albedo" else 1]]; t.links.new([q for q in src.outputs if q.enabled][0], e.inputs[0]); t.links.new(e.outputs[0], o.inputs[0])
        bpy.ops.object.bake(type="NORMAL" if what == "normal" else "EMIT")
        if what == "albedo":                    # linear -> sRGB, the file is written raw
            a = np.empty(size * size * 4, np.float32); im.pixels.foreach_get(a); a = np.clip(a, 0, 1); q = a.reshape(-1, 4)[:, :3]
            a.reshape(-1, 4)[:, :3] = np.where(q < 0.0031308, q * 12.92, 1.055 * q ** (1 / 2.4) - 0.055); im.pixels.foreach_set(a)
        p = os.path.join(out_dir, "%s_%s.jpg" % (prefix, what)); im.save_render(p, scene=sc); res["%s_%s" % (prefix, what)] = open(p, "rb").read(); print("baked", p, len(res["%s_%s" % (prefix, what)]))
    return res
