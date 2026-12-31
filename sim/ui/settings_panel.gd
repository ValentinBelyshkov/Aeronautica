## Picture and first-person camera settings. Opens over the menu and in flight.
class_name SettingsPanel
extends PanelContainer

const SKY := [["Утро", {"sun_elev": 11.0, "sun_az": 95.0, "clouds": 0.35, "fog": 0.3}], ["День", {"sun_elev": 38.0, "sun_az": 215.0, "clouds": 0.45, "fog": 0.12}],
	["Закат", {"sun_elev": 6.5, "sun_az": 285.0, "clouds": 0.5, "fog": 0.22}], ["Пасмурно", {"sun_elev": 35.0, "sun_az": 200.0, "clouds": 1.0, "fog": 0.4}]]

var g: Graphics
var world: SimWorld
var _w := {}
var _presets := {}
var _busy := false
var info: Label
var vr: VrView
var vr_ask: Callable
var _vr_b: Button


func _ready() -> void:
	set_anchors_and_offsets_preset(PRESET_CENTER)
	grow_horizontal = GROW_DIRECTION_BOTH
	grow_vertical = GROW_DIRECTION_BOTH
	custom_minimum_size.x = 960
	add_theme_stylebox_override("panel", Style.box(Color(Style.BG, 0.97), 8, 20))
	var all := VBoxContainer.new()
	all.add_theme_constant_override("separation", 12)
	add_child(all)
	all.add_child(Style.label("Настройки", 22))
	var cols := HBoxContainer.new()
	cols.add_theme_constant_override("separation", 32)
	all.add_child(cols)
	var v := _column(cols)
	v.add_child(Style.label("Качество картинки", 13, Style.DIM))
	var h := HBoxContainer.new()
	v.add_child(h)
	for p in Graphics.ORDER:
		var b := Style.button(Graphics.TITLES[p], func(): g.preset(p))
		b.toggle_mode = true
		b.size_flags_horizontal = SIZE_EXPAND_FILL
		h.add_child(b)
		_presets[p] = b
	_check(v, "auto", "Снижать качество само, если кадров меньше 35")
	_slider(v, "scale", "Чёткость", 0.4, 1.0, 0.05, func(x): return "%d%%" % roundi(x * 100))
	_slider(v, "grass", "Трава", 0.0, 1.0, 0.05, func(x): return "нет" if x < 0.01 else "%d%%" % roundi(x * 100))
	_slider(v, "trees", "Деревья с листвой", 0.0, 500.0, 10.0, func(x): return "нет" if x < 1.0 else "до %d м" % x)
	_choice(v, "shadow", "Тени", [[0, "Нет"], [1024, "Простые"], [2048, "Средние"], [4096, "Чёткие"], [8192, "Лучшие"]])
	_choice(v, "fx", "Эффекты", [[0, "Нет"], [1, "Основные"], [2, "Свет в дымке"], [3, "Все"]])
	_choice(v, "msaa", "Сглаживание", [[0, "FXAA"], [1, "MSAA 2x"], [2, "MSAA 4x"]])
	_choice(v, "fps_limit", "Предел кадров", [[0, "Нет"], [30, "30"], [60, "60"], [90, "90"], [120, "120"]])
	h = HBoxContainer.new()
	v.add_child(h)
	_check(h, "vsync", "Вертикальная синхронизация")
	_check(h, "fullscreen", "На весь экран (F11)")
	v = _column(cols)
	v.add_child(Style.label("Вид от первого лица", 13, Style.DIM))
	_slider(v, "fov", "Угол обзора", 70.0, 150.0, 1.0, func(x): return "%d°" % x)
	_slider(v, "tilt", "Наклон камеры вверх", -20.0, 50.0, 1.0, func(x): return "%d°" % x)
	v.add_child(HSeparator.new())
	v.add_child(Style.label("VR-очки", 13, Style.DIM))
	h = HBoxContainer.new()
	v.add_child(h)
	_vr_b = Style.button("", func(): vr_ask.call())
	_vr_b.size_flags_horizontal = SIZE_EXPAND_FILL
	h.add_child(_vr_b)
	h.add_child(Style.button("По центру (B)", func(): vr.center()))
	_choice(v, "vr_mode", "В полёте", [["inside", "Внутри дрона, головой вокруг"], ["screen", "Экран, как в FPV-очках"]])
	_slider(v, "vr_screen", "Ширина экрана", 40.0, 100.0, 1.0, func(x): return "%d°" % x)
	_check(v, "vr_level", "Держать горизонт ровно, меньше укачивает")
	vr.changed.connect(refresh)
	v.add_child(HSeparator.new())
	v.add_child(Style.label("Небо", 13, Style.DIM))
	h = HBoxContainer.new()
	v.add_child(h)
	for k in SKY:
		var b := Style.button(k[0], func(): world.set_weather(k[1]))
		b.size_flags_horizontal = SIZE_EXPAND_FILL
		h.add_child(b)
	info = Style.label("", 12, Style.DIM)
	all.add_child(info)
	all.add_child(Style.button("Готово", func(): visible = false, true))
	g.changed.connect(refresh)
	refresh()


