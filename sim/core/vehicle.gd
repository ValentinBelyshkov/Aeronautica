## One simulated vehicle: airframe + physics backend + SITL link + telemetry + navigation sensors.
class_name Vehicle
extends Node3D

var idx := 0
var kind := "copter"
var physics := "standard"
var world: SimWorld
var frame: Airframe
var phys: PhysicsBackend
var link := SitlLink.new()
var ap := Autopilot.new()
var uwb := UwbNav.new()
var slam := LidarSlam.new()
var model: Node3D
var t := 0.0
var spawn := Vector3.ZERO          # n, e, d
var spawn_yaw := 0.0
var track: Array[Vector3] = []
var note := ""
var steps := 0
var seed_ := 1
var closed := false
var _show := {}                    # state for the model, filled every frame
var _arming := false
var rc := []                       # RC channels; empty = SITL keeps its own (throttle down)

var _pending := false
var _support := -1e9               # roof or container under the vehicle, height
var _n_tick := 0
var _busy_cmd := 0


func setup(w: SimWorld, i: int, k: String, ph: String, e: float, n: float, yaw: float, build: Build = null) -> void:
	world = w
	idx = i
	kind = k
	physics = "standard" if k == "rover" and ph == "jsbsim" else ph
	frame = Airframe.from_build(build) if build else Airframe.create(k)
	phys = PhysicsBackend.create(physics, frame)
	model = Models.vehicle(k, i, build)
	add_child(model)
	phys.attach(self)
	spawn = Vector3(n, e, -world.height_at(e, n) - frame.gear_h)
	spawn_yaw = yaw
	respawn()


func home() -> String:
	var ll := world.ll(spawn.y, spawn.x)
	return "%.8f,%.8f,%.2f,%.1f" % [ll[0], ll[1], world.alt0 - spawn.z, rad_to_deg(spawn_yaw)]


func respawn() -> void:
	phys.reset(spawn.x, spawn.y, spawn.z, spawn_yaw)
	uwb.rng.seed = seed_ + 1000 * idx + 1
	slam.rng.seed = seed_ + 1000 * idx + 2
	slam.start(spawn.y, spawn.x, PI / 2 - spawn_yaw)
	uwb.valid = false
	track.clear()
	show_pose()


func title() -> String:
	return "%s %d" % [{"copter": "Коптер", "plane": "Самолёт", "rover": "Ровер"}[kind], idx + 1]


# --- physics tick, called by Main in this order for all vehicles

func begin(dt: float) -> void:
	phys.pull(dt)
	if _pending:
		link.send(t, phys.st, spawn.x, spawn.y, spawn.z, frame.airspeed)
	elif not link.connected:
		link.hello()


func finish(dt: float, wind: Vector3) -> void:
	var r := link.receive(100 if _pending and link.connected else 0)
	if r == 0:
		return                          # keep _pending: the same state is sent again on the next tick
	if r == 2 and steps > 0:
		note = "SITL перезапущен"
		respawn()
	if r != 3:
		t += dt
		steps += 1
		_n_tick += 1
		if world.has_obstacles and _n_tick % 4 == 0:
			_probe()
		frame.update(phys.st, link.pwm, dt, wind, _ground_d)
		phys.step(dt, wind)
		if rc and _n_tick % 8 == 0:
			var ch := rc.duplicate()
			if _arming:
				ch[2] = 1000              # ArduPilot arms only with the throttle down
			link.send_rc(ch)
		if _n_tick % 40 == 0:
			_sense()
	_pending = true


func _ground_d(n: float, e: float) -> float:
	return -maxf(world.height_at(e, n), _support)


func _probe() -> void:
	var p := phys.st.godot_pos()
	var q := PhysicsRayQueryParameters3D.create(p + Vector3(0, 0.3, 0), p + Vector3(0, -60, 0), 2)
	var h := get_world_3d().direct_space_state.intersect_ray(q)
	_support = h["position"].y if not h.is_empty() else -1e9


func _sense() -> void:
	var sp := get_world_3d().direct_space_state
	var p := phys.st.godot_pos()
	uwb.update(p + Vector3(0, 0.1, 0), world.anchors, sp)
	slam.update(t, p + Vector3(0, 0.15, 0), PI / 2 - phys.st.rpy().z, sp)


