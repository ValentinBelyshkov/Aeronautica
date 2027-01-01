## Detailed cars and rover. Meshes come from art/ground_*.py (or any other file with a name map), the motion is here.
extends RefCounted

const TINTS := [Color(0.86, 0.87, 0.87), Color(0.10, 0.105, 0.11), Color(0.93, 0.40, 0.05), Color(0.10, 0.27, 0.55), Color(0.33, 0.36, 0.26)]
const PAINTS := [Color(0.84, 0.85, 0.85), Color(0.06, 0.063, 0.07), Color(0.52, 0.03, 0.04), Color(0.08, 0.20, 0.42), Color(0.42, 0.44, 0.45), Color(0.80, 0.78, 0.70)]

static var _mats := {}
static var _parts := {}


static func make_rig(kind: String, variant: int, _build: Build) -> ModelRig:
	var r: ModelRig = Rover.new() if kind == "rover" else (Car.new() if kind == "car" else null)
	if r and not r.setup(variant):
		r.free()
		return null
	return r


## name -> [mesh, rest transform] of all parts in a glb; the scene is opened once
static func parts(file: String) -> Dictionary:
	if not _parts.has(file):
		var d := {}
		var sc := ModelRig.load_glb(file)
		if sc:
			for m in sc.find_children("*", "MeshInstance3D", true, false):
				var t: Transform3D = m.transform
				var p: Node = m.get_parent()
				while p != sc and p is Node3D:
					t = p.transform * t
					p = p.get_parent()
				d[String(m.name)] = [m.mesh, t]
			sc.free()
		for n in d.keys():
			if d.has(n + "_far"):
				d[n][0] = with_far(d[n][0], d[n + "_far"][0], 0.022)
			elif n in ["inner", "hub"]:
				d[n][0] = with_far(d[n][0], null, 0.04)
		_parts[file] = d
	return _parts[file]


## The automatic LODs cannot get rid of many small parts. Here the last level is a separate light mesh (null: nothing at all),
## used as soon as `err` metres are less than a pixel, so it follows the zoom of the camera too
static func with_far(m: ArrayMesh, far: ArrayMesh, err: float) -> ArrayMesh:
	var out := ArrayMesh.new()
	for i in m.get_surface_count():
		var a := m.surface_get_arrays(i)
		var mt := m.surface_get_material(i)
		var n: int = a[Mesh.ARRAY_VERTEX].size()
		var lods := {}
		for l in RenderingServer.mesh_get_surface(m.get_rid(), i).get("lods", []):
			if l["edge_length"] < err * 0.6:
				var b: PackedByteArray = l["index_data"]
				var ix := PackedInt32Array()
				if n > 65536:
					ix = b.to_int32_array()
				else:
					ix.resize(b.size() / 2)
					for k in ix.size():
						ix[k] = b.decode_u16(k * 2)
				lods[l["edge_length"]] = ix
		var last := PackedInt32Array([0, 0, 0])
		for j in far.get_surface_count() if far else 0:
			if far.surface_get_material(j).resource_name == mt.resource_name:
				var f := far.surface_get_arrays(j)
				for k in Mesh.ARRAY_INDEX:
					if a[k] != null:
						a[k].append_array(f[k])
				last = PackedInt32Array(Array(f[Mesh.ARRAY_INDEX]).map(func(q): return q + n))
		lods[err] = last
		out.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, a, [], lods, Mesh.ARRAY_FLAG_COMPRESS_ATTRIBUTES)
		out.surface_set_material(i, mt)
	return out


## Powder coat of the rover: the atlas gives dust, chips and roughness, its blue channel says how much colour is left
const COAT := "shader_type spatial;
render_mode diffuse_burley, specular_schlick_ggx;
uniform sampler2D base : source_color, filter_linear_mipmap_anisotropic;
uniform sampler2D orm : hint_default_white, filter_linear_mipmap_anisotropic;
uniform sampler2D bumps : hint_normal, filter_linear_mipmap_anisotropic;
uniform vec3 tint : source_color = vec3(1.0);
void fragment() {
	vec3 o = texture(orm, UV).rgb;
	vec3 c = texture(base, UV).rgb;
	ALBEDO = mix(c, tint * clamp(c * 1.35, 0.0, 1.2), smoothstep(0.1, 0.95, o.b));
	AO = o.r; ROUGHNESS = o.g; METALLIC = 0.0;
	CLEARCOAT = 0.35 * o.b; CLEARCOAT_ROUGHNESS = 0.18;
	NORMAL_MAP = texture(bumps, UV).rgb;
}"


