## Copters and the plane: detailed models put together from parts made by art/air.py. Vehicle axes: X forward, Y left, Z up.
## One material for everything: the mesh says which tile of the atlas a face uses, colours of the variant come per vehicle.
## Cheap by: light levels in every mesh, one merged mesh per vehicle for the shadow, equal parts instanced. warm() loads all of it early.
extends RefCounted

const LOW := ["q3", "q5", "q7", "q10"]           # lie on the ground
const CABIN := ["h63", "o63"]
const TURN := Basis(Vector3(1, 0, 0), Vector3(0, 0, 1), Vector3(0, -1, 0))      # Y up of the file -> Z up of a vehicle
const ACCENT := [Color(0.70, 0.15, 0.03), Color(0.85, 0.36, 0.03), Color(0.10, 0.11, 0.12), Color(0.85, 0.62, 0.05), Color(0.70, 0.22, 0.04)]
const CHORD := {
	"tri": [0.10, 0.14, 0.19, 0.212, 0.212, 0.198, 0.165, 0.03], "two": [0.11, 0.145, 0.178, 0.185, 0.172, 0.146, 0.112, 0.025],
	"carb": [0.07, 0.10, 0.138, 0.137, 0.122, 0.102, 0.076, 0.018]}

const HEAD := "shader_type spatial;
render_mode diffuse_burley, specular_schlick_ggx;
uniform sampler2DArray ta : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2DArray tb : filter_linear_mipmap_anisotropic, repeat_enable;
uniform float dust = 0.5;
instance uniform vec4 tint_a : source_color = vec4(0.9, 0.9, 0.9, 1.0);
instance uniform vec4 tint_b : source_color = vec4(0.8, 0.2, 0.02, 1.0);
instance uniform vec2 led = vec2(1.0, 0.0);
varying flat vec2 id;
varying vec3 op;
varying vec3 on;
"
const VERT := "	id = UV2;
	op = VERTEX * length(MODEL_MATRIX[0].xyz);
	on = NORMAL;
"
# tiles: 0 paint 1 carbon 2 plastic 3 metal 4 copper 5 board 6 strap 7 8 labels 9 print 10 glass (its picture is the dirt) 11 lamp 12 carton 13 seat 14 printed 15 gloss
const FRAG := "	int m = int(id.x + 0.01);
	float worn = step(0.1, fract(id.x + 0.01));
	vec3 t = texture(ta, vec3(UV, float(m))).rgb;
	vec3 b = texture(tb, vec3(UV, float(m))).rgb;
	vec3 an = abs(on);
	vec2 guv = (an.z > an.x && an.z > an.y ? op.xy : (an.x > an.y ? op.zy : op.xz)) / 0.17;
	vec3 g = texture(ta, vec3(guv, 10.0)).rgb;
	vec3 tint = id.y > 1.5 ? tint_b.rgb : (id.y > 0.5 ? tint_a.rgb : vec3(1.0));
	vec3 c = t * COLOR.rgb * tint;
	float r = b.z;
	float metal = 0.0;
	float coat = 0.0;
	float bump = 1.0;
	float spec = 0.5;
	if (m == 0) { coat = 0.7; r += 0.12; }
	else if (m == 1) { coat = 0.55; r += 0.14; c *= 0.75; spec = 0.2; }
	else if (m == 3) { float l = dot(c, vec3(0.33)); metal = mix(0.45, 1.0, smoothstep(0.08, 0.35, l)); r += 0.08 * (1.0 - metal); }
	else if (m == 4) { metal = 0.85; }
	else if (m == 9) { c = mix((id.y > 0.5 ? tint : vec3(0.03)) * 0.95, COLOR.rgb, t.r); coat = 0.5; }
	else if (m == 10) { c = COLOR.rgb; r = 0.04 + g.r * 0.10; bump = 0.0; coat = 1.0; }
	else if (m == 11) { c = COLOR.rgb * 0.5 + 0.1; r = 0.25; bump = 0.0; EMISSION = COLOR.rgb * (id.y > 0.5 ? led.y : led.x) * 7.0; }
	// edges lose their finish first
	float w = worn * smoothstep(0.46, 0.80, g.b * 0.75 + b.z * 0.25 + g.g * 0.2);
	if (m == 3) { c = mix(c, vec3(0.62, 0.62, 0.64), w * 0.85); metal = mix(metal, 1.0, w); r = mix(r, 0.28, w); }
	else if (m == 0 || m == 2 || m == 14 || m == 15) { c = mix(c, c * 1.25 + 0.05, w * 0.7); r = mix(r, 0.38, w * 0.6); coat *= 1.0 - w; }
	else if (m == 1) { c = mix(c, vec3(0.10), w * 0.7); r = mix(r, 0.6, w); coat *= 1.0 - 0.8 * w; }
	// finger marks, stains, dust on what looks up
	vec3 wn = (INV_VIEW_MATRIX * vec4(NORMAL, 0.0)).xyz;
	r = clamp(r + g.r * 0.22 + (g.b - 0.5) * 0.10, 0.03, 1.0);
	float d = dust * (0.10 + 0.55 * clamp(wn.y, 0.0, 1.0)) * (0.35 * g.b + 0.8 * g.g + 0.5 * (1.0 - COLOR.a));
	d = clamp(d, 0.0, 0.6) * (m == 11 ? 0.2 : m == 1 ? 0.45 : 1.0);
	c = mix(c, vec3(0.30, 0.265, 0.215), d * 0.55);
	r = mix(r, 0.9, d * 0.8);
	metal *= 1.0 - d * 0.6;
	ALBEDO = c * mix(0.72, 1.0, COLOR.a);
	ROUGHNESS = r;
	METALLIC = metal;
	SPECULAR = spec;
	AO = COLOR.a;
	AO_LIGHT_AFFECT = 0.35;
	NORMAL_MAP = vec3(b.xy, 1.0);
	NORMAL_MAP_DEPTH = bump;
	CLEARCOAT = coat * (1.0 - d);
	CLEARCOAT_ROUGHNESS = clamp((m == 1 ? 0.20 : 0.06) + g.r * 0.25 + g.b * 0.06, 0.0, 1.0);
