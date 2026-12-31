## Drone from parts: choose, see at once whether it flies and what to change, then fly it.
class_name Configurator
extends Control

signal fly(cfg: Dictionary)
signal closed

const FILE := "user://builds.json"

var b := {}
var physics := "standard"
var preview: Node3D
var _opt := {}
var _list: VBoxContainer
var _nums: GridContainer
var _verdict: Label
var _load: HSlider
var _load_l: Label
var _pre: OptionButton
var _mine := {}
var _name: LineEdit
var _busy := false
var spot: Node3D


func _ready() -> void:
	set_anchors_and_offsets_preset(PRESET_FULL_RECT)
	mouse_filter = MOUSE_FILTER_IGNORE
	var v := _side(PRESET_LEFT_WIDE, 410)
	v.add_child(Style.label("Конфигуратор", 28))
	_pre = OptionButton.new()
	_pre.item_selected.connect(_pick)
	_cap(v, "Готовые сборки")
	v.add_child(_pre)
	_part(v, "frame", "Рама", Build.FRAMES.keys().map(func(k): return [k, Build.FRAMES[k]["t"]]))
	_part(v, "motor", "Моторы", Build.MOTORS.keys().map(func(k): return [k, Build.MOTORS[k]["t"]]))
	_part(v, "prop", "Винты", Build.PROPS.keys().map(func(k): return [k, Build.prop_title(k)]))
	_part(v, "esc", "Регуляторы", Build.ESCS.keys().map(func(k): return [k, Build.esc_title(k)]))
	_part(v, "s", "Банок в батарее", Build.CELLS.map(func(k): return [k, "%dS, %.1f В" % [k, k * 3.7]]))
	_part(v, "mah", "Ёмкость", Build.MAH.map(func(k): return [k, "%d мА·ч" % k]))
	_part(v, "chem", "Тип батареи", Build.CHEM.keys().map(func(k): return [k, Build.CHEM[k]["t"]]))
	_part(v, "c", "Токоотдача", [5, 10, 15, 25, 45, 75, 100, 120].map(func(k): return [k, "%dC" % k]))
	var h := HBoxContainer.new()
	v.add_child(h)
	var l := Style.label("Груз", 14)
	l.custom_minimum_size.x = 130
	h.add_child(l)
	_load = HSlider.new()
	_load.max_value = 1.0
	_load.step = 0.005
	_load.size_flags_horizontal = SIZE_EXPAND_FILL
	_load.size_flags_vertical = SIZE_SHRINK_CENTER
	h.add_child(_load)
	_load_l = Style.label("", 14, Style.DIM)
	_load_l.custom_minimum_size.x = 64
	h.add_child(_load_l)
	_load.value_changed.connect(func(x): if not _busy: b["load"] = snappedf(150.0 * x * x * x, 0.05 if x < 0.35 else 0.5); show_build())
	v.add_child(Style.button("Подобрать всё под раму и груз", func(): b = Build.suggest(b); show_build()))
	h = HBoxContainer.new()
	v.add_child(h)
	_name = LineEdit.new()
	_name.placeholder_text = "название сборки"
	_name.size_flags_horizontal = SIZE_EXPAND_FILL
	h.add_child(_name)
	h.add_child(Style.button("Сохранить", _save))

	v = _side(PRESET_RIGHT_WIDE, 430)
	_verdict = Style.label("", 22)
	_verdict.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_verdict.custom_minimum_size.x = 380
	v.add_child(_verdict)
	_nums = GridContainer.new()
	_nums.columns = 2
	_nums.add_theme_constant_override("h_separation", 18)
	v.add_child(_nums)
	v.add_child(HSeparator.new())
	_list = VBoxContainer.new()
	_list.add_theme_constant_override("separation", 10)
	v.add_child(_list)
	var bar := PanelContainer.new()
	bar.set_anchors_and_offsets_preset(PRESET_CENTER_BOTTOM)
	bar.grow_horizontal = GROW_DIRECTION_BOTH
	bar.grow_vertical = GROW_DIRECTION_BEGIN
	bar.offset_bottom = -16
	add_child(bar)
	h = HBoxContainer.new()
	bar.add_child(h)
	h.add_child(Style.button("Лететь", func(): fly.emit({"physics": "standard"}), true))
	h.add_child(Style.button("Лететь, со столкновениями", func(): fly.emit({"physics": "jolt"})))
	h.add_child(Style.button("Назад", func(): closed.emit()))
	if FileAccess.file_exists(FILE):
		var d = JSON.parse_string(FileAccess.get_file_as_string(FILE))
		if d is Dictionary:
			for k in d:
				if d[k] is Dictionary and Build.check(d[k]) == "":
					_mine[k] = d[k]
	_fill()
	b = Build.PRESETS["fpv5"][1].duplicate()


func _side(preset: int, w: float) -> VBoxContainer:
	var p := PanelContainer.new()
	p.set_anchors_and_offsets_preset(preset)
	p.custom_minimum_size.x = w
	if preset == PRESET_RIGHT_WIDE:
		p.grow_horizontal = GROW_DIRECTION_BEGIN
	p.add_theme_stylebox_override("panel", Style.box(Style.BG, 0, 22, Color(0, 0, 0, 0)))
	add_child(p)
	var sc := ScrollContainer.new()
	sc.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	p.add_child(sc)
	var v := VBoxContainer.new()
	v.size_flags_horizontal = SIZE_EXPAND_FILL
	v.add_theme_constant_override("separation", 8)
	sc.add_child(v)
	return v


