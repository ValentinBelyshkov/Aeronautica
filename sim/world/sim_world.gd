## Scenery: a built-in test range or a real place (relief, imagery, OSM buildings), sun, sky, fog, wind,
## moving targets and UWB anchors.
class_name SimWorld
extends Node3D

signal status(text: String, frac: float)

## Pictures of the surfaces: part of the shader -> [set, metres in one tile]. A set is assets/textures/world_SET_a.res (colour, height)
## and world_SET_n.res (normal, roughness, occlusion). To use scans: SOURCE in art/world.py, then "python art/world.py pack bake".
const TEX := {
	"grass": ["grass", 2.5], "dirt": ["dirt", 2.0], "asphalt": ["asphalt", 3.0], "concrete": ["concrete", 3.0],     # ground
	"paint": ["paint", 2.0], "rust": ["rust", 2.0], "wood": ["bark_oak", 0.5],                                    # containers, shed, masts
}
const MASKS := {"macro": "macro_mask", "wear": "wear_mask", "marks": "marks_mask"}
## Photographed skies, upper half of an equirectangular picture (art/world_sky.gd). The nearest by height of the sun and clouds is taken and
## turned to the asked azimuth; when none is nearer than 12 degrees the computed sky is used. Without "elev" the sun is behind the clouds.
const SKIES := [
	{"file": "res://assets/textures/sky_kloofendal_43d_clear.res", "elev": 42.9, "az": 36.2, "clouds": 0.1, "gain": 1.5},
	{"file": "res://assets/textures/sky_kloofendal_48d_partly_cloudy.res", "elev": 47.9, "az": 34.3, "clouds": 0.45, "gain": 1.2},
	{"file": "res://assets/textures/sky_autumn_field.res", "elev": 29.1, "az": 36.3, "clouds": 0.4, "gain": 1.6},
	{"file": "res://assets/textures/sky_belfast_sunset.res", "elev": 4.2, "az": 48.4, "clouds": 0.5, "gain": 0.35},
	{"file": "res://assets/textures/sky_overcast_soil.res", "az": -9.2, "clouds": 1.0, "gain": 0.4}]
const TINTS := [Color(0.028, 0.125, 0.29), Color(0.33, 0.035, 0.022), Color(0.045, 0.165, 0.095), Color(0.52, 0.235, 0.025),
	Color(0.30, 0.31, 0.31), Color(0.03, 0.15, 0.17), Color(0.33, 0.085, 0.03), Color(0.07, 0.075, 0.085)]

const NEAR_MAX := 90.0                 # metres up to which trees have leaves of their own, below the best preset
const WOODS_PX := 512                  # picture of the woods for the ground shader
const WOODS_END := 900.0               # trees stand up to here, metres from the middle
const WOODS_STEP := 9.0
const WOODS_MIN := 0.13                # of the noise: higher = fewer woods
## kind, cell, count in a cell, share of it where the noise is low and high, size
const GRASS := [["lawn", 10.0, 360, 1.0, 1.0, 0.8, 1.3], ["tuft", 20.0, 260, 0.35, 1.0, 0.6, 1.15], ["dry", 20.0, 90, 0.1, 1.0, 0.6, 1.1],
	["bloom", 20.0, 60, 0.0, 1.0, 0.8, 1.2], ["yarrow", 20.0, 46, 1.0, 0.0, 0.7, 1.1],
	["nettle", 20.0, 90, 1.0, 1.0, 0.7, 1.25]]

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
var targets: Array = []                # {"node", "kind", "path", "speed", "s", "curve", "rig", "bird"}
var weather := {"sun_elev": 32.0, "sun_az": 235.0, "clouds": 0.45, "fog": 0.12, "wind": 0.0, "wind_dir": 270.0, "gust": 0.0}
var rng := RandomNumberGenerator.new()     # wind only
var _gust := Vector3.ZERO
var _scenery: Node3D
var _grass_mm := []                    # [instance, full count, half a cell in metres, share of the distance]
var _late := []                        # detailed trees still to be made: [variant, transform]
var _near_end := 0.0
var _far_trees: Array[MultiMeshInstance3D] = []
var _cells := []                       # of the grass: [kind, x, z]
var _tufts := []                       # their transforms
var _meadow := FastNoiseLite.new()
var _big := FastNoiseLite.new()         # where the woods are
var _woods: Image
var _near_trees: Array[RID] = []       # instances of the video server: nodes for so many would take a second to make
var _sock: Array[Node3D] = []          # windsock: the turning head, then the links of the cloth
var _sock_yaw := 0.0
var _clock := 0.0
var _looks := {}                       # materials of this scene
var _detail := [1.0, 260.0, 2]