"
const BLADE_V := "	fade = INSTANCE_CUSTOM.y;
	hub = length(VERTEX.xz);
	keep = INSTANCE_CUSTOM.w;
	if (fade > 0.995 && hub > INSTANCE_CUSTOM.w) { VERTEX = vec3(0.0); }
"
const BLADE_F := "	if (fract(52.9829189 * fract(dot(FRAGCOORD.xy, vec2(0.06711056, 0.00583715)))) < fade && hub > keep) { discard; }
"
# What a shutter sees: every blade smeared along its way during the exposure
const DISC := "shader_type spatial;
render_mode blend_mix, depth_draw_never, cull_disabled, shadows_disabled;
uniform float blades = 2.0;
uniform float chord[8];
uniform vec3 color : source_color = vec3(0.05);
uniform vec3 tip : source_color = vec3(0.05);
uniform float painted = 0.0;
instance uniform vec4 tint_b : source_color = vec4(0.8, 0.2, 0.02, 1.0);
varying flat vec4 k;
varying vec3 rx;
varying vec3 ry;
void vertex() {
	k = INSTANCE_CUSTOM;
	rx = (MODELVIEW_MATRIX * vec4(1.0, 0.0, 0.0, 0.0)).xyz;
	ry = (MODELVIEW_MATRIX * vec4(0.0, 1.0, 0.0, 0.0)).xyz;
}
float area(float x, float p, float h) { float n = floor(x / p + 0.5); return n * 2.0 * h + clamp(x - n * p, -h, h); }
varying vec3 radial;
void fragment() {
	vec2 q = UV * 2.0 - 1.0;
	float r = length(q);
	if (r > 1.0 || k.y < 0.005) { discard; }
	float a = atan(q.y, q.x) * k.z;
	float i = clamp(r * 7.0, 0.0, 6.999);
	float ch = mix(chord[int(i)], chord[int(i) + 1], fract(i));
	float h = ch / (2.0 * max(r, 0.08));
	float p = TAU / blades;
	float s = max(k.x, 0.02);
	float cov = (area(a + s, p, h) - area(a, p, h)) / s;
	vec3 rad = normalize(rx * q.x + ry * q.y);
	float face = abs(dot(VIEW, normalize(cross(rx, ry))));
	cov = 1.0 - pow(clamp(1.0 - cov, 0.001, 1.0), 1.0 + 0.10 / (face + 0.12));
	float e = fwidth(r);
	float ring = 0.92 + 0.08 * sin(r * 61.0) * sin(r * 23.0 + 1.0);
	ALBEDO = mix(mix(color, tip, smoothstep(0.895, 0.905, r)), tint_b.rgb * 0.45, painted);
	ALPHA = clamp(cov * ring * 0.7, 0.0, 0.9) * k.y * (1.0 - smoothstep(1.0 - 2.0 * e, 1.0, r)) * smoothstep(0.07, 0.10, r);
	ROUGHNESS = 0.45;
	SPECULAR = 0.5;
	radial = rad;
}
void light() {
	// a turning blade shines where the light and the eye mirror each other across its length
	DIFFUSE_LIGHT += LIGHT_COLOR * ATTENUATION * (0.35 + 0.65 * abs(dot(NORMAL, LIGHT))) / PI;
	float th = dot(radial, normalize(LIGHT + VIEW));
	SPECULAR_LIGHT += LIGHT_COLOR * ATTENUATION * pow(max(1.0 - th * th, 0.0), 700.0) * 0.16;
}
"

static var _files := {}
static var _mesh := {}            # name -> {mesh, xf (vehicle axes), soup (triangles of the shadow)}
static var _mark := {}
static var _body: ShaderMaterial
static var _blade: ShaderMaterial
static var _dark: StandardMaterial3D
static var _dark_blade: ShaderMaterial
static var _discs := {}
static var _quad: QuadMesh
static var _casts := {}           # configuration -> mesh of its shadow
static var _skin := {}            # skin of the passenger
static var _lock := Mutex.new()
static var _keep := []            # files of others that the passenger needs
static var _task := -1


static func make_rig(kind: String, variant: int, build: Build) -> ModelRig:
	if not kind in ["copter", "plane"]:
		return null
	var fr: String = "plane" if kind == "plane" else (build.d["frame"] if build else "stock")
	for f in ["kit", "mot", fr]:
		if not _file(f):
			return null
	var r: Air = Winged.new() if kind == "plane" else Copter.new()
	r.kind = kind
	r.variant = variant
	r.setup(fr, variant, build)
	r.finish(fr + (str(build.d.hash()) if build else ""))
	return r


