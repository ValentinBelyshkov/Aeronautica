## Radio settings, live signal and the map of the radio shadow around the pilot.
class_name RadioPanel
extends PanelContainer

const N := 90
const SPAN := 900.0
var main: Node
var radio: RadioLink
var live: Label
var _map: TextureRect
var _cap: Label
var _img: Image
var _row := -1
var _alt := 10.0
var _pw: OptionButton
var _kind: OptionButton
var _acc := 0.0


func _ready() -> void:
	set_anchors_and_offsets_preset(PRESET_CENTER_RIGHT)
	grow_horizontal = GROW_DIRECTION_BEGIN
	grow_vertical = GROW_DIRECTION_BOTH
	offset_left -= 16
	offset_right -= 16
	custom_minimum_size.x = 372
	var v := VBoxContainer.new()
	add_child(v)
	v.add_child(Style.label("Связь с дроном", 19))
	var o := OptionButton.new()
	var keys := RadioLink.VIDEO.keys()
	for k in keys:
		o.add_item(RadioLink.VIDEO[k]["title"])
	o.select(keys.find(radio.video))
	v.add_child(o)
	_kind = o
	_pw = OptionButton.new()
	for p in RadioLink.POWERS:
		_pw.add_item("Передатчик %d мВт" % p)
	v.add_child(_pw)
	_pw.item_selected.connect(func(i): radio.mw = RadioLink.POWERS[i]; redraw_map())
	o.item_selected.connect(func(i): radio.set_video(keys[i]); sync(); redraw_map())
	sync()
	var h := HBoxContainer.new()
	v.add_child(h)
	h.add_child(Style.label("Помехи вокруг", 14))
	var s := HSlider.new()
	s.max_value = 40.0
	s.step = 1.0
	s.value = radio.noise_db
	s.size_flags_horizontal = SIZE_EXPAND_FILL
	s.size_flags_vertical = SIZE_SHRINK_CENTER
	h.add_child(s)
	var l := Style.label("0 дБ", 14, Style.DIM)
	h.add_child(l)
	s.value_changed.connect(func(x): radio.noise_db = x; l.text = "%d дБ" % x)
	s.drag_ended.connect(func(_c): redraw_map())
	var c := CheckBox.new()
	c.text = "Терять управление вместе со связью"
	c.button_pressed = radio.control_loss
	c.toggled.connect(func(on): radio.control_loss = on)
	v.add_child(c)
	live = Style.label("", 14)
	live.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	live.custom_minimum_size = Vector2(346, 66)
	v.add_child(live)
	_map = TextureRect.new()
	_map.custom_minimum_size = Vector2(346, 300)
	_map.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	_map.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
	_map.draw.connect(_draw_map)
	v.add_child(_map)
	_cap = Style.label("", 12, Style.DIM)
	_cap.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_cap.custom_minimum_size.x = 346
	v.add_child(_cap)
	h = HBoxContainer.new()
	v.add_child(h)
	for a in [3.0, 10.0, 30.0, 100.0]:
		h.add_child(Style.button("%d м" % a, func(): _alt = a; redraw_map()))
	h.add_child(Style.button("Закрыть", func(): visible = false))
	visibility_changed.connect(func(): if visible: redraw_map())


func sync() -> void:
	_kind.select(RadioLink.VIDEO.keys().find(radio.video))
	var best := 0
	for i in RadioLink.POWERS.size():
		if absf(RadioLink.POWERS[i] - radio.mw) < absf(RadioLink.POWERS[best] - radio.mw):
			best = i
	_pw.select(best)
	_pw.disabled = radio.video == "ideal"
	if radio.video != "ideal":
		radio.mw = RadioLink.POWERS[best]


func redraw_map() -> void:
	_img = Image.create(N, N, false, Image.FORMAT_RGB8)
	_img.fill(Color(0.08, 0.09, 0.1))
	_row = 0
	_cap.text = "Карта приёма на высоте %d м над землёй, сторона %d м. Зелёное: чисто, жёлтое: помехи, тёмно-красное: радиотень" % [_alt, SPAN]


func _process(dt: float) -> void:
	if not visible:
		return
	var a: Vector3 = main.pilot_antenna()
	if _row >= 0:                       # a few lines per frame
		var sp := get_viewport().world_3d.direct_space_state
		var tmp := RadioLink.new()
		tmp.set_video(radio.video)
		tmp.mw = radio.mw
		tmp.noise_db = radio.noise_db
		for k in 2:
			for x in N:
				var e := (x + 0.5) / N * SPAN - SPAN / 2.0
				var n := SPAN / 2.0 - (_row + 0.5) / N * SPAN
				var q := tmp.static_quality(a, Vector3(e, main.world.height_at(e, n) + _alt, -n), main.world, sp)
				var col := Color(0.42, 0.07, 0.07).lerp(Color(0.93, 0.70, 0.12), minf(q * 2.0, 1.0)).lerp(Color(0.18, 0.66, 0.30), clampf(q * 2.0 - 1.0, 0.0, 1.0))
				_img.set_pixel(x, _row, col * (0.82 + 0.18 * clampf(main.world.height_at(e, n) / 60.0, 0.0, 1.0)))
			_row += 1
			if _row >= N:
				_row = -1
				break
		_map.texture = ImageTexture.create_from_image(_img)
	_acc += dt
	if _acc > 0.15:
		_acc = 0.0
		_map.queue_redraw()
		var r := radio
		var why := "Прямая видимость" if r.shadow_db < 3.0 else "Радиотень, мешает %s: минус %.0f дБ" % [r.shadow_by if r.shadow_by != "" else "препятствие", r.shadow_db]
		var far := r.open_range()
		live.text = "Видео %.0f дБм, картинка %.0f%%, до дрона %.0f м\n%s\n%s" % [r.rssi, r.quality * 100.0, r.dist, why, "" if is_inf(far) else "В чистом поле картинки хватит примерно на %.1f км" % (far / 1000.0)]


func _draw_map() -> void:
	var sz := minf(_map.size.x, _map.size.y)
	var o := (_map.size - Vector2(sz, sz)) / 2.0
	var at := func(p: Vector3) -> Vector2: return o + (Vector2(p.x, p.z) / SPAN + Vector2(0.5, 0.5)).clamp(Vector2.ZERO, Vector2.ONE) * sz
	var a: Vector2 = at.call(main.pilot_antenna())
	_map.draw_circle(a, 5, Color.WHITE)
	if main.current():
		var d: Vector2 = at.call(main.current().global_position)
		_map.draw_line(a, d, Color(1, 1, 1, 0.6), 1.5, true)
		_map.draw_circle(d, 5, Style.ACC)
