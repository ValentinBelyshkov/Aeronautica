## Free flight panel: device, live sticks, flight mode, stick setup.
class_name PilotPanel
extends PanelContainer

signal mode(name: String)
signal close

const MODES := [["LOITER", "Держит место", "Отпустил стики: висит на месте. Самый простой режим."],
	["ALT_HOLD", "Держит высоту", "Высоту держит сам, по горизонтали сносит."],
	["STABILIZE", "Ручной", "Газ и высота полностью на тебе. Нужен газ без возврата в центр."]]

var pilot: Pilot
var dev: Label
var hint: Label
var view: Control
var setup_btn: Button
var cancel_btn: Button
var btns := {}
var _err := ""


func _ready() -> void:
	custom_minimum_size.x = 300
	var v := VBoxContainer.new()
	add_child(v)
	v.add_child(Style.label("Свободный полёт", 17))
	dev = Style.label("", 13, Style.DIM)
	dev.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	dev.custom_minimum_size.x = 276
	v.add_child(dev)
	view = Control.new()
	view.custom_minimum_size = Vector2(276, 116)
	view.draw.connect(_draw_sticks)
	v.add_child(view)
	var h := HBoxContainer.new()
	v.add_child(h)
	for m in MODES:
		var b := Style.button(m[1], func(): mode.emit(m[0]))
		b.tooltip_text = m[2]
		b.toggle_mode = true
		b.add_theme_font_size_override("font_size", 13)
		b.focus_mode = FOCUS_NONE
		h.add_child(b)
		btns[m[0]] = b
	hint = Style.label("", 13)
	hint.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	hint.custom_minimum_size = Vector2(276, 54)
	v.add_child(hint)
	h = HBoxContainer.new()
	v.add_child(h)
	setup_btn = Style.button("Настроить стики", _setup)
	h.add_child(setup_btn)
	cancel_btn = Style.button("Закончить", func(): pilot.wizard_cancel() if pilot.wizard >= 0 else close.emit())
	h.add_child(cancel_btn)
	for b in [setup_btn, cancel_btn]:
		b.focus_mode = FOCUS_NONE


func _setup() -> void:
	if pilot.wizard < 0:
		_err = ""
		pilot.wizard_start()
	else:
		_err = pilot.wizard_next()


func refresh(v: Vehicle) -> void:
	dev.text = pilot.joy_name() if pilot.device >= 0 else ("Стики из API" if pilot.virtual != null else "Джойстик не найден. Подключи по USB, он появится сам")
	setup_btn.disabled = pilot.device < 0
	setup_btn.text = "Дальше" if pilot.wizard >= 0 else "Настроить стики"
	cancel_btn.text = "Отмена" if pilot.wizard >= 0 else "Закончить"
	var cur := v.ap.mode_name()
	for k in btns:
		btns[k].set_pressed_no_signal(k == cur)
	if pilot.wizard >= 0:
		hint.text = "%d из 5. %s%s" % [pilot.wizard + 1, Pilot.STEPS[pilot.wizard], "\n" + _err if _err != "" else ""]
	elif not v.ap.online():
		hint.text = "Жду автопилот"
	elif not v.ap.mav.armed:
		hint.text = "Взлёт: кнопка внизу. Или с пульта: газ вниз и вправо на 2-3 секунды, затем газ вверх"
	else:
		hint.text = "Управление у тебя"
	view.queue_redraw()


func _draw_sticks() -> void:
	var s := pilot.sticks
	for i in 2:
		var c := Vector2(70 + 136 * i, 56)
		view.draw_rect(Rect2(c - Vector2(48, 48), Vector2(96, 96)), Color(1, 1, 1, 0.07))
		view.draw_line(c - Vector2(48, 0), c + Vector2(48, 0), Color(1, 1, 1, 0.15))
		view.draw_line(c - Vector2(0, 48), c + Vector2(0, 48), Color(1, 1, 1, 0.15))
		var p := Vector2(s[3], -s[2]) if i == 0 else Vector2(s[0], -s[1])
		view.draw_circle(c + p * 44, 7, Style.ACC if pilot.ready_to_fly() else Style.DIM)
