## Synthetic dataset with domain randomisation: random targets, viewpoint, sun, haze and sensor noise.
## Output: images, YOLO labels, COCO json, class and instance masks, metric depth, camera poses.
class_name DatasetGen
extends Node

signal progress(done: int, total: int)
signal finished(dir: String)

var world: SimWorld
var running := false
var stop_flag := false
var done := 0
var total := 0
var dir := ""
var last_preview: Image

var _jobs: Array = []


## o: count, width, height, seed, name, classes [..], depth, masks, area (m), val (share)
func run(o: Dictionary) -> String:
	if running:
		return ""
	running = true
	stop_flag = false
	total = int(o.get("count", 200))
	done = 0
	var w := int(o.get("width", 960))
	var h := int(o.get("height", 540))
	var area := float(o.get("area", 70.0))
	var val := float(o.get("val", 0.15))
	var classes: Array = o.get("classes", ["copter", "plane", "rover", "person", "car"])
	var rng := RandomNumberGenerator.new()
	rng.seed = int(o.get("seed", 1))
	seed(int(rng.seed))
	dir = AppPaths.runs().path_join(str(o.get("name", "dataset_" + Time.get_datetime_string_from_system().replace(":", "-"))))
	for s in ["train", "val"]:
		for k in ["images", "labels"] + (["masks_class", "masks_instance"] if o.get("masks", true) else []) + (["depth"] if o.get("depth", true) else []):
			DirAccess.make_dir_recursive_absolute(dir.path_join("%s/%s" % [k, s]))
	var weather0: Dictionary = world.weather.duplicate()
	var parked := []
	for t in world.targets:
		parked.append([t, t["node"].visible])
		t["node"].visible = false
	var pool := []
	for k in classes:
		for v in 4:
			var node: Node3D
			if k in ["copter", "plane", "rover"]:
				node = Models.vehicle(k, v)
			else:
				node = Node3D.new()
				var mi := MeshInstance3D.new()
				mi.mesh = Models.make(k, v if k == "person" else v + int(rng.randi() % 2) * 2)
				node.add_child(mi)
				var inst := Labeler.new_instance(Models.class_of(k), node)
				node.set_meta("inst", inst)
				Labeler.tag(mi, Models.class_of(k), inst)
			world.add_child(node)
			node.visible = false
			pool.append([k, node])
	var sc := SensorCamera.new()
	add_child(sc)
	var meta_f := FileAccess.open(dir.path_join("frames.jsonl"), FileAccess.WRITE)
	var coco := {"info": {"description": "Aeronautica synthetic dataset", "seed": rng.seed}, "images": [], "annotations": [], "categories": []}
	for c in Labeler.DET:
		coco["categories"].append({"id": c, "name": Labeler.DET[c]})
	sc.setup(w, h, 50.0)
	var ann := 1
	for i in total:
		if stop_flag:
			break
		# --- randomise the scene
		var wt := {"sun_elev": rng.randf_range(7, 75), "sun_az": rng.randf_range(0, 360), "clouds": rng.randf_range(0.0, 1.0), "fog": pow(rng.randf(), 2.0) * 0.6}
		world.set_weather(wt)
		var ce := rng.randf_range(-area, area)
		var cn := rng.randf_range(-area, area)
		var focus := Vector3(ce, world.height_at(ce, cn), -cn)
		var vis := []
		for p in pool:
			p[1].visible = false
		for k in rng.randi_range(0 if rng.randf() < 0.08 else 1, 6):
			var p: Array = pool[rng.randi() % pool.size()]
			if p[1].visible:
				continue
			var air: bool = p[0] in ["copter", "plane"]
			var rad := rng.randf_range(0.5, 14.0 if not air else 9.0)
			var a := rng.randf() * TAU
			var pe := focus.x + cos(a) * rad
			var pn := -focus.z + sin(a) * rad
			var g := world.height_at(pe, pn)
			if _blocked(Vector3(pe, g, -pn)):
				continue
			var node: Node3D = p[1]
			var yaw := rng.randf() * TAU
			if air:
				var alt := rng.randf_range(0.5, 22.0)
				var lim := 0.45 if p[0] == "copter" else 0.7
				var att := Basis.from_euler(Vector3(rng.randf_range(-lim, lim), rng.randf_range(-0.35, 0.35), yaw), EULER_ORDER_ZYX)
				node.basis = Frames.from_enu_basis(att)
				node.position = Vector3(pe, g + alt, -pn)
			elif p[0] == "rover":
				node.basis = Frames.from_enu_basis(Basis(Vector3(0, 0, 1), yaw))
				node.position = Vector3(pe, g + 0.135, -pn)
			else:
				node.basis = Basis(Vector3.UP, yaw)
				node.position = Vector3(pe, g, -pn)
			node.visible = true
			Models.spin(node, rng.randf(), 0.02)
			vis.append(p)
		# --- viewpoint: look at one of the targets with an offset, small targets from closer
		var look := focus
		var dist := rng.randf_range(8.0, 70.0)
		if vis.size() > 0:
			var p: Array = vis[rng.randi() % vis.size()]
			look = p[1].position
			var big: float = {"copter": 0.55, "plane": 1.9, "rover": 0.7, "person": 1.7, "car": 4.4}[p[0]]
			dist = clampf(big * exp(rng.randf_range(log(3.5), log(38.0))), 1.6, 110.0)
		var from := look
		for attempt in 12:
			var az := rng.randf() * TAU
			var el := deg_to_rad(rng.randf_range(-12, 80) if rng.randf() < 0.8 else rng.randf_range(60, 89))
			from = look + Vector3(cos(az) * cos(el), sin(el), sin(az) * cos(el)) * dist
			var gmin := world.height_at(from.x, -from.z) + 0.6
			from.y = maxf(from.y, gmin)
			if not _hidden(from, look):
				break
		var fov := rng.randf_range(32.0, 65.0)
		sc.vfov = fov
		sc.cam.fov = fov
		sc.lab.fov = fov
		var d := (look - from).normalized()
		var b := Basis.looking_at(d, Vector3.UP if absf(d.y) < 0.98 else Vector3.FORWARD)
		var half := deg_to_rad(fov) * 0.5
		b = b * Basis(Vector3.UP, rng.randf_range(-0.8, 0.8) * half * w / h * 0.8) * Basis(Vector3.RIGHT, rng.randf_range(-0.75, 0.75) * half) * Basis(Vector3.BACK, rng.randf_range(-0.2, 0.2))
		sc.set_pose(Transform3D(b.orthonormalized(), from))
		sc.fx.set_shader_parameter("noise_amp", pow(rng.randf(), 2.0) * 0.16)
		sc.fx.set_shader_parameter("gain", rng.randf_range(0.7, 1.35))
		sc.fx.set_shader_parameter("vignette", rng.randf_range(0.0, 0.7))
		if i == 0:
			for k in 6:
				await get_tree().process_frame     # sky and shadows settle, shaders compile
		await get_tree().process_frame
		var cap: Array = await sc.capture()
		var split := "val" if fmod(i * 0.61803398875, 1.0) < val else "train"
		var name := "%06d" % i
		var res: Dictionary = {}
		var task := WorkerThreadPool.add_task(_save.bind(cap, w, h, Labeler.object_classes(), split, name, o, res))
		while not WorkerThreadPool.is_task_completed(task):
			await get_tree().process_frame
		WorkerThreadPool.wait_for_task_completion(task)
		var t: Transform3D = cap[2]
		var q := t.basis.get_rotation_quaternion()
		var boxes: Array = res["boxes"]
		var hist := [0, 0]
		for x in boxes:
			var node: Node3D = Labeler.objects[x["inst"]]["node"]
			var rel := t.affine_inverse() * node.global_transform
			var rq := rel.basis.get_rotation_quaternion()
			x["cam_xyz"] = [snappedf(rel.origin.x, 0.001), snappedf(-rel.origin.y, 0.001), snappedf(-rel.origin.z, 0.001)]
			x["cam_quat_godot_wxyz"] = [rq.w, rq.x, rq.y, rq.z]
			var bx: Array = x["box"]
			coco["annotations"].append({"id": ann, "image_id": i, "category_id": x["cls"], "bbox": [bx[0], bx[1], bx[2] - bx[0], bx[3] - bx[1]],
				"area": x["px"], "iscrowd": 0, "distance_m": x["dist"]})
			ann += 1
		coco["images"].append({"id": i, "file_name": "%s/%s.jpg" % [split, name], "width": w, "height": h})
		meta_f.store_line(JSON.stringify({"id": i, "file": "images/%s/%s.jpg" % [split, name], "split": split, "intrinsics": sc.intrinsics(),
			"camera": {"east": t.origin.x, "up": t.origin.y, "north": -t.origin.z, "quat_godot_wxyz": [q.w, q.x, q.y, q.z]},
			"weather": wt, "luma": res["luma"], "objects": boxes}))
		last_preview = cap[0]
		done = i + 1
		progress.emit(done, total)
	meta_f.close()
	_text("annotations_coco.json", JSON.stringify(coco))
	var names := []
	for c in Labeler.DET:
		names.append("  %d: %s" % [c - 1, Labeler.DET[c]])
	_text("dataset.yaml", "path: .\ntrain: images/train\nval: images/val\nnames:\n%s\n" % "\n".join(PackedStringArray(names)))
	_text("meta.json", JSON.stringify({"type": "dataset", "zone": world.zone, "count": done, "width": w, "height": h, "seed": rng.seed,
		"classes": Labeler.DET, "mask_classes": Labeler.NAMES, "depth": "npy float16, metres along the optical axis / 1000; 0 = sky", "generator": "Aeronautica 0.1"}, "\t"))
	for p in pool:
		p[1].queue_free()
	for p in parked:
		if is_instance_valid(p[0]["node"]):
			p[0]["node"].visible = p[1]
	sc.queue_free()
	world.set_weather(weather0)
	running = false
	finished.emit(dir)
	return dir


