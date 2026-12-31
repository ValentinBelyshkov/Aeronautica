## Scenery: a built-in test range or a real place (relief, imagery, OSM buildings), sun, sky, fog, wind,
## moving targets and UWB anchors.
class_name SimWorld
extends Node3D

signal status(text: String, frac: float)

var tile                               # Terrain, or GeoTile of the map module
var sun: DirectionalLight3D
var env: Environment
var sky_mat: ShaderMaterial
var lat0 := 55.7520
var lon0 := 37.6175
var alt0 := 150.0
var zone := "range"
var has_obstacles := false
var anchors: Array[Vector3] = []       # godot coordinates
var targets: Array = []                # {"node", "kind", "path", "speed", "s"}
var weather := {"sun_elev": 32.0, "sun_az": 235.0, "clouds": 0.45, "fog": 0.12, "wind": 0.0, "wind_dir": 270.0, "gust": 0.0}
var rng := RandomNumberGenerator.new()     # wind only
var _gust := Vector3.ZERO
var _scenery: Node3D
var _grass_mm := []                    # [instance, full count]
var _near_trees := []
var _far_trees := []
var _detail := [1.0, 260.0, 2]


func _ready() -> void:
	sun = DirectionalLight3D.new()
	sun.shadow_enabled = true
	sun.directional_shadow_max_distance = 220.0
	sun.directional_shadow_mode = DirectionalLight3D.SHADOW_PARALLEL_4_SPLITS
	sun.directional_shadow_split_1 = 0.05
	sun.directional_shadow_split_2 = 0.16
	sun.directional_shadow_split_3 = 0.42
	sun.directional_shadow_blend_splits = true
	sun.shadow_normal_bias = 1.2
	sun.light_angular_distance = 0.5
	add_child(sun)
	env = Environment.new()
	env.background_mode = Environment.BG_SKY
	var sky := Sky.new()
	sky_mat = ShaderMaterial.new()
	sky_mat.shader = load("res://shaders/sky.gdshader")
	sky.sky_material = sky_mat
	sky.process_mode = Sky.PROCESS_MODE_INCREMENTAL
	env.sky = sky
	env.ambient_light_source = Environment.AMBIENT_SOURCE_SKY
	env.ambient_light_sky_contribution = 1.0
	env.tonemap_mode = Environment.TONE_MAPPER_ACES
	env.tonemap_exposure = 1.0
	env.tonemap_white = 6.0
	env.ssao_enabled = true
	env.ssao_radius = 1.2
	env.ssao_intensity = 1.6
	env.glow_enabled = true
	env.glow_intensity = 0.35
	env.glow_bloom = 0.03
	env.fog_enabled = true
	env.fog_aerial_perspective = 0.6
	env.fog_sky_affect = 0.0
	if RenderingServer.get_current_rendering_method() == "gl_compatibility":      # old video cards: no light from the sky there
		env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
		env.ambient_light_color = Color(0.66, 0.75, 0.88)
		env.ambient_light_energy = 0.7
		env.tonemap_mode = Environment.TONE_MAPPER_FILMIC
		env.tonemap_white = 1.6
		env.tonemap_exposure = 1.25
	env.adjustment_enabled = true
	env.adjustment_contrast = 1.04
	env.adjustment_saturation = 1.1
	env.volumetric_fog_anisotropy = 0.55
	env.volumetric_fog_sky_affect = 0.0
	env.volumetric_fog_ambient_inject = 0.2
	var we := WorldEnvironment.new()
	we.environment = env
	add_child(we)
	set_weather({})


