## Passport of a run: everything needed to repeat it and to see what has changed since.
class_name Passport
extends RefCounted

const FORMAT := "aeronautica-passport/1"

static var _code := ""


static func versions(v: Vehicle) -> Dictionary:
	return {"app": ProjectSettings.get_setting("application/config/version", ""), "code_sha256": code_hash(),
		"godot": Engine.get_version_info()["string"], "os": OS.get_name(), "gpu": RenderingServer.get_video_adapter_name(), "render": RenderingServer.get_current_rendering_method(),
		"autopilot": v.ap.mav.firmware, "params_sha256": params_hash(v.kind)}


static func params_hash(kind: String) -> String:
	return FileAccess.get_sha256(AppPaths.root().path_join("configs/params/%s.parm" % kind))


## One hash over all scripts, scenes and shaders. In an exported build the sources are packed: hash of the executable.
static func code_hash() -> String:
	if _code == "":
		if not OS.has_feature("editor"):
			_code = FileAccess.get_sha256(OS.get_executable_path())
		else:
			var h := HashingContext.new()
			h.start(HashingContext.HASH_SHA256)
			for p in _files("res://"):
				h.update(p.to_utf8_buffer())
				h.update(FileAccess.get_file_as_bytes(p))
			_code = h.finish().hex_encode()
	return _code


static func _files(d: String) -> Array:
	var out := []
	for f in DirAccess.get_files_at(d):
		if f.get_extension() in ["gd", "tscn", "gdshader", "gdshaderinc", "godot"]:
			out.append(d.path_join(f))
	for s in DirAccess.get_directories_at(d):
		if not s.begins_with("."):
			out.append_array(_files(d.path_join(s)))
	out.sort()
	return out


static func save(dir: String, p: Dictionary) -> void:
	var f := FileAccess.open(dir.path_join("passport.json"), FileAccess.WRITE)
	f.store_string(JSON.stringify(p, "\t"))


## name: folder in runs/. Returns {} when there is no valid passport.
static func read(name: String) -> Dictionary:
	var p := AppPaths.runs().path_join(name.validate_filename()).path_join("passport.json")
	if not FileAccess.file_exists(p):
		return {}
	var d = JSON.parse_string(FileAccess.get_file_as_string(p))
	return d if d is Dictionary and d.get("format", "") == FORMAT else {}


## What differs between the versions of two runs, in plain words
static func changed(a: Dictionary, b: Dictionary) -> Array:
	var names := {"app": "версия симулятора", "code_sha256": "код симулятора", "godot": "версия Godot", "os": "система", "gpu": "видеокарта",
		"autopilot": "прошивка автопилота", "params_sha256": "параметры аппарата"}
	return names.keys().filter(func(k): return a.get(k) != b.get(k)).map(func(k): return names[k])
