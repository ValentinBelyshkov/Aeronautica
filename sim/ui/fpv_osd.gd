## Flight data over the first-person picture: horizon, height, speed, course, way home.
class_name FpvOsd
extends Control

const C := Color(1, 1, 1, 0.9)
var main: Node
var headset := false                   # drawn for the VR headset
var horizon := true


func _ready() -> void:
	set_anchors_and_offsets_preset(PRESET_FULL_RECT)
	mouse_filter = MOUSE_FILTER_IGNORE


func _process(_dt: float) -> void:
	if is_visible_in_tree():
		queue_redraw()


func _line(a: Vector2, b: Vector2, w := 2.0) -> void:
	draw_line(a, b, Color(0, 0, 0, 0.45), w + 2.5, true)
	draw_line(a, b, C, w, true)


func _txt(p: Vector2, s: String, size_ := 22, al := HORIZONTAL_ALIGNMENT_CENTER) -> void:
	var f := get_theme_default_font()
	var w := 320.0
	var o := p - Vector2({HORIZONTAL_ALIGNMENT_CENTER: w / 2, HORIZONTAL_ALIGNMENT_RIGHT: w, HORIZONTAL_ALIGNMENT_LEFT: 0.0}[al], 0)
	draw_string_outline(f, o, s, al, w, size_, 6, Color(0, 0, 0, 0.6))
	draw_string(f, o, s, al, w, size_, C)


func _draw() -> void:
	var v: Vehicle = main.current()
	if v == null:
		return
	var c := size / 2
	var r := v.phys.st.rpy()
	var cam: Camera3D = main.cam
	# horizon from the real camera, so it lies on the visible one
	var k := size.y / 2 / tan(deg_to_rad(cam.fov) / 2)
	var fw := -cam.global_basis.z
	var pitch := asin(clampf(fw.y, -1.0, 1.0))
	var roll := atan2(cam.global_basis.x.y, cam.global_basis.y.y)
	if horizon and absf(pitch) < 1.2:
		var dir := Vector2(cos(roll), sin(roll))
		var up := Vector2(sin(roll), -cos(roll))
		var o := c - up * tan(pitch) * k
		for s in [-1.0, 1.0]:
			_line(o + dir * 70 * s, o + dir * 210 * s)
			_line(o + dir * 210 * s, o + dir * 210 * s - up * 10)
	if horizon:
		_line(c + Vector2(-26, 0), c + Vector2(-9, 0))
		_line(c + Vector2(9, 0), c + Vector2(26, 0))
		_line(c + Vector2(0, -9), c + Vector2(0, -2))
	if headset and main.hud.toast.text != "":            # the panels of the window are not seen inside
		_txt(Vector2(c.x, c.y + 120), main.hud.toast.text, 20)
	_txt(Vector2(c.x + 330, c.y - 6), "%.1f м" % v.rel_alt(), 30, HORIZONTAL_ALIGNMENT_LEFT)
	_txt(Vector2(c.x + 330, c.y + 20), "%+.1f м/с" % -v.phys.st.v.z, 17, HORIZONTAL_ALIGNMENT_LEFT)
	_txt(Vector2(c.x - 330, c.y - 6), "%.0f км/ч" % (Vector2(v.phys.st.v.x, v.phys.st.v.y).length() * 3.6), 30, HORIZONTAL_ALIGNMENT_RIGHT)
	var hdg := fposmod(rad_to_deg(r.z), 360.0)
	for d in range(-40, 41, 10):
		var a := roundi((hdg + d) / 10.0) * 10
		var x := c.x + (a - hdg) * 7.0
		_line(Vector2(x, 86), Vector2(x, 92))
		_txt(Vector2(x, 80), {0: "С", 90: "В", 180: "Ю", 270: "З"}.get(posmod(a, 360), str(posmod(a, 360))), 15)
	_line(Vector2(c.x, 96), Vector2(c.x, 106), 3)
	var dn := v.spawn.x - v.phys.st.pn
	var de := v.spawn.y - v.phys.st.pe
	var dist := Vector2(dn, de).length()
	_txt(Vector2(c.x, size.y - 118), "%s   %s" % [v.ap.mode_name() if v.link.connected else "жду автопилот", "" if v.ap.mav.armed else "моторы выкл"], 20)
	_txt(Vector2(c.x, size.y - 94), "дом %.0f м" % dist, 17)
	var rl: RadioLink = main.radio
	if rl.video != "ideal":
		_txt(Vector2(40, size.y - 118), "видео %.0f дБм" % rl.rssi, 17, HORIZONTAL_ALIGNMENT_LEFT)
		_txt(Vector2(40, size.y - 94), "пульт %.0f дБм" % rl.rc_rssi, 17, HORIZONTAL_ALIGNMENT_LEFT)
	if v.frame.build:
		_txt(Vector2(size.x - 40, size.y - 118), "%.1f В  %.0f А" % [v.frame.volts, v.frame.amps], 17, HORIZONTAL_ALIGNMENT_RIGHT)
		_txt(Vector2(size.x - 40, size.y - 94), "батарея %.0f%%" % (v.frame.soc() * 100.0), 17, HORIZONTAL_ALIGNMENT_RIGHT)
	if dist > 5.0:
		var a := atan2(de, dn) - r.z
		var p := Vector2(c.x + 72, size.y - 100)
		var t := Vector2(sin(a), -cos(a))
		var q := Vector2(-t.y, t.x)
		_line(p - t * 10, p + t * 11)
		_line(p + t * 11, p + t * 3 + q * 6)
		_line(p + t * 11, p + t * 3 - q * 6)
