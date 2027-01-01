## Vehicles and dataset targets. Vehicles: local axes X forward, Y left, Z up. Others: Y up, X forward.
class_name Models
extends RefCounted

static var _cache := {}


static func make(what: String, variant := 0) -> ArrayMesh:
	var key := "%s%d" % [what, variant]
	if not _cache.has(key):
		_cache[key] = Callable(Models, "_" + what).call(variant)
	return _cache[key]


static func class_of(kind: String) -> int:
	return {"copter": Labeler.DRONE, "plane": Labeler.PLANE, "rover": Labeler.ROVER, "person": Labeler.PERSON, "car": Labeler.CAR, "bird": Labeler.BIRD}[kind]


const RIGS := {"copter": "air", "plane": "air", "rover": "ground", "car": "ground", "person": "live", "bird": "live"}


## Detailed animated model with its label, or null when there is none yet (then the simple one is used)
static func rig(kind: String, variant := 0, build: Build = null) -> ModelRig:
	var p := "res://world/models_%s.gd" % RIGS.get(kind, "none")
	if not ResourceLoader.exists(p):
		return null
	var r: ModelRig = load(p).make_rig(kind, variant, build)
	if r == null:
		return null
	r.kind = kind
	r.variant = variant
	var inst := Labeler.new_instance(class_of(kind), r)
	r.set_meta("inst", inst)
	for m in r.meshes():
		Labeler.tag(m, class_of(kind), inst)
	return r


const BODY := [Color(0.93, 0.94, 0.95), Color(0.09, 0.1, 0.11), Color(0.92, 0.36, 0.06), Color(0.12, 0.3, 0.6), Color(0.35, 0.38, 0.28)]


## Vehicle node with spinning propellers (meta "props") and its label instance
static func vehicle(kind: String, variant := 0, build: Build = null) -> Node3D:
	var detailed := rig(kind, variant, build)
	if detailed:
		return detailed
	var root := Node3D.new()
	var mi := MeshInstance3D.new()
	mi.mesh = _built(build, variant) if build else make(kind, variant)
	root.add_child(mi)
	var inst := Labeler.new_instance(class_of(kind), root)
	root.set_meta("inst", inst)
	Labeler.tag(mi, class_of(kind), inst)
	var props := []
	var spots := []
	if build:
		var dia: float = build.dia
		for m in build.motors():
			spots.append([Transform3D(Basis(), Vector3(m[0], -m[1], _mot_h(build) + build.arm * 0.01)), dia / 2.0, m[2], int(Build.PROPS[build.d["prop"]][2])])
		if float(build.d["load"]) >= 40.0:
			var man := MeshInstance3D.new()
			man.mesh = make("person", 2)
			man.basis = Basis(Vector3(1, 0, 0), Vector3(0, 0, 1), Vector3(0, -1, 0)) * 0.92
			man.position = Vector3(0.05, 0, -build.gear() + 0.12)
			root.add_child(man)
	elif kind == "copter":
		for m in Airframe.MOTORS:
			spots.append([Transform3D(Basis(), Vector3(m[0], -m[1], 0.052)), 0.125, m[2]])
	elif kind == "plane":
		spots.append([Transform3D(Basis(Vector3(0, 0, -1), Vector3(0, 1, 0), Vector3(1, 0, 0)), Vector3(0.52, 0, 0.0)), 0.15, 1.0])
	for s in spots:
		var p := MeshInstance3D.new()
		p.mesh = _prop(s[1], s[3] if s.size() > 3 else 2)
		p.transform = s[0]
		p.set_meta("dir", s[2])
		root.add_child(p)
		Labeler.tag(p, class_of(kind), inst)
		var d := MeshInstance3D.new()
		var dm := CylinderMesh.new()
		dm.top_radius = s[1]; dm.bottom_radius = s[1]; dm.height = 0.002; dm.rings = 0
		var mt := StandardMaterial3D.new()
		mt.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
		mt.albedo_color = Color(0.08, 0.08, 0.09, 0.22)
		mt.cull_mode = BaseMaterial3D.CULL_DISABLED
		dm.material = mt
		d.mesh = dm
		d.rotation = Vector3(PI / 2, 0, 0)
		d.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		d.visible = false
		p.add_child(d)
		props.append(p)
	root.set_meta("props", props)
	return root


