## Flies one mission in GUIDED, checks it against the truth and writes the passport of the run.
class_name MissionRun
extends Node

const LIMITS := {"point_error_m": 1.5, "ekf_error_m": 3.0, "landing_error_m": 2.0, "tilt_deg": 40.0, "rtf_min": 0.95, "fps_avg": 30.0}

var main: Node
var running := false
var phase := ""
var result := {}
var dir := ""
var _cancel := false
var _v: Vehicle
var _air := false
var _ekf_max := 0.0
var _tilt_max := 0.0
var _fps: Array[float] = []
var _rtf: Array[float] = []
var _acc := 0.0


## Returns "" or what is wrong with the mission
static func check(m: Dictionary) -> String:
	if not (m.get("points") is Array) or m["points"].is_empty() or m["points"].size() > 200:
		return "в миссии нужны точки: от 1 до 200"
	for p in m["points"]:
		if not (p is Array) or p.size() != 3 or not p.all(func(x): return x is float or x is int):
			return "точка миссии: [восток м, север м, высота м]"
		if p[2] < 2.0 or p[2] > 300.0 or Vector2(p[0], p[1]).length() > 3000.0:
			return "точка вне пределов: высота 2-300 м, до 3000 м от старта"
	return ""


## setup: {physics, seed, weather}. Points are metres from the take-off place.
func run(m: Dictionary, setup: Dictionary, name: String, repeat_of := "") -> Dictionary:
	running = true
	result = {}
	_ekf_max = 0.0
	_tilt_max = 0.0
	_fps.clear()
	_rtf.clear()
	_air = false
	phase = "запуск"
	var lim: Dictionary = LIMITS.merged(m.get("limits", {}), true)
	var err: String = main.start_flight({"kind": "copter", "count": 1, "physics": setup["physics"], "seed": setup["seed"]})
	_cancel = false
	if err != "":
		running = false
		phase = ""
		result = {"passed": false, "error": err}
		return result
	_v = main.current()
	main.begin_log(name, {"type": "mission", "mission": m, "seed": setup["seed"]})
	dir = main.log.dir
	var t0 := 0.0
	var pts := []
	phase = "взлёт"
	err = await _v.cmd_takeoff(float(m.get("alt", 10)))
	if err == "":
		_air = true
		t0 = _v.t
		if not await _until(func(): return absf(_v.rel_alt() - float(m.get("alt", 10))) < 0.7, 40):
			err = _why("не набрал высоту взлёта")
	var tol := float(m.get("tolerance", 1.5))
	if err == "":
		for i in m["points"].size():
			var p: Array = m["points"][i]
			phase = "точка %d из %d" % [i + 1, m["points"].size()]
			var want := Vector3(_v.spawn.y + p[0], _v.spawn.x + p[1], p[2])
			var start := _v.t
			_v.cmd_goto(want.x, want.y, want.z)
			var gap := func() -> float: return Vector3(_v.phys.st.pe - want.x, _v.phys.st.pn - want.y, _v.rel_alt() - want.z).length()
			if not await _until(func(): return gap.call() < tol and _v.phys.st.v.length() < 0.5, 30.0 + 1.0 * Vector2(p[0], p[1]).length()):
				err = _why("не дошёл до точки %d, осталось %.1f м" % [i + 1, gap.call()])
				break
			var worst := 0.0
			var hold_end := _v.t + float(m.get("hold", 2))
			while alive() and _v.t < hold_end:
				worst = maxf(worst, gap.call())
				await get_tree().process_frame
			if not alive():
				err = _why("")
				break
			pts.append({"point": i + 1, "error_m": snappedf(worst, 0.01), "time_s": snappedf(_v.t - start, 0.1)})
	var land_err := -1.0
	if alive() and _air:
		phase = "посадка"
		_v.cmd_mode("LAND")
		if await _until(func(): return not _v.ap.mav.armed, 60.0):
			var q: Array = m["points"][-1]
			land_err = Vector2(_v.phys.st.pe - _v.spawn.y - q[0], _v.phys.st.pn - _v.spawn.x - q[1]).length()
		elif err == "":
			err = _why("не сел или не выключил моторы")
	_air = false
	var met := {"points_reached": pts.size(), "point_error_m": pts.reduce(func(a, x): return maxf(a, x["error_m"]), 0.0), "landing_error_m": snappedf(land_err, 0.01),
		"ekf_error_m": snappedf(_ekf_max, 0.01), "tilt_deg": snappedf(_tilt_max, 0.1), "fps_avg": _avg(_fps), "fps_min": _fps.min() if _fps else 0.0,
		"fps_low_share": snappedf(float(_fps.filter(func(x): return x < lim["fps_avg"]).size()) / _fps.size(), 0.001) if _fps else 0.0,
		"rtf_avg": _avg(_rtf), "rtf_min": _rtf.min() if _rtf else 0.0, "flight_time_s": snappedf(_v.t - t0, 0.1) if is_instance_valid(_v) and t0 > 0.0 else 0.0}
	var ch := [_c("Все точки пройдены", pts.size(), m["points"].size(), pts.size() == m["points"].size())]
	for k in [["point_error_m", "Отклонение в точках, м"], ["ekf_error_m", "Ошибка навигации, м"], ["tilt_deg", "Наклон, °"]]:
		ch.append(_c(k[1], met[k[0]] if (pts if k[0] == "point_error_m" else _fps) else null, lim[k[0]], err == "" and met[k[0]] <= lim[k[0]]))
	ch.append(_c("Промах посадки, м", met["landing_error_m"] if land_err >= 0.0 else null, lim["landing_error_m"], land_err >= 0.0 and land_err <= lim["landing_error_m"]))
	ch.append(_c("Скорость к реальному времени, не меньше", met["rtf_avg"] if _rtf else null, lim["rtf_min"], met["rtf_avg"] >= lim["rtf_min"]))
	ch.append(_c("Кадров в секунду в среднем, не меньше", met["fps_avg"] if _fps else null, lim["fps_avg"], met["fps_avg"] >= lim["fps_avg"]))
	result = {"passed": err == "" and ch.all(func(c): return c["ok"]), "error": err, "checks": ch, "metrics": met, "points": pts}
	var w: SimWorld = main.world
	var pass_ := {"format": Passport.FORMAT, "created": Time.get_datetime_string_from_system(), "run": name, "seed": setup["seed"],
		"physics": setup["physics"], "zone": w.zone, "size": main.opts.get("size", "1000"), "weather": w.weather.duplicate(), "mission": m, "result": result}
	if is_instance_valid(_v):
		pass_["versions"] = Passport.versions(_v)
	if repeat_of != "":
		var old := Passport.read(repeat_of)
		var diff := {}
		var om: Dictionary = old.get("result", {}).get("metrics", {})
		for k in met:
			if om.has(k):
				diff[k] = {"was": om[k], "now": met[k], "delta": snappedf(float(met[k]) - float(om[k]), 0.01)}
		pass_["repeat"] = {"of": repeat_of, "same_verdict": old.get("result", {}).get("passed") == result["passed"],
			"changed": Passport.changed(old.get("versions", {}), pass_.get("versions", {})), "metrics": diff}
		result["repeat"] = pass_["repeat"]
	Passport.save(dir, pass_)
	if main.log.dir == dir:
		main.last_run = main.log.stop()
	running = false
	phase = ""
	return result


