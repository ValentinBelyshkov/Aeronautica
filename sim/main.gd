## Entry point. User options (after --):
##   --fly KIND  --count N  --physics standard|jolt|jsbsim   start without the menu
##   --place LAT,LON  --size M                                real place instead of the test range
##   --dataset N  --scenario range|sky  --classes drone,bird  --out NAME  --width W --height H --seed S --val 0.15 --masks 0 --depth 0
##                                                            generate a labelled dataset and quit
##   --host | --join IP   --lan    multiplayer, open the bench and telemetry ports to the network
##   --mission NAME|FILE  --seed S  --repeat RUN              fly a mission / repeat a run by its passport and quit
##   --api PORT  --bench PORT  --hw PORT  --net-port PORT  --quit-after SEC  --no-sitl
extends Node3D

var world: SimWorld
var vehicles: Array[Vehicle] = []
var sel := 0
var sitls: Array[SitlProc] = []
var log := FlightLog.new()
var last_run := ""
var ds: DatasetGen
var bench: BenchServer
var bench_cam: SensorCamera
var mp: MultiplayerLink
var api: ApiServer
var hw: HwMirror
var cam: Camera3D
var hud: Hud
var menu: StartMenu
var picker                             # MapPicker, null without the map module
var ui: CanvasLayer
var opts := {}
var seed_ := 1
var mission: MissionRun
var pilot: Pilot
var rtf := 1.0
var cam_mode := 0                  # 0 chase, 1 first person, 2 from the ground
var gfx: Graphics
var settings: SettingsPanel
var osd: FpvOsd
var hide_ui := false
var vr: VrView
var _look := Vector2.ZERO          # head turn in the first-person view
var _fly_cfg := {}
var radio := RadioLink.new()
var radio_ui: RadioPanel
var snow: ColorRect                # what bad radio does to the first-person picture
var conf: Configurator
var _poses := []                   # delayed camera of the digital video
var _freeze := 0.0
var _rc_lost := 0.0
var _fault := ""
var _low := false
var _port_tries := 0
var _watch := 0.0
var trail: MeshInstance3D
var _yaw := 0.6
var _pitch := 0.32
var _dist := 5.0
var _drag := false
var _rtf_t := 0.0
var _rtf_wall := 0
var _wind := Vector3.ZERO
var _menu_t := 0.0
var _loading := false
var _phys_us := 0.0
var _wait_us := 0.0


func _ready() -> void:
	get_window().min_size = Vector2i(1100, 680)
	_parse()
	world = SimWorld.new()
	add_child(world)
	cam = Camera3D.new()
	cam.cull_mask = 1 | 4
	cam.far = 9000.0
	cam.near = 0.08
	cam.fov = 58.0
	add_child(cam)
	trail = MeshInstance3D.new()
	trail.mesh = ImmediateMesh.new()
	trail.layers = 4
	trail.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(trail)
	gfx = Graphics.new()
	add_child(gfx)
	RenderingServer.viewport_set_measure_render_time(get_viewport().get_viewport_rid(), true)
	pilot = Pilot.new()
	add_child(pilot)
	pilot.lost.connect(_joy_lost)
	pilot.found.connect(func(n): hud.say("Подключён %s" % n); menu.status.text = "Подключён %s" % n)
	_make_ui()
	gfx.start(world, str(opts.get("quality", "")))
	gfx.lowered.connect(func(n): hud.say("Кадров мало, качество снижено: %s" % n, 8))
	world.status.connect(_on_status)
	ds = DatasetGen.new()
	ds.world = world
	add_child(ds)
	ds.progress.connect(_on_ds)
	bench_cam = SensorCamera.new()
	add_child(bench_cam)
	bench_cam.setup(640, 360, 50.0)
	bench = BenchServer.new()
	bench.cam = bench_cam
	bench.get_pose = _fpv
	add_child(bench)
	mp = MultiplayerLink.new()
	mp.name = "Mp"
	mp.world = world
	mp.get_states = _states
	mp.get_world = func(): return {"zone": world.zone, "weather": world.weather, "size": opts.get("size", "1000")}
	mp.world_info.connect(_on_world_info)
	add_child(mp)
	hw = HwMirror.new()
	hw.world = world
	add_child(hw)
	mission = MissionRun.new()
	mission.main = self
	add_child(mission)
	seed_ = int(opts.get("seed", 1))
	api = ApiServer.new()
	api.handler = _api
	add_child(api)
	var lan: bool = opts.has("lan")
	for p in [["API", api.open(int(opts.get("api", 8770)))], ["стенд детектора", bench.open(int(opts.get("bench", 8771)), lan)], ["телеметрия железа", hw.open(int(opts.get("hw", 14555)), lan)]]:
		if p[1] != OK:
			push_warning("порт занят: %s (второй симулятор на этом компьютере?)" % p[0])
	world.load_range()
	load("res://world/models_air.gd").warm(self)        # in the background: no freeze at the first take-off
	if opts.has("place"):
		var c: PackedStringArray = str(opts["place"]).split(",")
		await _load_place(float(c[0]), float(c[1]), float(opts.get("size", 1000)), 18, true, true)
	if opts.has("host"):
		_net("host", "")
	if opts.has("join"):
		_net("join", str(opts["join"]))
	if opts.has("dataset"):
		var bad: String = await _dataset(opts.merged({"count": opts["dataset"], "name": opts.get("out", "dataset_cli")}, true))
		if bad != "":
			printerr("[dataset] ", bad)
			get_tree().quit(1)
			return
		get_tree().quit()
	elif opts.has("mission") or opts.has("repeat"):
		var e := (await fly_repeat(str(opts["repeat"]))) if opts.has("repeat") else (await fly_mission(str(opts["mission"]), {"physics": opts.get("physics", "standard")}))
		print("[mission] ", e if e != "" else JSON.stringify(mission.result))
		stop_flight()
		get_tree().quit(0 if e == "" and mission.result.get("passed", false) else 1)
	elif opts.has("fly"):
		start_flight({"kind": opts["fly"], "count": int(opts.get("count", 1)), "physics": opts.get("physics", "standard")})
	if opts.has("quit-after"):
		get_tree().create_timer(float(opts["quit-after"])).timeout.connect(_quit)
	if opts.has("vr"):
		var e := vr.start(opts["vr"] == "test")
		print("[vr] ", e if e != "" else "on")
		if e != "":
			menu.status.text = e
	print("[aeronautica] ready")