func _text(f: String, s: String) -> void:
	var x := FileAccess.open(dir.path_join(f), FileAccess.WRITE)
	x.store_string(s)


func _blocked(p: Vector3) -> bool:
	var sp := world.get_world_3d().direct_space_state
	return not sp.intersect_ray(PhysicsRayQueryParameters3D.create(p + Vector3(0, 30, 0), p + Vector3(0, 0.3, 0), 2)).is_empty()


func _hidden(a: Vector3, b: Vector3) -> bool:
	var sp := world.get_world_3d().direct_space_state
	return not sp.intersect_ray(PhysicsRayQueryParameters3D.create(a, b + Vector3(0, 0.4, 0), 3)).is_empty()


# worker thread: files and pixel loops only
func _save(cap: Array, w: int, h: int, objs: Dictionary, split: String, name: String, o: Dictionary, res: Dictionary) -> void:
	var img: Image = cap[0]
	var aux: PackedByteArray = cap[1]
	var a := Labeler.analyze(aux, w, h, objs, o.get("masks", true), int(o.get("min_px", 20)))
	img.save_jpg(dir.path_join("images/%s/%s.jpg" % [split, name]), 0.93)
	var lines := PackedStringArray()
	for x in a["boxes"]:
		var b: Array = x["box"]
		lines.append("%d %.6f %.6f %.6f %.6f" % [x["cls"] - 1, (b[0] + b[2]) * 0.5 / w, (b[1] + b[3]) * 0.5 / h, float(b[2] - b[0]) / w, float(b[3] - b[1]) / h])
	var f := FileAccess.open(dir.path_join("labels/%s/%s.txt" % [split, name]), FileAccess.WRITE)
	f.store_string("\n".join(lines) + ("\n" if lines.size() else ""))
	f.close()
	if a.has("inst"):
		a["inst"].save_png(dir.path_join("masks_instance/%s/%s.png" % [split, name]))
		a["cls"].save_png(dir.path_join("masks_class/%s/%s.png" % [split, name]))
	if o.get("depth", true):
		var d := PackedByteArray()
		d.resize(w * h * 2)
		for i in w * h:
			d.encode_u16(i * 2, aux.decode_u16(i * 8 + 4))
		save_npy_f16(dir.path_join("depth/%s/%s.npy" % [split, name]), h, w, d)
	var small := img.duplicate() as Image
	small.resize(16, 9, Image.INTERPOLATE_TRILINEAR)
	var s := 0.0
	for y in 9:
		for x in 16:
			s += small.get_pixel(x, y).get_luminance()
	res["luma"] = snappedf(s / 144.0, 0.001)
	res["boxes"] = a["boxes"]


static func save_npy_f16(path: String, h: int, w: int, d: PackedByteArray) -> void:
	var s := "{'descr': '<f2', 'fortran_order': False, 'shape': (%d, %d), }" % [h, w]
	while (10 + s.length() + 1) % 64 != 0:
		s += " "
	s += "\n"
	var f := FileAccess.open(path, FileAccess.WRITE)
	f.store_buffer(PackedByteArray([0x93, 0x4E, 0x55, 0x4D, 0x50, 0x59, 1, 0, s.length() & 255, s.length() >> 8]))
	f.store_buffer(s.to_ascii_buffer())
	f.store_buffer(d)
