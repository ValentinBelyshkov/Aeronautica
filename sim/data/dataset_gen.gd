## Synthetic dataset with domain randomisation: targets, viewpoint, sun, haze and camera faults are random.
## Output: images, YOLO labels, COCO json, class and instance masks, metric depth, camera poses.
## Every frame has its own random numbers made of the seed and the frame number: same options, same labels.
class_name DatasetGen
extends Node

signal progress(done: int, total: int)
signal finished(dir: String)

const FORMAT := "aeronautica-dataset/1"
const SCENARIOS := {"range": ["copter", "plane", "rover", "person", "car", "bird"], "sky": ["copter", "plane", "bird"]}
const TITLES := {"range": "Полигон, все классы", "sky": "Дроны и птицы в небе"}
const BUILDS := ["fpv5", "fpv3", "fpv7", "fpv10", "cam17", "hexa18", "hexa30"]
const DEFAULTS := {"count": 200, "scenario": "range", "classes": [], "width": 960, "height": 540, "seed": 1, "val": 0.15, "masks": true, "depth": true, "area": 70.0, "name": ""}
const MIN_SIDE := 5                    # longer side of a labelled object, pixels
const MIN_PX := 8
const MIN_VISIBLE := 0.12              # objects hidden more than this are taken out of the scene
const TRIES := 6

var world: SimWorld
var running := false
var stop_flag := false
var done := 0
var total := 0
var dir := ""
var last_preview: Image
var o := {}
var per_min := 0.0

var _pool := []                        # {"kind", "node", "inst", "id", "size", "box": AABB}
var _walls: Array[Vector3] = []          # containers and houses: something to hide behind
var _sc: SensorCamera
var _par := clampi(OS.get_processor_count() / 2, 2, 8)      # frames labelled and written at the same time
var _ms := {}                          # time spent on drawing and in the workers


## Options with defaults filled in, or {"error": text}. Values may come from the command line as text.
static func options(d: Dictionary) -> Dictionary:
	var r := DEFAULTS.duplicate()
	for k in d:
		if not r.has(k):
			continue
		if r[k] is bool:
			r[k] = d[k] if d[k] is bool else str(d[k]).to_lower() in ["1", "1.0", "true", "yes", "on"]
		elif r[k] is int or r[k] is float:
			if not (d[k] is int or d[k] is float or str(d[k]).is_valid_float()):
				return {"error": "%s: нужно число" % k}
			r[k] = int(d[k]) if r[k] is int else float(d[k])
		elif r[k] is Array:
			r[k] = d[k] if d[k] is Array else Array(str(d[k]).split(",", false))
		else:
			r[k] = str(d[k])
	for k in [["count", 1, 1000000], ["width", 64, 4096], ["height", 64, 4096], ["val", 0.0, 0.9], ["area", 10.0, 1000.0]]:
		if r[k[0]] < k[1] or r[k[0]] > k[2]:
			return {"error": "%s: от %s до %s" % k}
	if not SCENARIOS.has(r["scenario"]):
		return {"error": "сценарий: %s" % ", ".join(SCENARIOS.keys())}
	var kinds := []
	for c in r["classes"]:
		var k: String = "copter" if str(c).strip_edges() == "drone" else str(c).strip_edges()
		if not k in SCENARIOS[r["scenario"]]:
			return {"error": "в сценарии %s нет класса %s" % [r["scenario"], c]}
		if not k in kinds:
			kinds.append(k)
	r["classes"] = SCENARIOS[r["scenario"]].filter(func(k): return kinds.is_empty() or k in kinds)
	r["name"] = r["name"].validate_filename()
	return r


