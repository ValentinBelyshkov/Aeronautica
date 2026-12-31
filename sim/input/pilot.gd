## Free flight: a USB joystick, gamepad or RC transmitter becomes the RC receiver of the simulated autopilot.
class_name Pilot
extends Node

signal lost
signal found(name: String)

const STICKS := ["roll", "pitch", "throttle", "yaw"]
const FILE := "user://joysticks.json"
const NEUTRAL := [1500, 1500, 1500, 1500, 1800, 1000, 1000, 1800]   # 5-8 as ArduPilot SITL sets them itself

var active := false
var device := -1
var virtual = null                 # sticks from the API: [roll, pitch, throttle, yaw], -1..1; null = joystick
var map := {}                      # stick -> {"axis", "min", "mid", "max"}; min is the "down/left" end
var sticks := [0.0, 0.0, 0.0, 0.0] # roll right, pitch forward, throttle up, yaw right: -1..1
var wizard := -1                   # step of the setup, -1 = off
var _saved := {}
var _rest := []
var _lo := []
var _hi := []


func _ready() -> void:
	if FileAccess.file_exists(FILE):
		var d = JSON.parse_string(FileAccess.get_file_as_string(FILE))
		_saved = d if d is Dictionary else {}
	Input.joy_connection_changed.connect(_on_joy)
	var j := Input.get_connected_joypads()
	if j:
		use(j[0])


func use(d: int) -> void:
	device = d
	wizard = -1
	map = _saved.get(_key(), _default())


func joy_name() -> String:
	return Input.get_joy_name(device) if device >= 0 else ""


func ready_to_fly() -> bool:
	return virtual != null or (device >= 0 and wizard < 0)


func _key() -> String:
	return "%s %s" % [Input.get_joy_guid(device), Input.get_joy_name(device)]


## Gamepad: mode 2, axes point down. Transmitter: the usual order aileron, elevator, throttle, rudder.
func _default() -> Dictionary:
	if Input.is_joy_known(device):
		return {"roll": _ax(JOY_AXIS_RIGHT_X, 1), "pitch": _ax(JOY_AXIS_RIGHT_Y, -1), "throttle": _ax(JOY_AXIS_LEFT_Y, -1), "yaw": _ax(JOY_AXIS_LEFT_X, 1)}
	return {"roll": _ax(0, 1), "pitch": _ax(1, 1), "throttle": _ax(2, 1), "yaw": _ax(3, 1)}


static func _ax(a: int, s: int) -> Dictionary:
	return {"axis": a, "min": -1.0 * s, "mid": 0.0, "max": 1.0 * s}


func _on_joy(d: int, on: bool) -> void:
	if on and device < 0:
		use(d)
		found.emit(joy_name())
	elif not on and d == device:
		var j := Input.get_connected_joypads()
		device = -1
		wizard = -1
		sticks = [0.0, 0.0, 0.0, 0.0]
		if j:
			use(j[0])
		lost.emit()


## Raw axis value -> -1..1 through the calibrated ends and centre
static func scale(v: float, m: Dictionary) -> float:
	var lo: float = m["min"]
	var mid: float = m["mid"]
	var hi: float = m["max"]
	var up := (v - mid) * signf(hi - lo) >= 0.0
	var span := absf(hi - mid) if up else absf(mid - lo)
	var x := clampf(absf(v - mid) / maxf(span, 0.05), 0.0, 1.0) * (1.0 if up else -1.0)
	return 0.0 if absf(x) < 0.03 else x


func _process(_dt: float) -> void:
	if wizard >= 0:
		_track()
	if virtual != null:
		sticks = virtual.duplicate()
	elif device >= 0:
		for i in 4:
			sticks[i] = scale(Input.get_joy_axis(device, map[STICKS[i]]["axis"]), map[STICKS[i]])


## RC channels in microseconds. ArduPilot: pitch forward is a LOW channel 2.
func channels() -> Array:
	var c := NEUTRAL.duplicate()
	c[0] = 1500 + roundi(sticks[0] * 500)
	c[1] = 1500 - roundi(sticks[1] * 500)
	c[2] = 1500 + roundi(sticks[2] * 500)
	c[3] = 1500 + roundi(sticks[3] * 500)
	return c


# --- setup: step 0 centre, steps 1-4 one stick to its "up/right" end and back to the other

const STEPS := ["Поставь все стики в центр", "Крен: до упора вправо, потом влево", "Тангаж: до упора вперёд, потом назад",
	"Газ: до упора вверх, потом вниз", "Рыскание: до упора вправо, потом влево"]


func wizard_start() -> void:
	if device >= 0:
		wizard = 0


func _axes() -> Array:
	return range(10).map(func(a): return Input.get_joy_axis(device, a))


func _track() -> void:
	if _lo.size() != 10:
		return
	var v := _axes()
	for a in 10:
		_first(a, v[a])
		_lo[a] = minf(_lo[a], v[a])
		_hi[a] = maxf(_hi[a], v[a])


var _dir := {}                     # axis -> sign of the first big move in this step


func _first(a: int, v: float) -> void:
	if not _dir.has(a) and absf(v - _rest[a]) > 0.35:
		_dir[a] = signf(v - _rest[a])


## "Дальше". Returns "" or what went wrong; the step is then repeated.
func wizard_next() -> String:
	if wizard < 0:
		return ""
	if wizard == 0:
		_rest = _axes()
		map = {}
	else:
		var err := take(STICKS[wizard - 1], _rest, _lo, _hi, _dir, map)
		if err != "":
			_arm_step()
			return err
	wizard += 1
	if wizard > 4:
		wizard = -1
		_saved[_key()] = map
		var f := FileAccess.open(FILE, FileAccess.WRITE)
		if f:
			f.store_string(JSON.stringify(_saved))
		return ""
	_arm_step()
	return ""


func wizard_cancel() -> void:
	if wizard >= 0:
		use(device)


func _arm_step() -> void:
	_lo = _axes()
	_hi = _axes()
	_dir = {}


## Which axis moved in this step. Kept apart from the hardware so that it can be tested.
static func take(stick: String, rest: Array, lo: Array, hi: Array, dir: Dictionary, into: Dictionary) -> String:
	var used := into.values().map(func(m): return m["axis"])
	var best := -1
	for a in lo.size():
		if not a in used and (best < 0 or hi[a] - lo[a] > hi[best] - lo[best]):
			best = a
	if best < 0 or hi[best] - lo[best] < 0.8 or not dir.has(best):
		return "Движения не видно. Отклони стик до упора в обе стороны"
	var up: bool = dir[best] > 0.0
	into[stick] = {"axis": best, "min": lo[best] if up else hi[best], "mid": clampf(rest[best], lo[best], hi[best]), "max": hi[best] if up else lo[best]}
	# a throttle that rested at its end: centre is the middle of the travel
	if absf(into[stick]["mid"] - lo[best]) < 0.2 or absf(into[stick]["mid"] - hi[best]) < 0.2:
		into[stick]["mid"] = (lo[best] + hi[best]) / 2.0
	return ""