static func coat(variant: int, from: BaseMaterial3D) -> Material:
	var key := "coat%d" % (variant % TINTS.size())
	if not _mats.has(key):
		if not _mats.has("coat_sh"):
			var sh := Shader.new()
			sh.code = COAT
			_mats["coat_sh"] = sh
		var m := ShaderMaterial.new()
		m.shader = _mats["coat_sh"]
		m.set_shader_parameter("base", from.albedo_texture)
		m.set_shader_parameter("orm", from.ao_texture)
		m.set_shader_parameter("bumps", from.normal_texture)
		m.set_shader_parameter("tint", TINTS[(variant + 2) % TINTS.size()])
		_mats[key] = m
	return _mats[key]


## Mass on a spring: x is the deflection, u the push
class Spring:
	var x := 0.0
	var v := 0.0
	var w := 10.0                        # rad/s
	var z := 0.35                        # damping

	func _init(freq: float, damp: float) -> void:
		w = TAU * freq
		z = damp

	func step(u: float, dt: float) -> float:
		dt = minf(dt, 0.05)
		v += (w * w * (u - x) - 2.0 * z * w * v) * dt
		x += v * dt
		return x


# ---------- rover: axes inside `wrap` are X forward, Y up, Z right
class Rover extends ModelRig:
	const WX := 0.26
	const WY := 0.19
	const WZ := -0.045
	const WR := 0.092
	const STEER := 0.5                   # rad at full stick, as in Airframe
	var wrap := Node3D.new()
	var body: Node3D
	var head: Node3D
	var whip: Node3D
	var led: MeshInstance3D
	var led_on: StandardMaterial3D
	var led_off: StandardMaterial3D
	var corners := []
	var roll_a := [0.0, 0.0, 0.0, 0.0]
	var bump := [0.0, 0.0, 0.0, 0.0]
	var steer := 0.0
	var dist := 0.0
	var t := 0.0
	var v0 := 0.0
	var acc := 0.0
	var pitch := Spring.new(3.2, 0.3)
	var lean := Spring.new(3.0, 0.3)
	var heave := Spring.new(3.6, 0.35)
	var sway_x := Spring.new(2.3, 0.07)
	var sway_z := Spring.new(2.5, 0.07)
	var _p: Dictionary

	func _part(n: String, to: Node3D) -> MeshInstance3D:
		var m := MeshInstance3D.new()
		m.name = n
		m.mesh = _p[n][0]
		to.add_child(m)
		return m

	func setup(v: int) -> bool:
		var g: GDScript = load("res://world/models_ground.gd")
		_p = g.parts("ground_rover")
		if not _p.has("chassis"):
			return false
		wrap.rotation.x = PI / 2.0
		add_child(wrap)
		body = _part("chassis", wrap)
		for i in body.mesh.get_surface_count():
			var mt: BaseMaterial3D = body.mesh.surface_get_material(i)
			if mt.resource_name == "paint":
				body.set_surface_override_material(i, g.coat(v, mt))
		head = _part("lidar", body)
		head.position = _p["lidar"][1].origin
		whip = _part("antenna", body)
		whip.position = _p["antenna"][1].origin
		led = _part("led", body)
		led.position = _p["led"][1].origin
		led_off = StandardMaterial3D.new()
		led_off.albedo_color = Color(0.03, 0.16, 0.06)
		led_off.roughness = 0.25
		led_on = led_off.duplicate()
		led_on.emission_enabled = true
		led_on.emission = Color(0.1, 1.0, 0.3)
		led_on.emission_energy_multiplier = 3.5
		led.material_override = led_off
		for i in 4:
			var c := {"e": 1.0 if i < 2 else -1.0, "s": -1.0 if i % 2 == 0 else 1.0}      # front left, front right, rear left, rear right
			for n in ["arm_lower", "arm_upper", "knuckle", "wheel", "shock_low", "shock_top", "coil", "shaft", "rod"]:
				c[n] = _part(n, wrap)
			corners.append(c)
		_apply()
		return true

	## Node at a, its local axis `ax` (0 X, 1 Y, 2 -Z) stretched towards b
	func _link(n: Node3D, a: Vector3, b: Vector3, along_y: bool, k: float, m: Basis) -> void:
		var d := (b - a).normalized()
		var x := (Vector3(1, 0, 0) - d * d.x).normalized()
		var bs := Basis(x, d, x.cross(d)) if along_y else Basis(x, d.cross(x) * -1.0, -d)
		n.transform = Transform3D(bs * Basis.from_scale(Vector3(1, k, 1) if along_y else Vector3(1, 1, k)) * m, a)

	func _apply() -> void:
		var tilt := Basis(Vector3(0, 0, 1), pitch.x) * Basis(Vector3(1, 0, 0), lean.x)
		body.transform = Transform3D(tilt, Vector3(0, heave.x, 0))
		var th := steer * STEER
		for i in 4:
			var c: Dictionary = corners[i]
			var e: float = c["e"]
			var s: float = c["s"]
			var mir := Basis.from_scale(Vector3(e, 1, -s))      # the kit part is the front left one
			var hub := Vector3(e * WX, WZ + bump[i], s * 0.148)
			var a := 0.0
			if i < 2 and absf(th) > 0.001:                       # both front wheels point at one turning centre
				var r := 2.0 * WX / tan(th)
				a = -atan(2.0 * WX / (r - s * WY))
			var turn := Basis(Vector3(0, 1, 0), a)
			var axle := hub + turn * Vector3(0, 0, s * 0.042)
			c["knuckle"].transform = Transform3D(turn * mir, hub)
			c["wheel"].transform = Transform3D(turn * Basis(Vector3(0, 0, 1), -roll_a[i]) * mir, axle)
			var lo := body.transform * Vector3(e * WX, -0.077, s * 0.070)
			var up := body.transform * Vector3(e * WX, -0.016, s * 0.075)
			for q in [["arm_lower", lo, hub + Vector3(0, -0.033, 0)], ["arm_upper", up, hub + Vector3(0, 0.031, 0)]]:
				var d: Vector3 = q[2] - q[1]
				c[q[0]].transform = Transform3D(Basis(Vector3(1, 0, 0), -s * atan2(d.y, absf(d.z))) * mir, q[1])
			var foot: Vector3 = c["arm_lower"].transform * Vector3(-0.019, 0.0085, -0.022)
			var eye := body.transform * Vector3(e * (WX - 0.019), 0.0685, s * 0.0785)
			var ln := foot.distance_to(eye)
			_link(c["shock_low"], foot, eye, true, 1.0, Basis())
			c["shock_top"].transform = Transform3D(c["shock_low"].transform.basis, eye)
			_link(c["coil"], foot.lerp(eye, 0.0152 / ln), eye, true, (ln - 0.0377) / 0.104, Basis())
			var inner := body.transform * Vector3(e * WX, WZ, s * 0.058)
			_link(c["shaft"], inner, axle - turn * Vector3(0, 0, s * 0.030), false, inner.distance_to(axle) - 0.030, Basis())
			var tie: Vector3 = c["knuckle"].transform * Vector3(-0.032, 0.0015, -0.002)
			var rack := body.transform * Vector3(e * (WX - 0.034), WZ + 0.004, s * 0.050)
			_link(c["rod"], rack, tie, true, rack.distance_to(tie), Basis())
		whip.basis = Basis(Vector3(0, 0, 1), sway_z.x) * Basis(Vector3(1, 0, 0), sway_x.x)

	func animate(s: Dictionary, dt: float) -> void:
		if dt <= 0.0:
			return
		var v: float = s.get("speed", 0.0)
		t += dt
		dist += absf(v) * dt
		steer = lerpf(steer, clampf(s.get("steer", 0.0), -1.0, 1.0), 1.0 - exp(-dt * 14.0))
		acc = lerpf(acc, clampf((v - v0) / dt, -8.0, 8.0), 1.0 - exp(-dt * 12.0))
		v0 = v
		var k := tan(steer * STEER) / (2.0 * WX)                  # curvature
		var rough := 0.0035 * clampf(absf(v) / 1.5, 0.0, 1.0)
		for i in 4:
			var c: Dictionary = corners[i]
			roll_a[i] = fposmod(roll_a[i] + v * (1.0 - k * WY * c["s"]) / WR * dt, TAU)
			var x: float = dist + c["e"] * WX + c["s"] * 3.7
			bump[i] = rough * (sin(x * 9.1) * 0.5 + sin(x * 23.7 + 1.3) * 0.35 + sin(x * 41.0) * 0.15)
		var side := clampf(v * v * k, -5.0, 5.0)
		pitch.step(acc * 0.006 + (bump[0] + bump[1] - bump[2] - bump[3]) * 0.7, dt)
		lean.step(-side * 0.008 + (bump[0] + bump[2] - bump[1] - bump[3]) * 0.8, dt)
		heave.step((bump[0] + bump[1] + bump[2] + bump[3]) * 0.2, dt)
		sway_z.step(acc * 0.035 + bump[0] * 14.0, dt)
		sway_x.step(side * 0.03 + bump[1] * 14.0, dt)
		head.rotate_y(-TAU * 5.0 * dt)
		var on: bool = fmod(t, 1.0) < (0.8 if s.get("armed", false) else 0.12)
		led.material_override = led_on if on else led_off
		_apply()

	func pose(rng: RandomNumberGenerator) -> void:
		steer = rng.randf_range(-1.0, 1.0) * rng.randf()
		for i in 4:
			roll_a[i] = rng.randf() * TAU
			bump[i] = rng.randf_range(-0.004, 0.004)
		pitch.x = rng.randf_range(-0.03, 0.03)
		lean.x = rng.randf_range(-0.03, 0.03)
		heave.x = rng.randf_range(-0.003, 0.003)
		sway_x.x = rng.randf_range(-0.10, 0.10)
		sway_z.x = rng.randf_range(-0.10, 0.10)
		head.rotation.y = rng.randf() * TAU
		led.material_override = led_on if rng.randf() < 0.7 else led_off
		_apply()