func _parse() -> void:
	var a := OS.get_cmdline_user_args()
	var i := 0
	while i < a.size():
		if a[i].begins_with("--"):
			var k := a[i].substr(2)
			if i + 1 < a.size() and not a[i + 1].begins_with("--"):
				opts[k] = a[i + 1]
				i += 1
			else:
				opts[k] = ""
		i += 1


func _make_ui() -> void:
	ui = CanvasLayer.new()
	add_child(ui)
	hud = Hud.new()
	hud.main = self
	hud.theme = Style.theme()
	hud.visible = false
	ui.add_child(hud)
	hud.command.connect(_command)
	osd = FpvOsd.new()
	osd.main = self
	osd.theme = hud.theme
	osd.visible = false
	ui.add_child(osd)
	ui.move_child(osd, 0)
	snow = ColorRect.new()
	snow.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	snow.mouse_filter = Control.MOUSE_FILTER_IGNORE
	snow.material = ShaderMaterial.new()
	snow.material.shader = load("res://shaders/video_noise.gdshader")
	snow.visible = false
	ui.add_child(snow)
	ui.move_child(snow, 1)
	radio.set_video("digital")
	radio_ui = RadioPanel.new()
	radio_ui.main = self
	radio_ui.radio = radio
	radio_ui.theme = hud.theme
	radio_ui.visible = false
	ui.add_child(radio_ui)
	conf = Configurator.new()
	conf.theme = hud.theme
	conf.visible = false
	conf.spot = Node3D.new()
	add_child(conf.spot)
	ui.add_child(conf)
	conf.closed.connect(func(): conf.close(); menu.visible = true)
	conf.fly.connect(func(c):
		var b := conf.b.duplicate()
		conf.close()
		start_flight({"kind": "copter", "count": 1, "physics": c["physics"], "build": b}))
	menu = StartMenu.new()
	menu.theme = hud.theme
	ui.add_child(menu)
	menu.fly.connect(start_flight)
	menu.free.connect(func(c): c["kind"] = "copter"; c["count"] = 1; if start_flight(c) == "": set_pilot(true))
	menu.dataset.connect(_dataset)
	menu.net.connect(_net)
	menu.pick_place.connect(func(): menu.visible = false; picker.open(true))
	menu.configure.connect(func(): menu.visible = false; conf.visible = true; conf.show_build())
	menu.settings.connect(func(): settings.visible = not settings.visible)
	if SimWorld.has_map():
		picker = load("res://map/map_picker.gd").new()
		picker.cache_dir = load("res://map/tile_builder.gd").default_root().path_join("cache")
		picker.theme = hud.theme
		picker.visible = false
		ui.add_child(picker)
		picker.cancelled.connect(func(): picker.visible = false; menu.visible = true)
		picker.picked.connect(func(la, lo, sz, z, b, r): await _load_place(la, lo, sz, z, b, r))
	vr = VrView.new()
	vr.main = self
	add_child(vr)
	gfx.changed.connect(vr.apply)
	settings = SettingsPanel.new()
	settings.g = gfx
	settings.vr = vr
	settings.vr_ask = _vr_button
	settings.world = world
	settings.theme = hud.theme
	settings.visible = false
	ui.add_child(settings)


func _on_status(t: String, f: float) -> void:
	if picker:
		picker.set_status(t, f)
	menu.status.text = t if f < 1.0 else ""


func _load_place(la: float, lo: float, sz: float, z: int, b: bool, r: bool) -> String:
	_loading = true
	stop_flight()
	opts["size"] = str(sz)
	var err := await world.load_place(la, lo, sz, z, b, r)
	_loading = false
	if err != "":
		if picker:
			picker.set_status(err, 1.0)
			picker.go_btn.disabled = false
		menu.status.text = err
		push_warning(err)
		return err
	menu.set_zone("%.4f, %.4f" % [la, lo])
	if picker:
		picker.visible = false
	menu.visible = true
	return ""


func _on_world_info(i: Dictionary) -> void:
	hud.say("Подключились к хосту")
	menu.status.text = "Подключились к хосту"
	world.set_weather(i.get("weather", {}))
	var z := str(i.get("zone", "range"))
	if z != world.zone and z != "range":
		var c := z.split(",")
		if c.size() == 2 and c[0].is_valid_float() and c[1].is_valid_float():
			await _load_place(float(c[0]), float(c[1]), clampf(float(i.get("size", 1000)), 200.0, 5000.0), 18, true, true)


func _net(role: String, ip: String) -> void:
	var port := int(opts.get("net-port", 8780))
	var e := mp.host(port) if role == "host" else (mp.join(ip, port) if ip != "" else ERR_INVALID_PARAMETER)
	menu.status.text = ("Хост открыт, порт UDP %d" % port if role == "host" else "Подключаюсь к %s" % ip) if e == OK else "Не вышло: %s" % error_string(e)


# --- flight

func start_flight(c: Dictionary) -> String:
	if ds.running or _loading:
		return "занято"
	stop_flight()
	seed_ = int(c.get("seed", seed_))
	world.reseed(seed_)
	_rtf_t = 0.0
	_rtf_wall = Time.get_ticks_msec()
	_fly_cfg = c.duplicate()
	conf.close()
	_fault = ""
	_low = false
	return add_vehicles(str(c.get("kind", "copter")), clampi(int(c.get("count", 1)), 1, 10), str(c.get("physics", "standard")), c.get("build", {}))


