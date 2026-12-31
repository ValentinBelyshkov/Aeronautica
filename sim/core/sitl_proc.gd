## Starts py/sitl_runner.py: inside WSL on Windows, directly on Linux and macOS.
class_name SitlProc
extends RefCounted

var ip := "127.0.0.1"
var pids: Array[int] = []
var error := ""
var log_file := ""


## homes: ["lat,lon,alt,yaw", ...]
func launch(kind: String, first: int, homes: Array, params := "") -> bool:
	var c := AppPaths.cfg()
	var runner := AppPaths.root().path_join("py/sitl_runner.py")
	var extra := PackedStringArray(["--vehicle", kind, "--count", str(homes.size()), "--first", str(first)])
	for h in homes:
		extra.append_array(["--home", h])
	if params != "":
		var wsl: bool = OS.get_name() == "Windows" and not c.has("sitl_dir")
		extra.append_array(["--params", "/mnt/" + params.substr(0, 1).to_lower() + params.substr(2) if wsl else params])
	if c.has("ardupilot"):
		extra.append_array(["--ardupilot", str(c["ardupilot"])])
	var exe := AppPaths.python()
	var args := PackedStringArray()
	if c.has("sitl_dir"):
		# binaries for this very system, WSL is not needed
		var d := str(c["sitl_dir"])
		if d.is_relative_path():
			d = AppPaths.root().path_join(d).simplify_path()
		args = extra + PackedStringArray(["--bin-dir", d])
		var need := [d.path_join({"copter": "ArduCopter", "plane": "ArduPlane", "rover": "ArduRover"}[kind] + (".exe" if OS.get_name() == "Windows" else ""))]
		if c.has("runner"):
			need.append(AppPaths.root().path_join(str(c["runner"])))
		for f in need:
			if not FileAccess.file_exists(f):
				error = "Нет файла %s. Распакуйте архив целиком в обычную папку. Если файл пропал сам, его убрал антивирус: верните из карантина и добавьте папку в исключения" % f
				return false
		log_file = OS.get_user_data_dir().path_join("autopilot_%d.log" % first)
		if FileAccess.file_exists(log_file):
			DirAccess.remove_absolute(log_file)
		args.append_array(["--log", log_file])
		if c.has("runner"):
			exe = AppPaths.root().path_join(str(c["runner"]))      # test package: the runner needs no Python
		else:
			args = PackedStringArray([runner]) + args
	elif OS.get_name() == "Windows":
		exe = "wsl.exe"
		var distro := PackedStringArray(["-d", str(c["wsl_distro"])]) if c.has("wsl_distro") else PackedStringArray()
		var out := []
		if OS.execute("wsl.exe", distro + PackedStringArray(["--", "hostname", "-I"]), out) != 0 or out.is_empty():
			error = "WSL не отвечает: SITL на Windows работает через WSL (см. README)"
			return false
		ip = str(out[0]).strip_edges().split(" ")[0]
		if not ip.is_valid_ip_address():
			error = "WSL вернул непонятный адрес: %s" % ip
			return false
		runner = "/mnt/" + runner.substr(0, 1).to_lower() + runner.substr(2)
		args = distro + PackedStringArray(["--", "python3", runner]) + extra
	else:
		args = PackedStringArray([runner]) + extra
	var pid := OS.create_process(exe, args)
	if pid <= 0:
		error = "SITL не запустился: %s" % exe
		return false
	pids.append(pid)
	return true


## "" while everything goes well, else {ports: other ports may help, text}
func problem() -> Dictionary:
	if log_file == "" or pids.is_empty() or OS.is_process_running(pids[0]):
		return {}
	var t := FileAccess.get_file_as_string(log_file).strip_edges() if FileAccess.file_exists(log_file) else ""
	if t.ends_with("QUIT from the simulator"):
		return {}
	if "ports are busy" in t:
		return {"retry": true, "text": "Порты автопилота заняты другой программой"}
	if t == "":
		return {"retry": false, "text": "Автопилот не запустился. Скорее всего, его остановил антивирус: добавьте папку программы в исключения"}
	return {"retry": true, "text": "Автопилот закрылся сразу после запуска. Подробности: %s" % log_file}