## Call once at the start of the program: files are read in a thread, then every kind is drawn for a moment in a tiny picture
## of its own, so that the shaders are ready too. Returns at once. host: any node that stays in the tree
static func warm(host: Node) -> void:
	if _task >= 0:
		return
	_task = WorkerThreadPool.add_task(_read_all, false, "aircraft")
	while not WorkerThreadPool.is_task_completed(_task):
		await host.get_tree().process_frame
	WorkerThreadPool.wait_for_task_completion(_task)
	if DisplayServer.get_name() == "headless" or _body == null:
		return
	var vp := SubViewport.new()
	vp.size = Vector2i(64, 64)
	vp.own_world_3d = true
	vp.msaa_3d = host.get_viewport().msaa_3d
	vp.use_taa = host.get_viewport().use_taa
	vp.render_target_update_mode = SubViewport.UPDATE_ALWAYS
	var cam := Camera3D.new()
	cam.position = Vector3(3, 2, 4)
	cam.basis = Basis.looking_at(-cam.position)
	cam.cull_mask &= ~(Labeler.LAYER | Labeler.OBJ_LAYER)
	var we := WorldEnvironment.new()
	we.environment = Environment.new()
	we.environment.background_mode = Environment.BG_COLOR
	we.environment.ssao_enabled = true
	we.environment.glow_enabled = true
	var sun := DirectionalLight3D.new()
	sun.shadow_enabled = true
	sun.basis = Basis.looking_at(Vector3(-1, -2, -1))
	for x in [cam, we, sun]:
		vp.add_child(x)
	host.add_child(vp)
	for w in [["copter", ""], ["plane", ""], ["copter", "fpv5"], ["copter", "hexa18"], ["copter", "man63"]]:
		var r := Models.rig(w[0], 0, Build.create(Build.PRESETS[w[1]][1]) if w[1] else null)
		if r == null:
			continue
		r.basis = Frames.vehicle_basis(Basis())
		vp.add_child(r)
		for u in [0.0, 0.12, 0.6]:                 # still, half blurred, blurred
			for i in 3:
				r.animate({"throttle": u, "armed": true}, 0.05)
				await host.get_tree().process_frame
		r.free()
	vp.queue_free()


static func _read_all() -> void:
	for f in ["kit", "mot", "stock", "plane"] + Build.FRAMES.keys():
		_file(f)
	for k in CHORD:
		for b in [2, 3]:
			_disc(k, b)
	for p in ["res://assets/models/live_person_2.glb", "res://world/models_live.gd", "res://shaders/label.gdshader"]:
		if ResourceLoader.exists(p):
			var r := load(p)
			_keep.append(r)
			if r is PackedScene:
				var n: Node = r.instantiate()
				for m in n.find_children("*", "MeshInstance3D", true, false):
					for i in m.mesh.get_surface_count():
						var mt: Material = m.mesh.surface_get_material(i)
						if mt is BaseMaterial3D and "skin" in mt.resource_name.to_lower():
							_plain(mt)
				n.free()
			if r is Shader:                        # compiled when a material asks for it
				var m := ShaderMaterial.new()
				m.shader = r
				_keep.append(m)


## Skin without light inside it
static func _plain(mt: BaseMaterial3D) -> BaseMaterial3D:
	if not _skin.has(mt):
		var c: BaseMaterial3D = mt.duplicate()
		c.subsurf_scatter_enabled = false
		_skin[mt] = c
	return _skin[mt]


# --- parts

static func _file(n: String) -> bool:
	if _files.has(n):
		return _files[n]
	_lock.lock()                                 # the warming thread may be reading this very file
	if not _files.has(n):
		_files[n] = _read(n)
	_lock.unlock()
	return _files[n]


static func _read(n: String) -> bool:
	var file := "res://assets/models/air_%s.res" % n
	if not ResourceLoader.exists(file):
		return false
	var f := load(file)
	if n == "kit":
		_materials(f.get_meta("layers"))
	var p: Dictionary = f.get_meta("parts")
	for k: String in p:
		var m: ArrayMesh = p[k][0]
		m.surface_set_material(0, _blade if k.begins_with("prop_") or k.begins_with("fold_") else _body)
		_mesh[k] = {"mesh": m, "xf": Transform3D(TURN, Vector3.ZERO) * p[k][1], "soup": p[k][2]}
	var q: Dictionary = f.get_meta("marks")
	for k: String in q:
		_mark[k] = TURN * q[k]
	return true


static func _materials(l: Array) -> void:
	_body = ShaderMaterial.new()
	_body.shader = Shader.new()
	_body.shader.code = HEAD + "void vertex() {\n" + VERT + "}\nvoid fragment() {\n" + FRAG + "}\n"
	_blade = ShaderMaterial.new()
	_blade.shader = Shader.new()
	_blade.shader.code = HEAD + "varying flat float fade;\nvarying float hub;\nvarying flat float keep;\nvoid vertex() {\n" + VERT + BLADE_V + "}\nvoid fragment() {\n" + BLADE_F + FRAG + "}\n"
	for i in 2:
		var t := Texture2DArray.new()
		t.create_from_images(l[i])
		for m in [_body, _blade]:
			m.set_shader_parameter(["ta", "tb"][i], t)
	_blade.set_shader_parameter("dust", 0.2)
	_dark = StandardMaterial3D.new()
	_dark_blade = ShaderMaterial.new()
	_dark_blade.shader = Shader.new()
	_dark_blade.shader.code = "shader_type spatial;\nvarying flat float fade;\nvarying float hub;\nvarying flat float keep;\nvoid vertex() {\n" + BLADE_V + "}\nvoid fragment() {\n" + BLADE_F + "}\n"
	_quad = QuadMesh.new()
	_quad.size = Vector2(2, 2)