func add_vehicles(kind: String, count: int, physics: String, parts := {}) -> String:
	if not (kind in Airframe.KINDS) or not (physics in PhysicsBackend.NAMES):
		return "нет такого аппарата или физики"
	var build: Build = null
	var pfile := ""
	if not parts.is_empty():
		var bad := Build.check(parts)
		if bad != "" or kind != "copter":
			return bad if bad != "" else "собирать можно только коптер"
		if physics == "jsbsim":
			return "свои сборки летают в Standard и Jolt"
		build = Build.create(parts)
		pfile = OS.get_user_data_dir().path_join("build_%s.parm" % opts.get("instance", "0"))
		var f := FileAccess.open(pfile, FileAccess.WRITE)
		f.store_string(build.params())
		f.close()
	var first := vehicles.size()
	var base := int(opts.get("instance", 0))
	var off := Vector2(float(opts.get("offset", 0)), 0.0)
	var homes := []
	for i in count:
		var k := first + i
		var v := Vehicle.new()
		add_child(v)
		var gap := maxf(3.0, build.arm * 4.0) if build else 3.0
		var e := (k % 3 - (1 if count > 1 else 0)) * gap
		var n := -float(k / 3) * gap
		var yaw := 0.0
		if kind == "plane":
			e = -60.0 + (k % 2) * 4.0 - (2.0 if count > 1 else 0.0)
			n = -115.0 - k * 7.0
		elif kind == "rover":
			n -= 4.0
		v.seed_ = seed_
		v.setup(world, base + k, kind, physics, e + off.x, n + off.y, yaw, build)
		vehicles.append(v)
		homes.append(v.home())
	if not opts.has("no-sitl"):
		var p := SitlProc.new()
		if not p.launch(kind, base + first, homes, pfile):
			menu.status.text = p.error
			hud.say(p.error, 15)
			push_error(p.error)
			return p.error
		sitls.append(p)
		for i in count:
			var v := vehicles[first + i]
			v.link.open(p.ip, 9502 + 10 * v.idx)
			v.ap.setup(kind, p.ip, 5792 + 10 * v.idx)
	sel = first
	menu.visible = false
	hud.visible = true
	_dist = {"copter": 3.4, "plane": 7.5, "rover": 4.0}[kind]
	if build:
		_dist = clampf((build.arm + build.dia / 2.0) * 5.5, 0.9, 16.0)
	_yaw = 0.75
	bench.own_inst = vehicles[sel].model.get_meta("inst")
	return ""


func stop_flight() -> void:
	if mission.running:
		mission.cancel()
	if log.active():
		last_run = log.stop()
	for v in vehicles:
		v.shutdown()
	pilot.active = false
	pilot.virtual = null
	vehicles.clear()
	sitls.clear()
	sel = 0
	hud.visible = false


func current() -> Vehicle:
	return vehicles[sel] if sel < vehicles.size() else null


func _physics_process(dt: float) -> void:
	var t0 := Time.get_ticks_usec()
	_wind = world.wind_ned(dt)
	if pilot.active and current():
		current().rc = pilot.channels() if pilot.ready_to_fly() else Pilot.NEUTRAL
		if radio.control_loss and _rc_lost > 0.5:
			current().rc = [1500, 1500, 900, 1500] + Pilot.NEUTRAL.slice(4)      # as a receiver without signal: the autopilot sees a failsafe
	for v in vehicles:
		v.begin(dt)
	for v in vehicles:
		v.finish(dt, _wind)
		if log.active():
			log.write(v, _wind, rtf)
	if vehicles:
		_phys_us = lerpf(_phys_us, Time.get_ticks_usec() - t0, 0.01)
		_wait_us = lerpf(_wait_us, vehicles.reduce(func(a, v): return a + v.link.wait_us, 0.0), 0.01)


func _process(dt: float) -> void:
	if not ds.running:
		world.move_targets(dt)
	var v := current()
	if v:
		var now := Time.get_ticks_msec()
		if now - _rtf_wall > 1000:
			if v.t > _rtf_t:
				rtf = (v.t - _rtf_t) * 1000.0 / (now - _rtf_wall)
			_rtf_t = v.t
			_rtf_wall = now
	for x in vehicles:
		x.show_pose()               # before the camera, or it would use the place of the previous frame
	_radio(dt, v)
	_camera(dt)
	_trail()
	if v:
		if v.link.connected and not ds.running:
			gfx.watch(dt)
		_watch_sitl(dt)
		_events(v)
	osd.visible = v != null and cam_mode == 1 and not ds.running
	hud.visible = (v != null or ds.running) and not hide_ui
	if vr.on:
		if v and vr.shown == "screen" and cam_mode == 1 and pilot.active:
			hud.visible = false                # goggles show only the picture and the flight data
		vr.update(dt, v, menu.visible or settings.visible or radio_ui.visible or conf.visible or (picker != null and picker.visible))


# --- view

## OpenXR must be there before the video card is opened, so the program starts again, also when the headset was plugged in later
func _vr_button() -> void:
	if vr.on:
		vr.stop()
		return
	var e := vr.start()
	if e == "":
		return
	var a := PackedStringArray(["--xr-mode", "on"])
	if OS.has_feature("editor"):
		a.append_array(["--path", ProjectSettings.globalize_path("res://")])
	a.append("--")
	for x in OS.get_cmdline_user_args():
		if x != "--vr":
			a.append(x)
	a.append("--vr")
	OS.set_restart_on_exit(true, a)
	_quit()


func _fpv() -> Transform3D:
	var v := current()
	if v == null:
		return cam.global_transform
	var b := v.global_transform.basis * Frames.camera(Vector3(1, 0, -0.18), Vector3(0.18, 0, 1))
	return Transform3D(b, v.global_position + v.global_transform.basis * ({"plane": Vector3(0.62, 0, 0), "rover": Vector3(0.36, 0, 0.12)}.get(v.kind, v.model.get("fpv") if v.model.get("fpv") != null else Vector3(0.2, 0, -0.04))))


## The autopilot is a separate program: when it fails to start, say why and try other ports once or twice
func _watch_sitl(dt: float) -> void:
	_watch += dt
	if _watch < 1.0:
		return
	_watch = 0.0
	for p in sitls:
		var e := p.problem()
		if e.is_empty():
			continue
		push_warning(e["text"])
		if e["retry"] and _port_tries < 2 and not vehicles.any(func(v): return v.link.connected) and not mission.running:
			_port_tries += 1
			opts["instance"] = str(int(opts.get("instance", 0)) + 11)
			var fly := pilot.active
			var sticks = pilot.virtual
			if start_flight(_fly_cfg) == "":
				hud.say("%s. Пробую другие" % e["text"], 8)
				if fly:
					pilot.virtual = sticks
					set_pilot(true)
		else:
			p.pids.clear()
			hud.say(e["text"], 60)
		return


