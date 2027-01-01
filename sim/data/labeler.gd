## Ground truth without guessing: every mesh gets an invisible twin on render layer 20 that carries its class
## and instance number. A label camera draws only that layer, so masks, boxes and depth match the picture
## pixel by pixel and occlusion is handled by the renderer.
class_name Labeler
extends RefCounted

const LAYER := 1 << 19
const OBJ_LAYER := 1 << 16     # objects only, without scenery: shows how much of an object is hidden. 1 << 17 is taken by vr_view.gd
# detection classes (YOLO ids = value - 1)
const DRONE := 1
const PLANE := 2
const ROVER := 3
const PERSON := 4
const CAR := 5
const BIRD := 6
# segmentation only
const TERRAIN := 10
const BUILDING := 11
const TREE := 12
const OBSTACLE := 13
const DET := {1: "drone", 2: "plane", 3: "rover", 4: "person", 5: "car", 6: "bird"}
const NAMES := {1: "drone", 2: "plane", 3: "rover", 4: "person", 5: "car", 6: "bird", 10: "terrain", 11: "building", 12: "tree", 13: "obstacle"}

static var _shaders := []      # label.gdshader for materials seen from both sides, for one-sided ones
static var _next := 1
static var objects := {}       # instance -> {"cls", "node"}


static func new_instance(cls: int, node: Node3D) -> int:
	# numbers are reused once the node is gone: the label image holds 1023 of them
	for k in objects.keys():
		if not is_instance_valid(objects[k]["node"]):
			objects.erase(k)
	while objects.has(_next):
		_next = _next % 1022 + 1
	var i := _next
	_next = _next % 1022 + 1
	objects[i] = {"cls": cls, "node": node}
	return i


static func _mat(cls: int, inst: int, extra: Dictionary, one_sided := false) -> ShaderMaterial:
	if _shaders.is_empty():
		var s: Shader = load("res://shaders/label.gdshader")
		var b := Shader.new()
		b.code = s.code.replace("cull_disabled", "cull_back")
		_shaders = [s, b]
	var m := ShaderMaterial.new()
	m.shader = _shaders[1 if one_sided else 0]
	m.set_shader_parameter("cls", float(cls))
	m.set_shader_parameter("inst", float(inst))
	for k in extra:
		m.set_shader_parameter(k, extra[k])
	return m


## Does the picture leave out the back faces of this surface? Then the label must too
static func _one_sided(gi: GeometryInstance3D, mesh: Mesh, i: int) -> bool:
	var m: Material = gi.material_override
	if m == null and gi is MeshInstance3D:
		m = gi.get_surface_override_material(i)
	if m == null:
		m = mesh.surface_get_material(i)
	if m is BaseMaterial3D:
		return m.cull_mode == BaseMaterial3D.CULL_BACK
	return not (m is ShaderMaterial and m.shader and ("cull_disabled" in m.shader.code or "cull_front" in m.shader.code))


## Cards of hair, leaves and nets: the label is cut by the same picture
static func _holes(gi: GeometryInstance3D, mesh: Mesh, i: int) -> Dictionary:
	var m: Material = gi.material_override
	if m == null and gi is MeshInstance3D:
		m = gi.get_surface_override_material(i)
	if m == null:
		m = mesh.surface_get_material(i)
	if m is BaseMaterial3D and m.transparency != BaseMaterial3D.TRANSPARENCY_DISABLED and m.albedo_texture:
		return {"alpha_tex": m.albedo_texture, "alpha_cut": m.alpha_scissor_threshold if m.transparency == BaseMaterial3D.TRANSPARENCY_ALPHA_SCISSOR else 0.5}
	return {}


