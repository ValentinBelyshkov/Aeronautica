## Photographed skies: upper half of a 4K .hdr, the sun cut down (the lamp of the scene replaces it), packed as BC6H.
## godot --headless --path sim -s art/world_sky.gd -- HDRI_DIR TEXTURES_DIR      (normally started by art/world.py sky)
## Prints the height of the sun and its direction in the picture for SKIES in sim/world/sim_world.gd.
extends SceneTree


func _initialize() -> void:
	var a := OS.get_cmdline_user_args()
	for f in DirAccess.get_files_at(a[0]):
		if f.ends_with(".hdr"):
			_sky(a[0].path_join(f), a[1].path_join("sky_" + f.replace("_puresky_4k.hdr", "") + ".res"))
	quit()


func _sky(from: String, to: String) -> void:
	var img := Image.load_from_file(from)
	img.convert(Image.FORMAT_RGBF)
	var w := img.get_width()
	var h := img.get_height() / 2 + 32                      # a strip below the horizon keeps the mipmaps clean
	img.crop(w, h)
	var d := img.get_data().to_float32_array()
	var top := 0.0
	var all := []
	for i in range(0, d.size(), 3 * 97):
		all.append(d[i] * 0.2126 + d[i + 1] * 0.7152 + d[i + 2] * 0.0722)
	all.sort()
	var mid: float = all[all.size() / 2]
	for i in range(0, d.size(), 3):
		top = maxf(top, d[i + 1])
	# the sun: middle of everything close to the brightest
	var c := Vector2.ZERO
	var n := 0.0
	for i in range(0, d.size(), 3):
		if d[i + 1] > top * 0.5:
			c += Vector2(i / 3 % w, i / 3 / w)
			n += 1.0
	c /= n
	var roof := mid * 14.0
	for i in range(0, d.size(), 3):
		var m := maxf(maxf(d[i], d[i + 1]), d[i + 2])
		if m > roof:
			var k := roof / m
			d[i] *= k; d[i + 1] *= k; d[i + 2] *= k
	img = Image.create_from_data(w, h, false, Image.FORMAT_RGBF, d.to_byte_array())
	img.generate_mipmaps()
	img.compress(Image.COMPRESS_BPTC)
	var e := ResourceSaver.save(ImageTexture.create_from_image(img), to, ResourceSaver.FLAG_COMPRESS)
	print("%s elev %.1f az_px %.1f deg, median %.3f, top %.0f (%.0f px), size %s format %d, %s %d kB" % [to.get_file(), 90.0 - (c.y + 0.5) / (w / 2.0) * 180.0, (c.x + 0.5) / w * 360.0, mid, top, n,
		img.get_size(), img.get_format(), error_string(e), FileAccess.open(to, FileAccess.READ).get_length() / 1024])
