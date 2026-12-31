## Semi-implicit Euler on flat earth. No collisions with walls: fast and fully predictable.
class_name StandardBackend
extends PhysicsBackend


func step(dt: float, _wind: Vector3) -> void:
	var acc := st.att * frame.force / frame.mass
	st.f_spec = frame.force / frame.mass
	acc.z += VehState.G
	var i := frame.inertia
	var w := st.omega
	var h := Vector3(i.x * w.x, i.y * w.y, i.z * w.z)
	var m := frame.moment - w.cross(h)
	st.omega += Vector3(m.x / i.x, m.y / i.y, m.z / i.z) * dt
	var ang := st.omega.length() * dt
	if ang > 1e-9:
		st.att = (st.att * Basis(st.omega.normalized(), ang)).orthonormalized()
	st.v += acc * dt
	st.pn += st.v.x * dt
	st.pe += st.v.y * dt
	st.pd += st.v.z * dt