## Returns the folder, or "" when the options are wrong or it is already running
func run(opt: Dictionary) -> String:
	if running:
		return ""
	o = options(opt)
	if o.has("error"):
		push_warning(o["error"])
		return ""
	running = true
	stop_flag = false
	total = o["count"]
	done = 0
	last_preview = null
	dir = _folder(o["name"] if o["name"] != "" else "dataset_" + Time.get_datetime_string_from_system().replace(":", "-"))
	for s in ["train", "val"]:
		for k in ["images", "labels"] + (["masks_class", "masks_instance"] if o["masks"] else []) + (["depth"] if o["depth"] else []):
			DirAccess.make_dir_recursive_absolute(dir.path_join("%s/%s" % [k, s]))
	var back := _prepare()
	var missing := _fill_pool()
	_sc = SensorCamera.new()
	add_child(_sc)
	_sc.setup(o["width"], o["height"], 50.0, true)
	var out := FileAccess.open(dir.path_join("frames.jsonl"), FileAccess.WRITE)
	var coco := {"info": {"description": "Aeronautica synthetic dataset", "seed": o["seed"], "scenario": o["scenario"]}, "licenses": [], "images": [], "annotations": [], "categories": []}
	for c in Labeler.DET:
		coco["categories"].append({"id": c, "name": Labeler.DET[c], "supercategory": "object"})
	for k in 6:
		await get_tree().process_frame       # sky and shadows settle, shaders compile
	var t0 := Time.get_ticks_msec()
	_ms = {"draw": 0.0, "save": 0.0}
	var todo := []                         # frames to draw again: something in them was too small or hidden
	var next := 0
	var active := []                       # [task, frame]: the frame belongs to the worker until the task ends
	var ready_ := {}
	var written := 0
	var again := 0
	while true:
		for at in range(active.size() - 1, -1, -1):
			if not WorkerThreadPool.is_task_completed(active[at][0]):
				continue
			WorkerThreadPool.wait_for_task_completion(active[at][0])
			var j: Dictionary = active.pop_at(at)[1]
			_ms["save"] += j["ms"]
			if j.has("bad"):
				again += 1
				todo.append({"i": j["i"], "try": j["try"] + (1 if j["bad"].is_empty() else 0), "hide": [] if j["bad"].is_empty() else j["hide"] + j["bad"], "n": j["n"] + 1})
				continue
			ready_[j["i"]] = j
			last_preview = j["cap"][0]
			j.erase("cap")
			done += 1
			per_min = done * 60000.0 / maxf(Time.get_ticks_msec() - t0, 1.0)
			progress.emit(done, total)
		while ready_.has(written):
			_record(ready_[written], out, coco)
			ready_.erase(written)
			written += 1
		if stop_flag:
			next = total
		if active.size() < _par and (todo or next < total):
			var j: Dictionary = todo.pop_front() if todo else {"i": next, "try": 0, "hide": [], "n": 0}
			if j["i"] == next:
				next += 1
			var t1 := Time.get_ticks_usec()
			await _shoot(j)
			_ms["draw"] += (Time.get_ticks_usec() - t1) / 1000.0
			active.append([WorkerThreadPool.add_task(_save.bind(j, o, dir), true), j])
		elif active:
			await get_tree().process_frame
		else:
			break
	var rest := ready_.keys()              # after a stop there may be a hole in the numbers
	rest.sort()
	for i in rest:
		_record(ready_[i], out, coco)
	out.close()
	_text("annotations_coco.json", JSON.stringify(coco))
	_card(missing, again, (Time.get_ticks_msec() - t0) / 1000.0)
	_restore(back)
	running = false
	finished.emit(dir)
	return dir


## A new folder: old and new frames never mix
func _folder(n: String) -> String:
	var k := 1
	var p := AppPaths.runs().path_join(n)
	while DirAccess.dir_exists_absolute(p):
		k += 1
		p = AppPaths.runs().path_join("%s_%d" % [n, k])
	return p


# --- the world during generation

func _prepare() -> Dictionary:
	var b := {"weather": world.weather.duplicate(), "hidden": [], "sway": [], "sky": world.env.sky.process_mode, "fog": world.env.volumetric_fog_temporal_reprojection_enabled,
		"vsync": DisplayServer.window_get_vsync_mode(), "fps": Engine.max_fps}
	for t in world.targets:
		b["hidden"].append([t["node"], t["node"].visible])
		t["node"].visible = false
	_walls.clear()
	for w in world.find_children("*", "StaticBody3D", true, false):
		if w.collision_layer == 2 and w.global_position != Vector3.ZERO:
			_walls.append(w.global_position)
	world.env.sky.process_mode = Sky.PROCESS_MODE_REALTIME        # light of this frame, not of the previous ones
	world.env.volumetric_fog_temporal_reprojection_enabled = false
	world.set_process(false)                                      # the windsock too: one position, the same in every run
	world._clock = 0.0
	world._process(100.0)
	for m in world.find_children("*", "GeometryInstance3D", true, false):
		for mat in _materials(m):                                  # leaves stand still, otherwise what they hide depends on the clock
			if mat is ShaderMaterial and mat.get_shader_parameter("sway") != null and not b["sway"].any(func(x): return x[0] == mat):
				b["sway"].append([mat, mat.get_shader_parameter("sway")])
				mat.set_shader_parameter("sway", 0.0)
	DisplayServer.window_set_vsync_mode(DisplayServer.VSYNC_DISABLED)
	Engine.max_fps = 0
	get_viewport().disable_3d = true
	return b