func _process(dt: float) -> void:
	show_pose()
	ap.poll()
	_show["throttle"] = throttle()
	_show["pwm"] = link.pwm
	_show["armed"] = ap.mav.armed
	_show["speed"] = phys.st.v.dot(phys.st.att.x) if kind == "rover" else phys.st.v.length()
	_show["airspeed"] = frame.airspeed
	_show["climb"] = -phys.st.v.z
	_show["steer"] = clampf((link.pwm[0] - 1500.0) / 500.0, -1.0, 1.0) if link.connected else 0.0
	Models.drive(model, _show, dt)
	if track.is_empty() or track[-1].distance_to(position) > 0.7:
		track.append(position)
		if track.size() > 1500:
			track = track.slice(300)


func show_pose() -> void:
	position = phys.st.godot_pos()
	basis = Frames.vehicle_basis(phys.st.att)


func throttle() -> float:
	if not link.connected:
		return 0.0
	match kind:
		"copter" when frame.build: return clampf((link.pwm[0] + link.pwm[1] + link.pwm[2] - 3000.0) / 3000.0, 0.0, 1.0)
		"copter": return clampf((link.pwm[0] + link.pwm[1] + link.pwm[2] + link.pwm[3] - 4000.0) / 4000.0, 0.0, 1.0)
		"plane": return clampf((link.pwm[2] - 1000.0) / 1000.0, 0.0, 1.0)
	return absf(link.pwm[2] - 1500.0) / 500.0


func rel_alt() -> float:
	return spawn.z - phys.st.pd


# --- commands (UI, API)

func _wait(cond: Callable, sec: float) -> bool:
	var t_end := Time.get_ticks_msec() + int(sec * 1000)
	var my := _busy_cmd
	while Time.get_ticks_msec() < t_end:
		if cond.call():
			return true
		await get_tree().create_timer(0.25).timeout
		if my != _busy_cmd or not is_inside_tree():
			return false
	return false


## Arm and take off (copter, plane) or arm in GUIDED (rover). Returns "" or a reason in plain words.
func cmd_takeoff(alt: float) -> String:
	_busy_cmd += 1
	print("[cmd] takeoff %d" % idx)
	var my := _busy_cmd
	note = "жду автопилот"
	if not await _wait(ap.online, 60):
		return _done("автопилот не отвечает по MAVLink") if my == _busy_cmd else "прервано"
	var mode := "TAKEOFF" if kind == "plane" else "GUIDED"
	note = "жду навигацию (EKF)"
	var got := false
	_arming = true
	await get_tree().create_timer(0.3).timeout
	for k in 60:
		ap.set_mode(mode)
		if ap.mode_name() == mode:
			ap.arm(true)
		await get_tree().create_timer(1.0).timeout
		if my != _busy_cmd:
			_arming = false
			return "прервано"
		if ap.mav.armed:
			got = true
			break
		note = "жду навигацию: %s" % (ap.mav.texts[-1] if ap.mav.texts else "")
	_arming = false
	if not got:
		return _done("не взвёлся: %s" % (ap.mav.texts[-1] if ap.mav.texts else "нет причины"))
	if kind == "copter":
		for k in 5:
			ap.mav.acks.erase(22)
			ap.takeoff(alt)
			if await _wait(func(): return rel_alt() > 0.5, 5):
				return _done("")
			if my != _busy_cmd:
				return "прервано"
		return _done("взвёлся, но не взлетает: ответ автопилота %s, %s" % [ap.mav.acks.get(22, "нет"), ap.mav.texts[-1] if ap.mav.texts else "сообщений нет"])
	return _done("")


func _done(s: String) -> String:
	note = s
	return s


func cmd_goto(e: float, n: float, alt: float) -> bool:
	print("[cmd] goto %d  %.1f %.1f %.1f" % [idx, e, n, alt])
	_busy_cmd += 1
	if ap.mode_name() != "GUIDED":
		ap.set_mode("GUIDED")
	var ll := world.ll(e, n)
	return ap.goto_ll(ll[0], ll[1], alt)