func _ready() -> void:
	_ask_files()                           # the range is what the program starts with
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
	env.tonemap_mode = Environment.TONE_MAPPER_AGX
	env.tonemap_exposure = 1.0
	env.tonemap_white = 8.0
	env.ssao_enabled = true
	env.ssao_radius = 1.0
	env.ssao_intensity = 1.8
	env.ssao_power = 1.4
	env.glow_enabled = true
	env.glow_intensity = 0.30
	env.glow_bloom = 0.0
	env.glow_hdr_threshold = 1.6
	env.glow_blend_mode = Environment.GLOW_BLEND_MODE_SOFTLIGHT
	env.fog_enabled = true
	env.fog_aerial_perspective = 0.35
	env.fog_sky_affect = 0.0
	if RenderingServer.get_current_rendering_method() == "gl_compatibility":      # old video cards: no light from the sky there
		env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
		env.ambient_light_color = Color(0.66, 0.75, 0.88)
		env.ambient_light_energy = 0.7
		env.tonemap_mode = Environment.TONE_MAPPER_FILMIC
		env.tonemap_white = 1.6
		env.tonemap_exposure = 1.25
	env.adjustment_enabled = true
	env.adjustment_contrast = 1.06
	env.adjustment_saturation = 1.0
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
	var photo := _photo_sky()
	var el := deg_to_rad(clampf(photo.get("elev", weather["sun_elev"]), 2.0, 89.0))
	var az := deg_to_rad(weather["sun_az"])
	var to_sun := Vector3(sin(az) * cos(el), sin(el), -cos(az) * cos(el))
	sun.basis = Basis.looking_at(-to_sun, Vector3.UP if absf(to_sun.y) < 0.99 else Vector3.FORWARD)
	var low := 1.0 - smoothstep(0.08, 0.6, el)
	# what is left of white light after the way through the air: 1 at noon, 11 air masses at the horizon
	var air := minf(1.0 / (sin(el) + 0.06), 12.0)
	var left := Vector3(exp(-0.085 * air), exp(-0.155 * air), exp(-0.30 * air)) * 1.35
	sun.light_color = Color(left.x, left.y, left.z) / maxf(left.x, 0.001)
	var cl: float = clampf(weather["clouds"], 0.0, 1.0)
	var shut := smoothstep(0.62, 1.0, cl)
	sun.light_energy = 2.9 * left.x * lerpf(1.0, 0.10, shut)
	sky_mat.set_shader_parameter("cloud_cover", cl)
	var f: float = clampf(weather["fog"], 0.0, 1.0)
	sky_mat.set_shader_parameter("haze", f)
	sky_mat.set_shader_parameter("hdri_mix", 1.0 if photo else 0.0)
	if photo:
		sky_mat.set_shader_parameter("hdri", load(photo["file"]))
		sky_mat.set_shader_parameter("hdri_turn", deg_to_rad(float(photo["az"]) - weather["sun_az"]))
		sky_mat.set_shader_parameter("hdri_gain", photo.get("gain", 1.0))
	# the eye opens when there is less light
	env.tonemap_exposure = lerpf(1.15, 1.8, maxf(low * 0.8, shut * 0.75))
	env.fog_density = 0.00032 + 0.012 * f * f * f + 0.0006 * f
	env.fog_light_color = Color(0.50, 0.62, 0.78).lerp(Color(0.86, 0.60, 0.42), low * 0.6)
	env.fog_light_energy = lerpf(0.75, 0.45, low) * lerpf(1.0, 0.75, shut)
	env.volumetric_fog_density = 0.0005 + 0.006 * f * f + 0.0010 * low
	env.volumetric_fog_albedo = env.fog_light_color.lerp(Color.WHITE, 0.5)
	_wind_to_shaders()
	_sun_to_ground()


func _sun_to_ground() -> void:
	if tile and tile.synthetic and tile.ground:
		var d := sun.basis.z               # to the sun
		var flat := Vector2(d.x, d.z)
		tile.ground.set_shader_parameter("sun_off", flat.normalized() * minf(5.0 * flat.length() / maxf(d.y, 0.05), 30.0))


func _photo_sky() -> Dictionary:
	var best := {}
	var d := 12.0
	for k in SKIES:
		var e := absf(k.get("elev", weather["sun_elev"]) - weather["sun_elev"]) + (15.0 if k.has("elev") else 60.0) * absf(k["clouds"] - weather["clouds"])
		if e < d and ResourceLoader.exists(k["file"]):
			d = e
			best = k
	return best


func _wind_to_shaders() -> void:
	var a := deg_to_rad(weather["wind_dir"])
	Foliage.set_all("wind", Vector3(-sin(a), cos(a), clampf(0.22 + float(weather["wind"]) / 13.0, 0.0, 1.3)))


## grass 0..1, trees: metres up to which trees have leaves, fx 0..3
func set_detail(grass: float, trees: float, fx: int) -> void:
	_detail = [grass, trees, fx]
	sky_mat.set_shader_parameter("octaves", [3, 4, 5, 6][fx])
	if tile and tile.synthetic and tile.ground:
		tile.ground.set_shader_parameter("detail", fx)
	# shade in corners costs a second pass over the whole scene, 3 ms on an RTX 3050; the surfaces here bring their own
	if zone == "range" and fx < 3:
		env.ssao_enabled = false
		trees = minf(trees, NEAR_MAX)
	sun.directional_shadow_blend_splits = fx == 3
	# a small shadow map is used for a shorter distance, or the far shadows get steps
	if zone == "range" and fx < 3:
		sun.directional_shadow_max_distance = [90.0, 125.0, 150.0][fx]
	if tile and tile.synthetic and tile.ground:
		tile.ground.set_shader_parameter("shade_from", minf(sun.directional_shadow_max_distance, trees + 15.0) if fx < 3 else 1e6)
	sun.shadow_blur = 1.7 if fx == 1 else 1.0
	sun.directional_shadow_fade_start = 0.7
	var reach := 42.0 + 58.0 * grass
	for g in _grass_mm:
		g[0].visible = grass > 0.01
		g[0].multimesh.visible_instance_count = int(g[1] * grass)
		g[0].visibility_range_end = reach * g[3] + g[2]
	Foliage.set_all("reach", reach)
	Foliage.set_all("near_end", trees if trees > 1.0 else 0.01)
	_near_end = trees
	for t in _near_trees:
		_near_range(t)
	# shadows of far trees are in the map of the woods; only the best preset draws them
	for m in _far_trees:
		m.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_ON if fx == 3 else GeometryInstance3D.SHADOW_CASTING_SETTING_OFF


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
	_free_trees()
	_far_trees.clear()
	_sock.clear()
	_looks.clear()


func _free_trees() -> void:
	for t in _near_trees:
		RenderingServer.free_rid(t)
	_near_trees.clear()
	_late.clear()