func _materials(g: GeometryInstance3D) -> Array:
	var out := [g.material_override]
	var me: Mesh = g.mesh if g is MeshInstance3D else (g.multimesh.mesh if g is MultiMeshInstance3D and g.multimesh else null)
	if me:
		for i in me.get_surface_count():
			out.append(me.surface_get_material(i))
			if g is MeshInstance3D:
				out.append(g.get_surface_override_material(i))
	return out


func _restore(b: Dictionary) -> void:
	for p in _pool:
		p["node"].queue_free()
	_pool.clear()
	_sc.queue_free()
	for h in b["hidden"]:
		if is_instance_valid(h[0]):
			h[0].visible = h[1]
	for m in b["sway"]:
		m[0].set_shader_parameter("sway", m[1])
	world.env.sky.process_mode = b["sky"]
	world.set_process(true)
	world.env.volumetric_fog_temporal_reprojection_enabled = b["fog"]
	DisplayServer.window_set_vsync_mode(b["vsync"])
	Engine.max_fps = b["fps"]
	get_viewport().disable_3d = false
	world.set_weather(b["weather"])


## Returns the kinds that have no model yet
func _fill_pool() -> Array:
	var missing := []
	for k in o["classes"]:
		var list := range(4).map(func(v): return [v, null])
		if k == "copter":
			for b in BUILDS:
				list.append([list.size(), Build.create(Build.PRESETS[b][1])])
		elif k == "bird":
			list = range(12).map(func(v): return [v, null])
		elif k in ["person", "car"]:
			list = range(10 if k == "person" else 6).map(func(v): return [v, null])
		for l in list:
			var node := _object(k, l[0], l[1])
			if node == null:
				missing.append(k)
				push_warning("датасет: нет модели %s, этот класс пропущен" % k)
				break
			world.add_child(node)
			node.visible = false
			var box := _bounds(node)
			_pool.append({"kind": k, "node": node, "inst": node.get_meta("inst"), "id": _pool.size() + 1, "box": box, "size": box.size[box.size.max_axis_index()]})
	return missing


func _object(k: String, v: int, b: Build) -> Node3D:
	var r := Models.rig(k, v, b)
	if r:
		return r
	if k in ["copter", "plane", "rover"]:
		return Models.vehicle(k, v, b)
	if not Models.new().has_method("_" + k):
		return null
	var node := Node3D.new()
	var mi := MeshInstance3D.new()
	mi.mesh = Models.make(k, v)
	node.add_child(mi)
	var inst := Labeler.new_instance(Models.class_of(k), node)
	node.set_meta("inst", inst)
	Labeler.tag(mi, Models.class_of(k), inst)
	return node


## Box around everything that is labelled, in the axes of the object. Skinned models give the box of their rest pose
static func _bounds(node: Node3D) -> AABB:
	var out := AABB()
	for m in node.find_children("*", "GeometryInstance3D", true, false):
		if not m.has_meta("label_twin"):
			continue
		var t := Transform3D()
		var n: Node = m
		while n != node:
			if n is Node3D:
				t = n.transform * t
			n = n.get_parent()
		var b: AABB = t * m.get_aabb()
		out = b if out.size == Vector3.ZERO else out.merge(b)
	return out


# --- one frame