# ---------- cars: X forward, Y up, Z right, wheels on y = 0
class Car extends ModelRig:
	## What a car file must have. Another mesh fits in by its own line: names of the parts in the glb.
	## wheels: one mesh used four times (left one, axle along Z through its origin), or four names in the order FL FR RL RR
	const MAPS := [
		{"file": "ground_sedan", "body": ["body"], "inner": ["inner"], "brake": ["brake"], "parts": "ground_parts", "wheels": ["wheel_sedan"], "hub": "hub", "paint": "paint", "radius": 0.33, "track": 0.775, "front": 1.38, "rear": -1.35, "sag": 1.0},
		{"file": "ground_suv", "body": ["body"], "inner": ["inner"], "brake": ["brake"], "parts": "ground_parts", "wheels": ["wheel_suv"], "hub": "hub", "paint": "paint", "radius": 0.35, "track": 0.785, "front": 1.38, "rear": -1.35, "sag": 1.25},
		{"file": "ground_van", "body": ["body"], "inner": ["inner"], "brake": ["brake"], "parts": "ground_parts", "wheels": ["wheel_van"], "hub": "hub", "paint": "paint", "radius": 0.33, "track": 0.79, "front": 1.38, "rear": -1.35, "sag": 1.35}]
	const MAX_STEER := 0.6
	var map: Dictionary
	var body := Node3D.new()
	var knuckles: Array[Node3D] = []
	var wheels: Array[Node3D] = []
	var brakes: Array[MeshInstance3D] = []
	var lit := false
	var roll_a := 0.0
	var steer := 0.0
	var pitch := Spring.new(1.5, 0.32)
	var lean := Spring.new(1.4, 0.32)
	var acc := 0.0
	var v0 := -1.0
	var yaw0 := 0.0
	var hold := 0.0

	func setup(v: int) -> bool:
		map = MAPS[v % 3]
		var g: GDScript = load("res://world/models_ground.gd")
		var p: Dictionary = g.parts(map["file"])
		var q: Dictionary = g.parts(map["parts"]) if map.has("parts") else p
		if p.is_empty() or q.is_empty():
			return false
		add_child(body)
		for n in map["body"] + map.get("inner", []) + map["brake"]:
			var m := _put(p, n, body)
			m.transform = p[n][1]
			if n in map["brake"]:
				brakes.append(m)
			if p.has(n + "_far"):
				_caster(p, n + "_far", body, m, func(mt): return g.car_mat(mt, v, map["paint"], q))
			if not n in map["body"]:                     # cabin, lamp bowls, underbody parts: inside the outline of the body
				m.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
			if n in map.get("inner", []):
				m.set_meta("no_label", true)
			for i in m.mesh.get_surface_count():
				var mt := m.mesh.surface_get_material(i)
				m.set_surface_override_material(i, g.car_mat(mt, v, map["paint"], q))
		for i in 4:
			var k := Node3D.new()
			k.position = Vector3(map["front"] if i < 2 else map["rear"], map["radius"], map["track"] * (-1.0 if i % 2 == 0 else 1.0))
			add_child(k)
			knuckles.append(k)
			var four: bool = map["wheels"].size() == 4
			var turn := Basis() if i % 2 == 0 or four else Basis(Vector3(0, 1, 0), PI)
			var spin := Node3D.new()
			k.add_child(spin)
			var w := _put(q, map["wheels"][i if four else 0], spin)
			w.basis = q[String(w.name)][1].basis if four else turn
			if four:
				k.position = q[String(w.name)][1] * w.mesh.get_aabb().get_center()
				w.position = -(w.basis * w.mesh.get_aabb().get_center())
			wheels.append(spin)
			if q.has(String(w.name) + "_far"):
				_caster(q, String(w.name) + "_far", spin, w, func(mt): return g.car_mat(mt, v, map["paint"], q, true))
			var ms := [w]
			if map.has("hub"):
				var h := _put(q, map["hub"], k)
				h.basis = turn
				h.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
				ms.append(h)
			for m in ms:
				for j in m.mesh.get_surface_count():
					m.set_surface_override_material(j, g.car_mat(m.mesh.surface_get_material(j), v, map["paint"], q, true))
		_light(false)
		return true

	func _put(p: Dictionary, n: String, to: Node3D) -> MeshInstance3D:
		var m := MeshInstance3D.new()
		m.name = n
		m.mesh = p[n][0]
		to.add_child(m)
		return m

	## The light mesh throws the shadow for the detailed one: four shadow cascades draw everything again
	func _caster(p: Dictionary, n: String, to: Node3D, instead: MeshInstance3D, mat: Callable) -> void:
		var m := _put(p, n, to)
		m.transform = instead.transform
		m.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_SHADOWS_ONLY
		m.set_meta("no_label", true)
		for i in m.mesh.get_surface_count():
			m.set_surface_override_material(i, mat.call(m.mesh.surface_get_material(i)))
		instead.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF

	func _light(on: bool) -> void:
		lit = on
		var g: GDScript = load("res://world/models_ground.gd")
		for b in brakes:
			b.material_override = g.brake_mat(on)

	func _apply() -> void:
		body.transform = Transform3D(Basis(Vector3(0, 0, 1), pitch.x) * Basis(Vector3(1, 0, 0), lean.x), Vector3(0, -absf(pitch.x) * 0.15, 0))
		var base: float = map["front"] - map["rear"]
		for i in 4:
			if i < 2:
				var side := -1.0 if i == 0 else 1.0
				var a := 0.0
				if absf(steer) > 0.0005:
					a = -atan(base / (base / tan(steer) - side * map["track"]))
				knuckles[i].rotation.y = a
			wheels[i].rotation.z = -roll_a

	func animate(s: Dictionary, dt: float) -> void:
		if dt <= 0.0:
			return
		var v: float = s.get("speed", 0.0)
		var yaw := global_rotation.y if is_inside_tree() else 0.0
		if v0 < 0.0:
			v0 = v
			yaw0 = yaw
		var rate := clampf(-angle_difference(yaw0, yaw) / dt, -2.5, 2.5)          # + is to the right
		yaw0 = yaw
		# the wheels follow the real turn of the body, s.steer is not needed
		var want: float = clampf(atan(rate * (map["front"] - map["rear"]) / maxf(absf(v), 1.0)), -MAX_STEER, MAX_STEER)
		steer = lerpf(steer, want, 1.0 - exp(-dt * 7.0))
		acc = lerpf(acc, clampf((v - v0) / dt, -9.0, 6.0), 1.0 - exp(-dt * 8.0))
		v0 = v
		roll_a = fposmod(roll_a + v / map["radius"] * dt, TAU)
		pitch.step(acc * 0.0045 * map["sag"], dt)
		lean.step(clampf(v * v * tan(steer) / (map["front"] - map["rear"]), -7.0, 7.0) * -0.0065 * map["sag"], dt)
		hold = 0.25 if acc < -0.6 else maxf(hold - dt, 0.0)
		if (hold > 0.0) != lit:
			_light(hold > 0.0)
		_apply()

	func pose(rng: RandomNumberGenerator) -> void:
		roll_a = rng.randf() * TAU
		steer = rng.randf_range(-MAX_STEER, MAX_STEER) * rng.randf()
		pitch.x = rng.randf_range(-0.022, 0.018)
		lean.x = rng.randf_range(-0.03, 0.03)
		_light(rng.randf() < 0.3)
		_apply()


