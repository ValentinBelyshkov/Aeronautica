## Last step of art/air.py, in Godot without a window: glb of every part -> sim/assets/models/air_<part>.res. Args: from, to, parts
## A file is a plain Resource with meta: parts {name: [mesh with its levels, place, triangles of the shadow]}, marks {name: point}, layers (kit: pictures, there are no textures without a window)
extends SceneTree

const ERR := [0.0016, 0.004, 0.011, 0.030]       # metres of error allowed to each level; the program scales them by lod_bias


func _initialize() -> void:
	var a := OS.get_cmdline_user_args()
	for n in a.slice(2):
		var r := Resource.new()
		pack(r, "%s/air_%s.glb" % [a[0], n])
		if n == "kit":
			r.set_meta("layers", [layers(a[0] + "/air_a.png", true), layers(a[0] + "/air_b.png", false)])
		var to := "%s/air_%s.res" % [a[1], n]
		var e := ResourceSaver.save(r, to, ResourceSaver.FLAG_COMPRESS)
		print("FILE %s %d KB%s" % [to.get_file(), FileAccess.get_file_as_bytes(to).size() / 1024, "" if e == OK else " ERROR %d" % e])
	quit()


func pack(r: Resource, file: String) -> void:
	var d := GLTFDocument.new()
	var st := GLTFState.new()
	if d.append_from_file(file, st) != OK:
		push_error("cannot read " + file)
		return
	var root := d.generate_scene(st)
	var arr := {}
	var at := {}
	var marks := {}
	for x: Node3D in root.find_children("*", "Node3D", true, false):
		var t := Transform3D()
		var p: Node = x
		while p != root:
			t = p.transform * t
			p = p.get_parent()
		if x is MeshInstance3D:
			arr[str(x.name)] = x.mesh.surface_get_arrays(0)
			at[str(x.name)] = t
		elif x is ImporterMeshInstance3D:
			arr[str(x.name)] = x.mesh.get_surface_arrays(0)
			at[str(x.name)] = t
		else:
			marks[str(x.name)] = t.origin
	var parts := {}
	for k: String in arr:
		if "__" in k:
			continue
		var full := tangents(arr[k])
		var lods := {}
		for l in 4:
			var b := tangents(arr["%s__%d" % [k, l + 1]])
			var n: int = full[Mesh.ARRAY_VERTEX].size()
			for c in Mesh.ARRAY_INDEX:
				if full[c] != null:
					full[c].append_array(b[c])
			var ix: PackedInt32Array = b[Mesh.ARRAY_INDEX].duplicate()
			for i in ix.size():
				ix[i] += n
			lods[ERR[l]] = ix
		var m := ArrayMesh.new()
		m.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, full, [], lods, Mesh.ARRAY_FLAG_COMPRESS_ATTRIBUTES)
		var s: Array = arr[k + "__shd"]
		var soup := PackedVector3Array()
		for i in s[Mesh.ARRAY_INDEX]:
			soup.append(s[Mesh.ARRAY_VERTEX][i])
		parts[k] = [m, at[k], soup]
	r.set_meta("parts", parts)
	r.set_meta("marks", marks)
	root.free()


func tangents(a: Array) -> Array:
	var st := SurfaceTool.new()
	st.create_from_arrays(a)
	st.generate_tangents()
	st.optimize_indices_for_cache()
	return st.commit_to_arrays()


## The 4 x 4 pictures of an atlas as layers, compressed for the card
func layers(file: String, color: bool) -> Array[Image]:
	var im := Image.load_from_file(file)
	im.convert(Image.FORMAT_RGBA8)
	var n := im.get_width() / 4
	var l: Array[Image] = []
	for i in 16:
		var p := im.get_region(Rect2i((i % 4) * n, (i / 4) * n, n, n))
		p.generate_mipmaps()
		p.compress(Image.COMPRESS_BPTC, Image.COMPRESS_SOURCE_SRGB if color else Image.COMPRESS_SOURCE_GENERIC)
		l.append(p)
	return l
