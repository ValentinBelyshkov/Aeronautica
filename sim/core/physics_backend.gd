## Integrates the forces of an Airframe. Subclasses: Standard (own integrator), Jolt (Godot rigid body), JSBSim.
class_name PhysicsBackend
extends RefCounted

const NAMES := ["standard", "jolt", "jsbsim"]

var st := VehState.new()
var frame: Airframe
var error := ""


static func create(name: String, af: Airframe) -> PhysicsBackend:
	var b: PhysicsBackend
	match name:
		"jolt": b = JoltBackend.new()
		"jsbsim": b = JsbsimBackend.new()
		_: b = StandardBackend.new()
	b.frame = af
	return b


func attach(_node: Node3D) -> void:
	pass


func reset(pn: float, pe: float, pd: float, yaw: float) -> void:
	st.pn = pn; st.pe = pe; st.pd = pd
	st.v = Vector3.ZERO
	st.omega = Vector3.ZERO
	st.att = Basis(Vector3(0, 0, 1), yaw)
	st.f_spec = Vector3(0, 0, -VehState.G)


## Take over the result of the last step (backends that step outside, such as Jolt).
func pull(_dt: float) -> void:
	pass


func step(_dt: float, _wind: Vector3) -> void:
	pass


func detach() -> void:
	pass