## Moves the parts of any vehicle model. s: see ModelRig.animate
static func drive(root: Node3D, s: Dictionary, dt: float) -> void:
	if root is ModelRig:
		root.animate(s, dt)
	else:
		spin(root, s.get("throttle", 0.0), dt)


static func spin(root: Node3D, throttle: float, dt: float) -> void:
	if root is ModelRig:
		root.animate({"throttle": throttle, "armed": throttle > 0.0}, dt)
		return
	for p in root.get_meta("props", []):
		if throttle > 0.02:
			p.rotate_object_local(Vector3(0, 0, 1), float(p.get_meta("dir")) * (6.0 + 40.0 * throttle) * dt * 2.0)
		p.get_child(p.get_child_count() - 1).visible = throttle > 0.05


static func _mot_h(b: Build) -> float:
	return clampf(b.arm * 0.16, 0.012, 0.16)


## Copter of the configurator: size, arms, motors, battery and load as chosen
static func _built(b: Build, v: int) -> ArrayMesh:
	var k := Kit.new()
	var r := b.arm
	var body := Kit.mat(BODY[(v + 2) % BODY.size()], 0.35)
	var dark := Kit.mat(Color(0.045, 0.05, 0.055), 0.45, 0.25)
	var alu := Kit.mat(Color(0.6, 0.62, 0.65), 0.3, 0.9)
	var bat := Kit.mat(Color(0.08, 0.09, 0.12), 0.6)
	var cabin := float(b.d["load"]) >= 40.0
	var br := b.body_r()
	var h := _mot_h(b)
	var mr := clampf(0.0095 * pow(float(Build.MOTORS[b.d["motor"]]["g"]) / 10.0, 0.40), 0.007, 0.16)
	k.box(dark, Vector3(0, 0, 0), Vector3(br * 2.1, br * 1.3, r * 0.03))
	k.box(dark, Vector3(0, 0, h * 0.8), Vector3(br * 1.9, br * 1.1, r * 0.02))
	for x in [-1.0, 1.0]:
		for y in [-1.0, 1.0]:
			k.rod(alu, Vector3(x * br * 0.8, y * br * 0.45, 0), Vector3(x * br * 0.8, y * br * 0.45, h * 0.8), r * 0.012, -1, 8)
	k.ball(body, Vector3(br * 0.1, 0, h * 0.5), Vector3(br * 1.8, br * 0.9, h * 1.0), 20)
	var vol := Build.bat_mass(b.d) / 2000.0                       # about 2 kg per litre
	var bs := pow(vol / 2.0, 1.0 / 3.0)
	k.box(bat, Vector3(-br * 0.1, 0, h * 0.8 + bs * 0.45 + r * 0.01), Vector3(bs * 2.2, bs, bs * 0.9))
	k.box(Kit.mat(Color(0.95, 0.65, 0.05), 0.5), Vector3(-br * 0.1, 0, h * 0.8 + bs * 0.45 + r * 0.01), Vector3(bs * 0.25, bs * 1.02, bs * 0.92))
	for m in b.motors():
		var p := Vector3(m[0], -m[1], 0.0)
		k.rod(dark, p.normalized() * br * 0.5, p, maxf(r * 0.035, 0.004), maxf(r * 0.026, 0.003))
		k.rod(alu, p + Vector3(0, 0, -mr * 0.25), p + Vector3(0, 0, h * 0.55), mr)
		k.rod(dark, p + Vector3(0, 0, h * 0.55), p + Vector3(0, 0, h), mr * 0.95, mr * 0.3)
		k.ball(Kit.mat(Color(0.1, 1.0, 0.25) if m[0] < 0.0 else Color(1.0, 0.12, 0.08), 0.5, 0.0, 4.0), p + Vector3(0, 0, -mr * 0.5), Vector3(mr, mr, mr * 0.6), 8)
	var g := b.gear()
	for y in [-1.0, 1.0]:
		for x in [-1.0, 1.0]:
			k.rod(dark, Vector3(x * r * 0.3, y * br * 0.5, 0), Vector3(x * r * 0.4, y * r * 0.55, -g + r * 0.02), r * 0.018, -1, 8)
		k.rod(dark, Vector3(-r * 0.5, y * r * 0.55, -g + r * 0.02), Vector3(r * 0.5, y * r * 0.55, -g + r * 0.02), r * 0.02, -1, 8)
	k.rod(dark, Vector3(br * 1.0, 0, h * 0.35), Vector3(br * 1.35, 0, h * 0.35), br * 0.13)
	k.rod(Kit.mat(Color(0.05, 0.08, 0.16), 0.05, 0.6), Vector3(br * 1.35, 0, h * 0.35), Vector3(br * 1.42, 0, h * 0.35), br * 0.10)
	var load := float(b.d["load"])
	if cabin:                             # floor, seat and a cage around the person
		k.box(alu, Vector3(0, 0, -g + 0.09), Vector3(1.0, 0.8, 0.04))
		for x in [-0.5, 0.5]:
			for y in [-0.45, 0.45]:
				k.rod(alu, Vector3(x, y, -g + 0.09), Vector3(x, y, 1.5), 0.022, -1, 8)
		k.box(dark, Vector3(0, 0, 1.52), Vector3(1.1, 1.0, 0.04))
	elif load > 0.0:
		var ls := minf(pow(load / 900.0, 1.0 / 3.0), g * 1.2)
		k.box(Kit.mat(Color(0.42, 0.30, 0.17), 0.9), Vector3(0, 0, -ls * 0.42 - r * 0.02), Vector3(ls * 1.25, ls, ls * 0.8))
	return k.build()