## Follow a moving target from behind until the next command. Position of the node is known exactly: this is a show, not a detector.
func cmd_chase(node: Node3D, dist: float, alt: float) -> void:
	print("[cmd] chase %d" % idx)
	_busy_cmd += 1
	var my := _busy_cmd
	note = ""
	var last := node.position
	var dir := Vector3(1, 0, 0)
	while my == _busy_cmd and not closed and is_instance_valid(node):
		if ap.mode_name() != "GUIDED":
			ap.set_mode("GUIDED")
		var step := node.position - last
		last = node.position
		if step.length() > 0.05:
			dir = dir.slerp(step.normalized(), 0.35).normalized() if dir.dot(step.normalized()) > -0.98 else step.normalized()
		var lead := step / 0.3 * 2.0                    # the autopilot lags behind a moving point by about two seconds
		var p := node.position + lead - dir * dist
		var ll := world.ll(p.x, -p.z)
		ap.goto_ll(ll[0], ll[1], alt)
		await get_tree().create_timer(0.3).timeout


## Flip works from ALT_HOLD; afterwards the vehicle goes back to holding its place
func cmd_flip() -> String:
	if rel_alt() < 1.0 or not ap.mav.armed:
		return "сначала взлети"
	cmd_mode("ALT_HOLD")
	var my := _busy_cmd
	rc = Pilot.NEUTRAL.duplicate()
	await get_tree().create_timer(0.8).timeout
	if my != _busy_cmd or closed:
		return "прервано"
	print("[cmd] mode FLIP %d" % idx)
	ap.set_mode("FLIP")
	var ok := await _wait(func(): return ap.mode_name() == "FLIP", 2)
	if not ok and my == _busy_cmd:
		return "автопилот отказался: %s" % (ap.mav.texts[-1] if ap.mav.texts else "без причины")
	await _wait(func(): return ap.mode_name() != "FLIP", 5)
	if my == _busy_cmd and not closed:
		cmd_mode("LOITER")
	return ""


func cmd_mode(m: String) -> bool:
	_arming = false
	print("[cmd] mode %s %d" % [m, idx])
	_busy_cmd += 1
	note = ""
	if m in ["LOITER", "ALT_HOLD"] and rc.is_empty():
		rc = Pilot.NEUTRAL.duplicate()      # without RC the throttle is down and the copter would descend
	return ap.set_mode(m)


func snapshot() -> Dictionary:
	var s := phys.st
	var r := s.rpy()
	var ll := world.ll(s.pe, s.pn)
	return {"id": idx, "kind": kind, "physics": physics, "sitl": link.connected, "mavlink": ap.online(), "mode": ap.mode_name(),
		"armed": ap.mav.armed, "t": snappedf(t, 0.001), "lat": ll[0], "lon": ll[1], "rel_alt": snappedf(rel_alt(), 0.01),
		"east": snappedf(s.pe, 0.01), "north": snappedf(s.pn, 0.01), "speed": snappedf(s.v.length(), 0.01),
		"rpy_deg": [snappedf(rad_to_deg(r.x), 0.1), snappedf(rad_to_deg(r.y), 0.1), snappedf(rad_to_deg(r.z), 0.1)],
		"uwb_error_m": snappedf(uwb.pos.distance_to(s.godot_pos()), 0.01) if uwb.valid else null,
		"slam_error_m": snappedf(Vector2(slam.pose.x - s.pe, slam.pose.y - s.pn).length(), 0.01) if slam.ok else null,
		"battery": {"v": snappedf(frame.volts, 0.01), "a": snappedf(frame.amps, 0.1), "soc": snappedf(frame.soc(), 0.001), "fault": frame.fault} if frame.build else null,
		"mavlink_tcp": "%s:%d" % [link_ip(), 5793 + 10 * idx], "note": note,
		"last_text": ap.mav.texts[-1] if ap.mav.texts else ""}


func link_ip() -> String:
	return ap.ip


func shutdown() -> void:
	closed = true
	_busy_cmd += 1
	link.quit()
	phys.detach()
	ap.tcp.disconnect_from_host()
	visible = false
	set_process(false)
	# commands still waiting on this object must get their answer before it is gone
	get_tree().create_timer(1.6).timeout.connect(queue_free)