## The pilot stands a few steps behind the start point
func pilot_antenna() -> Vector3:
	return Vector3(1.5, world.height_at(1.5, -7.0) + 1.8, 7.0)


func _radio(dt: float, v: Vehicle) -> void:
	if v == null or ds.running:
		snow.visible = false
		_rc_lost = 0.0
		return
	radio.update(dt, pilot_antenna(), v.global_position + Vector3(0, 0.05, 0), v.global_basis.z, world, get_world_3d().direct_space_state)
	_rc_lost = _rc_lost + dt if radio.rc_quality <= 0.0 else 0.0
	var dig: bool = RadioLink.VIDEO[radio.video]["digital"]
	snow.visible = cam_mode == 1 and radio.video != "ideal" and (not dig or radio.quality < 0.999)
	if snow.visible:
		var m: ShaderMaterial = snow.material
		m.set_shader_parameter("q", radio.quality)
		m.set_shader_parameter("digital", 1.0 if dig else 0.0)
		m.set_shader_parameter("ghost", clampf(radio.shadow_db / 18.0, 0.0, 1.0))
		m.set_shader_parameter("tick", fmod(Time.get_ticks_msec() / 1000.0, 1000.0))


## Digital video arrives late and freezes on lost packets; analog comes at once
func _received(t: Transform3D, dt: float) -> Transform3D:
	var s: Dictionary = RadioLink.VIDEO[radio.video]
	if not s["digital"]:
		_poses.clear()
		return t
	var now := Time.get_ticks_msec()
	_poses.append([now, t])
	if _freeze > 0.0 and _poses.size() > 1:
		_freeze -= dt
		if _poses.size() > 400:
			_poses.remove_at(1)
		return _poses[0][1]
	if radio.quality < 0.6 and randf() < (0.6 - radio.quality) * 5.0 * dt:
		_freeze = randf_range(0.1, 0.25 + 0.6 * (0.6 - radio.quality))
	var late := now - float(s["lat"]) * (1.0 + 2.0 * (1.0 - radio.quality))
	while _poses.size() > 1 and _poses[1][0] <= late:
		_poses.pop_front()
	return _poses[0][1]


## What happens to a drone made of parts: something burns, the battery runs out
func _events(v: Vehicle) -> void:
	if v.frame.build == null:
		return
	if v.frame.fault != "" and v.frame.fault != _fault:
		_fault = v.frame.fault
		print("[fault] ", _fault)
		hud.say(_fault, 15)
	if v.frame.soc() < 0.2 and not _low:
		_low = true
		hud.say("Осталось 20% батареи, пора садиться", 12)


## Pilot's camera on the nose. The head can be turned with the mouse.
func _pilot_view(v: Vehicle) -> Transform3D:
	var pos: Vector3 = {"plane": Vector3(0.62, 0, 0.05), "rover": Vector3(0.36, 0, 0.16)}.get(v.kind, Vector3(0.155, 0, 0.02))
	if v.frame.build:
		var bd := v.frame.build
		pos = Vector3(bd.arm * {4: 0.70, 6: 0.90, 8: 0.95}[bd.n], 0, -bd.arm * 0.03)
	var t := deg_to_rad(gfx.s["tilt"])
	var b := v.global_basis * Frames.camera(Vector3(cos(t), 0, sin(t)), Vector3(-sin(t), 0, cos(t)))
	if vr.on and vr.shown == "inside":
		_look = Vector2.ZERO            # the head looks around instead of the mouse
	return Transform3D(b * Basis(Vector3.UP, _look.x) * Basis(Vector3.RIGHT, _look.y), v.global_position + v.global_basis * pos)


func _camera(dt: float) -> void:
	for x in vehicles:
		x.model.visible = true
	cam.fov = 58.0
	cam.near = 0.08
	var v := current()
	if v == null:
		_menu_t += dt * 0.05
		var c := Vector3(6, 1.5, 0)
		cam.position = c + Vector3(cos(_menu_t + 2.4) * 17, 4.2, sin(_menu_t + 2.4) * 17)
		cam.position.y = maxf(cam.position.y, world.height_at(cam.position.x, -cam.position.z) + 2.0)
		cam.look_at(c)
		if conf.visible and conf.preview:
			var r := conf.size_m()
			var mid := conf.preview.global_position + Vector3(0, r * 0.05, 0)
			cam.near = 0.01
			cam.position = mid + Vector3(cos(_menu_t * 6.0), 0.55, sin(_menu_t * 6.0)) * r * 3.4
			cam.look_at(mid)
		return
	var p := v.global_position
	match cam_mode:
		1:
			var asp := get_viewport().get_visible_rect().size.aspect()
			cam.fov = rad_to_deg(2.0 * atan(tan(deg_to_rad(gfx.s["fov"]) / 2.0) / asp))
			cam.near = 0.02
			cam.global_transform = _received(_pilot_view(v), dt)
			v.model.visible = _poses.is_empty()      # a late picture would show the drone itself from behind
		2:
			var g := Vector3(9, 0, 9)
			g.y = world.height_at(g.x, -g.z) + 1.7
			cam.position = g
			if p.distance_to(g) > 0.5:
				cam.look_at(p)
		_:
			var az := _yaw
			if v.kind != "copter":
				az += -v.phys.st.rpy().z
			var d := Vector3(sin(az) * cos(_pitch), sin(_pitch), cos(az) * cos(_pitch)) * _dist
			var want := p + d
			want.y = maxf(want.y, world.height_at(want.x, -want.z) + 0.3)
			cam.position = cam.position.lerp(want, clampf(dt * 9.0, 0.0, 1.0)) if cam.position.distance_to(want) < 60.0 else want
			cam.look_at(p + Vector3(0, 0.15, 0))


func _trail() -> void:
	var m: ImmediateMesh = trail.mesh
	m.clear_surfaces()
	if ds.running:
		return
	for v in vehicles:
		if v.track.size() < 2 or cam_mode == 1:
			continue
		m.surface_begin(Mesh.PRIMITIVE_LINE_STRIP, _trail_mat())
		var n := v.track.size()
		for i in n:
			m.surface_set_color(Color(1.0, 0.5, 0.14, 0.85 * i / n))
			m.surface_add_vertex(v.track[i])
		m.surface_end()


