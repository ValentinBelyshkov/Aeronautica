## Ground of the test range: a flat field in the middle and hills around it.
class_name Terrain
extends Node3D

const POINTS := 257                    # height samples along a side
const PARTS := 4                       # meshes along a side, so that the ones out of sight are skipped
const FIELD := Vector2(130, 260)       # half size of the flat field, east and north
const RAMP := 420.0                    # metres from the field to full height of the hills

var synthetic := true
var ground := ShaderMaterial.new()
var size_m := 0.0
var step := 0.0                        # metres between samples
var h := PackedFloat32Array()          # rows from north to south, west to east in a row


func make(size: float, relief: float, seed_: int) -> void:
	size_m = size
	step = size / (POINTS - 1)
	var noise := FastNoiseLite.new()
	noise.seed = seed_
	noise.fractal_octaves = 4
	noise.frequency = 1.0 / 600.0
	h.resize(POINTS * POINTS)
	var lowest := 0.0
	for i in h.size():
		var p := _sample(i)
		var out := maxf(absf(p.x) - FIELD.x, absf(p.y) - FIELD.y)
		h[i] = (noise.get_noise_2d(p.x, p.y) + 0.25) * relief * smoothstep(0.0, RAMP, out)
		lowest = minf(lowest, h[i])
	ground.shader = load("res://shaders/procedural_ground.gdshader")
	for part in PARTS * PARTS:
		_mesh(part % PARTS, part / PARTS)
	_body()
	_horizon(lowest - 2.0)


## East and north of a sample.
func _sample(i: int) -> Vector2:
	return Vector2((i % POINTS) * step - size_m * 0.5, size_m * 0.5 - (i / POINTS) * step)


## Ground height, metres. Outside the range it is the height of the nearest edge.
func height_at(east: float, north: float) -> float:
	if h.is_empty():
		return 0.0
	var last := POINTS - 1.001
	var x := clampf((east + size_m * 0.5) / step, 0.0, last)
	var y := clampf((size_m * 0.5 - north) / step, 0.0, last)
	var i := int(y) * POINTS + int(x)
	var north_side := lerpf(h[i], h[i + 1], fmod(x, 1.0))
	var south_side := lerpf(h[i + POINTS], h[i + POINTS + 1], fmod(x, 1.0))
	return lerpf(north_side, south_side, fmod(y, 1.0))


func _normal(col: int, row: int) -> Vector3:
	var west := h[row * POINTS + maxi(col - 1, 0)]
	var east := h[row * POINTS + mini(col + 1, POINTS - 1)]
	var north := h[maxi(row - 1, 0) * POINTS + col]
	var south := h[mini(row + 1, POINTS - 1) * POINTS + col]
	return Vector3(west - east, 2.0 * step, north - south).normalized()


func _mesh(px: int, py: int) -> void:
	var cells := (POINTS - 1) / PARTS
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	for row in range(py * cells, (py + 1) * cells + 1):
		for col in range(px * cells, (px + 1) * cells + 1):
			var i := row * POINTS + col
			var p := _sample(i)
			st.set_normal(_normal(col, row))
			st.add_vertex(Frames.enu(p.x, p.y, h[i]))
	var w := cells + 1
	for q in cells * cells:
		var a := q / cells * w + q % cells
		for v in [a, a + 1, a + w, a + 1, a + w + 1, a + w]:
			st.add_index(v)
	var mi := MeshInstance3D.new()
	mi.mesh = st.commit()
	mi.material_override = ground
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(mi)
	Labeler.tag(mi, Labeler.TERRAIN, 0)


## For lidar, UWB line of sight, radio shadow and contacts in Jolt.
func _body() -> void:
	var map := HeightMapShape3D.new()
	map.map_width = POINTS
	map.map_depth = POINTS
	map.map_data = h
	var shape := CollisionShape3D.new()
	shape.shape = map
	shape.scale = Vector3(step, 1.0, step)
	var body := StaticBody3D.new()
	body.collision_layer = 1
	body.add_child(shape)
	add_child(body)


## Plain ground up to the horizon.
func _horizon(y: float) -> void:
	var mat := StandardMaterial3D.new()
	mat.albedo_color = Color(0.30, 0.34, 0.24)
	mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	var plane := PlaneMesh.new()
	plane.size = Vector2.ONE * 60000.0
	plane.material = mat
	var mi := MeshInstance3D.new()
	mi.mesh = plane
	mi.position.y = y
	add_child(mi)