static func brake_mat(on: bool) -> Material:
	var key := "brake%s" % on
	if not _mats.has(key):
		var m := StandardMaterial3D.new()
		m.albedo_color = Color(0.35, 0.01, 0.01)
		m.roughness = 0.25
		m.emission_enabled = on
		m.emission = Color(1.0, 0.03, 0.02)
		m.emission_energy_multiplier = 6.0
		_mats[key] = m
	return _mats[key]


const NOISE := "
uniform sampler2D grime : hint_default_white, filter_linear_mipmap, repeat_enable;
uniform vec3 dust_col : source_color = vec3(0.56, 0.50, 0.42);
varying vec3 op;
varying vec3 on;
vec3 tri(float s) {
	vec3 w = pow(abs(on), vec3(4.0)); w /= w.x + w.y + w.z;
	return texture(grime, op.zy * s).rgb * w.x + texture(grime, op.xz * s).rgb * w.y + texture(grime, op.xy * s).rgb * w.z;
}
// road dust: a soft gradient up from the sills, thrown up behind the wheels and on the tail, a thin film on top
uniform vec2 axles = vec2(1.38, -1.35);
float dirt(vec3 b) {
	float sill = smoothstep(0.66, 0.14, op.y);
	vec2 q = (vec2(op.x) - axles + 0.50) / 0.24;
	float spray = (exp(-q.x * q.x) + exp(-q.y * q.y)) * smoothstep(0.85, 0.25, op.y);
	float tail = smoothstep(-1.80, -2.20, op.x) * smoothstep(1.10, 0.35, op.y);
	return (1.0 - (1.0 - 0.50 * sill * sill) * (1.0 - 0.22 * spray) * (1.0 - 0.20 * tail) * (1.0 - 0.04 * max(on.y, 0.0))) * (0.92 + 0.16 * b.g);
}
void vertex() { op = VERTEX; on = NORMAL; }
"