static func _prop(r: float, blades := 2) -> ArrayMesh:
	var key := "prop%.3f_%d" % [r, blades]
	if blades > 2 and not _cache.has(key):
		var k3 := Kit.new()
		var m3 := Kit.mat(Color(0.75, 0.22, 0.05), 0.35)
		for i in blades:
			var a := i * TAU / blades
			k3.add(m3, _blade(r), Transform3D(Basis(Vector3(0, 0, 1), a), Vector3.ZERO))
		k3.rod(m3, Vector3(0, 0, -r * 0.05), Vector3(0, 0, r * 0.09), r * 0.09)
		_cache[key] = k3.build()
	if not _cache.has(key):
		var k := Kit.new()
		var m := Kit.mat(Color(0.06, 0.06, 0.07), 0.4)
		var w := r * 0.176
		k.box(m, Vector3(r * 0.5, 0, 0), Vector3(r, w, r * 0.024), Vector3(0.22, 0, 0))
		k.box(m, Vector3(-r * 0.5, 0, 0), Vector3(r, w, r * 0.024), Vector3(-0.22, 0, 0))
		k.rod(m, Vector3(0, 0, -r * 0.05), Vector3(0, 0, r * 0.1), r * 0.088)
		_cache[key] = k.build()
	return _cache[key]


static func _blade(r: float) -> Mesh:
	var b := BoxMesh.new()
	b.size = Vector3(r, r * 0.2, r * 0.025)
	var st := SurfaceTool.new()
	st.append_from(b, 0, Transform3D(Basis(Vector3(1, 0, 0), 0.28), Vector3(r * 0.5, 0, 0)))
	return st.commit()