var _tm: StandardMaterial3D


func _trail_mat() -> StandardMaterial3D:
	if _tm == null:
		_tm = StandardMaterial3D.new()
		_tm.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
		_tm.vertex_color_use_as_albedo = true
		_tm.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	return _tm


func _unhandled_input(ev: InputEvent) -> void:
	if ev is InputEventKey and ev.pressed and not ev.echo and ev.keycode == KEY_F11:
		gfx.put("fullscreen", not gfx.s["fullscreen"])
	if ev is InputEventKey and ev.pressed and not ev.echo and ev.keycode == KEY_B:
		vr.center()
	if current() == null:
		return
	if ev is InputEventMouseButton:
		if ev.button_index in [MOUSE_BUTTON_LEFT, MOUSE_BUTTON_MIDDLE]:
			_drag = ev.pressed
			if ev.double_click:
				_look = Vector2.ZERO
		elif ev.pressed and ev.button_index == MOUSE_BUTTON_WHEEL_UP and cam_mode == 1:
			gfx.put("fov", maxf(gfx.s["fov"] - 4.0, 70.0))
		elif ev.pressed and ev.button_index == MOUSE_BUTTON_WHEEL_DOWN and cam_mode == 1:
			gfx.put("fov", minf(gfx.s["fov"] + 4.0, 150.0))
		elif ev.pressed and ev.button_index == MOUSE_BUTTON_WHEEL_UP:
			_dist = maxf(_dist * 0.88, 0.5)
		elif ev.pressed and ev.button_index == MOUSE_BUTTON_WHEEL_DOWN:
			_dist = minf(_dist * 1.14, 250.0)
		elif ev.pressed and ev.button_index == MOUSE_BUTTON_RIGHT:
			var o := cam.project_ray_origin(ev.position)
			var q := PhysicsRayQueryParameters3D.create(o, o + cam.project_ray_normal(ev.position) * 4000.0, 3)
			var h := get_world_3d().direct_space_state.intersect_ray(q)
			if mission.running:
				hud.say("Идёт миссия. Прервать: Меню")
			elif not h.is_empty():
				var p: Vector3 = h["position"]
				var ok := current().cmd_goto(p.x, -p.z, hud.altitude())
				hud.say("Летим: %.0f м восток, %.0f м север" % [p.x, -p.z] if ok else "Автопилот ещё не на связи")
	elif ev is InputEventMouseMotion and _drag and cam_mode == 1:
		_look.x = clampf(_look.x - ev.relative.x * 0.004, -2.6, 2.6)
		_look.y = clampf(_look.y - ev.relative.y * 0.004, -1.4, 1.4)
	elif ev is InputEventMouseMotion and _drag:
		cam_mode = 0                  # turning the view from any camera means looking around the vehicle
		_yaw -= ev.relative.x * 0.006
		_pitch = clampf(_pitch + ev.relative.y * 0.005, -0.6, 1.5)
	elif ev is InputEventKey and ev.pressed and not ev.echo:
		match ev.keycode:
			KEY_TAB: _select((sel + 1) % vehicles.size())
			KEY_C: _command("camera")
			KEY_V: _command("fpv")
			KEY_H:
				hide_ui = not hide_ui
			KEY_R: _command("record")


## Sticks take over the current vehicle. In the air it changes to LOITER; on the ground it only waits for take-off.
func set_pilot(on: bool) -> String:
	var v := current()
	if v == null or v.kind != "copter":
		return "свободный полёт пока только на коптере"
	if on and mission.running:
		return "идёт миссия"
	pilot.active = on
	if not on:
		pilot.virtual = null
		v.rc = Pilot.NEUTRAL.duplicate()
	if v.ap.mav.armed:
		v.cmd_mode("LOITER")
	elif on:
		_pilot_ground(v)
	return ""


func _pilot_ground(v: Vehicle) -> void:
	while pilot.active and is_instance_valid(v) and not v.closed and not v.ap.mav.armed and v.note == "":
		if v.ap.online():
			if v.ap.mode_name() in ["LOITER", "ALT_HOLD"]:
				return
			v.cmd_mode("LOITER")
		await get_tree().create_timer(1.0).timeout


func _joy_lost() -> void:
	if pilot.active and pilot.virtual == null:
		hud.say("Джойстик отключился. Коптер держит место", 15)
		if current() and current().ap.mav.armed:
			current().cmd_mode("LOITER")


func _select(i: int) -> void:
	if pilot.active:
		hud.say("Сначала закончи свободный полёт")
		return
	sel = i
	bench.own_inst = vehicles[i].model.get_meta("inst")


func _command(c: String) -> void:
	var v := current()
	if mission.running and not c in ["camera", "fpv", "settings", "radio", "menu"]:
		hud.say("Идёт миссия. Прервать: Меню")
		return
	match c:
		"takeoff":
			hud.say("Взлетаем, как только автопилот будет готов" if v.kind != "rover" else "Включаю моторы")
			var e := await v.cmd_takeoff(hud.altitude())
			if e != "" and e != "прервано":
				hud.say(e, 10)
			elif e == "" and pilot.active:
				await _pilot_after_takeoff(v, hud.altitude())
		"pilot":
			var e := set_pilot(not pilot.active)
			if e != "":
				hud.say(e)
		"camera": cam_mode = (cam_mode + 1) % 3
		"fpv":
			cam_mode = 0 if cam_mode == 1 else 1
			_look = Vector2.ZERO
		"settings": settings.visible = not settings.visible
		"radio": radio_ui.visible = not radio_ui.visible
		"flip", "orbit", "chase_car", "chase_person", "motor_fail":
			var e := await trick(v, c)
			if e != "" and e != "прервано":
				hud.say(e, 8)
		"record": _record()
		"mission":
			var e := await fly_mission("square", {"physics": v.physics})
			if e != "":
				hud.say(e, 10)
		"repeat":
			var e := await fly_repeat(last_run.get_file()) if last_run != "" else "Сначала пройди миссию"
			if e != "":
				hud.say(e, 10)
		"report": hud.say("Отчёты появятся на этапе 4. Данные прогона: %s" % (last_run if last_run != "" else "ещё нет"), 10)
		"menu":
			stop_flight()
			menu.visible = true
		"dataset_stop": ds.stop_flag = true
		_:
			if not v.cmd_mode(c):
				hud.say("Автопилот ещё не на связи")