func _exit_tree() -> void:
	_free_trees()


func load_range() -> void:
	# relief and plans are made by other threads while this one waits for the files
	_ask_files()
	var land := Terrain.new()
	var relief := WorkerThreadPool.add_task(land.make.bind(3200.0, 130.0, 11))
	Foliage.fetch()
	WorkerThreadPool.wait_for_task_completion(relief)
	_clear(land)
	zone = "range"
	_cells.clear()
	for k in GRASS.size():
		var n := int(140.0 / GRASS[k][1])
		for x in range(-n, n):
			for z in range(-n, n):
				_cells.append([k, x, z])
	_tufts.clear()
	_tufts.resize(_cells.size())
	_meadow.frequency = 0.03
	_big.seed = 8
	_big.frequency = 0.0032
	_big.fractal_octaves = 3
	var spots := [{}]
	var trees := WorkerThreadPool.add_task(func(): spots[0] = _plan_forest())
	var blades := WorkerThreadPool.add_group_task(_plant, _cells.size())
	_ground()
	_yard()
	_lights()
	_windsock(Vector3(-47, 0, -34))
	_shed(Vector3(-40, 0, -45))
	_things()
	_make_anchors()
	_make_targets()
	has_obstacles = true
	WorkerThreadPool.wait_for_task_completion(trees)
	_forest(spots[0])
	WorkerThreadPool.wait_for_group_task_completion(blades)
	_grass()
	_tufts.clear()
	_wind_to_shaders()
	_sun_to_ground()
	set_detail(_detail[0], _detail[1], _detail[2])
	status.emit("Полигон готов", 1.0)


## Everything the range needs, read by other threads
func _ask_files() -> void:
	var t := []
	for p in TEX.values():
		t += [p[0] + "_a", p[0] + "_n"]
	for p in Foliage.TREES.size():
		t += [Foliage.TREES[p][1] + "_a", Foliage.TREES[p][1] + "_n", "tree_%d_a" % p, "tree_%d_n" % p]
	t += MASKS.values() + ["cards_a", "cards_n", "plant_shrub_a", "plant_wire_a"] + Foliage.PLANTS.values().map(func(x): return "plant_%s_a" % x[0])
	var m := ["world_container", "world_grass", "scan_grass", "scan_shrubs", "scan_rocks", "scan_yard", "world_props", "ground_suv", "ground_van", "ground_parts", "live_person_0", "live_person_1"]
	Foliage.ask(t.map(func(x): return Foliage.TEX % x) + m.map(func(x): return "res://assets/models/%s.glb" % x) + range(Foliage.TREES.size()).map(Foliage.ready_mesh))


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


# --- materials and parts

func _slots(m: ShaderMaterial, parts: Array) -> void:
	for p in parts:
		m.set_shader_parameter(p + "_a", Foliage.tex(TEX[p][0] + "_a"))
		m.set_shader_parameter(p + "_n", Foliage.tex(TEX[p][0] + "_n"))


func _ground() -> void:
	var g: ShaderMaterial = tile.ground
	_slots(g, ["grass", "dirt", "asphalt", "concrete"])
	g.set_shader_parameter("size_m", Vector4(TEX["grass"][1], TEX["dirt"][1], TEX["asphalt"][1], TEX["concrete"][1]))
	g.set_shader_parameter("macro", Foliage.tex(MASKS["macro"]))
	g.set_shader_parameter("wear", Foliage.tex(MASKS["wear"]))


## Painted or galvanised steel
func _steel(tint: Color, age := 0.4, metal := 0.0, more := {}) -> ShaderMaterial:
	var key := "%s %s %s %s" % [tint, age, metal, more]
	if not _looks.has(key):
		var m := Foliage.material("world_steel", {"tint": tint, "age": age, "metal": metal, "macro": Foliage.tex(MASKS["macro"]), "marks": Foliage.tex(MASKS["marks"]),
			"size_m": Vector2(TEX["paint"][1], TEX["rust"][1])}.merged(more), false)
		_slots(m, ["paint", "rust"])
		_looks[key] = m
	return _looks[key]


func _plain(c: Color, rough: float, emit := 0.0) -> StandardMaterial3D:
	var key := "%s %s %s" % [c, rough, emit]
	if not _looks.has(key):
		_looks[key] = Kit.mat(c, rough, 0.0, emit)
	return _looks[key]


func _wood() -> StandardMaterial3D:
	if not _looks.has("wood"):
		var m := Kit.mat(Color(1.0, 0.94, 0.86), 0.9)
		m.albedo_texture = Foliage.tex(TEX["wood"][0] + "_a")
		m.uv1_scale = Vector3.ONE / TEX["wood"][1]
		_looks["wood"] = m
	return _looks["wood"]


## Materials by their names in the glb
func _dress(gi: GeometryInstance3D, mesh: Mesh, paint: Material) -> void:
	for i in mesh.get_surface_count():
		var m: Material = {"paint": paint, "zinc": _steel(Color.WHITE, 0.35, 1.0), "rubber": _plain(Color(0.018, 0.018, 0.02), 0.7), "wood": _wood(),
			"glass": _glass()}.get(mesh.surface_get_material(i).resource_name, paint)
		gi.set_surface_override_material(i, m)


func _glass() -> StandardMaterial3D:
	if not _looks.has("glass"):
		var m := Kit.mat(Color(0.02, 0.028, 0.03), 0.04, 0.0)
		m.metallic_specular = 0.9
		_looks["glass"] = m
	return _looks["glass"]


## A part of a glb as a labelled mesh
func _part(file: String, name: String, parent: Node3D, t: Transform3D, paint: Material) -> MeshInstance3D:
	var mi := MeshInstance3D.new()
	mi.mesh = Foliage.meshes(file)[name]
	mi.transform = t
	_dress(mi, mi.mesh, paint)
	parent.add_child(mi)
	Labeler.tag(mi, Labeler.OBSTACLE, 0)
	return mi