func set_weather(w: Dictionary) -> void:
	for k in w:
		if weather.has(k):
			weather[k] = float(w[k])
	var el := deg_to_rad(clampf(weather["sun_elev"], 2.0, 89.0))
	var az := deg_to_rad(weather["sun_az"])
	var to_sun := Vector3(sin(az) * cos(el), sin(el), -cos(az) * cos(el))
	sun.basis = Basis.looking_at(-to_sun, Vector3.UP if absf(to_sun.y) < 0.99 else Vector3.FORWARD)
	var low := 1.0 - smoothstep(0.08, 0.6, el)
	sun.light_color = Color(1.0, 0.965, 0.91).lerp(Color(1.0, 0.66, 0.38), low)
	var cl: float = clampf(weather["clouds"], 0.0, 1.0)
	sun.light_energy = lerpf(1.55, 0.8, low) * lerpf(1.0, 0.22, smoothstep(0.65, 1.0, cl))
	sky_mat.set_shader_parameter("cloud_cover", cl)
	var f: float = clampf(weather["fog"], 0.0, 1.0)
	sky_mat.set_shader_parameter("haze", f)
	env.fog_density = 0.00012 + 0.012 * f * f * f + 0.0006 * f
	env.fog_light_color = Color(0.62, 0.70, 0.79).lerp(Color(0.9, 0.66, 0.48), low * 0.6)
	env.fog_light_energy = lerpf(0.85, 0.5, low)
	env.volumetric_fog_density = 0.0006 + 0.006 * f * f + 0.0012 * low
	env.volumetric_fog_albedo = env.fog_light_color.lerp(Color.WHITE, 0.5)


## grass 0..1, trees: metres up to which trees have leaves, fx 0..3
func set_detail(grass: float, trees: float, fx: int) -> void:
	_detail = [grass, trees, fx]
	sky_mat.set_shader_parameter("octaves", [3, 4, 5, 6][fx])
	if tile and tile.synthetic and tile.ground:
		tile.ground.set_shader_parameter("octaves", [2, 4, 5, 5][fx])
	for g in _grass_mm:
		g[0].visible = grass > 0.01
		g[0].multimesh.visible_instance_count = int(g[1] * grass)
		g[0].visibility_range_end = 45.0 + 60.0 * grass
	for t in _near_trees:
		t.visible = trees > 1.0
		t.visibility_range_end = trees + 105.0        # the distance is to the centre of a 150 m cell
	for t in _far_trees:
		t.visibility_range_begin = trees + 105.0 if trees > 1.0 else 0.0


func reseed(s: int) -> void:
	rng.seed = s
	_gust = Vector3.ZERO


## Wind NED at this moment: mean + first order gusts (2 s)
func wind_ned(dt: float) -> Vector3:
	var a := deg_to_rad(weather["wind_dir"])      # where it blows from
	var mean := Vector3(-cos(a), -sin(a), 0) * float(weather["wind"])
	var s: float = weather["gust"]
	if s > 0.0:
		var k := dt / 2.0
		_gust += -_gust * k + Vector3(rng.randfn(0, s), rng.randfn(0, s), rng.randfn(0, s * 0.4)) * sqrt(2.0 * k)
	else:
		_gust = Vector3.ZERO
	return mean + _gust


func height_at(e: float, n: float) -> float:
	return tile.height_at(e, n) if tile else 0.0


func ll(e: float, n: float) -> Array:
	return Geo.place(lat0, lon0, e, n)


## The map module (sim/map) is not in the public repository yet.
static func has_map() -> bool:
	return ResourceLoader.exists("res://map/geo_tile.gd")


func _clear(ground: Node3D) -> void:
	if tile:
		tile.queue_free()
	if _scenery:
		_scenery.queue_free()
	tile = ground
	add_child(tile)
	_scenery = Node3D.new()
	add_child(_scenery)
	anchors.clear()
	targets.clear()
	_grass_mm.clear()
	_near_trees.clear()
	_far_trees.clear()


func load_range() -> void:
	_clear(Terrain.new())
	zone = "range"
	tile.make(3200.0, 130.0, 11)
	has_obstacles = true
	_forest()
	_grass()
	_yard()
	_make_anchors()
	_make_targets()
	set_detail(_detail[0], _detail[1], _detail[2])
	status.emit("Полигон готов", 1.0)


