## In-flight screen: state on the left, navigation check on the right, commands at the bottom.
class_name Hud
extends Control

signal command(name: String)

var main: Node
var tel: Label
var sub: Label
var chips: HBoxContainer
var nav := {}
var slam_tex: TextureRect
var bar: HBoxContainer
var toast: Label
var foot: Label
var bench_lbl: Label
var bench_box: Control
var cam_view: TextureRect
var preview: TextureRect
var ds_box: Control
var ds_bar: ProgressBar
var ds_lbl: Label
var alt_box: SpinBox
var pilot_panel: PilotPanel
var side := []                     # panels that would cover the first-person picture
var _view_btn: Button
var _acc := 0.0
var _slam_acc := 0.0
var _bar_kind := ""
var _rec_btn: Button
var _toast_until := 0


func _ready() -> void:
	set_anchors_and_offsets_preset(PRESET_FULL_RECT)
	mouse_filter = MOUSE_FILTER_IGNORE
	var left := _panel(PRESET_TOP_LEFT, Vector2(16, 16), 300)
	side.append(left.get_parent())
	chips = HBoxContainer.new()
	left.add_child(chips)
	tel = Style.label("", 26)
	left.add_child(tel)
	sub = Style.label("", 14, Style.DIM)
	sub.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	sub.custom_minimum_size.x = 276
	left.add_child(sub)

	pilot_panel = PilotPanel.new()
	pilot_panel.pilot = main.pilot
	add_child(pilot_panel)
	pilot_panel.position = Vector2(16, 190)
	pilot_panel.mode.connect(func(m): command.emit(m))
	pilot_panel.close.connect(func(): command.emit("pilot"))
	pilot_panel.visible = false

	var right := _panel(PRESET_TOP_RIGHT, Vector2(-16, 16), 268)
	side.append(right.get_parent())
	right.add_child(Style.label("Навигация: ошибка от истины", 14, Style.DIM))
	var g := GridContainer.new()
	g.columns = 3
	g.add_theme_constant_override("h_separation", 12)
	right.add_child(g)
	for k in [["ekf", "EKF автопилота"], ["uwb", "UWB"], ["slam", "Лидар-SLAM"]]:
		var a := Style.label(k[1])
		a.size_flags_horizontal = SIZE_EXPAND_FILL
		g.add_child(a)
		var b := Style.label("—", 17)
		b.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
		b.custom_minimum_size.x = 64
		g.add_child(b)
		var c := Style.label("", 13, Style.DIM)
		c.custom_minimum_size.x = 56
		g.add_child(c)
		nav[k[0]] = [b, c]
	slam_tex = TextureRect.new()
	slam_tex.custom_minimum_size = Vector2(244, 170)
	slam_tex.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	slam_tex.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_COVERED
	slam_tex.clip_contents = true
	right.add_child(slam_tex)
	right.add_child(Style.label("Карта, которую строит лидар", 12, Style.DIM))

	var bb := _panel(PRESET_BOTTOM_RIGHT, Vector2(-16, -76), 300)
	bench_box = bb.get_parent()
	bb.add_child(Style.label("Проверка детектора на железе", 14, Style.DIM))
	cam_view = TextureRect.new()
	cam_view.custom_minimum_size = Vector2(276, 155)
	cam_view.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	bb.add_child(cam_view)
	bench_lbl = Style.label("", 14)
	bb.add_child(bench_lbl)
	bench_box.visible = false

	var ds := _panel(PRESET_CENTER, Vector2.ZERO, 660)
	ds_box = ds.get_parent()
	ds.add_child(Style.label("Генерирую датасет", 20))
	preview = TextureRect.new()
	preview.custom_minimum_size = Vector2(636, 358)
	preview.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	ds.add_child(preview)
	ds_bar = ProgressBar.new()
	ds.add_child(ds_bar)
	ds_lbl = Style.label("", 14, Style.DIM)
	ds.add_child(ds_lbl)
	ds.add_child(Style.button("Остановить и сохранить", func(): command.emit("dataset_stop")))
	ds_box.visible = false

	var pc := PanelContainer.new()
	pc.set_anchors_and_offsets_preset(PRESET_CENTER_BOTTOM)
	pc.grow_horizontal = GROW_DIRECTION_BOTH
	pc.grow_vertical = GROW_DIRECTION_BEGIN
	pc.offset_bottom = -16
	pc.add_theme_stylebox_override("panel", Style.box(Style.BG, 8, 8))
	add_child(pc)
	bar = HBoxContainer.new()
	bar.add_theme_constant_override("separation", 6)
	pc.add_child(bar)
	toast = Style.label("", 17)
	toast.set_anchors_and_offsets_preset(PRESET_CENTER_BOTTOM)
	toast.grow_horizontal = GROW_DIRECTION_BOTH
	toast.offset_bottom = -84
	toast.offset_top = -110
	toast.add_theme_color_override("font_outline_color", Color(0, 0, 0, 0.75))
	toast.add_theme_constant_override("outline_size", 7)
	add_child(toast)
	foot = Style.label("", 12, Color(1, 1, 1, 0.75))
	foot.set_anchors_and_offsets_preset(PRESET_CENTER_TOP)
	foot.grow_horizontal = GROW_DIRECTION_BOTH
	foot.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	foot.offset_top = 14
	foot.add_theme_color_override("font_outline_color", Color(0, 0, 0, 0.6))
	foot.add_theme_constant_override("outline_size", 5)
	add_child(foot)


