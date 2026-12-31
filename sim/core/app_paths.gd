## Where the project lives and which Python to use. Local overrides: configs/local.json (not in git).
class_name AppPaths
extends RefCounted

static var _cfg = null


static func root() -> String:
	if OS.has_feature("editor"):
		return ProjectSettings.globalize_path("res://").trim_suffix("/").get_base_dir()
	return OS.get_executable_path().get_base_dir()


static func cfg() -> Dictionary:
	if _cfg == null:
		var p := root().path_join("configs/local.json")
		_cfg = JSON.parse_string(FileAccess.get_file_as_string(p)) if FileAccess.file_exists(p) else {}
		if not (_cfg is Dictionary):
			push_warning("configs/local.json: не JSON")
			_cfg = {}
	return _cfg


static func python() -> String:
	var env := OS.get_environment("AERO_PYTHON")
	if env != "":
		return env
	return str(cfg().get("python", "python" if OS.get_name() == "Windows" else "python3"))


static func runs() -> String:
	var p := root().path_join("runs")
	DirAccess.make_dir_recursive_absolute(p)
	return p