func _shoot(j: Dictionary) -> void:
	var rng := RandomNumberGenerator.new()
	rng.seed = ("%d/%d/%d/%s" % [o["seed"], j["i"], j["try"], o["scenario"]]).md5_text().left(15).hex_to_int()
	for p in _pool:
		p["node"].visible = false
	j["weather"] = {"sun_elev": rng.randf_range(4, 75), "sun_az": rng.randf_range(0, 360), "clouds": rng.randf_range(0.0, 1.0), "fog": pow(rng.randf(), 2.0) * 0.6}
	world.set_weather(j["weather"])
	world.sky_mat.set_shader_parameter("cloud_seed", rng.randf_range(0.0, 100.0))
	var used: Array = _sky(rng, j) if o["scenario"] == "sky" else _range(rng, j)
	j["wanted"] = used.size()
	used = used.filter(func(p): return not p["id"] in j["hide"])
	_faults(rng, j, used)
	for p in used:
		p["node"].visible = true
	await get_tree().process_frame
	j["cap"] = await _sc.capture(rng.randf() * 100.0)
	var cam: Transform3D = j["cap"][2]
	j["cam"] = cam
	j["k"] = _sc.intrinsics()
	j["split"] = "val" if fmod((int(j["i"]) + 1) * 0.61803398875, 1.0) < o["val"] else "train"
	j["name"] = "%06d" % j["i"]
	var objs := {}
	var ids := {}
	var info := {}
	for p in used:
		objs[p["inst"]] = Models.class_of(p["kind"])
		ids[p["inst"]] = p["id"]
		var rel: Transform3D = cam.affine_inverse() * p["node"].global_transform
		var box := _bounds(p["node"])                   # of this pose
		var c: Vector3 = rel * box.get_center()
		var q := rel.basis.get_rotation_quaternion()
		info[p["inst"]] = {"id": p["id"], "kind": p["kind"], "size_m": snappedf(box.size[box.size.max_axis_index()], 0.001), "radius_m": snappedf(box.size.length() / 2.0, 0.001),
			"origin_cam": _cv(rel.origin), "center_cam": _cv(c), "quat_godot_wxyz": [q.w, q.x, q.y, q.z], "truncated": _truncated(rel, box, j["k"])}
	j["objs"] = objs
	j["ids"] = ids
	j["info"] = info


## Camera axes of computer vision: x right, y down, z forward
static func _cv(v: Vector3) -> Array:
	return [snappedf(v.x, 0.0001), snappedf(-v.y, 0.0001), snappedf(-v.z, 0.0001)]


## Share of the projected box that is outside the picture
static func _truncated(rel: Transform3D, box: AABB, k: Dictionary) -> float:
	var r := Rect2()
	for i in 8:
		var v := rel * box.get_endpoint(i)
		if v.z > -0.05:
			return 1.0
		var p := Vector2(k["cx"] - v.x / v.z * k["fx"], k["cy"] + v.y / v.z * k["fy"])
		r = Rect2(p, Vector2.ZERO) if i == 0 else r.expand(p)
	var a := r.get_area()
	return snappedf(1.0 - r.intersection(Rect2(0, 0, k["width"], k["height"])).get_area() / a, 0.001) if a > 0.0 else 0.0


func _place(p: Dictionary, pos: Vector3, rng: RandomNumberGenerator) -> void:
	var n: Node3D = p["node"]
	var k: String = p["kind"]
	var yaw := rng.randf() * TAU
	var roll := rng.randfn(0.0, {"copter": 0.18, "plane": 0.35, "bird": 0.25}.get(k, 0.0))
	var pitch := rng.randfn(0.0, {"copter": 0.18, "plane": 0.14, "bird": 0.16}.get(k, 0.0))
	if k in ["copter", "plane", "rover"]:
		n.basis = Frames.from_enu_basis(Basis.from_euler(Vector3(roll, pitch, yaw), EULER_ORDER_ZYX))
	else:
		n.basis = Basis(Vector3.UP, yaw) * Basis(Vector3.BACK, pitch) * Basis(Vector3.RIGHT, roll)
	n.position = pos
	var own := RandomNumberGenerator.new()
	own.seed = rng.randi()
	if n is ModelRig:
		n.pose(own)
		return
	for m in n.get_meta("props", []):
		if not m.has_meta("rest"):
			m.set_meta("rest", m.basis)
		m.basis = m.get_meta("rest") * Basis(Vector3(0, 0, 1), own.randf() * TAU)
	Models.spin(n, own.randf(), 0.0)


func _shuffled(rng: RandomNumberGenerator, a: Array) -> Array:
	var out := a.duplicate()
	for i in range(out.size() - 1, 0, -1):
		var k := rng.randi_range(0, i)
		var t = out[i]
		out[i] = out[k]
		out[k] = t
	return out


func _look(from: Vector3, dir_: Vector3, fov: float, roll: float) -> Transform3D:
	_sc.set_fov(fov)
	var d := dir_.normalized()
	return Transform3D((Basis.looking_at(d, Vector3.UP if absf(d.y) < 0.98 else Vector3.FORWARD) * Basis(Vector3.BACK, roll)).orthonormalized(), from)


