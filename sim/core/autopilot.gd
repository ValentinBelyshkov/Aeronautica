## MAVLink connection of one simulated vehicle: telemetry for the HUD and the log, commands from UI, API and MCP.
class_name Autopilot
extends RefCounted

const MODES := {
	"copter": {"STABILIZE": 0, "ALT_HOLD": 2, "AUTO": 3, "GUIDED": 4, "LOITER": 5, "RTL": 6, "CIRCLE": 7, "LAND": 9, "ACRO": 1, "BRAKE": 17, "FLIP": 14, "THROW": 18},
	"plane": {"MANUAL": 0, "CIRCLE": 1, "STABILIZE": 2, "FBWA": 5, "FBWB": 6, "CRUISE": 7, "AUTO": 10, "RTL": 11, "LOITER": 12, "TAKEOFF": 13, "GUIDED": 15},
	"rover": {"MANUAL": 0, "STEERING": 3, "HOLD": 4, "LOITER": 5, "AUTO": 10, "RTL": 11, "SMART_RTL": 12, "GUIDED": 15},
}

var kind := "copter"
var mav := MavlinkLite.new()
var tcp := StreamPeerTCP.new()
var ip := ""
var port := 0
var _t_try := 0
var _t_hb := 0
var _streams := false


func setup(k: String, ip_: String, port_: int) -> void:
	kind = k
	ip = ip_
	port = port_


func poll() -> void:
	if port == 0:
		return
	tcp.poll()
	var now := Time.get_ticks_msec()
	var s := tcp.get_status()
	if s != StreamPeerTCP.STATUS_CONNECTED:
		if s != StreamPeerTCP.STATUS_CONNECTING and now - _t_try > 1500:
			_t_try = now
			_streams = false
			tcp.disconnect_from_host()
			tcp.connect_to_host(ip, port)
		return
	var n := tcp.get_available_bytes()
	if n > 0:
		mav.feed(tcp.get_data(n)[1])
	if now - _t_hb > 1000:
		_t_hb = now
		tcp.put_data(mav.heartbeat())
		if mav.sysid > 0 and not _streams:
			_streams = true
			for r in [[30, 50000], [32, 50000], [33, 200000], [1, 1000000], [24, 1000000]]:
				tcp.put_data(mav.command_long(511, r))
		if mav.sysid > 0 and mav.firmware == "":
			tcp.put_data(mav.command_long(512, [148]))


func online() -> bool:
	return mav.sysid > 0 and Time.get_ticks_msec() - mav.last_ms < 3000


func mode_name() -> String:
	var k = MODES[kind].find_key(mav.custom_mode)
	return str(k) if k != null else ("—" if mav.custom_mode < 0 else "режим %d" % mav.custom_mode)


func set_mode(m: String) -> bool:
	if not online() or not MODES[kind].has(m):
		return false
	tcp.put_data(mav.command_long(176, [1, MODES[kind][m]]))
	return true


func arm(on: bool) -> bool:
	if not online():
		return false
	tcp.put_data(mav.command_long(400, [1 if on else 0]))
	return true


func takeoff(alt: float) -> bool:
	if not online():
		return false
	tcp.put_data(mav.command_long(22, [0, 0, 0, 0, 0, 0, alt]))
	return true


func goto_ll(lat: float, lon: float, rel_alt: float) -> bool:
	if not online():
		return false
	tcp.put_data(mav.goto_global(lat, lon, rel_alt))
	return true
