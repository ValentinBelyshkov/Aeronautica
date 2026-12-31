## JSBSim in a separate process (py/fdm_jsbsim.py): 6DoF on a rotating round earth, standard atmosphere and,
## for the plane, the aerodynamics from an XML model. One UDP round trip per physics step.
class_name JsbsimBackend
extends PhysicsBackend

const MAGIC := 0x4A534246
static var next_port := 9700

var udp := PacketPeerUDP.new()
var pid := -1
var port := 0
var alive := false
var lost := 0


func attach(_node: Node3D) -> void:
	port = next_port
	next_port += 1
	udp.connect_to_host("127.0.0.1", port)
	frame.aero_in_backend = frame.kind == "plane"
	var root := AppPaths.root()
	pid = OS.create_process(AppPaths.python(), [root.path_join("py/fdm_jsbsim.py"), "--port", str(port),
		"--kind", frame.kind, "--mass", str(frame.mass), "--parent", str(OS.get_process_id())])
	if pid <= 0:
		error = "JSBSim: не запустился Python (%s)" % AppPaths.python()


func reset(pn: float, pe: float, pd: float, yaw: float) -> void:
	super(pn, pe, pd, yaw)
	# wait for the process: importing jsbsim takes a second or two
	var t_end := Time.get_ticks_msec() + 15000
	while Time.get_ticks_msec() < t_end:
		_send(1, 0.0025, Vector3.ZERO)
		if _recv(200):
			alive = true
			return
	error = "JSBSim не отвечает (нужен пакет: pip install jsbsim)"
	push_error(error)


func _send(cmd: int, dt: float, wind: Vector3) -> void:
	var b := PackedByteArray()
	b.resize(8 + 8 * 19)
	b.encode_u32(0, MAGIC)
	b.encode_u32(4, cmd)
	var yaw := st.rpy().z
	var f := frame.force
	var m := frame.moment
	var c := frame.controls
	var vals := [dt, f.x, f.y, f.z, m.x, m.y, m.z, c.x, c.y, c.z, c.w, wind.x, wind.y, wind.z, st.pn, st.pe, st.pd, yaw, 0.0]
	for i in vals.size():
		b.encode_double(8 + 8 * i, vals[i])
	udp.put_packet(b)


func _recv(timeout_ms: int) -> bool:
	var t_end := Time.get_ticks_usec() + timeout_ms * 1000
	var t_spin := Time.get_ticks_usec() + 2000
	while udp.get_available_packet_count() == 0:
		var now := Time.get_ticks_usec()
		if now > t_end:
			return false
		if now > t_spin:
			OS.delay_usec(200)
	var p := PackedByteArray()
	while udp.get_available_packet_count() > 0:
		p = udp.get_packet()
	if p.size() < 8 + 8 * 16:
		return false
	var a := []
	for i in 16:
		a.append(p.decode_double(8 + 8 * i))
	st.pn = a[0]; st.pe = a[1]; st.pd = a[2]
	st.v = Vector3(a[3], a[4], a[5])
	st.att = Basis(Quaternion(a[7], a[8], a[9], a[6]).normalized())
	st.omega = Vector3(a[10], a[11], a[12])
	st.f_spec = Vector3(a[13], a[14], a[15])
	return true


func step(dt: float, wind: Vector3) -> void:
	if not alive:
		return
	_send(2, dt, wind)
	if _recv(200):
		lost = 0
	else:
		lost += 1
		if lost > 10:
			alive = false
			error = "JSBSim перестал отвечать"
			push_error(error)


func detach() -> void:
	_send(3, 0.0, Vector3.ZERO)
	udp.close()