## All classes on the ground and above it, the camera looks at one of them
func _range(rng: RandomNumberGenerator, j: Dictionary) -> Array:
	var area: float = o["area"]
	var ce := rng.randf_range(-area, area)
	var cn := rng.randf_range(-area, area)
	var wall = _walls[rng.randi() % _walls.size()] if _walls and rng.randf() < 0.3 else null
	if wall != null:                                     # targets behind a container, partly in sight
		var wa := rng.randf() * TAU
		ce = wall.x + cos(wa) * rng.randf_range(3.0, 6.0)
		cn = -wall.z + sin(wa) * rng.randf_range(3.0, 6.0)
	var look := Vector3(ce, world.height_at(ce, cn), -cn)
	var used := []
	var spots := []
	if rng.randf() >= 0.06:
		var order := []
		for k in _shuffled(rng, o["classes"]):          # classes first, then models: a class with more models is not more frequent
			order.append(_shuffled(rng, _pool.filter(func(p): return p["kind"] == k)))
		var n := rng.randi_range(1, 6)
		for i in 24:
			var from_kind: Array = order[i % order.size()]
			if used.size() >= n or from_kind.is_empty():
				continue
			var p: Dictionary = from_kind.pop_back()
			var air: bool = p["kind"] in ["copter", "plane", "bird"]
			var rad := rng.randf_range(0.5, 9.0 if air else 14.0)
			var a := rng.randf() * TAU
			var e := ce + cos(a) * rad
			var no := cn + sin(a) * rad
			var g := world.height_at(e, no)
			var up: float = p["size"] * 0.6 + rng.randf_range(0.4, 22.0) if air else (0.135 if p["kind"] == "rover" else 0.0)
			var pos := Vector3(e, g + up, -no)
			if _blocked(pos) or spots.any(func(s): return s[0].distance_to(pos) < (s[1] + p["size"]) * 0.55):
				continue
			spots.append([pos, p["size"]])
			_place(p, pos, rng)
			used.append(p)
	var dist := rng.randf_range(8.0, 70.0)
	var fov := rng.randf_range(32.0, 65.0)
	if used:
		var p: Dictionary = used[rng.randi() % used.size()]
		look = p["node"].position
		var px := exp(rng.randf_range(log(8.0), log(o["height"] * 0.7)))
		dist = clampf(p["size"] / px * o["height"] * 0.5 / tan(deg_to_rad(fov) * 0.5), p["size"] * 0.9 + 0.3, 160.0)
	var from := look
	for attempt in 12:
		var az := rng.randf() * TAU
		var el := deg_to_rad(rng.randf_range(-12, 80) if rng.randf() < 0.8 else rng.randf_range(60, 89))
		if wall != null:
			az = atan2(wall.z - look.z, wall.x - look.x) + rng.randfn(0.0, 0.35)
			el = deg_to_rad(rng.randf_range(0.0, 22.0))
			dist = maxf(dist, 9.0)
		from = look + Vector3(cos(az) * cos(el), sin(el), sin(az) * cos(el)) * dist
		from.y = maxf(from.y, world.height_at(from.x, -from.z) + 0.6)
		if not _blocked(from) and (wall != null or not _hidden(from, look)):
			break
	var half := deg_to_rad(fov) * 0.5
	var t := _look(from, look - from, fov, 0.0)
	t.basis = t.basis * Basis(Vector3.UP, rng.randf_range(-0.64, 0.64) * half * o["width"] / o["height"]) * Basis(Vector3.RIGHT, rng.randf_range(-0.75, 0.75) * half) * Basis(Vector3.BACK, rng.randf_range(-0.2, 0.2))
	_sc.set_pose(t.orthonormalized())
	j["view"] = "range"
	return used