## Many copies of a part with one material
func _many(name: String, at: Array, paint: Material, label := true) -> void:
	var src: Mesh = Foliage.meshes("world_props")[name]
	var mesh: Mesh = src.duplicate()
	for i in mesh.get_surface_count():
		mesh.surface_set_material(i, {"zinc": _steel(Color.WHITE, 0.35, 1.0), "wood": _wood()}.get(src.surface_get_material(i).resource_name, paint))
	var mm := MultiMesh.new()
	mm.transform_format = MultiMesh.TRANSFORM_3D
	mm.mesh = mesh
	mm.instance_count = at.size()
	for i in at.size():
		mm.set_instance_transform(i, at[i])
	var mi := MultiMeshInstance3D.new()
	mi.multimesh = mm
	mi.visibility_range_end = 400.0
	_scenery.add_child(mi)
	if label:
		Labeler.tag(mi, Labeler.OBSTACLE, 0)


func _body(parent: Node3D, size: Vector3, off: Vector3) -> void:
	var b := StaticBody3D.new()
	b.collision_layer = 2
	var cs := CollisionShape3D.new()
	var bx := BoxShape3D.new()
	bx.size = size
	cs.shape = bx
	cs.position = off
	b.add_child(cs)
	parent.add_child(b)


## v: colour. Every container has its own number, age, dents and stains
func _container(v: int, pos: Vector3, yaw: float) -> void:
	var r := RandomNumberGenerator.new()
	r.seed = hash(Vector3i(pos * 10.0))
	var c: Color = TINTS[v % 4] if r.randf() < 0.7 else TINTS[4 + r.randi() % 4]
	c = c * r.randf_range(0.85, 1.2)
	var mi := _part("world_container", "container%d" % (r.randi() % 2), _scenery, Transform3D(Basis(Vector3.UP, yaw), pos),
		_steel(c, r.randf_range(0.25, 0.85), 0.0, {"seed": r.randf() * 9.0, "number": float(r.randi() % 4)}))
	_body(mi, Vector3(6.1, 2.6, 2.44), Vector3(0, 1.3, 0))


## Container yard east of the pad: walls for lidar SLAM and shadows for UWB
func _yard() -> void:
	var rows := [[24, 14, 0, 0], [31, 14, 0, 1], [38.5, 11, 1, 3], [24, -14, 0, 2], [31, -14.5, 0, 1], [40, -9, 1, 0],
		[27, 3.5, 1, 3], [34, -3, 0, 0], [14, 22, 1, 2], [16, -22, 0, 3], [46, 3, 1, 1], [-22, 20, 0, 0], [-24, -18, 1, 2]]
	for i in rows.size():
		var r: Array = rows[i]
		var yaw: float = r[2] * PI / 2 + (0.08 if i % 3 == 0 else -0.03)
		_container(r[3], Vector3(r[0], height_at(r[0], -r[1]), r[1]), yaw)
		if i in [0, 4, 9]:
			_container(r[3] + 1, Vector3(r[0] + 0.2, 2.6, r[1]), yaw + 0.05)


## Woods with dense edges and clearings, stands of spruce among birch and oak, a few lone groups. Runs in a worker thread.
## Returns (variant, cell of 150 m) -> transforms
func _plan_forest() -> Dictionary:
	var r := RandomNumberGenerator.new()
	r.seed = 5
	var big := FastNoiseLite.new()
	big.seed = 8
	big.frequency = 0.0032
	big.fractal_octaves = 3
	var stand := FastNoiseLite.new()
	stand.seed = 4
	stand.frequency = 0.009
	var map := PackedByteArray()       # red: trees stand here, green: woods behind the last trees
	map.resize(WOODS_PX * WOODS_PX * 2)
	var px: float = tile.size_m / WOODS_PX
	for y in WOODS_PX:
		for x in WOODS_PX:
			var e: float = (x + 0.5 - WOODS_PX * 0.5) * px
			var z: float = (y + 0.5 - WOODS_PX * 0.5) * px
			if maxf(absf(e), absf(z)) > WOODS_END - 25.0:
				map[(y * WOODS_PX + x) * 2 + 1] = int(255.0 * smoothstep(WOODS_MIN - 0.02, WOODS_MIN + 0.06, big.get_noise_2d(e, -z)))
	var spots := {}
	var n := int(WOODS_END / WOODS_STEP)
	for cx in range(-n, n):
		for cy in range(-n, n):
			var e := (cx + r.randf()) * WOODS_STEP
			var z := (cy + r.randf()) * WOODS_STEP
			var w := big.get_noise_2d(e, z) - WOODS_MIN
			var lone := r.randf() < 0.05 and stand.get_noise_2d(e * 5.0, z * 5.0) > 0.42
			if (w < 0.0 or r.randf() > 0.55 + w * 6.0) and not lone or (absf(e) < 82 and absf(z) < 145) or (absf(e + 60.0) < 22 and absf(z) < 175):
				continue
			var deep := smoothstep(0.0, 0.10, w)
			var s := lerpf(r.randf_range(0.55, 1.1), r.randf_range(0.95, 1.5), deep) if not lone else r.randf_range(0.8, 1.4)
			var conifer := r.randf() < lerpf(0.10, 0.92, smoothstep(-0.12, 0.16, stand.get_noise_2d(e, z) + 0.12 * deep))
			var kind: int = 0 if conifer else 1 if r.randf() < 0.55 else 2
			var key := Vector3i(kind + 3 * (r.randi() % 2), floori(e / 150.0), floori(z / 150.0))
			if not spots.has(key):
				spots[key] = []
			spots[key].append(Transform3D(Basis(Vector3.UP, r.randf() * TAU).scaled(Vector3(s, s * r.randf_range(0.88, 1.22), s)), Vector3(e, height_at(e, z) - 0.1, -z)))
			var i := (int((-z / px) + WOODS_PX * 0.5) * WOODS_PX + int(e / px + WOODS_PX * 0.5)) * 2
			for o in [0, 2, -2, WOODS_PX * 2, -WOODS_PX * 2]:
				map[i + o] = mini(map[i + o] + (110 if o == 0 else 55), 255)
	_woods = Image.create_from_data(WOODS_PX, WOODS_PX, false, Image.FORMAT_RG8, map)
	return spots