static func _copter(v: int) -> ArrayMesh:
	var k := Kit.new()
	var body := Kit.mat(BODY[v % BODY.size()], 0.35)
	var dark := Kit.mat(Color(0.05, 0.055, 0.06), 0.5, 0.2)
	var alu := Kit.mat(Color(0.6, 0.62, 0.65), 0.3, 0.9)
	k.ball(body, Vector3(0, 0, 0.012), Vector3(0.27, 0.15, 0.085), 24)
	k.box(dark, Vector3(0, 0, -0.012), Vector3(0.20, 0.10, 0.035))
	k.box(dark, Vector3(-0.02, 0, 0.055), Vector3(0.10, 0.045, 0.012))
	k.rod(dark, Vector3(-0.05, 0, 0.05), Vector3(-0.05, 0, 0.105), 0.004)
	k.ball(body, Vector3(-0.05, 0, 0.11), Vector3(0.05, 0.05, 0.014))
	for m in Airframe.MOTORS:
		var p := Vector3(m[0], -m[1], 0.0)
		var front: bool = m[0] > 0.0
		k.rod(dark, Vector3(signf(p.x) * 0.05, signf(p.y) * 0.04, 0.0), p, 0.012, 0.009)
		k.rod(alu, p + Vector3(0, 0, -0.012), p + Vector3(0, 0, 0.038), 0.018)
		k.rod(dark, p + Vector3(0, 0, 0.038), p + Vector3(0, 0, 0.05), 0.017, 0.006)
		k.ball(Kit.mat(Color(0.1, 1.0, 0.25) if not front else Color(1.0, 0.12, 0.08), 0.5, 0.0, 4.0), p + Vector3(0, 0, -0.018), Vector3(0.018, 0.018, 0.01), 8)
	for sy in [-1.0, 1.0]:
		k.rod(dark, Vector3(0.05, sy * 0.06, -0.02), Vector3(0.05, sy * 0.12, -0.092), 0.005)
		k.rod(dark, Vector3(-0.05, sy * 0.06, -0.02), Vector3(-0.05, sy * 0.12, -0.092), 0.005)
		k.rod(dark, Vector3(-0.12, sy * 0.12, -0.094), Vector3(0.12, sy * 0.12, -0.094), 0.006)
	k.ball(dark, Vector3(0.105, 0, -0.045), Vector3(0.05, 0.05, 0.05))
	k.rod(Kit.mat(Color(0.05, 0.08, 0.16), 0.05, 0.6), Vector3(0.12, 0, -0.045), Vector3(0.137, 0, -0.045), 0.015)
	return k.build()


static func _plane(v: int) -> ArrayMesh:
	var k := Kit.new()
	var body := Kit.mat(BODY[v % BODY.size()], 0.4)
	var trim := Kit.mat(BODY[(v + 2) % BODY.size()], 0.4)
	var dark := Kit.mat(Color(0.05, 0.055, 0.06), 0.35, 0.1)
	k.ball(body, Vector3(0.12, 0, 0.0), Vector3(0.80, 0.17, 0.19), 24)
	k.rod(body, Vector3(0.05, 0, 0.015), Vector3(-0.85, 0, 0.045), 0.07, 0.022)
	k.ball(dark, Vector3(0.18, 0, 0.07), Vector3(0.28, 0.11, 0.10), 20)
	k.rod(trim, Vector3(0.49, 0, 0), Vector3(0.56, 0, 0), 0.03, 0.004)
	for s in [-1.0, 1.0]:
		k.box(body, Vector3(0.0, s * 0.34, 0.085), Vector3(0.30, 0.68, 0.028), Vector3(s * 0.05, 0, 0))
		k.box(trim, Vector3(0.0, s * 0.81, 0.108), Vector3(0.27, 0.27, 0.022), Vector3(s * 0.05, 0, s * -0.06))
		k.box(dark, Vector3(-0.155, s * 0.62, 0.095), Vector3(0.045, 0.44, 0.012), Vector3(s * 0.05, 0, 0))
		k.box(body, Vector3(-0.80, s * 0.16, 0.05), Vector3(0.17, 0.32, 0.014))
		k.rod(dark, Vector3(-0.06, s * 0.06, -0.06), Vector3(-0.08, s * 0.22, -0.13), 0.007)
		k.rod(dark, Vector3(-0.08, s * 0.205, -0.135), Vector3(-0.08, s * 0.235, -0.135), 0.06, -1, 18)
	k.box(trim, Vector3(-0.81, 0, 0.16), Vector3(0.16, 0.014, 0.24), Vector3(0, -0.25, 0))
	k.rod(dark, Vector3(0.35, 0, -0.06), Vector3(0.35, 0, -0.14), 0.007)
	k.rod(dark, Vector3(0.35, -0.013, -0.145), Vector3(0.35, 0.013, -0.145), 0.05, -1, 18)
	return k.build()


