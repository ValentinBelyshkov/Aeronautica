## Trees and grass: reads meshes and textures made by art/world.py, sets levels of detail, materials and wind.
## A tree from elsewhere works too: a glb with L0, L1, L2 (materials "bark" and "leaf") and a far sheet from art/world_bake.gd.
class_name Foliage
extends RefCounted

const TEX := "res://assets/textures/world_%s.res"
const TREES := [                       # glb, bark set, leaf tone, light through the leaves, black foot
	["world_tree_0", "bark_spruce", Color(0.98, 1.0, 1.0), 0.25, 0.0], ["world_tree_1", "bark_birch", Color(1.0, 1.0, 0.95), 0.7, 1.0], ["world_tree_2", "bark_oak", Color(0.97, 1.0, 0.95), 0.55, 0.0],
	["world_tree_3", "bark_spruce", Color(0.9, 0.98, 1.0), 0.25, 0.0], ["world_tree_4", "bark_birch", Color(1.0, 1.0, 0.95), 0.7, 1.0], ["world_tree_5", "bark_oak", Color(1.0, 1.0, 0.95), 0.55, 0.0]]
const LOD_ERROR := [0.055, 0.15]       # metres: L1 and L2 appear when this is smaller than a pixel (times the threshold of the preset)
const GRASS_ERROR := 0.022
const LAWN_SHARE := 0.55         # of the distance up to which grass is shown

static var _cache := {}
static var _asked: Array[String] = []
static var mats: Array[ShaderMaterial] = []      # everything that moves with the wind


static func tex(name: String) -> Texture2D:
	return load(TEX % name)


## Starts to read files in other threads; fetch() waits for them and keeps them. Files that do not exist are left out
static func ask(paths: Array) -> void:
	for p in paths:
		if not _cache.has(p) and not p in _asked and ResourceLoader.exists(p):
			ResourceLoader.load_threaded_request(p, "", true)
			_asked.append(p)


static func fetch() -> void:
	for p in _asked:
		_cache[p] = ResourceLoader.load_threaded_get(p)
	_asked.clear()


static func material(shader: String, params: Dictionary, windy := true) -> ShaderMaterial:
	var m := ShaderMaterial.new()
	m.shader = load("res://shaders/%s.gdshader" % shader)
	for k in params:
		m.set_shader_parameter(k, params[k])
	if windy:
		m.set_shader_parameter("sway", 1.0)
		mats.append(m)
	return m


static func set_all(param: String, v) -> void:
	for m in mats:
		m.set_shader_parameter(param, v)


## All meshes of a glb: name -> mesh
static func meshes(file: String) -> Dictionary:
	if not _cache.has(file):
		var d := {}
		var sc := ModelRig.load_glb(file)
		for m in sc.find_children("*", "MeshInstance3D", true, false):
			d[String(m.name)] = m.mesh
		sc.free()
		_cache[file] = d
	return _cache[file]


## One mesh whose levels are separate models: all vertices together, a list of triangles for each level
static func levels(list: Array, errors: Array, materials: Dictionary) -> ArrayMesh:
	var out := ArrayMesh.new()
	for name in materials:
		var all := []
		all.resize(Mesh.ARRAY_MAX)
		var idx := []
		for l in list.size():
			var m: ArrayMesh = list[l]
			var found := PackedInt32Array()
			for s in m.get_surface_count():
				if m.surface_get_material(s).resource_name != name:
					continue
				var a := m.surface_get_arrays(s)
				var base: int = 0 if all[0] == null else all[0].size()
				for k in [Mesh.ARRAY_VERTEX, Mesh.ARRAY_NORMAL, Mesh.ARRAY_TANGENT, Mesh.ARRAY_COLOR, Mesh.ARRAY_TEX_UV]:
					if a[k] != null and (base == 0 or all[k] != null):
						if base == 0:
							all[k] = a[k]
						else:
							all[k].append_array(a[k])
				found = a[Mesh.ARRAY_INDEX]
				for i in found.size():
					found[i] += base
			idx.append(found)
		all[Mesh.ARRAY_INDEX] = idx[0]
		var lods := {}
		for l in range(1, idx.size()):
			if idx[l].size():
				lods[errors[l - 1]] = idx[l]
		out.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, all, [], lods)
		out.surface_set_material(out.get_surface_count() - 1, materials[name])
	return out