## Real place. Returns "" or an error text.
func load_place(lat: float, lon: float, size: float, z: int, buildings: bool, roads: bool) -> String:
	if not has_map():
		return "в этой версии нет карты, летаем на полигоне"
	var tb = load("res://map/tile_builder.gd").new()
	add_child(tb)
	tb.status.connect(func(t, f): status.emit(t, f))
	var dir: String = await tb.build(lat, lon, size, z, buildings, roads)
	var err: String = tb.last_error
	tb.queue_free()
	if dir == "":
		return err
	_clear(load("res://map/geo_tile.gd").new())
	if not tile.load_tile(dir):
		return "участок не читается: %s" % dir
	zone = "%.6f,%.6f" % [lat, lon]
	lat0 = tile.origin["lat"]
	lon0 = tile.origin["lon"]
	alt0 = tile.origin["alt"]
	has_obstacles = tile.n_buildings > 0
	_make_anchors()
	_make_targets()
	return ""


func _solid(what: String, v: int, pos: Vector3, yaw: float, size: Vector3, off: Vector3) -> void:
	var mi := MeshInstance3D.new()
	mi.mesh = Models.make(what, v)
	mi.position = pos
	mi.rotation.y = yaw
	_scenery.add_child(mi)
	Labeler.tag(mi, Labeler.OBSTACLE, 0)
	var b := StaticBody3D.new()
	b.collision_layer = 2
	var cs := CollisionShape3D.new()
	var bx := BoxShape3D.new()
	bx.size = size
	cs.shape = bx
	cs.position = off
	b.add_child(cs)
	mi.add_child(b)


## Container yard east of the pad: walls for lidar SLAM and shadows for UWB
func _yard() -> void:
	var rows := [[24, 14, 0, 0], [31, 14, 0, 1], [38.5, 11, 1, 3], [24, -14, 0, 2], [31, -14.5, 0, 1], [40, -9, 1, 0],
		[27, 3.5, 1, 3], [34, -3, 0, 0], [14, 22, 1, 2], [16, -22, 0, 3], [46, 3, 1, 1], [-22, 20, 0, 0], [-24, -18, 1, 2]]
	for i in rows.size():
		var r: Array = rows[i]
		var yaw: float = r[2] * PI / 2 + (0.08 if i % 3 == 0 else -0.03)
		_solid("container", r[3], Vector3(r[0], height_at(r[0], -r[1]), r[1]), yaw, Vector3(6.1, 2.6, 2.44), Vector3(0, 1.3, 0))
		if i in [0, 4, 9]:
			_solid("container", r[3] + 1, Vector3(r[0] + 0.2, 2.6, r[1]), yaw + 0.05, Vector3(6.1, 2.6, 2.44), Vector3(0, 1.3, 0))


func _forest() -> void:
	var rng := RandomNumberGenerator.new()
	rng.seed = 5
	var spots := {}                    # (variant, cell) -> transforms: cells are culled and get their own detail level
	var clump := FastNoiseLite.new()
	clump.frequency = 0.006
	var tries := 0
	var count := 0
	while count < 4200 and tries < 60000:
		tries += 1
		var e := rng.randf_range(-900, 900)
		var n := rng.randf_range(-900, 900)
		if (absf(e) < 82 and absf(n) < 145) or (absf(e + 60.0) < 22 and absf(n) < 175) or clump.get_noise_2d(e, n) < 0.02:
			continue
		var s := rng.randf_range(0.75, 1.5)
		var key := Vector3i(rng.randi() % 6, floori(e / 150.0), floori(n / 150.0))
		if not spots.has(key):
			spots[key] = []
		spots[key].append(Transform3D(Basis(Vector3.UP, rng.randf() * TAU).scaled(Vector3(s, s * rng.randf_range(0.9, 1.2), s)), Vector3(e, height_at(e, n) - 0.1, -n)))
		count += 1
	var meshes := []
	var leafy := []
	for v in 6:
		meshes.append(Kit.with_lods(Models.make("tree", v)))
		leafy.append(Foliage.tree(v))
	for v in spots:
		var mm := MultiMesh.new()
		mm.transform_format = MultiMesh.TRANSFORM_3D
		mm.mesh = meshes[v.x]
		mm.instance_count = spots[v].size()
		for i in spots[v].size():
			mm.set_instance_transform(i, spots[v][i])
		var mi := MultiMeshInstance3D.new()
		mi.multimesh = mm
		_scenery.add_child(mi)
		Labeler.tag(mi, Labeler.TREE, 0)
		_far_trees.append(mi)
		var nm := MultiMesh.new()
		nm.transform_format = MultiMesh.TRANSFORM_3D
		nm.mesh = leafy[v.x]
		nm.instance_count = spots[v].size()
		for i in spots[v].size():
			nm.set_instance_transform(i, spots[v][i])
		var ni := MultiMeshInstance3D.new()
		ni.multimesh = nm
		_scenery.add_child(ni)
		_near_trees.append(ni)