static func _rover(v: int) -> ArrayMesh:
	var k := Kit.new()
	var body := Kit.mat(BODY[(v + 2) % BODY.size()], 0.45)
	var dark := Kit.mat(Color(0.045, 0.047, 0.05), 0.85)
	var alu := Kit.mat(Color(0.55, 0.57, 0.6), 0.35, 0.8)
	k.box(alu, Vector3(0, 0, -0.02), Vector3(0.60, 0.28, 0.05))
	k.box(body, Vector3(-0.03, 0, 0.055), Vector3(0.46, 0.26, 0.10))
	k.box(body, Vector3(0.23, 0, 0.035), Vector3(0.10, 0.24, 0.05), Vector3(0, 0.45, 0))
	k.box(dark, Vector3(-0.06, 0, 0.11), Vector3(0.30, 0.20, 0.012))
	for x in [-0.26, 0.26]:
		for s in [-1.0, 1.0]:
			k.rod(dark, Vector3(x, s * 0.15, -0.045), Vector3(x, s * 0.23, -0.045), 0.092, -1, 24)
			k.rod(alu, Vector3(x, s * 0.228, -0.045), Vector3(x, s * 0.235, -0.045), 0.05, -1, 16)
	k.rod(alu, Vector3(0.10, 0, 0.11), Vector3(0.10, 0, 0.26), 0.008)
	k.rod(dark, Vector3(0.10, 0, 0.26), Vector3(0.10, 0, 0.32), 0.035, -1, 20)
	k.rod(alu, Vector3(-0.2, 0.08, 0.10), Vector3(-0.2, 0.08, 0.34), 0.003)
	k.box(dark, Vector3(0.25, 0, 0.085), Vector3(0.04, 0.09, 0.035))
	return k.build()


static func _person(v: int) -> ArrayMesh:
	var k := Kit.new()
	var tops := [Color(0.85, 0.3, 0.08), Color(0.12, 0.22, 0.42), Color(0.75, 0.76, 0.72), Color(0.16, 0.3, 0.17), Color(0.5, 0.08, 0.1)]
	var top := Kit.mat(tops[v % tops.size()], 0.95)
	var legs := Kit.mat([Color(0.08, 0.1, 0.16), Color(0.2, 0.18, 0.14), Color(0.06, 0.06, 0.07)][v % 3], 0.95)
	var skin := Kit.mat([Color(0.72, 0.5, 0.38), Color(0.4, 0.26, 0.18), Color(0.85, 0.64, 0.5)][v % 3], 0.8)
	var sw := 0.16 if v % 2 == 0 else 0.05
	for s in [-1.0, 1.0]:
		k.rod(legs, Vector3(s * sw, 0.06, s * 0.09), Vector3(0, 0.88, s * 0.08), 0.055, 0.08)
		k.box(legs, Vector3(s * sw + 0.05, 0.04, s * 0.09), Vector3(0.26, 0.08, 0.10))
		k.rod(top, Vector3(0, 1.40, s * 0.19), Vector3(-s * sw * 0.8, 1.12, s * 0.25), 0.05, 0.043)
		k.rod(skin, Vector3(-s * sw * 0.8, 1.12, s * 0.25), Vector3(0.06 - s * sw, 0.88, s * 0.24), 0.04, 0.032)
	k.ball(top, Vector3(0, 1.17, 0), Vector3(0.27, 0.70, 0.42))
	k.rod(skin, Vector3(0, 1.45, 0), Vector3(0, 1.56, 0), 0.05)
	k.ball(skin, Vector3(0.01, 1.65, 0), Vector3(0.20, 0.25, 0.17))
	k.ball(legs, Vector3(-0.015, 1.70, 0), Vector3(0.21, 0.19, 0.185))
	return k.build()


