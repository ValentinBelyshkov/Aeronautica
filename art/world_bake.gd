## Compresses the packed textures (BC7 with mipmaps) and photographs the trees from 64 sides for the far version.
## godot --path sim -s art/world_bake.gd -- PACKED_DIR TEXTURES_DIR [textures] [trees]      (normally started by art/world.py)
extends SceneTree

const VIEWS := 8                       # views along a side of the sheet: half sphere, octahedral map
const CELL := 160


func _initialize() -> void:
	_go()


func _go() -> void:
	await process_frame
	ProjectSettings.set_setting("rendering/textures/vram_compression/compress_with_gpu", false)      # the GPU packer leaves broken blocks
	var a := OS.get_cmdline_user_args()
	var what := a.slice(2)
	if what.is_empty() or "textures" in what:
		for f in DirAccess.get_files_at(a[0]):
			if f.ends_with(".png"):
				var img := Image.load_from_file(a[0].path_join(f))
				_store(img, a[1].path_join("world_" + f.get_basename() + ".res"), f.ends_with("_a.png"))
	if what.is_empty() or "trees" in what:
		for v in 6:
			await _tree(v, a[1])
	quit()


func _store(img: Image, path: String, srgb: bool) -> void:
	img.generate_mipmaps()
	var was := img.duplicate() as Image
	if img.get_format() == Image.FORMAT_L8:
		img.compress(Image.COMPRESS_S3TC, Image.COMPRESS_SOURCE_GENERIC)
	elif not path.contains("_mask"):           # four unrelated pictures in one do not pack well
		img.compress(Image.COMPRESS_BPTC, Image.COMPRESS_SOURCE_SRGB if srgb else Image.COMPRESS_SOURCE_GENERIC)
	var e := ResourceSaver.save(ImageTexture.create_from_image(img), path, ResourceSaver.FLAG_COMPRESS)
	var back := img.duplicate() as Image
	if back.is_compressed():
		back.decompress()
	back.convert(was.get_format())
	var worst := 0.0
	for l in was.get_mipmap_count() - 1:       # the small levels too
		worst = maxf(worst, _level(was, l).compute_image_metrics(_level(back, l), false)["root_mean_squared"])
	if worst > 14.0:
		printerr("badly packed: ", path)
	print(path.get_file(), " error ", snappedf(worst, 0.01), " ", img.get_size(), " ", error_string(e), " ", FileAccess.open(path, FileAccess.READ).get_length() / 1024, " kB")


func _level(img: Image, l: int) -> Image:
	var n := 1 << l
	var from := img.get_mipmap_offset(l)
	var to := img.get_mipmap_offset(l + 1) if l < img.get_mipmap_count() else img.get_data_size()
	return Image.create_from_data(maxi(img.get_width() / n, 1), maxi(img.get_height() / n, 1), false, img.get_format(), img.get_data().slice(from, to))


func _tree(v: int, out: String) -> void:
	var F = load("res://world/foliage.gd")
	var ready: ArrayMesh = F.merged(v, {"bark": null, "leaf": null})
	print("tree %d mesh %s" % [v, error_string(ResourceSaver.save(ready, out.path_join("world_tree_%d_mesh.res" % v), ResourceSaver.FLAG_COMPRESS))])
	if OS.has_environment("WORLD_MESH_ONLY"):
		return
	F._cache.erase("tree%d" % v)
	var mesh: ArrayMesh = F.tree(v)
	var ball: Vector4 = F.ball(mesh)
	var vp := SubViewport.new()
	vp.size = Vector2i(CELL * 3, CELL * 3)
	vp.transparent_bg = true
	vp.own_world_3d = true
	vp.msaa_3d = Viewport.MSAA_4X
	vp.render_target_update_mode = SubViewport.UPDATE_DISABLED
	root.add_child(vp)
	var mi := MeshInstance3D.new()
	mi.mesh = mesh
	mi.lod_bias = 100.0
	vp.add_child(mi)
	var env := Environment.new()
	env.background_mode = Environment.BG_COLOR
	env.background_color = Color(0, 0, 0, 0)
	env.ambient_light_source = Environment.AMBIENT_SOURCE_DISABLED
	env.tonemap_mode = Environment.TONE_MAPPER_LINEAR
	var cam := Camera3D.new()
	cam.environment = env
	cam.projection = Camera3D.PROJECTION_ORTHOGONAL
	cam.size = ball.w * 2.0
	cam.near = 0.1
	cam.far = ball.w * 6.0
	vp.add_child(cam)
	for part in 2:
		var sheet := Image.create(VIEWS * CELL, VIEWS * CELL, false, Image.FORMAT_RGBA8)
		for s in mesh.get_surface_count():
			var src: ShaderMaterial = mesh.surface_get_material(s)
			var m := ShaderMaterial.new()
			m.shader = load("res://shaders/world_%s_bake.gdshader" % ("leaf" if src.shader.resource_path.contains("leaf") else "bark"))
			for u in src.shader.get_shader_uniform_list():
				m.set_shader_parameter(u["name"], src.get_shader_parameter(u["name"]))
			m.set_shader_parameter("bake_normal", part == 1)
			mi.set_surface_override_material(s, m)
		for j in VIEWS:
			for i in VIEWS:
				var d: Vector3 = F.view_dir(Vector2(i, j) / (VIEWS - 1.0))
				var b: Basis = F.view_basis(d)
				var c := Vector3(ball.x, ball.y, ball.z)
				cam.global_transform = Transform3D(b, c + d * ball.w * 3.0)
				vp.render_target_update_mode = SubViewport.UPDATE_ONCE
				if i + j == 0:
					for k in 4:
						await process_frame
					vp.render_target_update_mode = SubViewport.UPDATE_ONCE
				await RenderingServer.frame_post_draw
				var img := vp.get_texture().get_image()
				img.convert(Image.FORMAT_RGBA8)
				_spread(img)
				img.resize(CELL, CELL, Image.INTERPOLATE_TRILINEAR)
				sheet.blit_rect(img, Rect2i(0, 0, CELL, CELL), Vector2i(i, j) * CELL)
		_store(sheet, out.path_join("world_tree_%d_%s.res" % [v, "an"[part]]), part == 0)
		if OS.has_environment("WORLD_PEEK"):
			sheet.save_png(OS.get_environment("WORLD_PEEK").path_join("tree_%d_%d.png" % [v, part]))
	vp.queue_free()


## Fills the colour of empty pixels with the average, so that mipmaps do not get dark edges
func _spread(img: Image) -> void:
	img.fix_alpha_edges()
	var d := img.get_data()
	var s := [0, 0, 0, 0]
	for i in range(0, d.size(), 28):
		if d[i + 3] > 127:
			s[0] += d[i]; s[1] += d[i + 1]; s[2] += d[i + 2]; s[3] += 1
	var n := maxi(s[3], 1)
	var r := int(s[0] / n); var g := int(s[1] / n); var b := int(s[2] / n)
	for i in range(0, d.size(), 4):
		if d[i + 3] < 8 and d[i] + d[i + 1] + d[i + 2] < 12:
			d[i] = r; d[i + 1] = g; d[i + 2] = b
	img.set_data(img.get_width(), img.get_height(), false, Image.FORMAT_RGBA8, d)
