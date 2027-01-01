## Start screen: place, vehicle, physics. The scene behind it is already the test range.
class_name StartMenu
extends Control

signal fly(cfg: Dictionary)
signal free(cfg: Dictionary)
signal dataset(cfg: Dictionary)
signal pick_place
signal settings
signal configure
signal net(role: String, ip: String)

var zone_text := "Полигон"
var zone_lbl: Label
var kind := "copter"
var physics := "standard"
var count := 1
var status: Label
var hint: Label
var phys_btns := {}
var ds_count: SpinBox
var scenario := "sky"
var ip_edit: LineEdit
var actions: Array[Button] = []

const PHYS := {
	"standard": ["Standard", "Своя модель, без столкновений со стенами. Быстрее всех, хороша для роя."],
	"jolt": ["Jolt", "Твёрдое тело в Jolt: удары о здания, контейнеры и другие аппараты."],
	"jsbsim": ["JSBSim", "Авиационная модель: атмосфера, вращение Земли, аэродинамика крыла из XML."],
}


func _ready() -> void:
	set_anchors_and_offsets_preset(PRESET_FULL_RECT)
	mouse_filter = MOUSE_FILTER_IGNORE
	var p := PanelContainer.new()
	p.set_anchors_and_offsets_preset(PRESET_LEFT_WIDE)
	p.add_theme_stylebox_override("panel", Style.box(Style.BG, 0, 30, Color(0, 0, 0, 0)))
	p.custom_minimum_size.x = 430
	add_child(p)
	var sc := ScrollContainer.new()
	sc.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	p.add_child(sc)
	var v := VBoxContainer.new()
	v.size_flags_horizontal = SIZE_EXPAND_FILL
	v.add_theme_constant_override("separation", 9)
	sc.add_child(v)
	v.add_child(Style.label("Aeronautica", 34))
	v.add_child(_wrap(Style.label("Полёты ArduPilot, датасеты и проверка железа", 15, Style.DIM)))
	_cap(v, "Место")
	var h := HBoxContainer.new()
	v.add_child(h)
	zone_lbl = Style.label(zone_text, 16)
	zone_lbl.size_flags_horizontal = SIZE_EXPAND_FILL
	h.add_child(zone_lbl)
	if SimWorld.has_map():
		h.add_child(Style.button("Выбрать на карте", func(): pick_place.emit()))
	v.add_child(Style.button("Собрать свой дрон", func(): configure.emit()))
	v.add_child(Style.button("Настройки графики и камеры", func(): settings.emit()))
	# the package for testers has only what is checked: a copter with Standard and Jolt
	var test: bool = AppPaths.cfg().get("test_build", false)
	if not test:
		_cap(v, "Аппарат")
		_seg(v, [["copter", "Коптер"], ["plane", "Самолёт"], ["rover", "Ровер"]], func(k): kind = k; _update(), kind)
	_cap(v, "Сколько")
	_seg(v, [[1, "1"], [2, "2"], [3, "3"], [5, "5"]], func(k): count = k, count)
	_cap(v, "Физика")
	phys_btns = _seg(v, PHYS.keys().filter(func(k): return not test or k != "jsbsim").map(func(k): return [k, PHYS[k][0]]), func(k): physics = k; _update(), physics)
	hint = _wrap(Style.label("", 13, Style.DIM))
	hint.custom_minimum_size = Vector2(370, 38)
	v.add_child(hint)
	var go := Style.button("Лететь", func(): fly.emit(config()), true)
	v.add_child(go)
	actions.append(go)
	var fr := Style.button("Свободный полёт с джойстиком", func(): free.emit(config()))
	v.add_child(fr)
	actions.append(fr)
	if test:
		status = _wrap(Style.label("", 14, Style.WARN))
		v.add_child(status)
		_update()
		return
	v.add_child(HSeparator.new())
	_cap(v, "Датасет с разметкой")
	_seg(v, [["sky", "Дроны и птицы в небе"], ["range", "Полигон, все классы"]], func(k): scenario = k, scenario)
	h = HBoxContainer.new()
	v.add_child(h)
	ds_count = SpinBox.new()
	ds_count.min_value = 10
	ds_count.max_value = 100000
	ds_count.step = 10
	ds_count.value = 200
	ds_count.suffix = "кадров"
	ds_count.size_flags_horizontal = SIZE_EXPAND_FILL
	h.add_child(ds_count)
	var gb := Style.button("Сгенерировать", func(): dataset.emit({"count": int(ds_count.value), "scenario": scenario}))
	h.add_child(gb)
	actions.append(gb)
	_cap(v, "Совместный полёт")
	h = HBoxContainer.new()
	v.add_child(h)
	ip_edit = LineEdit.new()
	ip_edit.placeholder_text = "адрес хоста"
	ip_edit.size_flags_horizontal = SIZE_EXPAND_FILL
	h.add_child(ip_edit)
	h.add_child(Style.button("Войти", func(): net.emit("join", ip_edit.text.strip_edges())))
	h.add_child(Style.button("Стать хостом", func(): net.emit("host", "")))
	status = _wrap(Style.label("", 14, Style.WARN))
	v.add_child(status)
	_update()


func config() -> Dictionary:
	return {"kind": kind, "physics": physics, "count": count}


func _wrap(l: Label) -> Label:
	l.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	return l


func _cap(p: Control, t: String) -> void:
	p.add_child(Style.label(t, 13, Style.DIM))


func _seg(p: Control, items: Array, cb: Callable, sel) -> Dictionary:
	var h := HBoxContainer.new()
	h.add_theme_constant_override("separation", 6)
	p.add_child(h)
	var g := ButtonGroup.new()
	var out := {}
	for it in items:
		var b := Button.new()
		b.text = it[1]
		b.toggle_mode = true
		b.button_group = g
		b.size_flags_horizontal = SIZE_EXPAND_FILL
		b.button_pressed = it[0] == sel
		b.pressed.connect(func(): cb.call(it[0]))
		h.add_child(b)
		out[it[0]] = b
	return out


func _update() -> void:
	var no_jsb := kind == "rover"
	if phys_btns.has("jsbsim"):
		phys_btns["jsbsim"].disabled = no_jsb
	if no_jsb and physics == "jsbsim":
		physics = "standard"
		phys_btns["standard"].button_pressed = true
	hint.text = PHYS[physics][1] if not no_jsb or physics != "standard" else "Своя модель с колёсами и сцеплением. JSBSim только для летающих."


func set_zone(t: String) -> void:
	zone_text = t
	zone_lbl.text = t


func set_busy(b: bool) -> void:
	for a in actions:
		a.disabled = b