func _grass() -> void:
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	var rng := RandomNumberGenerator.new()
	rng.seed = 3
	for i in 15:
		var a := rng.randf() * TAU
		var p := Vector3(rng.randf_range(-0.36, 0.36), 0, rng.randf_range(-0.36, 0.36))
		var w := Vector3(cos(a), 0, sin(a)) * rng.randf_range(0.007, 0.013)
		var h := rng.randf_range(0.10, 0.30)
		var lean := Vector3(rng.randf_range(-0.12, 0.12), h, rng.randf_range(-0.12, 0.12))
		var mid := p + lean * Vector3(0.35, 0.6, 0.35)
		for v in [p - w, p + w, mid + w * 0.7, p - w, mid + w * 0.7, mid - w * 0.7, mid - w * 0.7, mid + w * 0.7, p + lean]:
			st.set_normal(Vector3.UP)
			st.add_vertex(v)
	var mesh := st.commit()
	# clover and daisies: a stem and a small head
	st.clear()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	for i in 4:
		var p := Vector3(rng.randf_range(-0.3, 0.3), 0, rng.randf_range(-0.3, 0.3))
		var top := p + Vector3(rng.randf_range(-0.04, 0.04), rng.randf_range(0.14, 0.26), rng.randf_range(-0.04, 0.04))
		for v in [p, p + Vector3(0.006, 0, 0), top]:
			st.set_color(Color(0, 0, 0))
			st.set_normal(Vector3.UP)
			st.add_vertex(v)
		for j in 6:
			for v in [top, top + Vector3(cos(j * TAU / 6), 0.25, sin(j * TAU / 6)) * 0.022, top + Vector3(cos((j + 1) * TAU / 6), 0.25, sin((j + 1) * TAU / 6)) * 0.022]:
				st.set_color(Color(1, 1, 1))
				st.set_normal(Vector3.UP)
				st.add_vertex(v)
	var flower := st.commit()
	var gm := ShaderMaterial.new()
	gm.shader = load("res://shaders/grass.gdshader")
	mesh.surface_set_material(0, gm)
	var fm := gm.duplicate()
	fm.set_shader_parameter("flower", 1.0)
	flower.surface_set_material(0, fm)
	var meadow := FastNoiseLite.new()
	meadow.frequency = 0.03
	# cells of 20 m so that far grass is culled
	for cx in range(-7, 7):
		for cz in range(-7, 7):
			var mm := MultiMesh.new()
			mm.transform_format = MultiMesh.TRANSFORM_3D
			mm.mesh = mesh
			var tr := []
			var fl := []
			for i in 1500:
				var x := (cx + rng.randf()) * 20.0
				var z := (cz + rng.randf()) * 20.0
				if (absf(x) < 7.3 and absf(z) < 7.3) or absf(x + 60.0) < 6.4:
					continue
				var s := rng.randf_range(0.6, 1.25)
				if meadow.get_noise_2d(x, z) > 0.12 and rng.randf() < 0.10:
					fl.append(Transform3D(Basis(Vector3.UP, rng.randf() * TAU), Vector3(x, height_at(x, -z), z)))
				tr.append(Transform3D(Basis(Vector3.UP, rng.randf() * TAU).scaled(Vector3(s, s, s)), Vector3(x, height_at(x, -z), z)))
			_strew(mm, tr)
			if fl:
				mm = MultiMesh.new()
				mm.transform_format = MultiMesh.TRANSFORM_3D
				mm.mesh = flower
				_strew(mm, fl)