static func tree(v: int) -> ArrayMesh:
	var key := "tree%d" % v
	if not _cache.has(key):
		var t: Array = TREES[v]
		var m := {
			"bark": material("world_bark", {"tex_a": tex(t[1] + "_a"), "tex_n": tex(t[1] + "_n"), "foot_dark": t[4]}),
			"leaf": material("world_leaf", {"tex_a": tex("cards_a"), "tex_n": tex("cards_n"), "tone": t[2], "through": t[3]})}
		var file := ready_mesh(v)
		if ResourceLoader.exists(file):
			_cache[key] = load(file)
			for i in 2:
				_cache[key].surface_set_material(i, m.values()[i])
		else:
			_cache[key] = merged(v, m)
	return _cache[key]


## The three levels in one mesh, put together by art/world_bake.gd beforehand, because it takes time
static func ready_mesh(v: int) -> String:
	return TEX % ("tree_%d_mesh" % v)


static func merged(v: int, m: Dictionary) -> ArrayMesh:
	var d := meshes(TREES[v][0])
	return levels([d["L0"], d["L1"], d["L2"]], LOD_ERROR, m)


## Label twin of a detailed tree: the same mesh with materials that cut and move the same way
static func tree_label() -> Array:
	if not _cache.has("tree_label"):
		_cache["tree_label"] = [material("world_bark_label", {"cls": float(Labeler.TREE)}), material("world_leaf_label", {"cls": float(Labeler.TREE), "tex_a": tex("cards_a")})]
	return _cache["tree_label"]


## Centre (xyz) and radius (w) of the ball around a tree
static func ball(m: Mesh) -> Vector4:
	var b := m.get_aabb()
	var c := b.get_center()
	c.x = 0.0
	c.z = 0.0
	var r := Vector2(maxf(absf(b.position.x), b.end.x), maxf(absf(b.position.z), b.end.z))
	return Vector4(c.x, c.y, c.z, maxf(b.size.y * 0.5, maxf(r.x, r.y)) * 1.06)


## Far version of a tree: [mesh, material, label material]
static func far_tree(v: int) -> Array:
	var key := "far%d" % v
	if not _cache.has(key):
		var b := ball(tree(v))
		var q := QuadMesh.new()
		q.custom_aabb = AABB(Vector3(-b.w, b.y - b.w, -b.w), Vector3.ONE * b.w * 2.0)
		var box := tree(v).get_aabb()
		var wide := maxf(maxf(-box.position.x, box.end.x), maxf(-box.position.z, box.end.z))
		var t := {"tex_a": tex("tree_%d_a" % v), "ball": b, "slim": minf(wide * 1.08 / b.w, 1.0)}
		_cache[key] = [q, material("world_far_tree", t.merged({"tex_n": tex("tree_%d_n" % v), "tone": TREES[v][2], "through": TREES[v][3], "dim": 0.58 if v % 3 == 0 else 0.78})),
			material("world_far_tree_label", t.merged({"cls": float(Labeler.TREE)}))]
	return _cache[key]


## Direction from the tree to the camera for a point 0..1 of the sheet: upper half sphere on a square
static func view_dir(g: Vector2) -> Vector3:
	var e := g * 2.0 - Vector2.ONE
	var p := Vector2(e.x + e.y, e.x - e.y) * 0.5
	return Vector3(p.x, 1.0 - absf(p.x) - absf(p.y), p.y).normalized()


static func view_basis(d: Vector3) -> Basis:
	var x := Vector3.RIGHT if absf(d.y) > 0.999 else Vector3.UP.cross(d).normalized()
	return Basis(x, d.cross(x), d)


## Scanned kinds -> [picture, colour]: the scans were taken in other light than the ground
const PLANTS := {"tuft": ["two", Vector3(0.85, 0.95, 0.7)], "dry": ["one", Vector3(1.8, 1.6, 1.2)],
	"bloom": ["dandelion", Vector3(1.3, 1.3, 1.1)], "yarrow": ["celandine", Vector3(1.2, 1.2, 1.0)], "nettle": ["nettle", Vector3(1.4, 1.5, 1.2)]}



static func grass(kind: String) -> ArrayMesh:
	var key := "grass_" + kind
	if not _cache.has(key):
		# the short lawn is the dearest kind and the first one that cannot be told from the ground
		var mat := material("grass", {"macro": tex("macro_mask"), "share": LAWN_SHARE if kind == "lawn" else 1.0})
		var scan: bool = PLANTS.has(kind)
		if scan:
			mat.set_shader_parameter("scan", true)
			mat.set_shader_parameter("leaf_a", tex("plant_%s_a" % PLANTS[kind][0]))
			mat.set_shader_parameter("grade", PLANTS[kind][1])
		var d := meshes("scan_grass" if scan else "world_grass")
		_cache[key] = levels([d[kind + "0"], d[kind + "1"]], [GRASS_ERROR], {PLANTS[kind][0] if scan else "grass": mat})
	return _cache[key]