## Unusual commands. Returns "" or a reason.
func trick(v: Vehicle, c: String) -> String:
	if v.kind != "copter":
		return "это умеет только коптер"
	if c == "motor_fail":
		v.frame.dead = randi() % v.frame.thrust.size() if v.frame.dead < 0 else -1
		print("[cmd] motor %d" % v.frame.dead)
		hud.say("Мотор %d остановился" % (v.frame.dead + 1) if v.frame.dead >= 0 else "Мотор снова работает")
		return ""
	if not v.ap.mav.armed or v.rel_alt() < 1.0:
		return "сначала взлети"
	match c:
		"flip": return await v.cmd_flip()
		"orbit":
			v.rc = Pilot.NEUTRAL.duplicate()
			v.cmd_mode("CIRCLE")
			hud.say("Облёт точки в 10 м перед носом")
		"chase_car", "chase_person":
			var kind := c.trim_prefix("chase_")
			for t in world.targets:
				if t["kind"] == kind and t["speed"] > 0.0:
					pilot.active = false
					v.cmd_chase(t["node"], 9.0 if kind == "car" else 5.0, maxf(hud.altitude() * 0.5, 4.0))
					hud.say("Лечу за машиной" if kind == "car" else "Лечу за человеком")
					return ""
			return "здесь некого догонять"
	return ""


## Take-off by the button, then the sticks
func _pilot_after_takeoff(v: Vehicle, want: float) -> void:
	var t := Time.get_ticks_msec() + 40000
	while is_instance_valid(v) and not v.closed and v.ap.mode_name() == "GUIDED" and Time.get_ticks_msec() < t:
		if v.rel_alt() > want - 0.7:
			v.cmd_mode("LOITER")
			hud.say("Управление у тебя")
			return
		await get_tree().create_timer(0.2).timeout


func _record(name := "") -> String:
	if log.active():
		last_run = log.stop()
		hud.say("Запись сохранена")
	else:
		var vs := vehicles.map(func(v): return {"id": v.idx + 1, "kind": v.kind, "physics": v.physics})
		log.start(name if name != "" else "flight_" + Time.get_datetime_string_from_system().replace(":", "-"),
			{"type": "flight", "zone": world.zone, "weather": world.weather.duplicate(), "vehicles": vs, "anchors": world.anchors.size()})
		hud.say("Пишу полёт")
	return last_run if not log.active() else log.dir


func begin_log(name: String, meta: Dictionary) -> void:
	if log.active():
		last_run = log.stop()
	meta.merge({"zone": world.zone, "weather": world.weather.duplicate(), "vehicles": vehicles.map(func(v): return {"id": v.idx + 1, "kind": v.kind, "physics": v.physics}), "anchors": world.anchors.size()})
	log.start(name, meta)


## m: name in configs/missions, or the mission itself. o: {physics, seed, name}. Returns "" or a reason.
func fly_mission(m, o: Dictionary) -> String:
	if ds.running or _loading or mission.running:
		return "занято"
	if m is String:
		var p := AppPaths.root().path_join("configs/missions/%s.json" % str(m).validate_filename())
		m = JSON.parse_string(FileAccess.get_file_as_string(p)) if FileAccess.file_exists(p) else null
	if not (m is Dictionary):
		return "нет такой миссии"
	var bad := MissionRun.check(m)
	if bad != "":
		return bad
	pilot.active = false
	var ph := str(o.get("physics", "standard"))
	if not ph in PhysicsBackend.NAMES:
		return "нет такой физики"
	seed_ = int(o.get("seed", seed_))
	var nm := _free_name(str(o.get("name", "")) if str(o.get("name", "")) != "" else "mission_" + Time.get_datetime_string_from_system().replace(":", "-"))
	hud.say("Миссия началась")
	var r := await mission.run(m, {"physics": ph, "seed": seed_}, nm, str(o.get("repeat_of", "")))
	hud.say(("Миссия пройдена" if r["passed"] else "Миссия не пройдена. " + str(r.get("error", ""))) + ("" if not r.has("repeat") else (". Вердикт повторился" if r["repeat"]["same_verdict"] else ". Вердикт другой")), 15)
	return ""


## Same place, weather, seed, physics and mission as in the passport of the run
func fly_repeat(run: String) -> String:
	if mission.running:
		return "занято"
	var p := Passport.read(run)
	if p.is_empty():
		return "у прогона нет паспорта"
	if p["zone"] != world.zone:
		if p["zone"] == "range":
			world.load_range()
		else:
			var c: PackedStringArray = str(p["zone"]).split(",")
			var e := await _load_place(float(c[0]), float(c[1]), float(p["size"]), 18, true, true)
			if e != "":
				return e
	world.set_weather(p["weather"])
	return await fly_mission(p["mission"], {"physics": p["physics"], "seed": p["seed"], "repeat_of": run, "name": run.validate_filename() + "_repeat"})


func _free_name(n: String) -> String:
	n = n.validate_filename()
	var k := 1
	var out := n
	while DirAccess.dir_exists_absolute(AppPaths.runs().path_join(out)):
		k += 1
		out = "%s_%d" % [n, k]
	return out


func _report() -> void:
	if log.active():
		_record()
	if last_run == "":
		hud.say("Сначала включи запись и слетай")
		return
	hud.say("Собираю отчёт")
	_make_report(["--open"])


func _on_ds(d: int, tot: int) -> void:
	hud.ds_bar.value = 100.0 * d / tot
	if opts.has("dataset") and d % 50 == 0:
		print("[dataset] %d of %d, %.0f per minute" % [d, tot, ds.per_min])
	hud.ds_lbl.text = "%d из %d  ·  %.0f в минуту  ·  %s" % [d, tot, ds.per_min, ds.dir.get_file()]
	if ds.last_preview and d % 3 == 1:
		hud.preview.texture = ImageTexture.create_from_image(ds.last_preview)