## Targets against the sky, clouds, horizon and tree line. The size in the picture is chosen first, the distance follows from it
func _sky(rng: RandomNumberGenerator, j: Dictionary) -> Array:
	var u := rng.randf()
	j["view"] = "ground" if u < 0.45 else ("air" if u < 0.8 else "zenith")
	var area: float = o["area"] * (4.0 if j["view"] == "air" else 1.5)
	var from := Vector3.ZERO
	for attempt in 12:
		var e := rng.randf_range(-area, area)
		var n := rng.randf_range(-area, area)
		from = Vector3(e, world.height_at(e, n) + (exp(rng.randf_range(log(12.0), log(120.0))) if j["view"] == "air" else rng.randf_range(1.0, 2.2)), -n)
		if not _blocked(from):
			break
	var fov := exp(rng.randf_range(log(14.0), log(62.0)))
	var el := deg_to_rad({"ground": rng.randf_range(2.0, 40.0), "air": rng.randf_range(-9.0, 25.0), "zenith": rng.randf_range(40.0, 88.0)}[j["view"]])
	var az := rng.randf() * TAU
	var cam := _look(from, Vector3(cos(az) * cos(el), sin(el), sin(az) * cos(el)), fov, rng.randfn(0.0, 0.12))
	_sc.set_pose(cam)
	var f: float = o["height"] * 0.5 / tan(deg_to_rad(fov) * 0.5)
	if rng.randf() < 0.1:
		return []                            # an honest empty sky
	var kinds: Array = o["classes"].filter(func(k): return _pool.any(func(p): return p["kind"] == k))
	var bags := {}
	for k in kinds:
		bags[k] = _shuffled(rng, _pool.filter(func(p): return p["kind"] == k))
	var plan := []
	for i in rng.randi_range(1, 4):
		plan.append([kinds[rng.randi() % kinds.size()], null])
	if "bird" in kinds and rng.randf() < 0.18:
		var c := [Vector2(rng.randf_range(-0.3, 0.3), rng.randf_range(-0.3, 0.3)), exp(rng.randf_range(log(7.0), log(40.0)))]
		for i in rng.randi_range(3, 8):
			plan.append(["bird", c])                 # a flock
	var used := []
	var spots := []
	for it in plan:
		if bags[it[0]].is_empty():
			continue
		var p: Dictionary = bags[it[0]].pop_back()
		for attempt in 8:
			var px := exp(lerpf(log(6.5), log(o["height"] * 0.55), pow(rng.randf(), 1.5)))
			var at := Vector2(rng.randf_range(-0.5, 0.5), rng.randf_range(-0.5, 0.5))
			if it[1] != null:
				px = it[1][1] * rng.randf_range(0.75, 1.35)
				at = it[1][0] + Vector2(rng.randfn(0.0, 0.1), rng.randfn(0.0, 0.1))
			var z := maxf(f * p["size"] / px, p["size"] * 0.8 + 0.3)
			var pos := cam * Vector3(at.x * o["width"] / f * z, at.y * o["height"] / f * z, -z)
			if pos.y < world.height_at(pos.x, -pos.z) + p["size"] * 0.6 + 0.5 or _hidden(from, pos) or spots.any(func(s): return s[0].distance_to(pos) < (s[1] + p["size"]) * 0.55):
				continue
			spots.append([pos, p["size"]])
			_place(p, pos, rng)
			used.append(p)
			break
	return used


## Exposure, white balance, blur, noise and compression. Blur depends on the smallest target, or it would vanish
func _faults(rng: RandomNumberGenerator, j: Dictionary, used: Array) -> void:
	var small := 40.0
	var f: float = _sc.intrinsics()["fy"]
	for p in used:
		small = minf(small, f * p["size"] / maxf(p["node"].position.distance_to(_sc.cams[0].position), 0.1))
	var c := {"ev": snappedf(rng.randfn(0.0, 0.45), 0.001), "noise": snappedf(pow(rng.randf(), 2.0) * 0.16, 0.0001), "vignette": snappedf(rng.randf_range(0.0, 0.7), 0.001),
		"warm": snappedf(rng.randfn(0.0, 0.07), 0.001), "tint": snappedf(rng.randfn(0.0, 0.025), 0.001), "jpeg": snappedf(rng.randf_range(0.5, 0.97), 0.001)}
	var a := rng.randf() * TAU
	var m := rng.randf_range(0.5, minf(0.45 * small, 16.0)) if rng.randf() < 0.45 else 0.0
	var d := rng.randf_range(0.3, minf(0.12 * small, 2.5)) if rng.randf() < 0.3 else 0.0
	c["motion_px"] = [snappedf(cos(a) * m, 0.01), snappedf(sin(a) * m, 0.01)]
	c["defocus_px"] = snappedf(d, 0.01)
	j["faults"] = c
	_sc.expo.exposure_multiplier = pow(2.0, clampf(c["ev"], -1.2, 1.2))
	_sc.fx.set_shader_parameter("noise_amp", c["noise"])
	_sc.fx.set_shader_parameter("vignette", c["vignette"])
	_sc.fx.set_shader_parameter("balance", Vector3(1.0 + c["warm"], 1.0 + c["tint"], 1.0 - c["warm"]))
	_sc.fx.set_shader_parameter("motion", Vector2(c["motion_px"][0], c["motion_px"][1]))
	_sc.fx.set_shader_parameter("defocus", c["defocus_px"])


