## The small part of MAVLink 2 that the simulator needs: decode telemetry, encode a few commands.
class_name MavlinkLite
extends RefCounted

const EXTRA := {0: 50, 1: 124, 24: 24, 30: 39, 32: 185, 33: 104, 76: 152, 77: 143, 86: 5, 148: 178, 253: 83}
const LEN := {0: 9, 1: 31, 24: 30, 30: 28, 32: 28, 33: 28, 76: 33, 77: 3, 86: 53, 148: 78, 253: 51}

var sysid := 0                 # of the vehicle, from its heartbeat
var vtype := 0
var custom_mode := -1
var armed := false
var last_ms := 0               # of any valid message
var msg_count := 0
var bad_crc := 0
var attitude := Vector3.ZERO   # rpy, rad
var rates := Vector3.ZERO
var ekf := []                  # x, y, z, vx, vy, vz NED from the EKF origin
var gps := []                  # lat, lon, alt AMSL, relative alt, heading deg
var fix_type := 0
var sats := 0
var battery := [0.0, -1]       # V, %
var texts: Array[String] = []
var firmware := ""             # "4.7.4 87818d91"
var acks := {}                 # command -> result

var _buf := PackedByteArray()
var _seq := 0

signal statustext(text: String, severity: int)


static func crc16(d: PackedByteArray, from: int, to: int, extra: int) -> int:
	var c := 0xFFFF
	for i in range(from, to + 1):
		var b := extra if i == to else d[i]
		var t := (b ^ (c & 0xFF)) & 0xFF
		t = (t ^ (t << 4)) & 0xFF
		c = ((c >> 8) ^ (t << 8) ^ (t << 3) ^ (t >> 4)) & 0xFFFF
	return c


func feed(data: PackedByteArray) -> void:
	_buf.append_array(data)
	var i := 0
	while i < _buf.size():
		var m := _buf[i]
		if m != 0xFD and m != 0xFE:
			i += 1
			continue
		var v2 := m == 0xFD
		var hdr := 10 if v2 else 6
		if _buf.size() - i < hdr + 2:
			break
		var ln := _buf[i + 1]
		var total := hdr + ln + 2 + (13 if v2 and (_buf[i + 2] & 1) else 0)
		if _buf.size() - i < total:
			break
		var id := (_buf[i + 7] | (_buf[i + 8] << 8) | (_buf[i + 9] << 16)) if v2 else _buf[i + 5]
		if not EXTRA.has(id):
			# unknown message: its CRC cannot be checked, trust the length only when a new frame follows
			if _buf.size() - i == total or _buf[i + total] in [0xFD, 0xFE]:
				i += total
				last_ms = Time.get_ticks_msec()
				msg_count += 1
			else:
				i += 1
			continue
		var crc := crc16(_buf, i + 1, i + hdr + ln, EXTRA[id])
		if crc != _buf.decode_u16(i + hdr + ln):
			bad_crc += 1
			i += 1
			continue
		var p := _buf.slice(i + hdr, i + hdr + ln)
		if p.size() < LEN[id]:
			p.resize(LEN[id])        # MAVLink 2 drops trailing zeros; resize() fills with zeros
			for k in range(ln, LEN[id]):
				p[k] = 0
		_handle(id, _buf[i + 5] if v2 else _buf[i + 3], _buf[i + 6] if v2 else _buf[i + 4], p)
		last_ms = Time.get_ticks_msec()
		msg_count += 1
		i += total
	_buf = _buf.slice(i)


func _handle(id: int, sid: int, cid: int, p: PackedByteArray) -> void:
	match id:
		0:
			if cid != 1 or p[4] == 6:
				return
			sysid = sid
			custom_mode = p.decode_u32(0)
			vtype = p[4]
			armed = (p[6] & 128) != 0
		1:
			battery = [p.decode_u16(14) / 1000.0, p.decode_s8(30)]
		24:
			fix_type = p[28]
			sats = p[29]
		30:
			attitude = Vector3(p.decode_float(4), p.decode_float(8), p.decode_float(12))
			rates = Vector3(p.decode_float(16), p.decode_float(20), p.decode_float(24))
		32:
			ekf = [p.decode_float(4), p.decode_float(8), p.decode_float(12), p.decode_float(16), p.decode_float(20), p.decode_float(24)]
		33:
			gps = [p.decode_s32(4) / 1e7, p.decode_s32(8) / 1e7, p.decode_s32(12) / 1000.0, p.decode_s32(16) / 1000.0, p.decode_u16(26) / 100.0]
		77:
			acks[p.decode_u16(0)] = p[2]
		148:
			firmware = ("%d.%d.%d %s" % [p[19], p[18], p[17], p.slice(36, 44).get_string_from_ascii()]).strip_edges()
		253:
			var t := p.slice(1, 51).get_string_from_ascii()
			texts.append(t)
			if texts.size() > 60:
				texts.pop_front()
			statustext.emit(t, p[0])


func encode(id: int, p: PackedByteArray) -> PackedByteArray:
	var d := PackedByteArray([0xFD, p.size(), 0, 0, _seq, 254, 190, id & 255, (id >> 8) & 255, (id >> 16) & 255])
	_seq = (_seq + 1) & 255
	d.append_array(p)
	var c := crc16(d, 1, d.size(), EXTRA[id])
	d.append(c & 255)
	d.append(c >> 8)
	return d


func heartbeat() -> PackedByteArray:
	return encode(0, PackedByteArray([0, 0, 0, 0, 6, 8, 0, 4, 3]))


func command_long(cmd: int, a: Array) -> PackedByteArray:
	var p := PackedByteArray()
	p.resize(33)
	for i in 7:
		p.encode_float(4 * i, float(a[i]) if i < a.size() else 0.0)
	p.encode_u16(28, cmd)
	p[30] = sysid
	p[31] = 1
	return encode(76, p)


## Guided target: latitude, longitude, height above home
func goto_global(lat: float, lon: float, rel_alt: float) -> PackedByteArray:
	var p := PackedByteArray()
	p.resize(53)
	p.fill(0)
	p.encode_s32(4, roundi(lat * 1e7))
	p.encode_s32(8, roundi(lon * 1e7))
	p.encode_float(12, rel_alt)
	p.encode_u16(48, 0x0DF8)
	p[50] = sysid
	p[51] = 1
	p[52] = 6
	return encode(86, p)
