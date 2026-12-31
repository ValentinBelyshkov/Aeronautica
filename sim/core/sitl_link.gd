## ArduPilot JSON SITL backend, physics side. Lockstep: SITL sends servo outputs and waits for the next state.
##
## SITL and Godot meet at the relay inside py/sitl_runner.py. We always speak first ("HELLO"), so no inbound
## firewall rule is needed when SITL runs in WSL or on another computer.
class_name SitlLink
extends RefCounted

const MAGIC_16 := 18458
const MAGIC_32 := 29569

var udp := PacketPeerUDP.new()
var connected := false
var frame_count := -1
var pwm := PackedInt32Array()
var resets := 0
var timeouts := 0
var rtt_us := 0.0
var wait_us := 0.0              # time the simulator stood waiting for this SITL in the last step
var _t_hello := 0
var _t_sent := 0
var _t_last := 0


func _init() -> void:
	pwm.resize(16)
	pwm.fill(1000)


func open(ip: String, port: int) -> int:
	return udp.connect_to_host(ip, port)


func hello() -> void:
	var now := Time.get_ticks_msec()
	if udp.is_socket_connected() and now - _t_hello > 500:
		_t_hello = now
		udp.put_packet("HELLO".to_utf8_buffer())


## 0 = nothing, 1 = new frame, 2 = SITL restarted (reset the vehicle), 3 = repeated frame
func receive(timeout_ms: int) -> int:
	var t0 := Time.get_ticks_usec()
	while udp.get_available_packet_count() == 0:
		var dt := Time.get_ticks_usec() - t0
		if dt >= timeout_ms * 1000:
			if connected:
				timeouts += 1
				if Time.get_ticks_msec() - _t_last > 3000:
					connected = false
			return 0
		if dt > 3000:
			OS.delay_usec(200)
	wait_us = Time.get_ticks_usec() - t0
	var d := PackedByteArray()
	while udp.get_available_packet_count() > 0:
		d = udp.get_packet()
	if d.size() < 40:
		return 0
	var magic := d.decode_u16(0)
	if magic != MAGIC_16 and magic != MAGIC_32:
		return 0
	var fc := d.decode_u32(4)
	for i in 16:
		pwm[i] = d.decode_u16(8 + 2 * i)
	_t_last = Time.get_ticks_msec()
	if _t_sent > 0:
		rtt_us = lerpf(rtt_us, Time.get_ticks_usec() - _t_sent, 0.02)
	var res := 1
	if not connected or fc < frame_count:
		if not connected:
			print("[sitl] connected, frame %d" % fc)
		resets += 1
		res = 2 if fc < frame_count or frame_count < 0 else 1
	elif fc == frame_count:
		res = 3
	connected = true
	frame_count = fc
	return res


func send(t: float, st: VehState, n0: float, e0: float, d0: float, airspeed: float) -> void:
	var g := st.omega
	var f := st.f_spec
	var q := st.att.get_rotation_quaternion()
	var s := "\n{\"timestamp\":%.6f,\"imu\":{\"gyro\":[%.7f,%.7f,%.7f],\"accel_body\":[%.6f,%.6f,%.6f]}," % [t, g.x, g.y, g.z, f.x, f.y, f.z]
	s += "\"position\":[%.4f,%.4f,%.4f],\"quaternion\":[%.8f,%.8f,%.8f,%.8f],\"velocity\":[%.5f,%.5f,%.5f],\"airspeed\":%.3f}\n" % [
		st.pn - n0, st.pe - e0, st.pd - d0, q.w, q.x, q.y, q.z, st.v.x, st.v.y, st.v.z, airspeed]
	udp.put_packet(s.to_utf8_buffer())
	_t_sent = Time.get_ticks_usec()


## RC receiver of the autopilot, microseconds; 0 = leave the channel as it is
func send_rc(ch: Array) -> void:
	var p := "RC".to_utf8_buffer()
	p.resize(34)
	for i in 16:
		p.encode_u16(2 + 2 * i, int(ch[i]) if i < ch.size() else 0)
	udp.put_packet(p)


func quit() -> void:
	if udp.is_socket_connected():
		udp.put_packet("QUIT".to_utf8_buffer())