## Inside a container or a house, or under it
func _blocked(p: Vector3) -> bool:
	var sp := world.get_world_3d().direct_space_state
	return not sp.intersect_ray(PhysicsRayQueryParameters3D.create(p + Vector3(0, 60, 0), p + Vector3(0, 0.3, 0), 2)).is_empty()


func _hidden(a: Vector3, b: Vector3) -> bool:
	var sp := world.get_world_3d().direct_space_state
	return not sp.intersect_ray(PhysicsRayQueryParameters3D.create(a, b + Vector3(0, 0.4, 0), 3)).is_empty()


# --- worker thread: pixel loops and files only

static func _save(j: Dictionary, o: Dictionary, dir: String) -> void:
	var t0 := Time.get_ticks_usec()
	_save_frame(j, o, dir)
	j["ms"] = (Time.get_ticks_usec() - t0) / 1000.0


static func _save_frame(j: Dictionary, o: Dictionary, dir: String) -> void:
	var img: Image = j["cap"][0]
	var aux: PackedByteArray = j["cap"][1]
	var w: int = o["width"]
	var h: int = o["height"]
	var a := Labeler.analyze(aux, w, h, j["objs"], true, 1, j["ids"])
	var alone := {}
	for x in Labeler.analyze(j["cap"][3], w, h, j["objs"], false, 1)["boxes"]:
		alone[x["inst"]] = x["px"]
	var bad := []
	for x in a["boxes"]:
		x.merge(j["info"][x["inst"]])
		x["visible"] = snappedf(minf(float(x["px"]) / maxi(alone.get(x["inst"], x["px"]), 1), 1.0), 0.001)
		var b: Array = x["box"]
		if x["px"] < MIN_PX or maxi(b[2] - b[0], b[3] - b[1]) < MIN_SIDE or x["visible"] < MIN_VISIBLE:
			bad.append(x["id"])
	# in the picture but not in the labels: such objects are taken out and the frame is drawn again
	if j["n"] < TRIES * 2 and (bad or (j["wanted"] > 0 and a["boxes"].is_empty() and j["try"] < TRIES)):
		j["bad"] = bad
		return
	var boxes: Array = a["boxes"].filter(func(x): return not x["id"] in bad)
	boxes.sort_custom(func(x, y): return x["id"] < y["id"])
	var mask: PackedByteArray = a["inst"].get_data()
	var lines := PackedStringArray()
	for x in boxes:
		var b: Array = x["box"]
		x.erase("inst")
		x["overlap"] = boxes.any(func(y): return y["id"] != x["id"] and y["box"][0] < b[2] and b[0] < y["box"][2] and y["box"][1] < b[3] and b[1] < y["box"][3])
		x["rle"] = Labeler.rle(mask, w, h, x["id"], b)
		lines.append("%d %.6f %.6f %.6f %.6f" % [x["cls"] - 1, (b[0] + b[2]) * 0.5 / w, (b[1] + b[3]) * 0.5 / h, float(b[2] - b[0]) / w, float(b[3] - b[1]) / h])
	j["boxes"] = boxes
	j["unlabelled"] = bad.size()
	var at := "%s/%s" % [j["split"], j["name"]]
	img.save_jpg(dir.path_join("images/%s.jpg" % at), j["faults"]["jpeg"])
	var f := FileAccess.open(dir.path_join("labels/%s.txt" % at), FileAccess.WRITE)
	f.store_string("\n".join(lines) + ("\n" if lines.size() else ""))
	f.close()
	if o["masks"]:
		a["inst"].save_png(dir.path_join("masks_instance/%s.png" % at))
		a["cls"].save_png(dir.path_join("masks_class/%s.png" % at))
	if o["depth"]:
		var d := Image.create_from_data(w, h, false, Image.FORMAT_RGBAH, aux)
		d.convert(Image.FORMAT_RH)
		save_npz_f16(dir.path_join("depth/%s.npz" % at), "depth", h, w, d.get_data())
	var small := img.duplicate() as Image
	small.resize(16, 9, Image.INTERPOLATE_TRILINEAR)
	var s := 0.0
	for y in 9:
		for x in 16:
			s += small.get_pixel(x, y).get_luminance()
	j["luma"] = snappedf(s / 144.0, 0.001)


