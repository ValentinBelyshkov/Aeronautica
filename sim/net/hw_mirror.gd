## A real flight controller next to the simulated ones: reads its MAVLink (UDP) and draws the vehicle in the scene.
## Read only by design: this class has no code that sends anything to the controller.
class_name HwMirror
extends Node3D

var udp := PacketPeerUDP.new()
var mav := MavlinkLite.new()
var world: SimWorld
var model: Node3D
var origin := []
var label: Label3D
var port := 0


func open(p: int, lan: bool) -> int:
	port = p
	return udp.bind(p, "*" if lan else "127.0.0.1")


func online() -> bool:
	return mav.last_ms > 0 and Time.get_ticks_msec() - mav.last_ms < 3000


func _process(dt: float) -> void:
	while udp.get_available_packet_count() > 0:
		mav.feed(udp.get_packet())
	if mav.sysid == 0:
		return
	if model == null:
		model = Models.vehicle("plane" if mav.vtype == 1 else ("rover" if mav.vtype == 10 else "copter"), 3)
		add_child(model)
		label = Label3D.new()
		label.text = "железо"
		label.billboard = BaseMaterial3D.BILLBOARD_ENABLED
		label.font_size = 40
		label.pixel_size = 0.004
		label.position = Vector3(0, 0.55, 0)
		label.no_depth_test = true
		add_child(label)
	# no GPS: stand on the pad and show the attitude only
	var p := Vector3(-3.5, 1.2, 0)
	if mav.gps.size() == 5 and mav.fix_type >= 3:
		if origin.is_empty():
			origin = mav.gps.duplicate()
		var en := Geo.offset(origin[0], origin[1], mav.gps[0], mav.gps[1])
		p = Vector3(-3.5 + en[0], maxf(mav.gps[3], 0.0) + 0.2, -en[1])
	p.y += world.height_at(p.x, -p.z)
	position = position.lerp(p, clampf(dt * 8.0, 0.0, 1.0))
	var a := mav.attitude
	model.basis = Frames.vehicle_basis(Basis.from_euler(Vector3(a.x, a.y, a.z), EULER_ORDER_ZYX))
	Models.spin(model, 0.5 if mav.armed else 0.0, dt)
