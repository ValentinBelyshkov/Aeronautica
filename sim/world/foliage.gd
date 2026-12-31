## Trees with real leaves near the camera. Textures are drawn by code, no asset files.
class_name Foliage
extends RefCounted

static var _mats := {}


static func tree(v: int) -> ArrayMesh:
	return _spruce(v) if v % 3 == 0 else _leafy(v)


static func _blob(img: Image, c: Vector2, ang: float, l: float, w: float, col: Color) -> void:
	var d := Vector2(cos(ang), sin(ang))
	var n := Vector2(-d.y, d.x)
	for y in range(maxi(int(c.y - l), 0), mini(int(c.y + l) + 1, img.get_height())):
		for x in range(maxi(int(c.x - l), 0), mini(int(c.x + l) + 1, img.get_width())):
			var p := Vector2(x, y) - c
			var u := p.dot(d) / l
			var h := p.dot(n) / (w * (1.0 - 0.45 * u))
			if u * u + h * h < 1.0:
				img.set_pixel(x, y, Color(col * (0.88 + 0.22 * absf(h)) if absf(h) > 0.12 else col * 1.25, 1.0))


static func _mat(kind: String) -> ShaderMaterial:
	if _mats.has(kind):
		return _mats[kind]
	var rng := RandomNumberGenerator.new()
	rng.seed = 21
	var img := Image.create(256, 256, false, Image.FORMAT_RGBA8)
	if kind == "leaf":
		img.fill(Color(0.35, 0.42, 0.16, 0.0))
		for i in 95:
			var r := 104.0 * sqrt(rng.randf())
			var a := rng.randf() * TAU
			_blob(img, Vector2(128, 128) + Vector2(cos(a), sin(a)) * r, a + rng.randf_range(-0.9, 0.9), rng.randf_range(13, 20), rng.randf_range(6, 9),
				Color(0.42, 0.50, 0.19) * rng.randf_range(0.6, 1.15))
	else:
		img.fill(Color(0.17, 0.25, 0.14, 0.0))
		for i in 330:                 # a flat spruce branch, root on the left
			var u := i / 330.0
			var side := 1.0 if i % 2 else -1.0
			var root := Vector2(6 + 236 * u, 128)
			var ln := (1.0 - u * 0.86) * 104.0 * rng.randf_range(0.7, 1.0)
			var dir := Vector2(0.62, side * 0.78)
			var base := Color(0.17, 0.27, 0.14) * rng.randf_range(0.65, 1.25)
			for k in int(ln):
				var p := root + dir * k + Vector2(0, 0.0012 * k * k * side * -1.0)
				if (k / 3 + i) % 5 == 4:
					continue
				for o in 2:
					var q := Vector2i(p) + Vector2i(o, 0)
					if q.x >= 0 and q.y >= 0 and q.x < 256 and q.y < 256:
						img.set_pixelv(q, Color(base * (0.8 + 0.5 * k / 104.0), 1.0))
	img.generate_mipmaps()
	var m := ShaderMaterial.new()
	m.shader = load("res://shaders/leaves.gdshader")
	m.set_shader_parameter("tex", ImageTexture.create_from_image(img))
	m.set_shader_parameter("sway", 1.0 if kind == "leaf" else 0.5)
	_mats[kind] = m
	return m


static func _card(st: SurfaceTool, c: Vector3, x: Vector3, y: Vector3, n: Vector3, col: Color) -> void:
	var p := [c - x - y, c + x - y, c + x + y, c - x + y]
	var uv := [Vector2(0, 1), Vector2(1, 1), Vector2(1, 0), Vector2(0, 0)]
	for i in [0, 1, 2, 0, 2, 3]:
		st.set_color(col)
		st.set_normal(n)
		st.set_uv(uv[i])
		st.add_vertex(p[i])


static func _join(k: Kit, st: SurfaceTool, m: Material) -> ArrayMesh:
	var out := k.build()
	st.commit(out)
	out.surface_set_material(out.get_surface_count() - 1, m)
	return out


