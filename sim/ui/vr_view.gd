## Picture in a VR headset (OpenXR). The ordinary window stays as it is, the headset gets its own viewport.
## "inside": the pilot sits in the drone, stereo, the head turns the view. "screen": the window on a screen before the eyes, as in FPV goggles.
## OpenXR must be ready before the video card is opened, therefore the program restarts with --xr-mode on when the headset is switched on.
class_name VrView
extends Node

const LAYER := 1 << 17                  # seen only in the headset
const DIST := 3.0

signal changed

var main: Node
var on := false
var fake := false                       # Godot's phone interface: two pictures side by side without a headset, for checks
var shown := ""                         # what the headset shows now: inside or screen
var _xr: XRInterface
var _vp: SubViewport
var _origin: XROrigin3D
var _head: XRCamera3D
var _screen: MeshInstance3D
var _dot: MeshInstance3D
var _osd_vp: SubViewport
var _osd: FpvOsd
var _osd_q: MeshInstance3D
var _snow: MeshInstance3D
var _dark: World3D
var _note: ColorRect                    # in the window instead of the scene
var _center := 0.0
var _fpv := false


## "" or why it did not start
func start(test := false) -> String:
	if on:
		return ""
	fake = test
	_xr = XRServer.find_interface("Native mobile" if test else "OpenXR")
	if _xr == null:
		return "В этой сборке нет поддержки VR"
	if not _xr.is_initialized() and not (test and _xr.initialize()):
		return "Шлем не найден. Подключите его, запустите его программу (Meta Quest Link, SteamVR) и нажмите ещё раз"
	XRServer.primary_interface = _xr
	if _vp == null:
		_build()
	if not test and not _xr.is_connected("pose_recentered", center):
		_xr.connect("pose_recentered", center)
		_xr.connect("instance_exiting", stop)
	on = true
	shown = ""
	_vp.use_xr = true
	_vp.render_target_update_mode = SubViewport.UPDATE_ALWAYS
	_osd_vp.render_target_update_mode = SubViewport.UPDATE_ALWAYS
	_head.current = true
	apply()
	_center = 0.7                   # when the tracking is ready
	changed.emit()
	return ""


func stop() -> void:
	if not on:
		return
	on = false
	_window(true)
	_vp.use_xr = false
	_vp.render_target_update_mode = SubViewport.UPDATE_DISABLED
	_osd_vp.render_target_update_mode = SubViewport.UPDATE_DISABLED
	main.gfx.vr = false
	main.gfx.apply()
	changed.emit()


## The view straight ahead is where the head looks now
func center() -> void:
	if on and not fake:
		XRServer.center_on_hmd(XRServer.RESET_BUT_KEEP_TILT, false)


## After every change of the picture settings
func apply() -> void:
	if not on:
		return
	var g: Graphics = main.gfx
	g.vr = true
	var root := get_viewport()
	_vp.msaa_3d = root.msaa_3d if root.msaa_3d != Viewport.MSAA_DISABLED else Viewport.MSAA_2X
	_vp.mesh_lod_threshold = root.mesh_lod_threshold
	_vp.scaling_3d_mode = Viewport.SCALING_3D_MODE_BILINEAR
	_vp.scaling_3d_scale = clampf(g.s["scale"], 0.5, 1.0)
	if DisplayServer.get_name() != "headless":
		DisplayServer.window_set_vsync_mode(DisplayServer.VSYNC_DISABLED)       # the headset sets the pace
	Engine.max_fps = 0


func _quad(size: Vector2, m: Material) -> MeshInstance3D:
	var q := QuadMesh.new()
	q.size = size
	var n := MeshInstance3D.new()
	n.mesh = q
	n.material_override = m
	n.layers = LAYER
	n.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	return n


func _flat(tex: Texture2D, clear: bool, prio: int) -> StandardMaterial3D:
	var m := StandardMaterial3D.new()
	m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	m.albedo_texture = tex
	m.disable_fog = true
	m.no_depth_test = true
	m.render_priority = prio
	if clear:
		m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	return m


func _build() -> void:
	_vp = SubViewport.new()
	_vp.size = Vector2i(1600, 800)
	_vp.audio_listener_enable_3d = false
	_vp.gui_disable_input = true
	_dark = World3D.new()                    # an empty black world for the screen
	_dark.environment = Environment.new()
	_dark.environment.background_mode = Environment.BG_COLOR
	_dark.environment.background_color = Color.BLACK
	_vp.world_3d = _dark
	add_child(_vp)
	_origin = XROrigin3D.new()
	_origin.current = true
	_vp.add_child(_origin)
	_head = XRCamera3D.new()
	_head.far = 9000.0
	_head.near = 0.02
	_head.cull_mask = 1 | 4 | LAYER
	_origin.add_child(_head)
	_screen = _quad(Vector2.ONE, _flat(get_viewport().get_texture(), false, 0))
	_origin.add_child(_screen)
	var dm := StandardMaterial3D.new()              # the mouse is not a part of the window picture
	dm.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	dm.albedo_color = Style.ACC
	dm.no_depth_test = true
	dm.render_priority = 5
	_dot = _quad(Vector2(0.035, 0.035), dm)
	_dot.rotation.z = PI / 4
	_screen.add_child(_dot)
	_osd_vp = SubViewport.new()
	_osd_vp.size = Vector2i(1440, 810)
	_osd_vp.transparent_bg = true
	_osd_vp.disable_3d = true
	add_child(_osd_vp)
	_osd = FpvOsd.new()
	_osd.main = main
	_osd.headset = true
	_osd.theme = main.hud.theme
	_osd_vp.add_child(_osd)
	_osd_q = _quad(Vector2.ONE, _flat(_osd_vp.get_texture(), true, 20))
	_origin.add_child(_osd_q)
	# the same radio noise as in the window, rewritten for a 3D pass
	var sh := Shader.new()
	sh.code = load("res://shaders/video_noise.gdshader").code.replace("shader_type canvas_item;", "shader_type spatial;\nrender_mode unshaded, depth_test_disabled, depth_draw_never, cull_disabled, fog_disabled, shadows_disabled;\nvoid vertex() { POSITION = vec4(VERTEX.xy * 2.0, 1.0, 1.0); }") \
		.replace("COLOR = vec4(mix(c, vec3(0.015, 0.018, 0.022), dead), 1.0);", "ALBEDO = mix(c, vec3(0.015, 0.018, 0.022), dead);\n\tALPHA = 1.0;")
	var sm := ShaderMaterial.new()
	sm.shader = sh
	sm.render_priority = 10
	_snow = _quad(Vector2.ONE, sm)
	_snow.extra_cull_margin = 16000.0
	_head.add_child(_snow)
	_snow.position.z = -1.0


