## Rigid body state. Position is NED metres from the world origin in 64-bit floats, attitude is body FRD -> NED.
class_name VehState
extends RefCounted

const G := 9.80665

var pn := 0.0
var pe := 0.0
var pd := 0.0
var v := Vector3.ZERO          # NED, m/s
var att := Basis()             # body FRD -> NED
var omega := Vector3.ZERO      # body rates, rad/s
var f_spec := Vector3(0, 0, -G)  # accelerometer reading, body FRD, m/s^2


func godot_pos() -> Vector3:
	return Vector3(pe, -pd, -pn)


## roll, pitch, yaw in radians
func rpy() -> Vector3:
	return Vector3(atan2(att.y.z, att.z.z), -asin(clampf(att.x.z, -1.0, 1.0)), atan2(att.x.y, att.x.x))