func cancel() -> void:
	_cancel = true


func alive() -> bool:
	return not _cancel and is_instance_valid(_v) and not _v.closed


func _why(s: String) -> String:
	if not alive():
		return "прервано"
	return s + (" (%s)" % _v.ap.mav.texts[-1] if _v.ap.mav.texts else "")


static func _c(name: String, value, limit, ok: bool) -> Dictionary:
	return {"name": name, "value": value, "limit": limit, "ok": ok}


static func _avg(a: Array[float]) -> float:
	return snappedf(a.reduce(func(s, x): return s + x, 0.0) / a.size(), 0.01) if a else 0.0


## Waits in simulated time; the wall clock guards against a frozen simulation
func _until(cond: Callable, sec: float) -> bool:
	var t_end := _v.t + sec
	var wall := Time.get_ticks_msec() + int(sec * 3000)
	while alive() and _v.t < t_end and Time.get_ticks_msec() < wall:
		if cond.call():
			return true
		await get_tree().process_frame
	return false


func _process(dt: float) -> void:
	if not _air or not alive():
		return
	var s := _v.phys.st
	_tilt_max = maxf(_tilt_max, rad_to_deg(acos(clampf(s.att.z.z, -1.0, 1.0))))
	_acc += dt
	if _acc < 1.0:
		return
	_acc = 0.0
	_fps.append(Engine.get_frames_per_second())
	_rtf.append(snappedf(main.rtf, 0.001))
	var e: Array = _v.ap.mav.ekf
	if e.size() == 6:
		_ekf_max = maxf(_ekf_max, Vector3(e[0] - s.pn + _v.spawn.x, e[1] - s.pe + _v.spawn.y, e[2] - s.pd + _v.spawn.z).length())