func _forest(spots: Dictionary) -> void:
	tile.ground.set_shader_parameter("woods", ImageTexture.create_from_image(_woods))
	tile.ground.set_shader_parameter("woods_m", tile.size_m)
	for v in spots:
		var far := Foliage.far_tree(v.x)
		var mm := MultiMesh.new()
		mm.transform_format = MultiMesh.TRANSFORM_3D
		mm.mesh = far[0]
		mm.instance_count = spots[v].size()
		for i in spots[v].size():
			mm.set_instance_transform(i, spots[v][i])
			# an instance for each: its own level of detail, and the renderer still draws equal ones together
			_late.append([v.x, spots[v][i]])
		var mi := MultiMeshInstance3D.new()
		mi.multimesh = mm
		mi.material_override = far[1]
		_scenery.add_child(mi)
		_twin(mi, [far[2]])
		_far_trees.append(mi)
	# the trees around the start now, the others in the next frames: nobody is near them yet
	_late.sort_custom(func(a, b): return a[1].origin.length_squared() > b[1].origin.length_squared())
	_grow(_late.size() - _late.bsearch_custom(300.0 * 300.0, func(a, b): return a[1].origin.length_squared() > b))
	# nodes that are never seen: whoever looks for the materials of the scene finds those of the trees here
	for v in Foliage.TREES.size():
		var t := MeshInstance3D.new()
		t.mesh = Foliage.tree(v)
		t.visible = false
		_twin(t, Foliage.tree_label())
		_scenery.add_child(t)


## Detailed trees as instances of the video server, each with its label twin. An instance for each tree: its own level of detail,
## and the renderer still draws equal ones together
func _grow(n: int) -> void:
	var place := get_world_3d().scenario
	var bark: RID = Foliage.tree_label()[0].get_rid()
	var leaf: RID = Foliage.tree_label()[1].get_rid()
	for i in mini(n, _late.size()):
		var x: Array = _late.pop_back()
		var mesh := Foliage.tree(x[0]).get_rid()
		for twin in 2:
			var t := RenderingServer.instance_create2(mesh, place)
			RenderingServer.instance_set_transform(t, x[1])
			if twin:
				RenderingServer.instance_set_layer_mask(t, Labeler.LAYER)
				RenderingServer.instance_geometry_set_cast_shadows_setting(t, RenderingServer.SHADOW_CASTING_SETTING_OFF)
				RenderingServer.instance_set_surface_override_material(t, 0, bark)
				RenderingServer.instance_set_surface_override_material(t, 1, leaf)
			_near_trees.append(t)
			_near_range(t)


func _near_range(t: RID) -> void:
	RenderingServer.instance_set_visible(t, _near_end > 1.0)
	RenderingServer.instance_geometry_set_visibility_range(t, 0.0, _near_end + 9.0, 0.0, 0.0, RenderingServer.VISIBILITY_RANGE_FADE_DISABLED)      # to the middle of the crown


## Label twin with materials of its own, because the trees move and have holes
func _twin(gi: GeometryInstance3D, m: Array) -> void:
	var t: GeometryInstance3D
	if gi is MultiMeshInstance3D:
		t = MultiMeshInstance3D.new()
		t.multimesh = gi.multimesh
		t.material_override = m[0]
	else:
		t = MeshInstance3D.new()
		t.mesh = gi.mesh
		for i in m.size():
			t.set_surface_override_material(i, m[i])
	t.layers = Labeler.LAYER
	t.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	t.set_meta("label_twin", true)
	gi.add_child(t)


## Kinds of grass in square cells, so that the far ones are skipped
func _grass() -> void:
	for c in _tufts.size():
		var b: PackedFloat32Array = _tufts[c]
		if b.is_empty():
			continue
		var g: Array = GRASS[_cells[c][0]]
		var mm := MultiMesh.new()
		mm.transform_format = MultiMesh.TRANSFORM_3D
		mm.mesh = Foliage.grass(g[0])
		mm.instance_count = b.size() / 12
		mm.buffer = b
		var mi := MultiMeshInstance3D.new()
		mi.multimesh = mm
		mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		_scenery.add_child(mi)
		_grass_mm.append([mi, mm.instance_count, g[1] * 0.75, Foliage.LAWN_SHARE if g[0] == "lawn" else 1.0])


## Transforms of one cell, in a worker thread
func _plant(c: int) -> void:
	var g: Array = GRASS[_cells[c][0]]
	var r := RandomNumberGenerator.new()
	r.seed = hash(_cells[c])
	var b := PackedFloat32Array()
	for i in g[2]:
		var x: float = (_cells[c][1] + r.randf()) * g[1]
		var z: float = (_cells[c][2] + r.randf()) * g[1]
		var s := r.randf_range(g[5], g[6])
		var a := r.randf() * TAU
		if r.randf() > lerpf(g[3], g[4], smoothstep(-0.3, 0.35, _meadow.get_noise_2d(x, z))) or not _grows(x, z):
			continue
		if g[0] == "nettle" and absf(x) < 80.0 or g[0] == "nettle" and absf(_big.get_noise_2d(x, -z) - WOODS_MIN - 0.01) > 0.035:      # at the edge of the woods
			continue
		b.append_array([cos(a) * s, 0.0, sin(a) * s, x, 0.0, s, 0.0, height_at(x, -z), -sin(a) * s, 0.0, cos(a) * s, z])
	_tufts[c] = b