## Flat blades for the shadow
static func _far(kind: String) -> ArrayMesh:
	var key := "far_" + kind
	if not _mesh.has(key):
		var a := []
		a.resize(Mesh.ARRAY_MAX)
		a[Mesh.ARRAY_VERTEX] = _mesh["prop_%s_1" % kind]["soup"]
		var m := ArrayMesh.new()
		m.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, a)
		_mesh[key] = {"mesh": m}
	return _mesh[key]["mesh"]


static func _disc(kind: String, n: int) -> ShaderMaterial:
	var key := kind + str(n)
	if not _discs.has(key):
		var m := ShaderMaterial.new()
		m.shader = Shader.new() if _discs.is_empty() else _discs.values()[0].shader
		if _discs.is_empty():
			m.shader.code = DISC
		m.set_shader_parameter("blades", float(n))
		m.set_shader_parameter("chord", PackedFloat32Array(CHORD[kind]))
		m.set_shader_parameter("painted", 1.0 if kind == "tri" else 0.0)
		m.set_shader_parameter("color", {"tri": Color(0.10, 0.10, 0.11), "two": Color(0.10, 0.10, 0.11), "carb": Color(0.13, 0.13, 0.14)}[kind])
		m.set_shader_parameter("tip", {"tri": Color(0.10, 0.10, 0.11), "two": Color(0.75, 0.75, 0.76), "carb": Color(0.13, 0.13, 0.14)}[kind])
		_discs[key] = m
	return _discs[key]


## Common to all: body node, propellers, lamps
class Air:
	extends ModelRig
	var S := load("res://world/models_air.gd")
	var body := Node3D.new()
	var fpv := Vector3(0.2, 0, -0.04)          # where the pilot's camera sits
	var size := 0.25
	var rps_max := 120.0
	var tau := 0.05
	var n := 0
	var spots: Array[Transform3D] = []         # propeller seats
	var dirs := PackedFloat32Array()
	var rps := PackedFloat32Array()
	var ang := PackedFloat32Array()
	var bell: MultiMesh
	var bell_at := PackedVector3Array()
	var blades := []                           # MultiMesh of each direction
	var slots := PackedInt32Array()
	var disc: MultiMesh
	var blur: MultiMeshInstance3D
	var rad := 0.1
	var lit: Array[GeometryInstance3D] = []
	var clock := 0.0
	var ta := Color.WHITE
	var tb := Color.WHITE
	var _led := Vector2(-1, -1)
	var fine := 1.0                            # lod_bias: big vehicles change to light levels further away
	var near := true                           # close enough to see it shake
	var casts := []                            # [part, place] of everything in the merged shadow
	var shade: MultiMeshInstance3D             # shadow of the propellers while they are still blades
	var _tick := 0

	func setup(_f: String, v: int, _b: Build) -> void:
		ta = Models.BODY[posmod(v, Models.BODY.size())]
		tb = S.ACCENT[posmod(v, S.ACCENT.size())]
		add_child(body)

	func dress(g: GeometryInstance3D) -> void:
		g.set_instance_shader_parameter("tint_a", ta)
		g.set_instance_shader_parameter("tint_b", tb)
		g.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		g.lod_bias = fine
		lit.append(g)

	## The shadow of all parts in their rest position as one light mesh. Everything else casts none
	func finish(key: String) -> void:
		var C: Dictionary = S._casts
		if not C.has(key):
			var all := PackedVector3Array()
			for c in casts:
				all.append_array((c[1] as Transform3D) * (S._mesh[c[0]]["soup"] as PackedVector3Array))
			var a := []
			a.resize(Mesh.ARRAY_MAX)
			a[Mesh.ARRAY_VERTEX] = all
			var m := ArrayMesh.new()
			m.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, a)
			m.surface_set_material(0, S._dark)
			if C.size() > 40:                          # somebody is turning the knobs of the configurator
				C.clear()
			C[key] = m
		casts.clear()
		var g := MeshInstance3D.new()
		g.name = "shadow"
		g.mesh = C[key]
		g.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_SHADOWS_ONLY
		g.set_meta("no_label", true)
		body.add_child(g)

	## The label twins were made with the default: they have to change level together with the picture
	func _enter_tree() -> void:
		for g in lit:
			for t in g.get_children():
				if t.has_meta("label_twin"):
					t.lod_bias = g.lod_bias

	## A part where the file has it, or at t (vehicle axes)
	func part(what: String, t = null, up: Node3D = null) -> MeshInstance3D:
		var p: Dictionary = S._mesh[what]
		var m := MeshInstance3D.new()
		m.name = what
		m.mesh = p["mesh"]
		m.transform = p["xf"] if t == null else (t as Transform3D) * Transform3D(S.TURN, Vector3.ZERO)
		(up if up else body).add_child(m)
		dress(m)
		if t != null:
			m.lod_bias = fine / (t as Transform3D).basis.get_scale().x
		if up == null:
			casts.append([what, m.transform])
		return m

	## A part that turns about its own origin: returns the pivot, in vehicle axes
	func joint(what: String, up: Node3D, up_at: Vector3) -> Node3D:
		var p: Dictionary = S._mesh[what]
		var j := Node3D.new()
		j.name = what + "_j"
		j.position = p["xf"].origin - up_at
		up.add_child(j)
		part(what, null, j).transform = Transform3D(p["xf"].basis, Vector3.ZERO)
		casts.append([what, p["xf"]])
		return j

	func many(mesh: Mesh, count: int, custom := false) -> MultiMeshInstance3D:
		var g := MultiMeshInstance3D.new()
		var mm := MultiMesh.new()
		mm.transform_format = MultiMesh.TRANSFORM_3D
		mm.use_custom_data = custom
		mm.mesh = mesh
		mm.instance_count = count
		g.multimesh = mm
		body.add_child(g)
		return g

	func props(kind_: String, blade_n: int, r: float, with_bell: String) -> void:
		n = spots.size()
		rad = r
		rps.resize(n); ang.resize(n); slots.resize(n)
		for i in n:
			ang[i] = i * 1.7
		if with_bell != "":
			var g := many(S._mesh[with_bell]["mesh"], n)
			g.name = "bells"
			dress(g)
			bell = g.multimesh
		if kind_ != "fold":
			var cnt := [0, 0]
			for i in n:
				var c := 0 if dirs[i] > 0.0 else 1
				slots[i] = cnt[c]
				cnt[c] += 1
			for c in 2:
				if cnt[c] == 0:
					blades.append(null)
					continue
				var g := many(S._mesh["prop_%s_%d" % [kind_, 1 - 2 * c]]["mesh"], cnt[c], true)
				g.name = "props%d" % c
				dress(g)
				blades.append(g.multimesh)
			shade = many(S._far(kind_), n, true)
			shade.name = "prop_shadow"
			shade.material_override = S._dark_blade
			shade.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_SHADOWS_ONLY
			shade.set_meta("no_label", true)
		var dk := "two" if kind_ == "fold" else kind_
		var g := many(S._quad, n, true)
		g.name = "blur"
		blur = g
		dress(g)
		g.material_override = S._disc(dk, blade_n)
		g.set_meta("no_label", true)
		disc = g.multimesh

	func meshes() -> Array:
		var out := super()
		for m in find_children("*", "MultiMeshInstance3D", true, false):
			if not m.has_meta("no_label") and not m.has_meta("label_twin"):
				out.append(m)
		return out

	func lamps(nav: float, strobe: float) -> void:
		var v := Vector2(nav, strobe)
		if v != _led:
			_led = v
			for g in lit:
				g.set_instance_shader_parameter("led", v)

	func turn(i: int, want: float, dt: float) -> void:
		rps[i] += (want - rps[i]) * clampf(dt / (tau if want > rps[i] else tau * 3.0), 0.0, 1.0)
		if rps[i] < 0.05 and want <= 0.0:
			rps[i] = 0.0
		ang[i] = fposmod(ang[i] + rps[i] * dt * TAU * dirs[i], TAU)

	func smear(i: int) -> float:
		return rps[i] * 0.011 * TAU            # exposure about 1/90 s

	## Motor speed from its command 0..1
	func command(i: int, s: Dictionary) -> float:
		var u: float = s.get("throttle", 0.0)
		if s.has("pwm") and i < s["pwm"].size() and s["pwm"][i] > 0:
			u = (s["pwm"][i] - 1000.0) / 1000.0
		return rps_max * pow(clampf(u, 0.0, 1.0), 0.8) if u > 0.03 else 0.0

	func blink(s: Dictionary, dt: float) -> void:
		clock = fmod(clock + dt, 60.0)
		var on: bool = s.get("armed", s.get("throttle", 0.0) > 0.02)
		var a := fmod(clock, 1.2)
		lamps((1.0 if fmod(clock, 0.9) < 0.6 else 0.12) if on else 0.55, 1.6 if on and (a < 0.05 or (a > 0.14 and a < 0.19)) else 0.0)

	## Motors shake the frame a little
	func shake(k: float) -> void:
		_tick += 1
		if _tick % 16 == 1 and is_inside_tree():
			var c := get_viewport().get_camera_3d()
			near = c == null or c.global_position.distance_squared_to(global_position) < 400.0 * size
		if not near or k < 0.35:
			if body.position != Vector3.ZERO:
				body.transform = Transform3D()
			return
		var a := maxf(k - 0.35, 0.0) * size * 0.0022
		body.position = Vector3(sin(clock * 311.0), sin(clock * 367.0 + 1.0), sin(clock * 283.0 + 2.0)) * a
		body.rotation = Vector3(sin(clock * 331.0), sin(clock * 293.0 + 2.0), 0.0) * a / size * 1.2


