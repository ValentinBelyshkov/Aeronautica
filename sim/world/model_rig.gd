## A detailed model with moving parts. Every kind has its own subclass; the rest of the program sees only this.
## Vehicles (copter, plane, rover): local axes X forward, Y left, Z up. Others: X forward, Y up, origin on the ground (bird: at the body).
class_name ModelRig
extends Node3D

var kind := ""
var variant := 0


## Every frame. s holds what is known, missing keys mean "at rest":
## throttle 0..1, pwm [16], speed m/s, airspeed m/s, steer -1..1, climb m/s, armed bool
func animate(_s: Dictionary, _dt: float) -> void:
	pass


## A random moment of the animation, for dataset frames. Must depend on rng only.
func pose(_rng: RandomNumberGenerator) -> void:
	pass


## All visible meshes, to be labelled. Transparent effects (propeller discs, glow) stay out through the meta "no_label".
func meshes() -> Array:
	var out := []
	for m in find_children("*", "MeshInstance3D", true, false):
		if not m.has_meta("no_label") and not m.has_meta("label_twin"):
			out.append(m)
	return out


## res://assets/models/<file>.glb as a new node, or null
static func load_glb(file: String) -> Node3D:
	var p := "res://assets/models/%s.glb" % file
	return (load(p) as PackedScene).instantiate() if ResourceLoader.exists(p) else null
