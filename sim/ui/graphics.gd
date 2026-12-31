## Picture quality: presets for weak and strong computers, saved in user://settings.json.
class_name Graphics
extends Node

signal changed
signal lowered(name: String)

const FILE := "user://settings.json"
const ORDER := ["low", "medium", "high", "ultra"]
const TITLES := {"low": "Низкое", "medium": "Среднее", "high": "Высокое", "ultra": "Ультра"}
# scale: 3D resolution; shadow: atlas size; grass: share of blades; trees: metres with leaves; fx: 0 none, 1 basic, 2 full, 3 everything
const PRESETS := {
	"low": {"scale": 0.67, "msaa": 0, "shadow": 1024, "grass": 0.0, "trees": 0.0, "fx": 0},
	"medium": {"scale": 0.85, "msaa": 1, "shadow": 2048, "grass": 0.3, "trees": 60.0, "fx": 1},
	"high": {"scale": 1.0, "msaa": 1, "shadow": 4096, "grass": 0.6, "trees": 120.0, "fx": 2},
	"ultra": {"scale": 1.0, "msaa": 2, "shadow": 8192, "grass": 1.0, "trees": 260.0, "fx": 3},
}

var world: SimWorld
var s := {"preset": "", "auto": true, "scale": 1.0, "msaa": 1, "shadow": 4096, "grass": 1.0, "trees": 260.0, "fx": 2,
	"vsync": true, "fps_limit": 0, "fullscreen": false, "fov": 110.0, "tilt": 8.0,
	"vr_mode": "inside", "vr_screen": 70.0, "vr_level": false}
var save_on := true
var vr := false                        # the headset is on: it needs far more frames
var _slow := 0.0
var _hold := 0.0


func start(w: SimWorld, forced := "") -> void:
	world = w
	if FileAccess.file_exists(FILE):
		var d = JSON.parse_string(FileAccess.get_file_as_string(FILE))
		if d is Dictionary:
			for k in s:
				if d.has(k) and typeof(d[k]) in ([TYPE_FLOAT, TYPE_INT] if s[k] is float or s[k] is int else [typeof(s[k])]):
					s[k] = d[k]
	if forced in ORDER:
		save_on = false
		s["auto"] = false
		preset(forced)
	elif not (s["preset"] in ORDER or s["preset"] == "custom"):
		preset(guess())
	else:
		apply()


## First start: by the type of the video adapter. After that "auto" lowers the preset when the picture is slow.
static func guess() -> String:
	if RenderingServer.get_current_rendering_method() != "forward_plus":
		return "low"
	match RenderingServer.get_video_adapter_type():
		RenderingDevice.DEVICE_TYPE_DISCRETE_GPU: return "high"
		RenderingDevice.DEVICE_TYPE_INTEGRATED_GPU: return "low"
	return "low"


func preset(p: String) -> void:
	s["preset"] = p
	s.merge(PRESETS[p], true)
	apply()


func put(k: String, v) -> void:
	s[k] = v
	if PRESETS["low"].has(k):
		s["preset"] = "custom"
		s["auto"] = false
	apply()


func title() -> String:
	return TITLES.get(s["preset"], "Своё")


func apply() -> void:
	_hold = 6.0
	_slow = 0.0
	var vp := get_viewport()
	var fx := int(s["fx"])
	var fwd := RenderingServer.get_current_rendering_method() == "forward_plus"
	vp.scaling_3d_scale = clampf(float(s["scale"]), 0.4, 1.0)
	vp.scaling_3d_mode = Viewport.SCALING_3D_MODE_FSR if fwd and s["scale"] < 0.99 else Viewport.SCALING_3D_MODE_BILINEAR
	vp.msaa_3d = [Viewport.MSAA_DISABLED, Viewport.MSAA_2X, Viewport.MSAA_4X][clampi(int(s["msaa"]), 0, 2)]
	vp.screen_space_aa = Viewport.SCREEN_SPACE_AA_FXAA if int(s["msaa"]) == 0 else Viewport.SCREEN_SPACE_AA_DISABLED
	vp.mesh_lod_threshold = [4.0, 2.0, 1.0, 0.7][fx]
	var sh := int(s["shadow"])
	RenderingServer.directional_shadow_atlas_set_size(maxi(sh, 256), true)
	RenderingServer.directional_soft_shadow_filter_set_quality([RenderingServer.SHADOW_QUALITY_HARD, RenderingServer.SHADOW_QUALITY_SOFT_LOW,
		RenderingServer.SHADOW_QUALITY_SOFT_MEDIUM, RenderingServer.SHADOW_QUALITY_SOFT_HIGH][fx])
	world.sun.shadow_enabled = sh > 0
	world.sun.light_angular_distance = 0.5 if fx == 3 else 0.0       # soft sun is grainy without the best filter
	world.sun.directional_shadow_mode = DirectionalLight3D.SHADOW_PARALLEL_2_SPLITS if fx == 0 else DirectionalLight3D.SHADOW_PARALLEL_4_SPLITS
	world.sun.directional_shadow_max_distance = [90.0, 180.0, 260.0, 400.0][fx]
	var e := world.env
	e.ssao_enabled = fwd and fx >= 1
	e.ssil_enabled = fwd and fx >= 3
	e.glow_enabled = fx >= 1
	e.volumetric_fog_enabled = fwd and fx >= 2
	e.volumetric_fog_length = 180.0
	world.set_detail(float(s["grass"]), float(s["trees"]), fx)
	if DisplayServer.get_name() != "headless":
		DisplayServer.window_set_vsync_mode(DisplayServer.VSYNC_ENABLED if s["vsync"] else DisplayServer.VSYNC_DISABLED)
		var m := DisplayServer.window_get_mode()
		if s["fullscreen"] and m != DisplayServer.WINDOW_MODE_FULLSCREEN:
			DisplayServer.window_set_mode(DisplayServer.WINDOW_MODE_FULLSCREEN)
		elif not s["fullscreen"] and m == DisplayServer.WINDOW_MODE_FULLSCREEN:
			DisplayServer.window_set_mode(DisplayServer.WINDOW_MODE_WINDOWED)
	Engine.max_fps = int(s["fps_limit"])
	if save_on:
		var f := FileAccess.open(FILE, FileAccess.WRITE)
		if f:
			f.store_string(JSON.stringify(s, "\t"))
	changed.emit()


## Call every frame in flight
func watch(dt: float) -> void:
	if not s["auto"] or not s["preset"] in ORDER or s["preset"] == "low":
		return
	_hold -= dt
	if _hold > 0.0 or not (vr or get_window().has_focus()):
		return
	var want := 35.0 if int(s["fps_limit"]) == 0 else minf(35.0, float(s["fps_limit"]) * 0.8)
	if vr:
		want = 60.0
	_slow = _slow + dt if Engine.get_frames_per_second() < want else maxf(_slow - dt, 0.0)
	if _slow > 5.0:
		preset(ORDER[ORDER.find(s["preset"]) - 1])
		lowered.emit(title())