class Copter:
	extends Air
	const SIT := {"sit": true}
	var yaw: Node3D
	var roll: Node3D
	var cam: Node3D
	var man: ModelRig
	var gim := Vector3(0, 0, -0.12)            # yaw, roll, pitch of the camera on the drone
	# what the cards get for bells, blades, their shadow and blur: 3 x 4 numbers of the place and 4 of the blur per motor
	var b_bell := PackedFloat32Array()
	var b_prop := [PackedFloat32Array(), PackedFloat32Array()]
	var b_shade := PackedFloat32Array()
	var b_disc := PackedFloat32Array()
	var still := false
	var wait := 0.0

	func setup(f: String, v: int, b: Build) -> void:
		super(f, v, b)
		var K: Dictionary = S._mark
		if b == null:
			part("stock")
			for m in Airframe.MOTORS:
				var p := Vector3(m[0], -m[1], K["stock_seat"].z)
				bell_at.append(p)
				spots.append(Transform3D(Basis(), p + Vector3(0, 0, 0.027)))
				dirs.append(m[2])
			_stators("mot_stock_s", f)
			props("two", 2, 0.125, "mot_stock_b")
			_gimbal(K["stock_gim"], 1.0)
			rps_max = 125.0
		else:
			_from(f, b, K)
		_buffers()
		_place_all()
		lamps(0.55, 0.0)

	func _buffers() -> void:
		for i in n:
			var o := spots[i].origin
			var at := bell_at[i]
			b_bell.append_array([1, 0, 0, at.x, 0, 0, -1, at.y, 0, 1, 0, at.z])
			var p := [1, 0, 0, o.x, 0, 0, -1, o.y, 0, rad, 0, o.z, 0, 0, dirs[i], 0.12]      # the hub stays
			b_prop[0 if dirs[i] > 0.0 else 1].append_array(p)
			b_shade.append_array(p)
			b_disc.append_array([1, 0, 0, o.x, 0, 1, 0, o.y, 0, 0, rad, o.z + rad * 0.04, 0, 0, dirs[i], 0.12])

	## All at once: a call to the engine costs more than the numbers
	func _place_all() -> void:
		var least := 1.0
		var most := 0.0
		var q0: PackedFloat32Array = b_prop[0]
		var q1: PackedFloat32Array = b_prop[1]
		b_prop = [null, null]                      # one owner: no copies while writing
		for i in n:
			var c := cos(ang[i])
			var s := sin(ang[i])
			var k := i * 12
			b_bell[k] = c; b_bell[k + 2] = s; b_bell[k + 4] = s; b_bell[k + 6] = -c
			c *= rad; s *= rad
			var sm := rps[i] * 0.0691                  # see smear()
			var f := smoothstep(0.10, 0.55, sm)
			least = minf(least, f)
			most = maxf(most, f)
			k = i * 16
			b_shade[k] = c; b_shade[k + 2] = s; b_shade[k + 4] = s; b_shade[k + 6] = -c; b_shade[k + 13] = f
			b_disc[k] = c; b_disc[k + 1] = -s; b_disc[k + 4] = s; b_disc[k + 5] = c; b_disc[k + 12] = sm; b_disc[k + 13] = f
			k = slots[i] * 16
			if dirs[i] > 0.0:
				q0[k] = c; q0[k + 2] = s; q0[k + 4] = s; q0[k + 6] = -c; q0[k + 13] = f
			else:
				q1[k] = c; q1[k + 2] = s; q1[k + 4] = s; q1[k + 6] = -c; q1[k + 13] = f
		bell.buffer = b_bell
		blades[0].buffer = q0
		blades[1].buffer = q1
		b_prop = [q0, q1]
		shade.visible = least < 0.99                # a turning blade throws none
		if shade.visible:
			shade.multimesh.buffer = b_shade
		blur.visible = most > 0.005
		if blur.visible:
			disc.buffer = b_disc

	func _stators(what: String, f: String, k := 1.0) -> void:
		var g := many(S._mesh[what]["mesh"], bell_at.size())
		g.name = "motors"
		dress(g)
		for i in bell_at.size():
			var p := bell_at[i]
			var t := Transform3D(Basis(Vector3(0, 0, 1), atan2(p.y, p.x)) * S.TURN * k, p)
			g.multimesh.set_instance_transform(i, t)
			casts.append([what, t])
			casts.append([what.trim_suffix("_s") + "_b", t])

	func _gimbal(at: Vector3, k: float) -> void:
		var from := casts.size()
		yaw = joint("gim_yaw", body, Vector3.ZERO)
		yaw.position = at
		yaw.scale = Vector3.ONE * k
		roll = joint("gim_roll", yaw, Vector3.ZERO)
		cam = joint("gim_cam", roll, S._mesh["gim_roll"]["xf"].origin)
		for c in casts.slice(from):
			c[1] = Transform3D(Basis() * k, at) * c[1]
		_aim()

	func _from(f: String, b: Build, K: Dictionary) -> void:
		size = b.arm
		fine = clampf(pow(b.arm / 0.25, 0.35), 0.75, 1.7)
		tau = b.tau
		rps_max = b.motor(1.0, float(b.d["s"]) * 3.9)[2]
		var load := float(b.d["load"])
		var low: bool = f in S.LOW
		var ground := -b.gear()
		var o := Vector3.ZERO                      # small frames lie on the ground, or on their load
		var bs := Vector3.ZERO
		var cabin: bool = f in S.CABIN
		var use_gim := f in ["q17", "h10"] and load > 0.15 and load < 1.3
		if load > 0.0 and not use_gim and not (cabin and load >= 40.0):
			var side := pow(load / 900.0 / (1.25 * 0.8), 1.0 / 3.0)
			bs = Vector3(side, side, side)
			if not low and not cabin:              # keep clear of the ground: lower and wider
				var h := minf(side * 0.8, (K[f + "_load"].z - ground) * 0.86)
				bs = Vector3(1, 1, 0) * sqrt(load / 900.0 / h / 1.25) + Vector3(0, 0, h / 0.8)
		if low:
			o = Vector3(0, 0, ground + bs.z * 0.8)
		part(f, Transform3D(Basis(), o))
		if bs.x > 0.0 and cabin:                   # the load sits in the chair
			part("box_l", Transform3D(Basis.from_scale(bs), K[f + "_load"] + Vector3(0, 0, bs.z * 0.8)))
		elif bs.x > 0.0:
			part("box_s" if load < 3.0 else "box_l", Transform3D(Basis.from_scale(bs), (o if low else K[f + "_load"])))
		if use_gim:
			_gimbal(K[f + "_gim"], 1.0 if f == "h10" else 1.35)
		# motors, regulators, propellers
		var mot: String = {"2207_2650": "2207_1950"}.get(b.d["motor"], b.d["motor"])
		var seat: float = K[f + "_seat"].z + o.z
		var h: float = S._mesh["mot_%s_b" % mot]["mesh"].get_aabb().end.y
		for m in b.motors():
			var p := Vector3(m[0], -m[1], seat)
			bell_at.append(p)
			spots.append(Transform3D(Basis(), p + Vector3(0, 0, h)))
			dirs.append(m[2])
		_stators("mot_%s_s" % mot, f)
		var pr: Array = Build.PROPS[b.d["prop"]]
		props("tri" if pr[2] == 3 else "two" if pr[0] < 12.0 else "carb", pr[2], b.dia / 2.0, "mot_%s_b" % mot)
		if not low:
			var g := float(Build.ESCS[b.d["esc"]][2])
			var big := g > 50.0
			var e := many(S._mesh["esc_l" if big else "esc_s"]["mesh"], n)
			e.name = "escs"
			dress(e)
			var k := pow(g / (150.0 if big else 13.0), 1.0 / 3.0)
			var at: Vector3 = K[f + "_esc"]
			for i in n:
				var q := Basis(Vector3(0, 0, 1), atan2(bell_at[i].y, bell_at[i].x))
				var t := Transform3D(q * S.TURN * k, q * at)
				e.multimesh.set_instance_transform(i, t)
				casts.append(["esc_l" if big else "esc_s", t])
		# battery: real volume at about 2 kg per litre
		var kg := Build.bat_mass(b.d)
		var what := "bat_ion" if b.d["chem"] == "liion" else "bat_case" if kg > 6.0 else "bat_lipo"
		var packs := 4 if cabin else 2 if what == "bat_lipo" and kg > 2.2 else 1
		var c := pow(kg / 2.0 / packs, 1.0 / 3.0)
		var flat := clampf(pow(float(b.d["s"]) / packs / 6.0, 0.3), 0.6, 1.1) if what == "bat_lipo" else 1.0
		var sc := Vector3(c / sqrt(flat), c / sqrt(flat), c * flat)
		var bat: Vector3 = K[f + "_bat"] + o
		var bats := many(S._mesh[what]["mesh"], packs)
		bats.name = "battery"
		dress(bats)
		for i in packs:
			var p := bat
			if cabin:
				p += Vector3(0, (0.105 if i % 2 else -0.105) * maxf(c / 2.05, 1.0), (i / 2) * 0.090 * c)
			elif packs == 2:
				p.y += (i - 0.5) * 0.090 * sc.y
			if not low and not cabin:
				p.x -= maxf(0.0835 * sc.x - 0.07, 0.0) * 0.6
			var t := Transform3D(Basis.from_scale(sc) * S.TURN, p)
			bats.multimesh.set_instance_transform(i, t)
			casts.append([what, t])
		if cabin and load >= 40.0:
			man = Models.rig("person", 2)
			var hold: Node3D = man
			if man == null:
				hold = MeshInstance3D.new()
				hold.mesh = Models.make("person", 2)
			hold.basis = S.TURN * 0.96
			hold.position = K[f + "_man"]
			body.add_child(hold)
			if man:
				man.animate({"sit": true}, 1.0)
				for m in man.meshes():                 # two thousand triangles do for his shadow
					m.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
					for i in m.mesh.get_surface_count():   # light inside the skin costs a pass over the whole screen
						var mt: Material = m.get_active_material(i)
						if mt is BaseMaterial3D and mt.subsurf_scatter_enabled:
							m.set_surface_override_material(i, S._plain(mt))
				casts.append(["sitter", Transform3D(Basis(), K[f + "_man"]) * S._mesh["sitter"]["xf"]])
		fpv = K.get(f + "_cam", Vector3(size, 0, 0)) + o

	func meshes() -> Array:
		var out := super()
		if man:                                    # the passenger has a label of his own
			out = out.filter(func(m): return not man.is_ancestor_of(m))
		return out

	func _aim() -> void:
		yaw.rotation.z = gim.x
		roll.rotation.x = gim.y
		cam.rotation.y = gim.z

	func animate(s: Dictionary, dt: float) -> void:
		var top := 0.0
		for i in n:
			turn(i, command(i, s), dt)
			top = maxf(top, rps[i] / rps_max)
		if top > 0.0 or not still:
			still = top == 0.0
			_place_all()
		blink(s, dt)
		shake(top)
		if man:
			wait += dt
			if near or wait > 0.1:
				man.animate(SIT, wait)
				wait = 0.0
		if yaw and is_inside_tree():
			var t := global_basis.orthonormalized().transposed()
			var up := t * Vector3(0, 1, 0)
			var fw := Vector3(1, 0, 0) - up * up.x
			if fw.length_squared() > 0.02:         # level camera, looking a little down
				fw = fw.normalized()
				var lf := up.cross(fw)
				var r := asin(clampf(lf.z, -1.0, 1.0))
				var want := Vector3(clampf(atan2(-lf.x, lf.y), -0.9, 0.9), clampf(r, -0.7, 0.7), clampf(atan2(-fw.z, up.z) + 0.10, -0.8, 1.5))
				gim = gim.lerp(want, clampf(dt * 22.0, 0.0, 1.0))
				_aim()

	func pose(rng: RandomNumberGenerator) -> void:
		var u := rng.randf_range(0.25, 0.8) if rng.randf() < 0.85 else 0.0
		for i in n:
			rps[i] = rps_max * pow(clampf(u + rng.randf_range(-0.06, 0.06), 0.0, 1.0), 0.8) if u > 0.0 else 0.0
			ang[i] = rng.randf() * TAU
		_place_all()
		lamps(1.0 if rng.randf() < 0.65 else 0.12, 1.6 if rng.randf() < 0.15 else 0.0)
		if yaw:
			gim = Vector3(rng.randf_range(-0.3, 0.3), rng.randf_range(-0.3, 0.3), rng.randf_range(-0.3, 1.2))
			_aim()
		if man:
			man.animate({"sit": true}, rng.randf() * 3.0)


