"""Scanned-look people of Microsoft Rocketbox (MIT) -> sim/assets/models/live_person_N.glb
blender -b --factory-startup -P art/scan_people.py -- SCANS_DIR [0 1 2 3]      (normally started by art/world.py people)
Only the mesh, the skeleton and the textures are taken: the program moves people itself (PersonRig in sim/world/models_live.gd)."""
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
import numpy as np
from live_common import export

A = sys.argv[sys.argv.index("--") + 1:]
SRC = os.path.join(A[0], "rocketbox", "Assets", "Avatars")
WHO = ["Adults/Male_Adult_08", "Adults/Female_Adult_01", "Professions/Construction_Male_01", "Adults/Male_Adult_14"]
SIZE = {"body": 2048, "head": 1024, "opacity": 1024, "helmet": 512, "tools": 512}


def pixels(path, n, grey=False):
    im = bpy.data.images.load(path)
    im.colorspace_settings.name = "Non-Color"            # the numbers as they are in the file
    if im.size[0] > n:
        im.scale(n, n * im.size[1] // im.size[0])
    a = np.empty(im.size[0] * im.size[1] * 4, np.float32); im.pixels.foreach_get(a)
    a = a.reshape(im.size[1], im.size[0], 4)
    bpy.data.images.remove(im)
    return a


def image(name, a, srgb):
    alpha = bool(a[..., 3].min() < 0.98)
    im = bpy.data.images.new(name, a.shape[1], a.shape[0], alpha=alpha)
    im.colorspace_settings.name = "sRGB" if srgb else "Non-Color"
    im.pixels.foreach_set(a.astype(np.float32).ravel()); im.update(); im.pack()
    return im


def dress(m, tex, part):
    """One PBR material out of colour, normal and specular pictures"""
    n = SIZE[part]
    find = lambda what: next((os.path.join(tex, f) for f in sorted(os.listdir(tex)) if f.lower().endswith("_%s_%s.tga" % (part, what))), None)
    col = pixels(find("color"), n)
    m.name = {"body": "cloth", "head": "skin"}.get(part, part)
    m.use_nodes = True
    nt = m.node_tree; nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial"); b = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(b.outputs[0], out.inputs[0])
    def put(img, sock):
        t = nt.nodes.new("ShaderNodeTexImage"); t.image = img
        if sock:
            nt.links.new(t.outputs["Color"], b.inputs[sock])
        return t
    t = put(image(part + "_alb", col, True), "Base Color")
    b.inputs["Metallic"].default_value = 0.0; b.inputs["Roughness"].default_value = 0.75
    m.use_backface_culling = part != "opacity"
    if part == "opacity":                                  # hair and eyelashes: cards with holes
        g = nt.nodes.new("ShaderNodeMath"); g.operation = "GREATER_THAN"; g.inputs[1].default_value = 0.22
        nt.links.new(t.outputs["Alpha"], g.inputs[0]); nt.links.new(g.outputs[0], b.inputs["Alpha"])
    if find("normal") and part != "opacity":
        nm = nt.nodes.new("ShaderNodeNormalMap"); nt.links.new(put(image(part + "_nrm", pixels(find("normal"), n), False), None).outputs["Color"], nm.inputs["Color"])
        nt.links.new(nm.outputs[0], b.inputs["Normal"])
    if find("specular") and part != "opacity":
        s = pixels(find("specular"), n // 2); lum = s[..., :3].mean(-1)
        r = np.ones_like(s); r[..., 1] = np.clip(0.92 - lum * (0.75 if part == "head" else 0.95), 0.30, 0.95); r[..., 2] = 0.0
        sp = nt.nodes.new("ShaderNodeSeparateColor")
        nt.links.new(put(image(part + "_orm", r, False), None).outputs["Color"], sp.inputs[0])
        nt.links.new(sp.outputs["Green"], b.inputs["Roughness"])


def person(i):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    d = os.path.join(SRC, *WHO[i].split("/"))
    bpy.ops.import_scene.fbx(filepath=os.path.join(d, "Export", os.path.basename(d) + ".fbx"), use_anim=False)
    tex = os.path.join(d, "Textures")
    arm = next(o for o in bpy.data.objects if o.type == "ARMATURE")
    for o in list(bpy.data.objects):
        if o.type not in ("MESH", "ARMATURE"):
            bpy.data.objects.remove(o)
    done = set()
    for o in bpy.data.objects:
        if o.type != "MESH":
            continue
        print(o.name, len(o.data.polygons), [m.name for m in o.data.materials])
        for m in o.data.materials:
            part = next((p for p in SIZE if p in m.name.lower()), "body")
            if m not in done:
                done.add(m); dress(m, tex, part)
        # at most 4 bones for a vertex, that is what the program reads
        bpy.context.view_layer.objects.active = o
        bpy.ops.object.vertex_group_limit_total(limit=4)
        bpy.ops.object.vertex_group_normalize_all(lock_active=False)
    # centimetres and turns of the file go into the points and the bones: the program measures the mesh as it is
    bpy.ops.object.select_all(action="DESELECT")
    for o in bpy.data.objects:
        o.select_set(True)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    for o in bpy.data.objects:
        print(o.name, [round(x, 2) for x in o.dimensions], tuple(o.matrix_world.to_scale()))
    print("bones", len(arm.data.bones), [b.name for b in arm.data.bones][:24], tuple(arm.scale), tuple(arm.rotation_euler))
    export("live_person_%d" % i, 88)


for i in [int(x) for x in A[1:]] or range(len(WHO)):
    person(i)