## Call it when the materials are in place. extra: parameters of label.gdshader, for leaves {"alpha_tex": texture, "alpha_cut": 0.4}
static func tag(gi: GeometryInstance3D, cls: int, inst: int, extra := {}) -> GeometryInstance3D:
	var t: GeometryInstance3D
	if gi is MultiMeshInstance3D:
		t = MultiMeshInstance3D.new()
		t.multimesh = gi.multimesh
	else:
		t = MeshInstance3D.new()
		t.mesh = gi.mesh
		t.skin = gi.skin
	var mesh: Mesh = gi.multimesh.mesh if gi is MultiMeshInstance3D else gi.mesh
	var sides := range(mesh.get_surface_count() if mesh else 0).map(func(i): return _one_sided(gi, mesh, i))
	var holes := range(sides.size()).map(func(i): return _holes(gi, mesh, i))
	if gi is MultiMeshInstance3D and sides.size() == 1:
		extra = extra.merged(holes[0])
	if gi is MultiMeshInstance3D or not (true in sides and false in sides) and holes.all(func(h): return h.is_empty()):
		t.material_override = _mat(cls, inst, extra, not (false in sides))
	else:
		for i in sides.size():
			t.set_surface_override_material(i, _mat(cls, inst, extra.merged(holes[i]), sides[i]))
	t.layers = LAYER | (OBJ_LAYER if DET.has(cls) else 0)
	t.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	t.set_meta("label_twin", true)
	gi.add_child(t)
	if gi is MeshInstance3D and gi.skin:
		t.skeleton = NodePath("../" + str(gi.skeleton))     # the twin moves with the same bones
	return t


## Boxes from a label image (RGBA half floats). Runs in a worker thread: touches only its arguments.
## objs: instance -> class. ids: instance -> number in the instance mask (without it the instance itself).
## Returns {"boxes": [...], "inst": L8 image, "cls": L8 image}
static func analyze(aux: PackedByteArray, w: int, h: int, objs: Dictionary, want_masks: bool, min_px: int, ids := {}) -> Dictionary:
	var px := aux.to_int32_array()      # two numbers per pixel: depth | class << 16, code | alpha << 16
	var acc := {}                       # code -> [x0, y0, x1, y1, n, min depth]
	var mi := PackedByteArray()
	var mc := PackedByteArray()
	if want_masks:
		mi.resize(w * h)
		mc.resize(w * h)
	var tmp := PackedByteArray([0, 0])
	var o := 1
	for y in h:
		var x := 0
		while x < w:
			var key := px[o] & 0xffff
			var x0 := x
			var near := 65535
			while x < w and px[o] & 0xffff == key:
				var d := px[o - 1] & 0xffff      # positive half floats sort like integers
				if d < near: near = d
				x += 1
				o += 2
			if key == 0:
				continue
			tmp.encode_u16(0, key)
			var code := roundi(tmp.decode_half(0) * 2048.0)
			if not acc.has(code):
				acc[code] = [w, h, -1, -1, 0, 65535]
			var r: Array = acc[code]
			r[0] = mini(r[0], x0)
			r[1] = mini(r[1], y)
			r[2] = maxi(r[2], x)
			r[3] = y + 1
			r[4] += x - x0
			r[5] = mini(r[5], near)
			if want_masks:
				var vi: int = ids.get(code, code & 255) if code < 1024 else 0
				var vc: int = code - 1024 if code >= 1024 else int(objs.get(code, 0))
				for i in range(y * w + x0, y * w + x):
					mi[i] = vi
					mc[i] = vc
	var boxes := []
	for k in acc:
		var a: Array = acc[k]
		if not objs.has(k) or a[4] < min_px:
			continue
		tmp.encode_u16(0, a[5])
		boxes.append({"inst": k, "cls": objs[k], "name": DET[objs[k]], "box": [a[0], a[1], a[2], a[3]],
			"px": a[4], "dist": snappedf(tmp.decode_half(0), 0.01)})
	var out := {"boxes": boxes}
	if want_masks:
		out["inst"] = Image.create_from_data(w, h, false, Image.FORMAT_L8, mi)
		out["cls"] = Image.create_from_data(w, h, false, Image.FORMAT_L8, mc)
	return out


## COCO run lengths (columns first) of one object of an instance mask
static func rle(mask: PackedByteArray, w: int, h: int, id: int, box: Array) -> Array:
	var out := []
	var end := 0                        # where the last run of ones ended
	for x in range(box[0], box[2]):
		var y: int = box[1]
		while y < box[3]:
			if mask[y * w + x] != id:
				y += 1
				continue
			var y0 := y
			while y < box[3] and mask[y * w + x] == id:
				y += 1
			var at := x * h + y0
			if at == end and out:
				out[-1] += y - y0
			else:
				out.append(at - end)
				out.append(y - y0)
			end = x * h + y
	if end < w * h:
		out.append(w * h - end)
	return out


static func object_classes() -> Dictionary:
	var d := {}
	for k in objects:
		if is_instance_valid(objects[k]["node"]):
			d[k] = objects[k]["cls"]
	return d
