## The vehicle is a Jolt rigid body: it hits buildings, obstacles and other vehicles.
class_name JoltBackend
extends PhysicsBackend

var body: RigidBody3D
var _v_prev := Vector3.ZERO
var _fresh := true


func attach(node: Node3D) -> void:
	body = RigidBody3D.new()
	body.name = "jolt_body"
	body.top_level = true
	body.gravity_scale = 0.0          # gravity is one of our forces; custom_integrator would make Jolt drop them
	body.can_sleep = false
	body.continuous_cd = true
	body.mass = frame.mass
	body.inertia = frame.inertia
	body.center_of_mass_mode = RigidBody3D.CENTER_OF_MASS_MODE_CUSTOM
	body.linear_damp_mode = RigidBody3D.DAMP_MODE_REPLACE
	body.angular_damp_mode = RigidBody3D.DAMP_MODE_REPLACE
	body.linear_damp = 0.0
	body.angular_damp = 0.0
	body.collision_layer = 4
	body.collision_mask = 2 | 4      # the ground itself is handled by the contacts of the airframe
	var cs := CollisionShape3D.new()
	var bx := BoxShape3D.new()
	bx.size = {"plane": Vector3(1.1, 1.8, 0.16), "rover": Vector3(0.62, 0.44, 0.2)}.get(frame.kind, Vector3(0.44, 0.52, 0.12))
	if frame.build:
		var r := frame.build.arm
		bx.size = Vector3(r * 1.7, r * 1.7, r * 0.3)
	cs.shape = bx
	body.add_child(cs)
	node.add_child(body)


func reset(pn: float, pe: float, pd: float, yaw: float) -> void:
	super(pn, pe, pd, yaw)
	var t := Transform3D(Frames.vehicle_basis(st.att), st.godot_pos())
	body.global_transform = t
	PhysicsServer3D.body_set_state(body.get_rid(), PhysicsServer3D.BODY_STATE_TRANSFORM, t)
	body.linear_velocity = Vector3.ZERO
	body.angular_velocity = Vector3.ZERO
	_v_prev = Vector3.ZERO
	_fresh = true


func pull(dt: float) -> void:
	if _fresh:
		return
	var ps := PhysicsServer3D.body_get_direct_state(body.get_rid())
	if ps == null:
		return
	var t := ps.transform
	var b := t.basis.orthonormalized()
	st.pn = -t.origin.z
	st.pe = t.origin.x
	st.pd = -t.origin.y
	st.att = Frames.attitude(b)
	var lv := ps.linear_velocity
	st.v = Vector3(-lv.z, lv.x, -lv.y)
	var w := b.transposed() * ps.angular_velocity
	st.omega = Vector3(w.x, -w.y, -w.z)
	st.f_spec = st.att.transposed() * ((st.v - _v_prev) / dt - Vector3(0, 0, VehState.G))
	_v_prev = st.v


func step(_dt: float, _wind: Vector3) -> void:
	var b := Frames.vehicle_basis(st.att)
	var w := st.omega
	var i := frame.inertia
	var m := frame.moment - w.cross(Vector3(i.x * w.x, i.y * w.y, i.z * w.z))
	var f := frame.force
	body.apply_central_force(b * Vector3(f.x, -f.y, -f.z) + Vector3(0, -VehState.G * frame.mass, 0))
	body.apply_torque(b * Vector3(m.x, -m.y, -m.z))
	_fresh = false


func detach() -> void:
	if is_instance_valid(body):
		body.queue_free()