## While the pilot is inside the scene the window does not draw it: two worlds at once cost two thirds of the frames
func _window(world_on: bool) -> void:
	get_viewport().disable_3d = not world_on
	if _note == null:
		_note = ColorRect.new()
		_note.color = Color(0.04, 0.045, 0.05)
		_note.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
		_note.mouse_filter = Control.MOUSE_FILTER_IGNORE
		_note.theme = main.hud.theme
		main.ui.add_child(_note)
		main.ui.move_child(_note, 0)
		var l := Style.label("Картинка в VR-очках", 24, Style.DIM)
		l.set_anchors_and_offsets_preset(Control.PRESET_CENTER)
		l.grow_horizontal = Control.GROW_DIRECTION_BOTH
		_note.add_child(l)
	_note.visible = not world_on


func _show(what: String) -> void:
	shown = what
	var inside := what == "inside"
	_vp.world_3d = null if inside else _dark
	_screen.visible = not inside
	_osd_q.visible = inside
	_window(not inside)
	main.gfx.apply()                                          # calls apply() here through "changed"


## Every frame after the camera of the window
func update(dt: float, v: Vehicle, panels: bool) -> void:
	if not on:
		return
	if _center > 0.0:
		_center -= dt
		if _center <= 0.0:
			center()
	var g: Dictionary = main.gfx.s
	var want := "inside" if v != null and g["vr_mode"] == "inside" and not panels else "screen"
	if want != shown:
		_show(want)
	var fpv: bool = main.cam_mode == 1 and v != null
	if fpv and not _fpv:
		center()
	_fpv = fpv
	var eye := XRServer.get_hmd_transform().origin if fake else Vector3.ZERO      # the phone interface stands at eye height
	if shown == "screen":
		_origin.global_transform = Transform3D.IDENTITY
		var px := Vector2(get_viewport().get_visible_rect().size)
		var w: float = 2.0 * DIST * tan(deg_to_rad(g["vr_screen"]) / 2.0)
		(_screen.mesh as QuadMesh).size = Vector2(w, w * px.y / px.x)
		# in goggles the screen is fixed to the head, a menu is easier to read when it stands still
		var t := _head.transform if fpv and not panels else Transform3D(Basis(), eye)
		_screen.transform = t * Transform3D(Basis(), Vector3(0, 0, -DIST))
		var m := get_viewport().get_mouse_position() / px - Vector2(0.5, 0.5)
		_dot.position = Vector3(m.x * w, -m.y * w * px.y / px.x, 0.01)
		_dot.visible = not fpv or panels
		_snow.visible = false
		return
	var c: Transform3D = main.cam.global_transform
	if not fpv or g["vr_level"]:                 # only the course: the horizon stays level
		var f := -c.basis.z
		f.y = 0.0
		if f.length() > 0.05:
			c.basis = Basis.looking_at(f.normalized(), Vector3.UP)
		else:
			c.basis = Basis(Vector3.UP, _origin.global_rotation.y)
	_origin.global_transform = c * Transform3D(Basis(), -eye)
	var h := 2.0 * DIST * tan(deg_to_rad(main.cam.fov) / 2.0) if fpv else 3.0
	(_osd_q.mesh as QuadMesh).size = Vector2(h * 16.0 / 9.0, h)
	_osd_q.transform = Transform3D(Basis(), eye + Vector3(0, 0, -DIST))
	_osd.horizon = fpv and not g["vr_level"]
	_snow.visible = main.snow.visible
	if _snow.visible:
		var a: ShaderMaterial = main.snow.material
		for k in ["q", "digital", "ghost", "tick"]:
			_snow.material_override.set_shader_parameter(k, a.get_shader_parameter(k))


## What each eye gets, as pictures in the user folder. For checks
func shot(n: String) -> String:
	var rd := RenderingServer.get_rendering_device()
	if not on or rd == null:
		return "VR is off"
	var t := RenderingServer.texture_get_rd_texture(RenderingServer.viewport_get_texture(_vp.get_viewport_rid()))
	if not t.is_valid():
		return "no picture"
	var f := rd.texture_get_format(t)
	print("[vr] eyes %dx%d, layers %d, format %d" % [f.width, f.height, f.array_layers, f.format])
	for i in f.array_layers:
		var im := Image.create_from_data(f.width, f.height, false, Image.FORMAT_RGBA8, rd.texture_get_data(t, i).slice(0, f.width * f.height * 4))
		im.save_png("user://%s_%d.png" % [n, i])
	return ""
