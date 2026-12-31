## Ground truth without guessing: every mesh gets an invisible twin on render layer 20 that carries its class
## and instance number. A label camera draws only that layer, so masks, boxes and depth match the picture
## pixel by pixel and occlusion is handled by the renderer.
class_name Labeler
extends RefCounted

const LAYER := 1 << 19
const FX_LAYER := 1 << 18
const MAX_DEPTH := 1000.0
# detection classes (YOLO ids = value - 1)
const DRONE := 1
const PLANE := 2
const ROVER := 3
const PERSON := 4
const CAR := 5
# segmentation only
const TERRAIN := 10
const BUILDING := 11
const TREE := 12
const OBSTACLE := 13
const DET := {1: "drone", 2: "plane", 3: "rover", 4: "person", 5: "car"}
const NAMES := {1: "drone", 2: "plane", 3: "rover", 4: "person", 5: "car", 10: "terrain", 11: "building", 12: "tree", 13: "obstacle"}

static var _shader: Shader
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


static func _mat(cls: int, inst: int) -> ShaderMaterial:
	if _shader == null:
		_shader = load("res://shaders/label.gdshader")
	var m := ShaderMaterial.new()
	m.shader = _shader
	m.set_shader_parameter("cls", float(cls))
	m.set_shader_parameter("inst", float(inst))
	m.set_shader_parameter("label_max_depth", MAX_DEPTH)
	return m


static func tag(gi: GeometryInstance3D, cls: int, inst: int) -> void:
	var t: GeometryInstance3D
	if gi is MultiMeshInstance3D:
		t = MultiMeshInstance3D.new()
		t.multimesh = gi.multimesh
	else:
		t = MeshInstance3D.new()
		t.mesh = gi.mesh
	t.material_override = _mat(cls, inst)
	t.layers = LAYER
	t.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	gi.add_child(t)


## Boxes from a label image (RGBA half floats). Runs in a worker thread: touches only its arguments.
## objs: instance -> class. Returns {"boxes": [...], "inst": L8 image, "cls": L8 image}
static func analyze(aux: PackedByteArray, w: int, h: int, objs: Dictionary, want_masks: bool, min_px: int) -> Dictionary:
	var acc := {}               # key -> [x0, y0, x1, y1, n, min depth, inst, cls]
	var mi := PackedByteArray()
	var mc := PackedByteArray()
	if want_masks:
		mi.resize(w * h)
		mc.resize(w * h)
	var last := -1
	var r: Array = []
	var o := 0
	for y in h:
		for x in w:
			var key := aux.decode_u32(o)
			if key != last:
				last = key
				if not acc.has(key):
					acc[key] = [w, h, -1, -1, 0, 65535, roundi(aux.decode_half(o) * 1024.0), roundi(aux.decode_half(o + 2) * 64.0)]
				r = acc[key]
			if x < r[0]: r[0] = x
			if x > r[2]: r[2] = x
			if y < r[1]: r[1] = y
			r[3] = y
			r[4] += 1
			var d := aux.decode_u16(o + 4)    # positive half floats sort like integers
			if d < r[5]: r[5] = d
			if want_masks:
				mi[o >> 3] = r[6] & 255
				mc[o >> 3] = r[7]
			o += 8
	var boxes := []
	var tmp := PackedByteArray([0, 0])
	for k in acc:
		var a: Array = acc[k]
		if not DET.has(a[7]) or not objs.has(a[6]) or a[4] < min_px:
			continue
		tmp.encode_u16(0, a[5])
		boxes.append({"inst": a[6], "cls": a[7], "name": DET[a[7]], "box": [a[0], a[1], a[2] + 1, a[3] + 1],
			"px": a[4], "dist": snappedf(tmp.decode_half(0) * MAX_DEPTH, 0.01)})
	var out := {"boxes": boxes}
	if want_masks:
		out["inst"] = Image.create_from_data(w, h, false, Image.FORMAT_L8, mi)
		out["cls"] = Image.create_from_data(w, h, false, Image.FORMAT_L8, mc)
	return out


static func object_classes() -> Dictionary:
	var d := {}
	for k in objects:
		if is_instance_valid(objects[k]["node"]):
			d[k] = objects[k]["cls"]
	return d