func _panel(preset: int, off: Vector2, w: float) -> VBoxContainer:
	var p := PanelContainer.new()
	p.custom_minimum_size.x = w
	add_child(p)
	p.set_anchors_and_offsets_preset(preset, Control.PRESET_MODE_MINSIZE)
	if preset in [PRESET_TOP_RIGHT, PRESET_BOTTOM_RIGHT]:
		p.grow_horizontal = GROW_DIRECTION_BEGIN
	if preset == PRESET_BOTTOM_RIGHT:
		p.grow_vertical = GROW_DIRECTION_BEGIN
	if preset == PRESET_CENTER:
		p.grow_horizontal = GROW_DIRECTION_BOTH
		p.grow_vertical = GROW_DIRECTION_BOTH
	p.offset_left += off.x
	p.offset_right += off.x
	p.offset_top += off.y
	p.offset_bottom += off.y
	var v := VBoxContainer.new()
	p.add_child(v)
	return v


func say(s: String, sec := 5.0) -> void:
	toast.text = s
	_toast_until = Time.get_ticks_msec() + int(sec * 1000)


func _make_bar(kind: String) -> void:
	_bar_kind = kind
	for c in bar.get_children():
		c.queue_free()
	var items: Array = {"copter": [["takeoff", "Взлёт"], ["LOITER", "Держать место"], ["RTL", "Домой"], ["LAND", "Сесть"]],
		"plane": [["takeoff", "Взлёт"], ["LOITER", "Круг"], ["RTL", "Домой"]],
		"rover": [["takeoff", "Включить моторы"], ["HOLD", "Стоп"], ["RTL", "Домой"]]}.get(kind, [])
	for i in items:
		bar.add_child(Style.button(i[1], func(): command.emit(i[0])))
	if kind != "rover":
		alt_box = SpinBox.new()
		alt_box.min_value = 2
		alt_box.max_value = 300
		alt_box.value = 10 if kind == "copter" else 40
		alt_box.suffix = "м"
		alt_box.tooltip_text = "Высота взлёта и полёта к точке"
		bar.add_child(alt_box)
	bar.add_child(VSeparator.new())
	if kind == "copter":
		bar.add_child(Style.button("Джойстик", func(): command.emit("pilot")))
		bar.add_child(Style.button("Миссия", func(): command.emit("mission")))
		bar.add_child(Style.button("Повторить", func(): command.emit("repeat")))
	_rec_btn = Style.button("Запись", func(): command.emit("record"))
	bar.add_child(_rec_btn)
	if not AppPaths.cfg().get("test_build", false):
		bar.add_child(Style.button("Отчёт", func(): command.emit("report")))
	if kind == "copter":
		var tr := MenuButton.new()
		tr.text = "Трюки"
		tr.flat = false
		var items2 := [["flip", "Сальто"], ["orbit", "Облёт точки"], ["chase_car", "Погоня за машиной"], ["chase_person", "Идти за человеком"], ["motor_fail", "Отказ мотора, ещё раз: починить"]]
		for i in items2:
			tr.get_popup().add_item(i[1])
		tr.get_popup().index_pressed.connect(func(i): command.emit(items2[i][0]))
		bar.add_child(tr)
	_view_btn = Style.button("От первого лица", func(): command.emit("fpv"))
	_view_btn.tooltip_text = "V: от первого или третьего лица. C: ещё и вид с земли"
	bar.add_child(_view_btn)
	bar.add_child(Style.button("Связь", func(): command.emit("radio")))
	bar.add_child(Style.button("Настройки", func(): command.emit("settings")))
	bar.add_child(Style.button("Меню", func(): command.emit("menu")))


func altitude() -> float:
	return alt_box.value if is_instance_valid(alt_box) else 0.0


func _chip(t: String, col: Color) -> void:
	var p := PanelContainer.new()
	p.add_theme_stylebox_override("panel", Style.box(Color(col, 0.18), 4, 5, Color(col, 0.5)))
	p.add_child(Style.label(t, 13))
	chips.add_child(p)