## No grass on concrete, asphalt, in the ruts of the car and under the shed
func _grows(x: float, z: float) -> bool:
	if (absf(x) < 7.05 and absf(z) < 7.05) or absf(x + 60.0) < 6.05 and absf(z) < 130.1 or (absf(x + 40.0) < 2.1 and absf(z + 45.0) < 1.3):
		return false
	var q := Vector2(absf(x + 60.0) - 8.0, absf(z) - 120.0)
	var loop := absf(q.max(Vector2.ZERO).length() + minf(maxf(q.x, q.y), 0.0))
	return absf(loop - 0.78) > 0.2


## A scanned thing with its own pictures; solid, unless it is small
func _thing(file: String, name: String, x: float, z: float, yaw: float, size := 1.0, up := 0.0) -> MeshInstance3D:
	var mi := MeshInstance3D.new()
	mi.mesh = Foliage.meshes(file)[name]
	mi.transform = Transform3D(Basis(Vector3.UP, yaw).scaled(Vector3.ONE * size), Vector3(x, height_at(x, -z) + up, z))
	mi.visibility_range_end = 450.0
	_scenery.add_child(mi)
	for i in mi.mesh.get_surface_count():
		if mi.mesh.surface_get_material(i).resource_name == "wire":
			var net := _cut("plant_wire_a", Color(0.75, 0.76, 0.77), 0.55, 0.3)
			net.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA      # thin wires fade with the distance instead of breaking into dots
			mi.set_surface_override_material(i, net)
	Labeler.tag(mi, Labeler.OBSTACLE, 0)
	var b := mi.mesh.get_aabb()
	_body(mi, b.size * 0.94, b.get_center())
	return mi


## Leaves and nets out of a picture with holes
func _cut(picture: String, c: Color, rough: float, metal := 0.0) -> StandardMaterial3D:
	if not _looks.has(picture):
		var m := Kit.mat(c, rough, metal)
		m.albedo_texture = Foliage.tex(picture)
		m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA_SCISSOR
		m.alpha_scissor_threshold = 0.3
		m.cull_mode = BaseMaterial3D.CULL_DISABLED
		_looks[picture] = m
	return _looks[picture]


## What lies around: work things at the shed, a net fence behind the yard, boulders, stumps and willows at the woods
func _things() -> void:
	for t in [["generator", -36.9, -43.6, 0.3], ["toolbox", -37.0, -45.0, 1.1], ["barrel0", -42.6, -44.2, 0.4], ["barrel1", -43.3, -44.8, 2.0], ["barrel0", -42.7, -45.0, 3.1],
		["crate", -42.9, -46.4, 0.1], ["covered", -31.5, -45.5, 0.25], ["barrier", -51.0, -40.0, 1.57], ["barrier", -51.0, -38.3, 1.62], ["barrier", -51.1, -36.6, 1.5],
		["crate", 20.3, -14.5, 1.4], ["crate", 20.1, -13.2, 1.7], ["barrel1", 27.9, 10.9, 0.0], ["barrel0", 28.6, 11.3, 1.0]]:
		_thing("scan_yard", t[0], t[1], t[2], t[3])
	_thing("scan_yard", "crate", 20.2, -13.9, 1.5, 1.0, 0.46)
	for i in 12:
		_thing("scan_yard", "fence", 54.0, -12.0 + i * 1.9, PI / 2)
	var r := RandomNumberGenerator.new()
	r.seed = 21
	var bush := {}
	var n := 0
	for i in 24000:
		var x := r.randf_range(-320.0, 320.0)
		var z := r.randf_range(-320.0, 320.0)
		var w := _big.get_noise_2d(x, -z) - WOODS_MIN
		if absf(w) > 0.03 or (absf(x) < 78.0 and absf(z) < 150.0) or (absf(x + 60.0) < 24.0 and absf(z) < 180.0):
			continue
		n += 1
		if n % 40 == 0:
			_thing("scan_rocks", "stump" if r.randf() < 0.35 else "rock%d" % (r.randi() % 4), x, z, r.randf() * TAU, r.randf_range(0.6, 1.3))
			continue
		var key := Vector3i(r.randi() % 4, floori(x / 140.0), floori(z / 140.0))
		if not bush.has(key):
			bush[key] = []
		bush[key].append(Transform3D(Basis(Vector3.UP, r.randf() * TAU).scaled(Vector3.ONE * r.randf_range(1.0, 2.0)), Vector3(x, height_at(x, -z), z)))
	var leaf := _cut("plant_shrub_a", Color(0.50, 0.62, 0.40), 0.75)
	leaf.backlight_enabled = true
	leaf.backlight = Color(0.16, 0.20, 0.06)
	for k in bush:
		var mm := MultiMesh.new()
		mm.transform_format = MultiMesh.TRANSFORM_3D
		mm.mesh = Foliage.meshes("scan_shrubs")["shrub%d" % k.x]
		mm.instance_count = bush[k].size()
		for i in bush[k].size():
			mm.set_instance_transform(i, bush[k][i])
		var mi := MultiMeshInstance3D.new()
		mi.multimesh = mm
		mi.material_override = leaf
		mi.visibility_range_end = 200.0
		_scenery.add_child(mi)
		Labeler.tag(mi, Labeler.TREE, 0)


