## A camera of the simulated vehicle or of the dataset generator: picture + label image of the same moment.
class_name SensorCamera
extends Node

var width := 640
var height := 360
var vfov := 50.0
var rgb_vp: SubViewport
var lab_vp: SubViewport
var cam: Camera3D
var lab: Camera3D
var fx: ShaderMaterial
var busy := false


func setup(w: int, h: int, fov_v: float) -> void:
	width = w
	height = h
	vfov = fov_v
	rgb_vp = _vp(false)
	cam = Camera3D.new()
	cam.cull_mask = 1 | Labeler.FX_LAYER
	rgb_vp.add_child(cam)
	var q := MeshInstance3D.new()
	var qm := QuadMesh.new()
	qm.size = Vector2(1, 1)
	q.mesh = qm
	fx = ShaderMaterial.new()
	fx.shader = load("res://shaders/sensor.gdshader")
	fx.render_priority = 127
	q.material_override = fx
	q.layers = Labeler.FX_LAYER
	q.extra_cull_margin = 16384.0
	q.position = Vector3(0, 0, -1)
	q.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	cam.add_child(q)
	lab_vp = _vp(true)
	lab = Camera3D.new()
	lab.cull_mask = Labeler.LAYER
	var e := Environment.new()
	e.background_mode = Environment.BG_COLOR
	e.background_color = Color.BLACK
	e.ambient_light_source = Environment.AMBIENT_SOURCE_DISABLED
	e.tonemap_mode = Environment.TONE_MAPPER_LINEAR
	lab.environment = e
	lab_vp.add_child(lab)
	for c in [cam, lab]:
		c.fov = vfov
		c.near = 0.05
		c.far = 6000.0


func _vp(hdr: bool) -> SubViewport:
	var v := SubViewport.new()
	v.size = Vector2i(width, height)
	v.render_target_update_mode = SubViewport.UPDATE_DISABLED
	v.use_hdr_2d = hdr
	v.msaa_3d = Viewport.MSAA_DISABLED if hdr else Viewport.MSAA_2X
	v.positional_shadow_atlas_size = 0
	add_child(v)
	return v


func set_pose(t: Transform3D) -> void:
	cam.global_transform = t
	lab.global_transform = t


func intrinsics() -> Dictionary:
	var f := height * 0.5 / tan(deg_to_rad(vfov) * 0.5)
	return {"width": width, "height": height, "fx": f, "fy": f, "cx": width * 0.5, "cy": height * 0.5}


## Render one frame now. Returns [rgb Image, label bytes, camera transform]
func capture() -> Array:
	busy = true
	fx.set_shader_parameter("seed", randf() * 100.0)
	rgb_vp.render_target_update_mode = SubViewport.UPDATE_ONCE
	lab_vp.render_target_update_mode = SubViewport.UPDATE_ONCE
	var t := cam.global_transform
	await RenderingServer.frame_post_draw
	var a := rgb_vp.get_texture().get_image()
	var b := lab_vp.get_texture().get_image()
	if a.get_format() != Image.FORMAT_RGB8:
		a.convert(Image.FORMAT_RGB8)
	if b.get_format() != Image.FORMAT_RGBAH:
		b.convert(Image.FORMAT_RGBAH)
	busy = false
	return [a, b.get_data(), t]