## Returns "" or a reason
func _dataset(d: Dictionary) -> String:
	var bad := "занято" if ds.running or _loading else str(DatasetGen.options(d).get("error", ""))
	if bad != "":
		menu.status.text = bad
		return bad
	stop_flight()
	menu.visible = false
	hud.visible = true
	hud.ds_box.visible = true
	var q := [gfx.s.duplicate(), gfx.save_on]
	if not opts.has("quality"):                 # the same pictures on every computer
		gfx.save_on = false
		gfx.preset("high")
	last_run = await ds.run(d)
	gfx.s = q[0]
	gfx.save_on = q[1]
	gfx.apply()
	hud.ds_box.visible = false
	hud.visible = false
	menu.visible = true
	menu.status.text = "Датасет готов, кадров %d: %s" % [ds.done, last_run]
	print("[dataset] %d frames, %.0f per minute: %s" % [ds.done, ds.per_min, last_run])
	_make_report([] if opts.has("dataset") or d.has("quiet") else ["--open"])
	return ""


func _make_report(extra: Array) -> void:
	if AppPaths.cfg().has("report"):           # the package: a program that needs no Python
		OS.create_process(AppPaths.root().path_join(str(AppPaths.cfg()["report"])), [last_run] + extra)
	else:
		OS.create_process(AppPaths.python(), [AppPaths.root().path_join("py/report.py"), last_run] + extra)


## Where the frame time goes, ms
func _perf() -> Dictionary:
	return {"physics_step": snappedf(_phys_us / 1000.0, 0.001), "sitl_wait": snappedf(_wait_us / 1000.0, 0.001),
		"cpu_process": snappedf(Performance.get_monitor(Performance.TIME_PROCESS) * 1000.0, 0.01),
		"gpu": snappedf(RenderingServer.viewport_get_measured_render_time_gpu(get_viewport().get_viewport_rid()), 0.01),
		"draw_calls": Performance.get_monitor(Performance.RENDER_TOTAL_DRAW_CALLS_IN_FRAME), "tris": Performance.get_monitor(Performance.RENDER_TOTAL_PRIMITIVES_IN_FRAME)}


func _states() -> Array:
	return vehicles.map(func(v): return [v.idx, v.kind, v.title(), v.position, v.basis.get_rotation_quaternion(), v.throttle()])


# --- API

func _veh(d: Dictionary) -> Vehicle:
	var i := int(d.get("id", 0))
	for v in vehicles:
		if v.idx == i:
			return v
	return null