## Lights along the edges of the pad and of the runway
func _lights() -> void:
	var pad := []
	var run := []
	for i in 5:
		for s in [-1.0, 1.0]:
			pad.append(Transform3D(Basis(), Vector3(-7.3 + i * 3.65, 0, s * 7.3)))
			if i > 0 and i < 4:
				pad.append(Transform3D(Basis(), Vector3(s * 7.3, 0, -7.3 + i * 3.65)))
	for i in 11:
		for s in [-1.0, 1.0]:
			run.append(Transform3D(Basis(), Vector3(-60.0 + s * 6.5, 0, -130.0 + i * 26.0)))
	_many("light", pad + run, _steel(Color(0.50, 0.24, 0.02), 0.3))
	_many("lens", pad, _plain(Color(0.10, 0.85, 0.35), 0.15, 1.6))
	_many("lens", run, _plain(Color(1.0, 0.93, 0.80), 0.15, 1.2))


func _windsock(at: Vector3) -> void:
	at.y = height_at(at.x, -at.z)
	_part("world_props", "pole", _scenery, Transform3D(Basis(), at), _steel(Color(0.50, 0.045, 0.02), 0.35, 0.0, {"stripes": 2.0}))
	var head := Node3D.new()
	head.position = at
	_scenery.add_child(head)
	_part("world_props", "ring", head, Transform3D(), _steel(Color.WHITE, 0.3, 1.0))
	_sock = [head]
	var last := head
	for i in 6:
		var n := Node3D.new()
		n.position = Vector3(0.38, 5.88, 0) if i == 0 else Vector3(0.4, 0, 0)
		last.add_child(n)
		var m := _plain(Color(0.80, 0.16, 0.015) if i % 2 == 0 else Color(0.72, 0.71, 0.68), 0.85)
		m.cull_mode = BaseMaterial3D.CULL_DISABLED
		m.backlight_enabled = true
		m.backlight = m.albedo_color * 0.5
		_part("world_props", "sock%d" % i, n, Transform3D(), m)
		_sock.append(n)
		last = n


func _shed(at: Vector3) -> void:
	at.y = height_at(at.x, -at.z)
	var mi := _part("world_props", "shed", _scenery, Transform3D(Basis(), at), _steel(Color(0.36, 0.38, 0.37), 0.35, 0.0, {"seed": 2.0}))
	_part("world_props", "glass", mi, Transform3D(), _glass())
	_body(mi, Vector3(4.1, 2.7, 2.5), Vector3(0, 1.35, 0))
	var posts := []
	var wires := []
	for i in 15:
		var p := Vector3(at.x - 8.0 + i * 3.0, 0, at.z - 6.0)
		p.y = height_at(p.x, -p.z)
		posts.append(Transform3D(Basis(Vector3.UP, sin(i * 9.1) * 0.15).rotated(Vector3.RIGHT, sin(i * 5.3) * 0.04), p))
		if i < 14:
			wires.append(Transform3D(Basis(), p))
	_many("post", posts, _wood())
	_many("wire", wires, _steel(Color.WHITE, 0.6, 1.0))


func _process(dt: float) -> void:
	if _late:
		_grow(_late.size() if dt > 1.0 else 250)      # a long step: everything at once, datasets ask for it
	_clock += dt
	if _sock.is_empty():
		return
	var v: float = float(weather["wind"]) + 0.5 * _gust.length() + 0.9 + 0.5 * sin(_clock * 0.31)
	var a := deg_to_rad(weather["wind_dir"])
	var want := atan2(-cos(a), -sin(a)) + sin(_clock * 0.37) * 0.5 / (1.0 + v * 0.4) + sin(_clock * 1.9) * 0.05      # where it blows to
	_sock_yaw = lerp_angle(_sock_yaw, want, 1.0 - exp(-dt * (0.5 + v * 0.25)))
	_sock[0].rotation.y = _sock_yaw
	var drop := 1.45 / (1.0 + pow(v / 3.6, 2.4))                      # slope of the cloth, radians: limp to straight
	for i in range(1, _sock.size()):
		var k := i / 6.0
		var wave := sin(_clock * (2.2 + v * 0.55) - i * 0.95) * (0.03 + 0.012 * minf(v, 10.0)) * k
		_sock[i].rotation = Vector3(0, wave * 0.8, -drop * [0.42, 0.30, 0.16, 0.07, 0.03, 0.02][i - 1] + wave)


func _make_anchors() -> void:
	var box := _plain(Color(0.62, 0.63, 0.62), 0.42)
	var led := _plain(Color(0.1, 0.75, 1.0), 0.4, 6.0)
	for a in [[-18, -16, 2.0], [-18, 17, 5.0], [12, -28, 5.0], [12, 28, 2.0], [48, -18, 2.5], [48, 18, 5.5]]:
		var g := height_at(a[0], a[1])
		var top := Vector3(a[0], g + a[2], -a[1])
		anchors.append(top)
		var yaw := Basis(Vector3.UP, atan2(a[1], a[0]) + PI)            # the flat side looks at the pad
		_part("world_props", "tripod", _scenery, Transform3D(yaw, Vector3(a[0], g, -a[1])), box)
		_part("world_props", "mast", _scenery, Transform3D(Basis.from_scale(Vector3(1, a[2] - 0.9 - 0.06, 1)), Vector3(a[0], g + 0.88, -a[1])), box)
		var head := _part("world_props", "head", _scenery, Transform3D(yaw, top), box)
		_part("world_props", "led", head, Transform3D(), led)


func _make_targets() -> void:
	add_target("car", 1, [[-52, -120], [-52, 120], [-68, 120], [-68, -120]], 7.0)
	add_target("person", 0, [[8, 12], [18, 9], [17, -7], [9, -11]], 1.3)
	add_target("person", 1, [[-10, 9], [-14, -8], [-9, -12], [-5, 6]], 1.1)
	add_target("car", 5, [[-30, 30]], 0.0)