## Two-layer car paint: metallic base, clear coat with orange peel, dust on top. The back side is the dark lining of the cabin
const PAINT := "shader_type spatial;
render_mode cull_disabled, specular_schlick_ggx;
uniform vec3 tint : source_color = vec3(0.6);
uniform float flake = 0.5;
%s
void fragment() {
	if (!FRONT_FACING) { ALBEDO = vec3(0.022, 0.022, 0.024); ROUGHNESS = 0.95; }
	else {
		vec3 b = tri(5.0); vec3 f = tri(23.0);
		float d = dirt(b);
		float near = smoothstep(6.0, 1.0, -VERTEX.z);
		NORMAL = normalize(NORMAL + (b - 0.5) * 0.004 + (f - 0.5) * 0.010 * near);
		ALBEDO = mix(tint * (1.0 + flake * 0.35 * (f.g - 0.5) * near), dust_col * (0.90 + 0.15 * b.g), d * 0.85);
		METALLIC = flake * (1.0 - d);
		ROUGHNESS = mix(0.38, 0.95, d);
		CLEARCOAT = 1.0 - d; CLEARCOAT_ROUGHNESS = 0.03 + 0.6 * d;
	}
}"

## Everything that is not paint: colour in the vertices, roughness and metal in the second UV set, tyre relief in the atlas
const TRIM := "shader_type spatial;
render_mode cull_disabled, specular_schlick_ggx;
uniform sampler2D atlas : source_color, filter_linear_mipmap_anisotropic;
uniform sampler2D relief : hint_normal, filter_linear_mipmap_anisotropic;
uniform float wheel = 0.0;
%s
void fragment() {
	vec3 b = tri(5.0);
	float tyre = step(UV.y, 0.885);
	float d = mix(dirt(b), mix(0.16 - 0.08 * UV2.y, 0.20 + 0.22 * smoothstep(0.26, 0.335, length(op.xy)), tyre) * (0.9 + 0.2 * b.g), wheel) * COLOR.a;
	ALBEDO = mix(COLOR.rgb * texture(atlas, UV).rgb * mix(1.0, 1.35, tyre), dust_col * (0.75 + 0.15 * b.g), clamp(d, 0.0, 0.9) * mix(0.8, 0.55, tyre));
	NORMAL_MAP = texture(relief, UV).rgb; NORMAL_MAP_DEPTH = 1.6 * tyre;
	METALLIC = UV2.y * (1.0 - d);
	ROUGHNESS = clamp(mix(UV2.x * (0.94 + 0.12 * b.g), 0.95, d), 0.03, 1.0);
	if (!FRONT_FACING) { ALBEDO = vec3(0.01); ROUGHNESS = 1.0; METALLIC = 0.0; }      // seen from the cabin: gap walls let no daylight in
	SPECULAR = (FRONT_FACING ? 0.5 : 0.0) * (1.0 - smoothstep(0.96, 0.99, UV2.x));          // the bottom of a gap stays black
}"