func _column(p: Control) -> VBoxContainer:
	var v := VBoxContainer.new()
	v.add_theme_constant_override("separation", 9)
	v.size_flags_horizontal = SIZE_EXPAND_FILL
	p.add_child(v)
	return v


func _row(p: Control, t: String) -> HBoxContainer:
	var h := HBoxContainer.new()
	h.add_theme_constant_override("separation", 10)
	p.add_child(h)
	var l := Style.label(t, 14)
	l.custom_minimum_size.x = 170
	h.add_child(l)
	return h


func _slider(p: Control, k: String, t: String, a: float, b: float, step: float, f: Callable) -> void:
	var h := _row(p, t)
	var sl := HSlider.new()
	sl.min_value = a
	sl.max_value = b
	sl.step = step
	sl.size_flags_horizontal = SIZE_EXPAND_FILL
	sl.size_flags_vertical = SIZE_SHRINK_CENTER
	h.add_child(sl)
	var l := Style.label("", 14, Style.DIM)
	l.custom_minimum_size.x = 72
	h.add_child(l)
	sl.value_changed.connect(func(x):
		l.text = f.call(x)
		if not _busy:
			g.put(k, x))
	_w[k] = func(): sl.value = g.s[k]; l.text = f.call(sl.value)


func _choice(p: Control, k: String, t: String, items: Array) -> void:
	var o := OptionButton.new()
	o.size_flags_horizontal = SIZE_EXPAND_FILL
	for i in items:
		o.add_item(i[1])
	_row(p, t).add_child(o)
	o.item_selected.connect(func(i): g.put(k, items[i][0]))
	_w[k] = func():
		for i in items.size():
			if str(g.s[k]) == str(items[i][0]) or (g.s[k] is float and items[i][0] is int and int(g.s[k]) == items[i][0]):
				o.select(i)


func _check(p: Control, k: String, t: String) -> void:
	var c := CheckBox.new()
	c.text = t
	c.add_theme_font_size_override("font_size", 14)
	p.add_child(c)
	c.toggled.connect(func(on): if not _busy: g.put(k, on))
	_w[k] = func(): c.button_pressed = g.s[k]


func refresh() -> void:
	_busy = true
	for k in _w:
		_w[k].call()
	for p in _presets:
		_presets[p].set_pressed_no_signal(p == g.s["preset"])
	_vr_b.text = "Выключить" if vr.on else "Включить (программа перезапустится)" if not XRServer.find_interface("OpenXR") or not XRServer.find_interface("OpenXR").is_initialized() else "Включить"
	info.text = "%s, %s" % [RenderingServer.get_video_adapter_name(), {"forward_plus": "Vulkan или Direct3D 12"}.get(RenderingServer.get_current_rendering_method(), "упрощённый режим OpenGL")]
	_busy = false