func _strew(mm: MultiMesh, tr: Array) -> void:
	mm.instance_count = tr.size()
	for i in tr.size():
		mm.set_instance_transform(i, tr[i])
	var mi := MultiMeshInstance3D.new()
	mi.multimesh = mm
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	mi.visibility_range_end_margin = 15.0
	mi.visibility_range_fade_mode = GeometryInstance3D.VISIBILITY_RANGE_FADE_SELF
	_scenery.add_child(mi)
	_grass_mm.append([mi, tr.size()])


func _make_anchors() -> void:
	var glow := Kit.mat(Color(0.1, 0.75, 1.0), 0.4, 0.0, 2.0)
	for a in [[-18, -16, 2.0], [-18, 17, 5.0], [12, -28, 5.0], [12, 28, 2.0], [48, -18, 2.5], [48, 18, 5.5]]:
		var g := height_at(a[0], a[1])
		var top := Vector3(a[0], g + a[2], -a[1])
		anchors.append(top)
		var k := Kit.new()
		k.rod(Kit.mat(Color(0.5, 0.52, 0.55), 0.4, 0.6), Vector3(0, 0.9 - a[2], 0), Vector3.ZERO, 0.018, -1, 8)
		k.box(glow, Vector3(0, 0.06, 0), Vector3(0.10, 0.14, 0.05))
		var mi := MeshInstance3D.new()
		mi.mesh = k.build()
		mi.position = top
		_scenery.add_child(mi)
		var legs := MeshInstance3D.new()
		legs.mesh = Models.make("anchor")
		legs.position = Vector3(a[0], g, -a[1])
		_scenery.add_child(legs)


func _make_targets() -> void:
	add_target("car", 1, [[-52, -120], [-52, 120], [-68, 120], [-68, -120]], 7.0)
	add_target("person", 0, [[8, 12], [18, 9], [17, -7], [9, -11]], 1.3)
	add_target("person", 1, [[-10, 9], [-14, -8], [-9, -12], [-5, 6]], 1.1)
	add_target("car", 5, [[-30, 30]], 0.0)


## A target that walks a closed path of [east, north] points
func add_target(kind: String, variant: int, path: Array, speed: float) -> Node3D:
	var node := Node3D.new()
	var mi := MeshInstance3D.new()
	mi.mesh = Models.make(kind, variant)
	node.add_child(mi)
	_scenery.add_child(node)
	var inst := Labeler.new_instance(Models.class_of(kind), node)
	node.set_meta("inst", inst)
	Labeler.tag(mi, Models.class_of(kind), inst)
	targets.append({"node": node, "kind": kind, "path": path, "speed": speed, "s": 0.0})
	_place(targets[-1])
	return node


func _place(t: Dictionary) -> void:
	var p: Array = t["path"]
	var pos := Vector2(p[0][0], p[0][1])
	var dir := Vector2(1, 0)
	if p.size() > 1:
		var total := 0.0
		for i in p.size():
			total += Vector2(p[i][0], p[i][1]).distance_to(Vector2(p[(i + 1) % p.size()][0], p[(i + 1) % p.size()][1]))
		var s := fmod(t["s"], total)
		for i in p.size():
			var a := Vector2(p[i][0], p[i][1])
			var b := Vector2(p[(i + 1) % p.size()][0], p[(i + 1) % p.size()][1])
			var l := a.distance_to(b)
			if s <= l:
				pos = a.lerp(b, s / l)
				dir = (b - a) / l
				break
			s -= l
	var node: Node3D = t["node"]
	node.position = Vector3(pos.x, height_at(pos.x, pos.y), -pos.y)
	node.rotation.y = atan2(dir.y, dir.x)


func move_targets(dt: float) -> void:
	for t in targets:
		if t["speed"] > 0.0:
			t["s"] += t["speed"] * dt
			_place(t)