static func _car(v: int) -> ArrayMesh:
	var k := Kit.new()
	var cols := [Color(0.8, 0.81, 0.82), Color(0.05, 0.055, 0.065), Color(0.5, 0.04, 0.05), Color(0.06, 0.16, 0.36), Color(0.42, 0.44, 0.45), Color(0.8, 0.78, 0.7)]
	var paint := Kit.mat(cols[v % cols.size()], 0.22, 0.35)
	var glass := Kit.mat(Color(0.02, 0.03, 0.04), 0.06, 0.5)
	var dark := Kit.mat(Color(0.03, 0.03, 0.033), 0.9)
	var van := v % 3 == 2
	k.box(paint, Vector3(0, 0.58, 0), Vector3(4.35, 0.52, 1.78))
	k.box(dark, Vector3(0, 0.33, 0), Vector3(4.2, 0.16, 1.7))
	var h := 0.85 if van else 0.56
	var x0 := -2.1 if van else -1.75
	var x1 := 0.75
	var st := SurfaceTool.new()          # cabin: trapezium
	for part in [[glass, 0.0, 0.0], [paint, h - 0.05, 0.05]]:
		var y0: float = 0.84 + part[1]
		var y1: float = 0.84 + h + part[2]
		var ix := 0.12 if van else 0.55
		var f0: float = part[1] / h
		var b := [Vector3(x0 + ix * f0, y0, 0.8 - 0.12 * f0), Vector3(x1 - 0.75 * f0, y0, 0.8 - 0.12 * f0)]
		var t := [Vector3(x0 + ix, y1, 0.68), Vector3(x1 - 0.75, y1, 0.68)]
		var c := [b[0], b[1], Vector3(b[1].x, y0, -b[1].z), Vector3(b[0].x, y0, -b[0].z), t[0], t[1], Vector3(t[1].x, y1, -0.68), Vector3(t[0].x, y1, -0.68)]
		st.begin(Mesh.PRIMITIVE_TRIANGLES)
		for f in [[0, 1, 5, 4], [1, 2, 6, 5], [2, 3, 7, 6], [3, 0, 4, 7], [4, 5, 6, 7]]:
			for i in [0, 1, 2, 0, 2, 3]:
				st.set_uv(Vector2.ZERO)
				st.add_vertex(c[f[i]])
		st.generate_normals()
		st.generate_tangents()
		k.add(part[0], st.commit(), Transform3D())
		st.clear()
	for x in [-1.35, 1.38]:
		for s in [-1.0, 1.0]:
			k.rod(dark, Vector3(x, 0.33, s * 0.72), Vector3(x, 0.33, s * 0.92), 0.33, -1, 20)
			k.rod(Kit.mat(Color(0.5, 0.52, 0.54), 0.3, 0.8), Vector3(x, 0.33, s * 0.90), Vector3(x, 0.33, s * 0.925), 0.2, -1, 12)
	for s in [-1.0, 1.0]:
		k.box(Kit.mat(Color(1.0, 0.97, 0.9), 0.1, 0.0, 0.5), Vector3(2.16, 0.66, s * 0.66), Vector3(0.05, 0.14, 0.34))
		k.box(Kit.mat(Color(0.7, 0.02, 0.02), 0.2, 0.0, 0.4), Vector3(-2.16, 0.68, s * 0.68), Vector3(0.05, 0.14, 0.30))
	return k.build()