## A target that goes along a closed path of [east, north] points, corners rounded
func add_target(kind: String, variant: int, path: Array, speed: float) -> Node3D:
	var rig := Models.rig(kind, variant)
	var node: Node3D = rig if rig else Node3D.new()
	_scenery.add_child(node)
	if rig == null:
		var mi := MeshInstance3D.new()
		mi.mesh = Models.make(kind, variant)
		node.add_child(mi)
		var inst := Labeler.new_instance(Models.class_of(kind), node)
		node.set_meta("inst", inst)
		Labeler.tag(mi, Models.class_of(kind), inst)
	var c := _rounded(path, 6.0 if kind == "car" else 0.9)
	targets.append({"node": node, "kind": kind, "path": path, "speed": speed, "s": c.get_baked_length() * fmod(targets.size() * 0.618, 1.0), "curve": c, "rig": rig, "steer": 0.0})
	_place(targets[-1])
	return node


static func _rounded(path: Array, radius: float) -> Curve2D:
	var c := Curve2D.new()
	c.bake_interval = 0.1
	var n := path.size()
	for i in n + 1 if n > 1 else 1:
		var p := Vector2(path[i % n][0], path[i % n][1])
		if n < 3:
			c.add_point(p)
			continue
		var a := Vector2(path[(i + n - 1) % n][0], path[(i + n - 1) % n][1]) - p
		var b := Vector2(path[(i + 1) % n][0], path[(i + 1) % n][1]) - p
		var ra := a.normalized() * minf(radius, a.length() * 0.45)
		var rb := b.normalized() * minf(radius, b.length() * 0.45)
		if i > 0:
			c.add_point(p + ra, Vector2.ZERO, -ra * 0.56)
		c.add_point(p + rb, -rb * 0.56, Vector2.ZERO)
	return c


func _place(t: Dictionary) -> void:
	var node: Node3D = t["node"]
	var c: Curve2D = t["curve"]
	var l := c.get_baked_length()
	var pos := c.get_point_position(0)
	var dir := Vector2(1, 0)
	if l > 0.1:
		var s := fposmod(t["s"], l)
		pos = c.sample_baked(s)
		var half := 1.3 if t["kind"] == "car" else 0.25            # like the two axles: the turn starts and ends smoothly
		var ahead := c.sample_baked(fposmod(s + half, l))
		dir = ahead - c.sample_baked(fposmod(s - half, l))
		var far := c.sample_baked(fposmod(s + half * 2.0, l)) - pos
		t["steer"] = clampf(dir.angle_to(far) * 2.2, -1.0, 1.0)
	node.position = Vector3(pos.x, height_at(pos.x, pos.y), -pos.y)
	node.rotation.y = atan2(dir.y, dir.x)


func move_targets(dt: float) -> void:
	for t in targets:
		if t.has("bird"):
			_fly(t, dt)
			continue
		if t["speed"] > 0.0:
			t["s"] += t["speed"] * dt
			_place(t)
		if t["rig"] and t["node"].visible:
			t["rig"].animate({"speed": t["speed"], "steer": t["steer"]}, dt)


## A loose flock above the range, labelled BIRD: wide circles whose centre, size and height drift. Not called by itself.
func add_birds(n: int, seed: int) -> Array[Node3D]:
	var r := RandomNumberGenerator.new()
	r.seed = seed
	var out: Array[Node3D] = []
	var kind := r.randi() % 4
	var home := Vector3(r.randf_range(-60, 60), r.randf_range(22, 45), r.randf_range(-60, 60))
	for i in n:
		var rig := Models.rig("bird", kind)
		if rig == null:
			return out
		_scenery.add_child(rig)
		var speed := r.randf_range(8.5, 12.0)
		targets.append({"node": rig, "kind": "bird", "path": [], "speed": speed, "s": r.randf() * 100.0, "rig": rig, "steer": 0.0, "bank": 0.0,
			"bird": [home + Vector3(r.randfn(0, 14), r.randfn(0, 4), r.randfn(0, 14)), r.randf_range(18, 42), 1.0 if r.randf() < 0.8 else -1.0, r.randf() * TAU]})
		_fly(targets[-1], 0.0)
		out.append(rig)
	return out


func _bird_at(b: Array, t: float, speed: float) -> Vector3:
	var a: float = b[3] + b[2] * (t * speed / b[1] + 0.5 * sin(t * 0.11 + b[3]))
	var r: float = b[1] * (1.0 + 0.28 * sin(t * 0.17 + b[3] * 2.0))
	var c: Vector3 = b[0] + Vector3(sin(t * 0.021 + b[3] * 0.1) * 45.0, sin(t * 0.13 + b[3] * 3.0) * 5.0 + sin(t * 0.43 + b[3]) * 0.9, cos(t * 0.027) * 45.0)
	return c + Vector3(cos(a) * r, 0.0, sin(a) * r)


func _fly(t: Dictionary, dt: float) -> void:
	t["s"] += dt
	var b: Array = t["bird"]
	var p := _bird_at(b, t["s"], t["speed"])
	var q := _bird_at(b, t["s"] + 0.1, t["speed"])
	var q2 := _bird_at(b, t["s"] + 0.2, t["speed"])
	var v := (q - p) * 10.0
	var turn := Vector2(v.x, v.z).angle_to(Vector2(q2.x - q.x, q2.z - q.z)) * 10.0        # radians per second, + to the right
	p.y = maxf(p.y, height_at(p.x, -p.z) + 6.0)
	var node: Node3D = t["node"]
	node.position = p
	node.rotation = Vector3(0, atan2(-v.z, v.x), 0)
	t["rig"].animate({"speed": v.length(), "climb": v.y, "bank": atan(v.length() * turn / 9.81)}, dt)