func _cap(p: Control, t: String) -> void:
	p.add_child(Style.label(t, 13, Style.DIM))


func _part(p: Control, k: String, t: String, items: Array) -> void:
	var h := HBoxContainer.new()
	p.add_child(h)
	var l := Style.label(t, 14)
	l.custom_minimum_size.x = 130
	h.add_child(l)
	var o := OptionButton.new()
	o.size_flags_horizontal = SIZE_EXPAND_FILL
	o.clip_text = true
	for i in items:
		o.add_item(i[1])
	h.add_child(o)
	o.item_selected.connect(func(i): b[k] = items[i][0]; show_build())
	_opt[k] = [o, items]


func _fill() -> void:
	_pre.clear()
	for k in Build.PRESETS:
		_pre.add_item(Build.PRESETS[k][0])
	for k in _mine:
		_pre.add_item("Моя: " + k)


func _pick(i: int) -> void:
	var n := Build.PRESETS.size()
	b = (Build.PRESETS.values()[i][1] if i < n else _mine.values()[i - n]).duplicate()
	show_build()


func _save() -> void:
	var k := _name.text.strip_edges().left(40)
	if k == "":
		_name.grab_focus()
		return
	_mine[k] = b.duplicate()
	var f := FileAccess.open(FILE, FileAccess.WRITE)
	f.store_string(JSON.stringify(_mine, "\t"))
	_fill()
	_pre.select(Build.PRESETS.size() + _mine.keys().find(k))


func show_build() -> void:
	_busy = true
	for k in _opt:
		var items: Array = _opt[k][1]
		for i in items.size():
			if str(items[i][0]) == str(b[k]) or (b[k] is float and items[i][0] is int and int(b[k]) == items[i][0]):
				_opt[k][0].select(i)
	_load.value = pow(float(b["load"]) / 150.0, 1.0 / 3.0)
	_load_l.text = Build.kg(b["load"]) if float(b["load"]) > 0.0 else "нет"
	_busy = false
	_pre.select(-1)
	var all := Build.PRESETS.values().map(func(x): return x[1]) + _mine.values()
	for i in all.size():
		if all[i].keys().all(func(k): return str(all[i][k]) == str(b[k]) or (b[k] is float and is_equal_approx(b[k], float(all[i][k])))):
			_pre.select(i)
			break
	var o := Build.create(b)
	var r := o.report()
	var shown := {}
	var warn: bool = r["issues"].any(func(x): return x["level"] == "warn")
	_verdict.text = "Не взлетит" if not r["lifts"] else ("Так лететь нельзя" if not r["ok"] else ("Полетит, но есть замечания" if warn else "Полетит хорошо"))
	_verdict.add_theme_color_override("font_color", Style.BAD if not r["ok"] else (Style.WARN if warn else Style.GOOD))
	for c in _nums.get_children() + _list.get_children():
		c.queue_free()
	var rows := [["Взлётный вес", Build.kg(r["mass"])], ["Тяга всех моторов", Build.kg(r["thrust_kg"])], ["Запас тяги", "в %.1f раза" % r["twr"]]]
	if r["lifts"]:
		rows.append_array([["Газ на висении", "%.0f%%" % (r["hover"] * 100)], ["Время висения", "%.0f мин" % r["minutes"]], ["Ток на висении", "%.0f А" % r["i_hover"]], ["Эффективность", "%.1f г/Вт" % r["g_w"]]])
	rows.append_array([["Ток на полном газу", "%.0f А, на мотор %.0f А" % [r["i_max"], r["motor_a"]]], ["Просадка батареи", "%.0f%%" % (r["sag"] * 100)], ["Обороты", "%d об/мин" % r["rpm"]]])
	for x in rows:
		_nums.add_child(Style.label(x[0], 14, Style.DIM))
		_nums.add_child(Style.label(x[1], 15))
	for i in r["issues"]:
		var box := VBoxContainer.new()
		box.add_theme_constant_override("separation", 4)
		_list.add_child(box)
		var l := Style.label({"bad": "Нельзя: ", "warn": "Внимание: ", "tip": "Совет: "}[i["level"]] + i["text"], 14, {"bad": Style.BAD, "warn": Style.WARN, "tip": Style.TEXT}[i["level"]])
		l.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
		l.custom_minimum_size.x = 380
		box.add_child(l)
		if i.has("fix") and not shown.has(i["fix_text"]):
			shown[i["fix_text"]] = true
			var ch: Dictionary = i["fix"]
			var bt := Style.button("Поставить: " + i["fix_text"], func(): b.merge(ch, true); show_build())
			bt.add_theme_font_size_override("font_size", 13)
			bt.size_flags_horizontal = SIZE_SHRINK_BEGIN
			box.add_child(bt)
	_list.add_child(Style.label("Расчёт по типичным деталям, точность около 20%", 12, Style.DIM))
	if preview:
		preview.queue_free()
	preview = Models.vehicle("copter", 0, o)
	preview.basis = Frames.vehicle_basis(Basis())
	spot.add_child(preview)
	preview.position = Vector3(0, o.gear(), 0)


func size_m() -> float:
	var o := Build.create(b)
	return o.arm + o.dia / 2.0


func close() -> void:
	visible = false
	if preview:
		preview.queue_free()
		preview = null