func _process(dt: float) -> void:
	_acc += dt
	_slam_acc += dt
	if Time.get_ticks_msec() > _toast_until:
		toast.text = ""
	if _acc < 0.1:
		return
	_acc = 0.0
	var v: Vehicle = main.current()
	if v == null:
		return
	if v.kind != _bar_kind:
		_make_bar(v.kind)
	for c in chips.get_children():
		c.queue_free()
	_chip(v.title(), Style.DIM)
	_chip(StartMenu.PHYS[v.physics][0], Style.DIM)
	if v.phys.error != "":
		_chip("ошибка физики", Style.BAD)
	elif not v.link.connected:
		_chip("жду SITL", Style.WARN)
	else:
		_chip(v.ap.mode_name(), Style.ACC)
		_chip("моторы вкл" if v.ap.mav.armed else "моторы выкл", Style.GOOD if v.ap.mav.armed else Style.DIM)
	var fpv: bool = main.cam_mode == 1
	side[0].visible = not fpv
	side[1].visible = not fpv and not main.radio_ui.visible
	_view_btn.text = "От третьего лица" if fpv else "От первого лица"
	pilot_panel.visible = main.pilot.active and (not fpv or not v.ap.mav.armed or main.pilot.wizard >= 0)
	if pilot_panel.visible:
		pilot_panel.refresh(v)
	var s := v.phys.st
	tel.text = "%.1f м    %.1f м/с" % [v.rel_alt(), s.v.length()]
	var msg: String = v.phys.error if v.phys.error != "" else v.note
	if msg == "" and v.ap.mav.texts:
		msg = v.ap.mav.texts[-1]
	if v.frame.build:
		msg = "Батарея %.1f В, %.0f%%, ток %.0f А\n%s" % [v.frame.volts, v.frame.soc() * 100.0, v.frame.amps, msg]
	sub.text = "курс %d°   ветер %.0f м/с\n%s" % [roundi(fposmod(rad_to_deg(s.rpy().z), 360.0)) % 360, main.world.weather["wind"], msg]
	var m := v.ap.mav
	if m.ekf.size() == 6 and v.ap.online():
		_nav("ekf", Vector3(m.ekf[0] - s.pn + v.spawn.x, m.ekf[1] - s.pe + v.spawn.y, m.ekf[2] - s.pd + v.spawn.z).length(), "GPS %d" % m.sats, 1.0, 3.0)
	else:
		_nav("ekf", -1, "нет связи", 1, 3)
	_nav("uwb", v.uwb.pos.distance_to(s.godot_pos() + Vector3(0, 0.1, 0)) if v.uwb.valid else -1.0, "%d из %d" % [v.uwb.used, main.world.anchors.size()], 0.3, 1.0)
	_nav("slam", Vector2(v.slam.pose.x - s.pe, v.slam.pose.y - s.pn).length() if v.slam.ok else -1.0, "%d лучей" % v.slam.hits, 0.5, 2.0)
	if _slam_acc > 1.0:
		_slam_acc = 0.0
		var im := v.slam.map_image()
		var c := Vector2i(int((v.slam.pose.x - v.slam.center.x) / 0.25) + 240, 240 - int((v.slam.pose.y - v.slam.center.y) / 0.25))
		var r := Rect2i(clampi(c.x - 122, 0, 480 - 244), clampi(c.y - 85, 0, 480 - 170), 244, 170)
		im = im.get_region(r)
		im.convert(Image.FORMAT_RGB8)
		var d := Rect2i(c - r.position - Vector2i(2, 2), Vector2i(5, 5))
		im.fill_rect(d, Style.ACC)
		slam_tex.texture = ImageTexture.create_from_image(im)
	_rec_btn.text = "Стоп запись" if main.log.active() else "Запись"
	var b: BenchServer = main.bench
	bench_box.visible = b.connected() and b.device != ""
	if bench_box.visible:
		cam_view.texture = b.cam.rgb_vp.get_texture()
		bench_lbl.text = "%s\nзадержка %.0f мс, инференс %.0f мс, кадров %d" % [b.device, b.stats["latency_ms"], b.stats["infer_ms"], b.stats["answers"]]
	var net: String = "  ·  в сети: %d" % (main.mp.peers() + 1) if main.mp.active() else ""
	foot.text = "%d fps  ·  скорость %.2fx%s  ·  НСУ: TCP %s:%d\n%s" % [
		Engine.get_frames_per_second(), main.rtf, net, v.ap.ip, 5790 + 10 * v.idx,
		"" if fpv else "Мышь с зажатой кнопкой: вокруг дрона  ·  Колёсико: ближе, дальше  ·  Правый клик: лететь туда\nV: от первого лица  ·  C: сменить камеру  ·  H: спрятать панели  ·  F11: на весь экран"]


func _nav(k: String, e: float, d: String, good: float, bad: float) -> void:
	nav[k][0].text = "%.2f м" % e if e >= 0.0 else "—"
	nav[k][0].add_theme_color_override("font_color", Style.DIM if e < 0.0 else (Style.GOOD if e < good else (Style.WARN if e < bad else Style.BAD)))
	nav[k][1].text = d
