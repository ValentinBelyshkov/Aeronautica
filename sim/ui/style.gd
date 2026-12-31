class_name Style
extends RefCounted

const BG := Color(0.055, 0.068, 0.078, 0.90)
const LINE := Color(1, 1, 1, 0.09)
const TEXT := Color(0.92, 0.94, 0.95)
const DIM := Color(0.62, 0.67, 0.70)
const ACC := Color(1.0, 0.50, 0.14)
const GOOD := Color(0.33, 0.80, 0.42)
const BAD := Color(0.95, 0.38, 0.36)
const WARN := Color(0.98, 0.72, 0.18)


static func box(bg: Color, r := 6, pad := 12, border := LINE) -> StyleBoxFlat:
	var s := StyleBoxFlat.new()
	s.bg_color = bg
	s.set_corner_radius_all(r)
	s.set_content_margin_all(pad)
	s.border_color = border
	s.set_border_width_all(1 if border.a > 0.0 else 0)
	return s


static func theme() -> Theme:
	var t := Theme.new()
	var f := SystemFont.new()
	f.font_names = PackedStringArray(["Segoe UI", "Inter", "SF Pro Text", "Roboto", "Noto Sans", "DejaVu Sans"])
	t.default_font = f
	t.default_font_size = 15
	t.set_color("font_color", "Label", TEXT)
	t.set_stylebox("panel", "PanelContainer", box(BG))
	for c in ["Button", "OptionButton", "MenuButton"]:
		t.set_stylebox("normal", c, box(Color(1, 1, 1, 0.07), 5, 8))
		t.set_stylebox("hover", c, box(Color(1, 1, 1, 0.13), 5, 8))
		t.set_stylebox("pressed", c, box(ACC, 5, 8, Color(0, 0, 0, 0)))
		t.set_stylebox("disabled", c, box(Color(1, 1, 1, 0.03), 5, 8))
		t.set_stylebox("focus", c, box(Color(0, 0, 0, 0), 5, 8, ACC))
		t.set_color("font_color", c, TEXT)
		t.set_color("font_pressed_color", c, Color(0.08, 0.05, 0.02))
		t.set_color("font_hover_pressed_color", c, Color(0.08, 0.05, 0.02))
		t.set_color("font_disabled_color", c, Color(1, 1, 1, 0.3))
	for st in ["normal", "hover", "pressed", "hover_pressed", "disabled"]:
		t.set_stylebox(st, "CheckBox", box(Color(0, 0, 0, 0), 5, 4, Color(0, 0, 0, 0)))
	for on in [false, true]:
		var im := Image.create(20, 20, false, Image.FORMAT_RGBA8)
		im.fill_rect(Rect2i(1, 1, 18, 18), Color(1, 1, 1, 0.55))
		im.fill_rect(Rect2i(3, 3, 14, 14), Color(0.09, 0.105, 0.115))
		if on:
			im.fill_rect(Rect2i(5, 5, 10, 10), ACC)
		t.set_icon("checked" if on else "unchecked", "CheckBox", ImageTexture.create_from_image(im))
	t.set_color("font_pressed_color", "CheckBox", TEXT)
	t.set_color("font_hover_pressed_color", "CheckBox", TEXT)
	t.set_stylebox("normal", "LineEdit", box(Color(0, 0, 0, 0.35), 5, 8))
	t.set_stylebox("focus", "LineEdit", box(Color(0, 0, 0, 0), 5, 8, ACC))
	t.set_stylebox("background", "ProgressBar", box(Color(1, 1, 1, 0.08), 4, 2, Color(0, 0, 0, 0)))
	t.set_stylebox("fill", "ProgressBar", box(ACC, 4, 2, Color(0, 0, 0, 0)))
	return t


static func label(txt: String, size := 15, col := TEXT) -> Label:
	var l := Label.new()
	l.text = txt
	l.add_theme_font_size_override("font_size", size)
	l.add_theme_color_override("font_color", col)
	return l


static func button(txt: String, cb: Callable, primary := false) -> Button:
	var b := Button.new()
	b.text = txt
	b.pressed.connect(cb)
	if primary:
		b.add_theme_stylebox_override("normal", box(ACC, 5, 10, Color(0, 0, 0, 0)))
		b.add_theme_stylebox_override("hover", box(ACC.lightened(0.15), 5, 10, Color(0, 0, 0, 0)))
		b.add_theme_color_override("font_color", Color(0.08, 0.05, 0.02))
		b.add_theme_color_override("font_hover_color", Color(0.08, 0.05, 0.02))
		b.add_theme_font_size_override("font_size", 17)
	return b