class Winged:
	extends Air
	var flaps := {}                            # part -> pivot
	var rest := {}
	var ctl := Vector4.ZERO                    # aileron left, right, elevator, rudder
	var spin_: Node3D
	var fold := []
	var foldm := []
	var open := 0.0
	var roll_ := 0.0

	func setup(f: String, v: int, b: Build) -> void:
		super(f, v, b)
		size = 0.5
		rps_max = 160.0
		tau = 0.12
		part("plane")
		for k in ["ail_l", "ail_r", "ele_l", "ele_r", "rud", "nose", "wheel_n", "wheel_l", "wheel_r"]:
			var up: Node3D = flaps["nose"] if k == "wheel_n" else body
			var j := joint(k, up, S._mesh["nose"]["xf"].origin if k == "wheel_n" else Vector3.ZERO)
			flaps[k] = j
			# hinges lie along the local Y of the part: keep it as the axis
			rest[k] = (S._mesh[k]["xf"].basis * S.TURN.inverse()).orthonormalized()
			j.basis = rest[k]
			j.get_child(0).transform = Transform3D(S.TURN, Vector3.ZERO)
		var at: Vector3 = S._mark["plane_prop"]
		var ax := Basis(Vector3(0, 0, -1), Vector3(0, 1, 0), Vector3(1, 0, 0))
		spots.append(Transform3D(ax, at))
		dirs.append(1.0)
		props("fold", 2, 0.15, "")
		spin_ = Node3D.new()
		body.add_child(spin_)
		part("spinner", Transform3D(), spin_)
		for i in 2:
			var h := Node3D.new()
			h.basis = Basis(Vector3(0, 0, 1), i * PI)
			spin_.add_child(h)
			var j := Node3D.new()
			j.position = S._mark["plane_fold"]
			h.add_child(j)
			var g := many(S._mesh["fold_blade"]["mesh"], 1, true)
			g.reparent(j, false)
			dress(g)
			g.multimesh.set_instance_transform(0, Transform3D(S.TURN, Vector3.ZERO))
			fold.append(j)
			foldm.append(g.multimesh)
		fpv = Vector3(0.62, 0, 0)
		_show()
		lamps(0.55, 0.0)

	func _show() -> void:
		var sm := smear(0)
		blur.visible = sm > 0.10
		if blur.visible:
			disc.set_instance_transform(0, spots[0] * Transform3D(Basis(Vector3(0, 0, 1), ang[0]) * rad, Vector3(0, 0, rad * 0.04)))
			disc.set_instance_custom_data(0, Color(sm, smoothstep(0.10, 0.55, sm), 1.0, 0.12))
		spin_.transform = spots[0] * Transform3D(Basis(Vector3(0, 0, 1), ang[0]), Vector3.ZERO)
		var f := smoothstep(0.10, 0.55, smear(0))
		for i in 2:
			fold[i].rotation.y = lerpf(1.08, 0.0, open)
			foldm[i].set_instance_custom_data(0, Color(0, f, 1, 0.008))
		for k in 4:
			var key: String = ["ail_l", "ail_r", "ele_l", "rud"][k]
			flaps[key].basis = rest[key] * Basis(Vector3(0, 1, 0), ctl[k])
		flaps["ele_r"].basis = rest["ele_r"] * Basis(Vector3(0, 1, 0), ctl.z)
		flaps["nose"].basis = rest["nose"] * Basis(Vector3(0, 0, 1), -ctl.w * 0.8)
		for k in ["wheel_n", "wheel_l", "wheel_r"]:
			flaps[k].basis = Basis(Vector3(0, 1, 0), roll_)

	func animate(s: Dictionary, dt: float) -> void:
		var u: float = s.get("throttle", 0.0)
		var want := Vector4.ZERO
		if s.has("pwm") and s["pwm"].size() > 3 and s["pwm"][2] > 0:
			var p = s["pwm"]
			u = (p[2] - 1000.0) / 1000.0
			var a := clampf((p[0] - 1500.0) / 500.0, -1.0, 1.0)
			want = Vector4(-a * 0.42, a * 0.42, clampf((p[1] - 1500.0) / 500.0, -1.0, 1.0) * 0.45, clampf((p[3] - 1500.0) / 500.0, -1.0, 1.0) * 0.45)
		ctl = ctl.lerp(want, clampf(dt * 18.0, 0.0, 1.0))
		turn(0, rps_max * pow(clampf(u, 0.0, 1.0), 0.8) if u > 0.03 else 0.0, dt)
		open = lerpf(open, clampf(rps[0] / 9.0, 0.0, 1.0), clampf(dt * 14.0, 0.0, 1.0))
		var v: float = s.get("speed", 0.0)
		roll_ = fposmod(roll_ + (v if v < 14.0 else 0.0) * dt / 0.055, TAU)
		blink(s, dt)
		shake(rps[0] / rps_max * 0.8)
		_show()

	func pose(rng: RandomNumberGenerator) -> void:
		rps[0] = rps_max * rng.randf_range(0.3, 0.95) if rng.randf() < 0.85 else 0.0
		open = 1.0 if rps[0] > 0.0 else 0.0
		ang[0] = rng.randf() * TAU
		var a := rng.randf_range(-0.35, 0.35)
		ctl = Vector4(-a, a, rng.randf_range(-0.3, 0.3), rng.randf_range(-0.3, 0.3))
		roll_ = rng.randf() * TAU
		lamps(1.0 if rng.randf() < 0.65 else 0.12, 1.6 if rng.randf() < 0.15 else 0.0)
		_show()