static func save_npz_f16(path: String, name: String, h: int, w: int, d: PackedByteArray) -> void:
	var s := "{'descr': '<f2', 'fortran_order': False, 'shape': (%d, %d), }" % [h, w]
	while (10 + s.length() + 1) % 64 != 0:
		s += " "
	s += "\n"
	var z := ZIPPacker.new()
	z.open(path)
	z.compression_level = 1
	z.start_file(name + ".npy")
	z.write_file(PackedByteArray([0x93, 0x4E, 0x55, 0x4D, 0x50, 0x59, 1, 0, s.length() & 255, s.length() >> 8]) + s.to_ascii_buffer() + d)
	z.close_file()
	z.close()


# --- files of the whole set

func _record(j: Dictionary, out: FileAccess, coco: Dictionary) -> void:
	var file := "%s/%s.jpg" % [j["split"], j["name"]]
	for x in j["boxes"]:
		var b: Array = x["box"]
		coco["annotations"].append({"id": coco["annotations"].size() + 1, "image_id": j["i"], "category_id": x["cls"], "bbox": [b[0], b[1], b[2] - b[0], b[3] - b[1]],
			"area": x["px"], "iscrowd": 0, "segmentation": {"size": [o["height"], o["width"]], "counts": x["rle"]}, "distance_m": x["dist"], "visible": x["visible"], "truncated": x["truncated"]})
		x.erase("rle")
		x["yolo"] = x["cls"] - 1
	coco["images"].append({"id": j["i"], "file_name": file, "width": o["width"], "height": o["height"]})
	var t: Transform3D = j["cam"]
	var q := t.basis.get_rotation_quaternion()
	out.store_line(JSON.stringify({"id": j["i"], "file": "images/" + file, "split": j["split"], "scenario": o["scenario"], "view": j["view"], "intrinsics": j["k"],
		"camera": {"east": t.origin.x, "up": t.origin.y, "north": -t.origin.z, "quat_godot_wxyz": [q.w, q.x, q.y, q.z]},
		"weather": j["weather"], "faults": j["faults"], "luma": j["luma"], "unlabelled": j["unlabelled"], "objects": j["boxes"]}))
	out.flush()


func _card(missing: Array, again: int, sec: float) -> void:
	var ids: Array = o["classes"].filter(func(k): return not k in missing).map(func(k): return Models.class_of(k) - 1)
	ids.sort()
	var y := "# Class numbers never change. This set has only: %s\n# Train on them alone: yolo detect train data=dataset.yaml classes=%s\ntrain: images/train\nval: images/val\nnames:\n" % [
		", ".join(ids.map(func(i): return Labeler.DET[i + 1])), str(ids).replace(" ", "")]
	for c in Labeler.DET:
		y += "  %d: %s\n" % [c - 1, Labeler.DET[c]]
	_text("dataset.yaml", y)
	var used := o.duplicate()
	used.erase("name")
	_text("meta.json", JSON.stringify({"type": "dataset", "format": FORMAT, "name": dir.get_file(), "title": TITLES[o["scenario"]], "scenario": o["scenario"], "count": done, "asked": total,
		"stopped": done < total, "width": o["width"], "height": o["height"], "seed": o["seed"], "options": used, "class_ids": ids, "missing_models": missing,
		"zone": world.zone, "detail": world._detail, "created": Time.get_datetime_string_from_system(), "seconds": snappedf(sec, 0.1), "frames_per_minute": snappedf(done * 60.0 / maxf(sec, 0.1), 0.1),
		"redrawn": again, "ms_per_shot": {"draw": snappedf(_ms["draw"] / maxi(done + again, 1), 0.1), "label_and_save": snappedf(_ms["save"] / maxi(done + again, 1), 0.1), "workers": _par}, "classes": Labeler.DET, "mask_classes": Labeler.NAMES, "rules": {"min_side_px": MIN_SIDE, "min_px": MIN_PX, "min_visible": MIN_VISIBLE},
		"notes": {"depth": "npz, key depth, float16, metres along the optical axis, 0 = sky", "camera_axes": "x right, y down, z forward",
			"visible": "share of pixels not hidden by scenery; other objects are marked by overlap", "blur": "labels are for the middle of the exposure", "distortion": "none, a pinhole camera"},
		"versions": {"app": ProjectSettings.get_setting("application/config/version", ""), "code_sha256": Passport.code_hash(), "godot": Engine.get_version_info()["string"],
			"gpu": RenderingServer.get_video_adapter_name(), "render": RenderingServer.get_current_rendering_method()}}, "\t"))


func _text(f: String, s: String) -> void:
	var x := FileAccess.open(dir.path_join(f), FileAccess.WRITE)
	x.store_string(s)
	x.close()