static func _tree(v: int) -> ArrayMesh:
	var k := Kit.new()
	var rng := RandomNumberGenerator.new()
	rng.seed = 100 + v
	var bark := Kit.mat(Color(0.16, 0.115, 0.08) if v % 3 != 1 else Color(0.62, 0.6, 0.55), 1.0)
	if v % 3 == 0:                      # spruce
		var g := Kit.mat(Color(0.065, 0.14, 0.065), 1.0)
		k.rod(bark, Vector3.ZERO, Vector3(0, 3.0, 0), 0.17, 0.10, 8)
		for i in 7:
			var y := 1.2 + i * 1.15
			var r := 2.0 * (1.0 - i / 7.6)
			k.rod(g, Vector3(rng.randf_range(-0.1, 0.1), y, rng.randf_range(-0.1, 0.1)), Vector3(0, y + 2.0, 0), r, 0.02, 9)
	else:                               # birch or oak: clumps of leaves
		var c := Color(0.22, 0.32, 0.08) if v % 3 == 1 else Color(0.13, 0.225, 0.06)
		var ht := 7.5 if v % 3 == 1 else 6.0
		k.rod(bark, Vector3.ZERO, Vector3(0, ht * 0.8, 0), 0.15, 0.05, 8)
		for i in 15:
			var a := rng.randf() * TAU
			var y := rng.randf_range(ht * 0.38, ht)
			var r: float = rng.randf_range(0.2, 1.0) * (1.4 if v % 3 == 1 else 2.0) * sin(PI * clampf((y / ht - 0.25) * 1.15, 0.05, 0.98))
			var s := rng.randf_range(1.0, 1.9)
			k.ball(Kit.mat(c * rng.randf_range(0.75, 1.3), 1.0) if i < 4 else k._st.keys()[1 + i % 3], Vector3(cos(a) * r, y, sin(a) * r), Vector3(s, s * 0.75, s), 8)
	return k.build()


static func _container(v: int) -> ArrayMesh:
	var k := Kit.new()
	var cols := [Color(0.07, 0.2, 0.36), Color(0.45, 0.1, 0.06), Color(0.2, 0.32, 0.24), Color(0.62, 0.42, 0.1)]
	var m := Kit.mat(cols[v % 4], 0.6, 0.15)
	k.box(m, Vector3(0, 1.3, 0), Vector3(6.0, 2.5, 2.34))
	for i in 24:
		for s in [-1.0, 1.0]:
			k.box(m, Vector3(-2.88 + i * 0.25, 1.3, s * 1.19), Vector3(0.12, 2.3, 0.05))
	for x in [-3.0, 3.0]:
		for z in [-1.18, 1.18]:
			k.box(m, Vector3(x, 1.3, z), Vector3(0.12, 2.6, 0.12))
	for z in [-0.7, -0.25, 0.25, 0.7]:
		k.rod(Kit.mat(Color(0.7, 0.7, 0.7), 0.4, 0.6), Vector3(3.04, 0.2, z), Vector3(3.04, 2.4, z), 0.02, -1, 6)
	return k.build()


static func _anchor(_v: int) -> ArrayMesh:
	var k := Kit.new()
	var dark := Kit.mat(Color(0.08, 0.085, 0.09), 0.5)
	for i in 3:
		var a := i * TAU / 3.0
		k.rod(dark, Vector3(cos(a) * 0.45, 0, sin(a) * 0.45), Vector3(0, 0.9, 0), 0.015, -1, 6)
	k.rod(dark, Vector3(0, 0.8, 0), Vector3(0, 1.0, 0), 0.02, -1, 8)
	return k.build()
