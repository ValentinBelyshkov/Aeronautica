## A camera of the simulated vehicle or of the dataset generator: picture + label image of the same moment.
class_name SensorCamera
extends Node

var width := 640
var height := 360
var vfov := 50.0
var cams: Array[Camera3D] = []      # picture, labels and, for datasets, labels of the objects without scenery
var vps: Array[SubViewport] = []
var rgb_vp: SubViewport
var fx: ShaderMaterial
var expo: CameraAttributesPractical
var busy := false


func setup(w: int, h: int, fov_v: float, alone := false) -> void:
	width = w
	height = h
	_add(false, 1)
	rgb_vp = vps[0]
	if alone:
		rgb_vp.msaa_3d = Viewport.MSAA_4X
	expo = CameraAttributesPractical.new()
	cams[0].attributes = expo
	fx = ShaderMaterial.new()
	fx.shader = load("res://shaders/sensor.gdshader")
	var r := ColorRect.new()
	r.size = Vector2(w, h)
	r.material = fx
	vps[0].add_child(r)
	_add(true, Labeler.LAYER)
	if alone:
		_add(true, Labeler.OBJ_LAYER)
	set_fov(fov_v)


func _add(label: bool, mask: int) -> void:
	var v := SubViewport.new()
	v.size = Vector2i(width, height)
	v.render_target_update_mode = SubViewport.UPDATE_DISABLED
	v.use_hdr_2d = label
	v.msaa_3d = Viewport.MSAA_DISABLED if label else Viewport.MSAA_2X
	v.positional_shadow_atlas_size = 0
	add_child(v)
	var c := Camera3D.new()
	c.cull_mask = mask
	c.near = 0.05
	c.far = 6000.0
	if label:
		var e := Environment.new()
		e.background_mode = Environment.BG_COLOR
		e.background_color = Color.BLACK
		e.ambient_light_source = Environment.AMBIENT_SOURCE_DISABLED
		e.tonemap_mode = Environment.TONE_MAPPER_LINEAR
		c.environment = e
	v.add_child(c)
	vps.append(v)
	cams.append(c)


func set_fov(v: float) -> void:
	vfov = v
	for c in cams:
		c.fov = v


func set_pose(t: Transform3D) -> void:
	for c in cams:
		c.global_transform = t


func intrinsics() -> Dictionary:
	var f := height * 0.5 / tan(deg_to_rad(vfov) * 0.5)
	return {"width": width, "height": height, "fx": f, "fy": f, "cx": width * 0.5, "cy": height * 0.5}


## Render one frame now. Returns [rgb Image, label bytes, camera transform, label bytes of objects alone]
func capture(noise_seed := -1.0) -> Array:
	busy = true
	fx.set_shader_parameter("seed", noise_seed if noise_seed >= 0.0 else randf() * 100.0)
	for v in vps:
		v.render_target_update_mode = SubViewport.UPDATE_ONCE
	var t := cams[0].global_transform
	await RenderingServer.frame_post_draw
	var im := vps.map(func(v): return v.get_texture().get_image())
	im[0].convert(Image.FORMAT_RGB8)
	for i in range(1, im.size()):
		im[i].convert(Image.FORMAT_RGBAH)
	busy = false
	return [im[0], im[1].get_data(), t] + ([im[2].get_data()] if im.size() > 2 else [])