## Glass: reflects more at a shallow angle, and there it also hides more of what is behind
const GLASS := "shader_type spatial;
render_mode cull_back, specular_schlick_ggx, depth_draw_opaque;
uniform vec3 tint : source_color = vec3(0.02, 0.03, 0.03);
uniform float cover = 0.4;
uniform float film = 1.0;
%s
void fragment() {
	vec3 a = tri(1.3);
	float fr = pow(1.0 - clamp(dot(NORMAL, VIEW), 0.0, 1.0), 4.0);
	float d = film * 0.07 * smoothstep(0.45, 0.85, a.r);
	ALBEDO = mix(tint, dust_col, d); ROUGHNESS = 0.02 + 0.25 * d; SPECULAR = 0.75; METALLIC = 0.0;
	ALPHA = clamp(cover + d + 0.75 * fr, 0.0, 1.0);
}"


static func _shader(name: String, code: String) -> ShaderMaterial:
	if not _mats.has(name):
		var sh := Shader.new()
		sh.code = code % NOISE
		_mats[name] = sh
	var m := ShaderMaterial.new()
	m.shader = _mats[name]
	return m


## Materials of a car file by name; everything unknown stays as the file has it
static func car_mat(from: Material, variant: int, paint: String, q: Dictionary, wheel := false) -> Material:
	var n := from.resource_name if from else ""
	var key := n
	if n == paint:
		key = "paint%d" % (variant % PAINTS.size())
	elif n == "trim" and wheel:
		key = "trim_wheel"
	elif not n in ["trim", "glass", "lens", "redlens", "lamp"]:
		return from
	if _mats.has(key):
		return _mats[key]
	var tex: BaseMaterial3D = null                    # the textures are kept once, with the wheels
	for k in q:
		for i in q[k][0].get_surface_count():
			if q[k][0].surface_get_material(i).resource_name == "trim" and q[k][0].surface_get_material(i).albedo_texture:
				tex = q[k][0].surface_get_material(i)
	var m: Material
	if n == paint:
		m = _shader("sh_paint", PAINT)
		m.set_shader_parameter("tint", PAINTS[variant % PAINTS.size()])
		m.set_shader_parameter("flake", [0.1, 0.35, 0.3, 0.5, 0.7, 0.35][variant % 6])
	elif n == "trim":
		m = _shader("sh_trim", TRIM)
		m.set_shader_parameter("wheel", 1.0 if wheel else 0.0)
		if tex:
			m.set_shader_parameter("atlas", tex.albedo_texture)
			m.set_shader_parameter("relief", tex.normal_texture)
	elif n == "lamp":
		m = from.duplicate()
		m.emission_enabled = true
		m.emission_energy_multiplier = 2.2
	else:
		m = _shader("sh_glass", GLASS)
		m.set_shader_parameter("tint", {"glass": Color(0.10, 0.13, 0.125), "lens": Color(0.5, 0.53, 0.55), "redlens": Color(0.42, 0.01, 0.01)}[n])
		m.set_shader_parameter("cover", {"glass": 0.42, "lens": 0.05, "redlens": 0.50}[n])
		m.set_shader_parameter("film", 1.0 if n == "glass" else 0.4)
	if tex and m is ShaderMaterial:
		m.set_shader_parameter("grime", tex.ao_texture)
	_mats[key] = m
	return m