func _api(d: Dictionary) -> Dictionary:
	var c := str(d["cmd"])
	var err := func(s: String) -> Dictionary: return {"ok": false, "error": s}
	match c:
		"status":
			return {"ok": true, "zone": world.zone, "origin": [world.lat0, world.lon0, world.alt0], "weather": world.weather, "rtf": snappedf(rtf, 0.01),
				"fps": Engine.get_frames_per_second(), "perf": _perf(), "vehicles": vehicles.map(func(v): return v.snapshot()), "recording": log.dir, "last_run": last_run,
				"seed": seed_, "mission": {"running": mission.running, "phase": mission.phase, "run": mission.dir.get_file(), "result": mission.result},
				"dataset": {"running": ds.running, "done": ds.done, "total": ds.total, "dir": ds.dir, "per_minute": snappedf(ds.per_min, 0.1)},
				"bench": {"device": bench.device, "stats": bench.stats, "dir": bench.dir},
				"hardware": {"online": hw.online(), "messages": hw.mav.msg_count, "armed": hw.mav.armed},
				"network": {"role": mp.role, "peers": mp.peers(), "ghosts": mp.ghosts.size()}}
		"fly":
			if d.has("preset"):
				if not Build.PRESETS.has(d["preset"]):
					return err.call("нет такой готовой сборки")
				d["build"] = Build.PRESETS[d["preset"]][1]
			if d.has("build") and not (d["build"] is Dictionary):
				return err.call("build: описание деталей")
			var e := start_flight(d)
			return {"ok": true, "vehicles": vehicles.size()} if e == "" else err.call(e)
		"add":
			var e := add_vehicles(str(d.get("kind", "copter")), clampi(int(d.get("count", 1)), 1, 10 - mini(vehicles.size(), 9)), str(d.get("physics", "standard")))
			return {"ok": true, "vehicles": vehicles.size()} if e == "" else err.call(e)
		"stop":
			stop_flight()
			menu.visible = true
			return {"ok": true, "last_run": last_run}
		"place":
			var e := await _load_place(float(d["lat"]), float(d["lon"]), clampf(float(d.get("size", 1000)), 200, 5000), int(d.get("zoom", 18)), true, true)
			return {"ok": true, "zone": world.zone} if e == "" else err.call(e)
		"mission", "repeat":
			if mission.running:
				return err.call("миссия уже идёт")
			d["name"] = str(d.get("name", "")).validate_filename()
			var e := (await fly_repeat(str(d.get("run", "")))) if c == "repeat" else (await fly_mission(d.get("mission", "square"), d))
			return {"ok": true, "run": mission.dir.get_file(), "result": mission.result} if e == "" else err.call(e)
		"weather":
			world.set_weather(d)
			return {"ok": true, "weather": world.weather}
		"takeoff", "goto", "mode", "disarm":
			var v := _veh(d)
			if v == null:
				return err.call("нет аппарата с таким id")
			if mission.running:
				return err.call("идёт миссия, прервать: stop")
			if c == "takeoff":
				var e := await v.cmd_takeoff(float(d.get("alt", 10)))
				if e == "" and pilot.active and v == current():
					await _pilot_after_takeoff(v, float(d.get("alt", 10)))
				return {"ok": e == "", "error": e}
			if c == "goto":
				return {"ok": v.cmd_goto(float(d["east"]), float(d["north"]), float(d.get("alt", 10)))}
			if c == "disarm":
				return {"ok": v.ap.arm(false)}
			return {"ok": v.cmd_mode(str(d["mode"]).to_upper())}
		"record":
			if mission.running:
				return err.call("миссия пишется сама")
			if bool(d.get("on", true)) == log.active():
				return {"ok": true, "dir": log.dir if log.active() else last_run}
			if vehicles.is_empty():
				return err.call("нет аппаратов")
			return {"ok": true, "dir": _record(str(d.get("name", "")).validate_filename())}
		"dataset":
			var e := "уже идёт генерация или загрузка" if ds.running or _loading else str(DatasetGen.options(d).get("error", ""))
			if e != "":
				return err.call(e)
			d["quiet"] = true
			_dataset(d)
			return {"ok": true, "dir": ds.dir, "total": ds.total}
		"dataset_stop":
			ds.stop_flag = true
			return {"ok": true, "done": ds.done, "dir": ds.dir}
		"pilot":
			if d.has("sticks"):
				var s = d["sticks"]
				if not (s is Array) or s.size() != 4 or not s.all(func(x): return x is float):
					return err.call("sticks: [крен, тангаж, газ, рыскание] от -1 до 1")
				pilot.virtual = s.map(func(x): return clampf(x, -1.0, 1.0))
			var e := ""
			if d.has("on") and bool(d["on"]) != pilot.active:
				e = set_pilot(bool(d["on"]))
			return {"ok": e == "", "error": e, "active": pilot.active, "joystick": pilot.joy_name(), "sticks": pilot.sticks, "channels": pilot.channels()}
		"trick":
			var v := _veh(d)
			if v == null or not str(d.get("name", "")) in ["flip", "orbit", "chase_car", "chase_person", "motor_fail"]:
				return err.call("нет аппарата или такого трюка")
			var e := await trick(v, str(d["name"]))
			return {"ok": e == "", "error": e}
		"build":
			var b = d.get("parts", {})
			if d.has("preset"):
				if not Build.PRESETS.has(d["preset"]):
					return err.call("готовые сборки: %s" % ", ".join(Build.PRESETS.keys()))
				b = Build.PRESETS[d["preset"]][1].merged(b, true)
			var bad := Build.check(b) if b is Dictionary else "parts: описание деталей"
			if bad != "":
				return err.call(bad)
			if d.get("show", false) and vehicles.is_empty():
				menu.visible = false
				conf.visible = true
				conf.b = b.duplicate()
				conf.show_build()
			return {"ok": true, "parts": b, "report": Build.create(b).report()}
		"radio":
			if d.has("video"):
				if not RadioLink.VIDEO.has(d["video"]):
					return err.call("видео: %s" % ", ".join(RadioLink.VIDEO.keys()))
				radio.set_video(d["video"])
			radio.mw = clampf(float(d.get("mw", radio.mw)), 1.0, 1e6)
			radio.noise_db = clampf(float(d.get("noise_db", radio.noise_db)), 0.0, 60.0)
			radio.control_loss = bool(d.get("control_loss", radio.control_loss))
			radio_ui.sync()
			radio_ui.visible = bool(d.get("panel", radio_ui.visible))
			return {"ok": true, "video": radio.video, "rssi": snappedf(radio.rssi, 0.1), "quality": snappedf(radio.quality, 0.01), "shadow_db": snappedf(radio.shadow_db, 0.1),
				"shadow_by": radio.shadow_by, "rc_rssi": snappedf(radio.rc_rssi, 0.1), "rc_quality": snappedf(radio.rc_quality, 0.01), "distance": snappedf(radio.dist, 0.1), "open_range_m": radio.open_range() if radio.video != "ideal" else null}
		"vr":
			var e := ""
			if d.has("on"):
				if d["on"]:
					e = vr.start(bool(d.get("test", false)))
				else:
					vr.stop()
			if d.get("button", false):
				_vr_button.call_deferred()          # the same as the button of the settings, may restart the program
			for k in ["vr_mode", "vr_screen", "vr_level"]:
				if d.has(k) and typeof(d[k]) == typeof(gfx.s[k]):
					gfx.put(k, d[k])
			if d.has("shot"):
				await get_tree().process_frame
				await RenderingServer.frame_post_draw
				e = vr.shot(str(d["shot"]).validate_filename())
			return {"ok": e == "", "error": e, "on": vr.on, "shows": vr.shown, "head": str(XRServer.get_hmd_transform().origin)}
		"graphics":
			if d.has("preset"):
				if not d["preset"] in Graphics.ORDER:
					return err.call("качество: low, medium, high, ultra")
				gfx.preset(d["preset"])
			settings.visible = bool(d.get("panel", settings.visible))
			return {"ok": true, "settings": gfx.s}
		"camera":
			hide_ui = bool(d.get("hide_ui", hide_ui))
			cam_mode = clampi(int(d.get("mode", 0)), 0, 2)
			_yaw = float(d.get("yaw", _yaw))
			_pitch = float(d.get("pitch", _pitch))
			_dist = float(d.get("dist", _dist))
			if d.has("id"):
				for i in vehicles.size():
					if vehicles[i].idx == int(d["id"]):
						_select(i)
			return {"ok": true}
		"screenshot":
			await RenderingServer.frame_post_draw
			var img := get_viewport().get_texture().get_image()
			var p := AppPaths.runs().path_join("shots")
			DirAccess.make_dir_recursive_absolute(p)
			p = p.path_join(str(d.get("name", "shot")).validate_filename() + ".png")
			img.save_png(p)
			return {"ok": true, "path": p, "width": img.get_width(), "height": img.get_height()}
		"onboard":
			if bench_cam.busy:
				return err.call("камера занята")
			bench_cam.set_pose(_fpv())
			var cap: Array = await bench_cam.capture()
			var p := AppPaths.runs().path_join("shots")
			DirAccess.make_dir_recursive_absolute(p)
			p = p.path_join(str(d.get("name", "onboard")).validate_filename() + ".jpg")
			cap[0].save_jpg(p, 0.93)
			var objs := Labeler.object_classes()
			objs.erase(bench.own_inst)
			return {"ok": true, "path": p, "boxes": Labeler.analyze(cap[1], bench_cam.width, bench_cam.height, objs, false, 20)["boxes"]}
		"quit":
			get_tree().create_timer(0.2).timeout.connect(_quit)
			return {"ok": true}
	return err.call("неизвестная команда: %s" % c)


func _quit() -> void:
	stop_flight()
	get_tree().quit()


func _notification(what: int) -> void:
	if what == NOTIFICATION_WM_CLOSE_REQUEST:
		stop_flight()