static func _leafy(v: int) -> ArrayMesh:
	var birch := v % 3 == 1
	var rng := RandomNumberGenerator.new()
	rng.seed = 300 + v
	var k := Kit.new()
	var bark := Kit.mat(Color(0.62, 0.6, 0.55) if birch else Color(0.15, 0.11, 0.08), 0.95)
	var ht := 8.2 if birch else 7.0
	var c := Vector3(0, ht * 0.62, 0)
	var r := Vector3(1.9, ht * 0.40, 1.9) if birch else Vector3(2.9, ht * 0.40, 2.9)
	k.rod(bark, Vector3.ZERO, Vector3(0.1, ht * 0.85, 0.05), 0.16 if birch else 0.24, 0.04, 9)
	var tint := Color(1.0, 1.02, 0.8) if birch else Color(0.68, 0.82, 0.62)
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	for i in 9:
		var a := i * 2.4
		var d := Vector3(cos(a), rng.randf_range(0.25, 0.8), sin(a)).normalized()
		var y := ht * rng.randf_range(0.28, 0.6)
		k.rod(bark, Vector3(0, y, 0), Vector3(0, y, 0) + d * r.x * 0.85, 0.05, 0.012, 5)
	for i in 105:
		var d := Vector3(rng.randfn(), rng.randfn(), rng.randfn()).normalized()
		var f := pow(rng.randf(), 0.4)
		var lump := 0.82 + 0.25 * sin(d.x * 5.0 + v) * cos(d.z * 4.0 + d.y * 3.0)
		var p := c + d * r * f * lump
		var x := Vector3(rng.randfn(), rng.randfn() * 0.6, rng.randfn()).normalized()
		var y := x.cross(d if absf(x.dot(d)) < 0.95 else Vector3.UP).normalized()
		var s := rng.randf_range(0.55, 0.9) * (0.85 if birch else 1.1)
		var light := lerpf(0.42, 1.12, f) * lerpf(0.75, 1.1, d.y * 0.5 + 0.5) * rng.randf_range(0.85, 1.12)
		_card(st, p, x * s, y * s, (d + Vector3(0, 0.35, 0)).normalized(), Color(tint * light, 1.0))
	return _join(k, st, _mat("leaf"))


static func _spruce(v: int) -> ArrayMesh:
	var rng := RandomNumberGenerator.new()
	rng.seed = 300 + v
	var k := Kit.new()
	var ht := 10.0
	k.rod(Kit.mat(Color(0.16, 0.115, 0.08), 1.0), Vector3.ZERO, Vector3(0, ht * 0.97, 0), 0.17, 0.02, 8)
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	var tiers := 15
	for i in tiers:
		var u := i / float(tiers - 1)
		var y := lerpf(1.1, ht * 0.95, pow(u, 0.9))
		var l := lerpf(2.35, 0.35, u) * rng.randf_range(0.9, 1.1)
		var n := 8 if u < 0.6 else 5
		for j in n:
			var a := (j + rng.randf_range(-0.25, 0.25)) * TAU / n + i * 0.7
			var o := Vector3(cos(a), 0, sin(a))
			var d := (o + Vector3(0, lerpf(-0.42, 0.45, u) + rng.randf_range(-0.1, 0.1), 0)).normalized()
			var side := Vector3(-sin(a), rng.randf_range(-0.25, 0.25), cos(a)).normalized()
			var ln := l * rng.randf_range(0.85, 1.12)
			var col := Color(Color(1, 1, 1) * lerpf(0.7, 1.1, u) * rng.randf_range(0.85, 1.15), 1.0)
			var nn := (o + Vector3(0, 0.55, 0)).normalized()
			_card(st, Vector3(0, y, 0) + d * ln * 0.5, d * ln * 0.5, side * ln * 0.36, nn, col)
			_card(st, Vector3(0, y - 0.05, 0) + d * ln * 0.5, d * ln * 0.5, (side * 0.45 + Vector3(0, 0.75, 0)).normalized() * ln * 0.27, nn, col * 0.85)
	for j in 3:                      # top
		var a := j * TAU / 3.0
		_card(st, Vector3(0, ht * 0.97, 0), Vector3(0, 0.6, 0), Vector3(cos(a), 0, sin(a)) * 0.2, Vector3(cos(a), 0.6, sin(a)).normalized(), Color(1.1, 1.1, 1.1))
	return _join(k, st, _mat("spruce"))
