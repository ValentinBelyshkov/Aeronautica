## Forces and moments of a vehicle from servo outputs and motion: motors, wing, wheels, ground contact.
## Every physics backend receives the same forces, so backends differ only in how they integrate and collide.
class_name Airframe
extends RefCounted

const KINDS := ["copter", "plane", "rover"]

var kind := "copter"
var mass := 1.5
var inertia := Vector3(0.0347, 0.0458, 0.0977)
var contacts: Array[Vector3] = []      # body FRD
var front_contacts := 0                # the first N contacts steer
var k_n := 900.0                       # N/m per contact
var c_n := 25.0                        # N s/m per contact
var mu_long := 0.7
var mu_lat := 0.7
var c_t := 40.0                        # tangential N s/m per contact
var gear_h := 0.1
var aero_in_backend := false           # JSBSim computes the wing itself

# last outputs
var force := Vector3.ZERO              # body FRD, without gravity
var moment := Vector3.ZERO
var airspeed := 0.0
var alpha := 0.0
var controls := Vector4.ZERO           # aileron, elevator, throttle, rudder: -1..1, throttle 0..1
var thrust := PackedFloat64Array([0, 0, 0, 0])
var dead := -1                         # stopped motor
var build: Build                       # made in the configurator; null = the standard 1.5 kg copter
var volts := 0.0
var amps := 0.0
var used_ah := 0.0
var fault := ""                        # what has burned
var _mot := []
var _w := PackedFloat64Array()
var _heat := PackedFloat64Array()
var _burnt := {}

const MOTORS := [[0.13, 0.22, 1.0], [-0.13, -0.20, 1.0], [0.13, -0.22, -1.0], [-0.13, 0.20, -1.0]]
const T_MAX := 7.5
const THST_EXPO := 0.65

# small trainer plane, 3.2 kg; the same numbers are in configs/jsbsim/aircraft/aero_uav/aero_uav.xml
const S := 0.55
const B := 1.9
const C := 0.30


static func create(k: String) -> Airframe:
	var a := Airframe.new()
	a.kind = k
	match k:
		"plane":
			a.mass = 3.2
			a.inertia = Vector3(0.25, 0.30, 0.50)
			a.contacts = [Vector3(0.35, 0, 0.20), Vector3(-0.08, 0.22, 0.20), Vector3(-0.08, -0.22, 0.20)]
			a.front_contacts = 1
			a.k_n = 1800.0; a.c_n = 45.0; a.mu_long = 0.03; a.mu_lat = 0.8; a.c_t = 60.0
			a.gear_h = 0.195
		"rover":
			a.mass = 8.0
			a.inertia = Vector3(0.25, 0.45, 0.60)
			a.contacts = [Vector3(0.26, 0.20, 0.14), Vector3(0.26, -0.20, 0.14), Vector3(-0.26, 0.20, 0.14), Vector3(-0.26, -0.20, 0.14)]
			a.front_contacts = 2
			a.k_n = 3000.0; a.c_n = 110.0; a.mu_long = 0.8; a.mu_lat = 0.9; a.c_t = 150.0
			a.gear_h = 0.135
		_:
			a.contacts = [Vector3(0.13, 0.15, 0.10), Vector3(0.13, -0.15, 0.10), Vector3(-0.13, 0.15, 0.10), Vector3(-0.13, -0.15, 0.10),
				Vector3(0.13, 0.22, -0.06), Vector3(-0.13, -0.20, -0.06), Vector3(0.13, -0.22, -0.06), Vector3(-0.13, 0.20, -0.06)]   # legs, then motors: lies on them upside down
			a.gear_h = 0.096
	return a


static func from_build(b: Build) -> Airframe:
	var a := Airframe.new()
	a.build = b
	a.mass = b.mass
	a.inertia = b.inertia()
	a._mot = b.motors()
	for v in [a.thrust, a._w, a._heat]:
		v.resize(b.n)
		v.fill(0.0)
	a.gear_h = b.gear()
	var x := b.arm * 0.45
	var y := b.arm * 0.55
	a.contacts = [Vector3(x, y, a.gear_h), Vector3(x, -y, a.gear_h), Vector3(-x, y, a.gear_h), Vector3(-x, -y, a.gear_h)]
	for m in a._mot:
		a.contacts.append(Vector3(m[0], m[1], -b.arm * 0.12))
	a.k_n = 600.0 * a.mass
	a.c_n = 16.0 * a.mass
	a.c_t = 26.0 * a.mass
	a.volts = Build.cell_v(1.0) * float(b.d["s"])
	return a


func soc() -> float:
	return clampf(1.0 - used_ah * 1000.0 / float(build.d["mah"]), 0.0, 1.0) if build else 1.0


## Motors with real propellers fed from a battery that sags and runs out
func _built(st: VehState, pwm: PackedInt32Array, dt: float, va: Vector3) -> void:
	var b := build
	var cell := Build.cell_v(soc())
	volts = maxf(cell * float(b.d["s"]) - amps * b.r_bat, 0.0)
	var kq := b.cp * Build.RHO * pow(b.dia, 5) / TAU
	var ktt := b.ct * Build.RHO * pow(b.dia, 4)
	var lim: float = minf(float(Build.MOTORS[b.d["motor"]]["a"]), float(Build.ESCS[b.d["esc"]][0]))
	var pitch: float = Build.PROPS[b.d["prop"]][1] * 0.0254
	var a := clampf(dt / b.tau, 0.0, 1.0)
	var sum := 0.0
	for i in b.n:
		var u := clampf((pwm[i] - 1000.0) / 1000.0, 0.0, 1.0)
		if u < 0.03 or i == dead or _burnt.has(i):
			u = 0.0
		if u > 0.05 and int(b.d["s"]) > int(Build.ESCS[b.d["esc"]][1]):
			for k in b.n:
				_burnt[k] = true
			fault = "Регуляторы сгорели: батарея %dS, а они до %dS" % [b.d["s"], Build.ESCS[b.d["esc"]][1]]
			u = 0.0
		var p := b.motor(u, volts)
		_w[i] += (p[2] - _w[i]) * a
		var w := _w[i]
		var climb := -va.z / maxf(w * pitch, 0.5)
		var t := ktt * w * w * clampf(1.0 - climb * 0.75, 0.2, 1.25)
		thrust[i] = t
		if u > 0.0:
			sum += p[1] * u
			_heat[i] = maxf(_heat[i] + (pow(p[1] / lim, 2.0) - 1.0) * dt, 0.0)
			if _heat[i] > 5.0:
				_burnt[i] = true
				fault = "Мотор %d сгорел: ток %.0f А при пределе %.0f А" % [i + 1, p[1], lim]
		var m: Array = _mot[i]
		force.z -= t
		moment += Vector3(-m[1] * t, m[0] * t, m[2] * kq * w * w)
	amps = lerpf(amps, sum + 0.4, clampf(dt / 0.02, 0.0, 1.0))
	used_ah += amps * dt / 3600.0
	var k := pow(b.arm / 0.25, 2.0)
	force += -va * 0.09 * mass - va * va.length() * 0.02 * k
	moment -= Vector3(st.omega.x * inertia.x, st.omega.y * inertia.y, st.omega.z * inertia.z) * 0.1


static func _norm(pwm: float) -> float:
	return clampf((pwm - 1500.0) / 500.0, -1.0, 1.0)


## ground_d: Callable(n, e) -> NED down of the supporting surface
func update(st: VehState, pwm: PackedInt32Array, dt: float, wind: Vector3, ground_d: Callable) -> void:
	force = Vector3.ZERO
	moment = Vector3.ZERO
	var va := st.att.transposed() * (st.v - wind)
	airspeed = va.length()
	match kind:
		"copter":
			if build:
				_built(st, pwm, dt, va)
			else:
				_copter(st, pwm, dt, va)
		"plane": _plane(st, pwm, dt, va)
		"rover": _rover(pwm, dt, va)
	_ground(st, ground_d)


func _copter(st: VehState, pwm: PackedInt32Array, dt: float, va: Vector3) -> void:
	var a := clampf(dt / 0.025, 0.0, 1.0)
	for i in 4:
		var u := clampf((pwm[i] - 1000.0) / 1000.0, 0.0, 1.0)
		var lin := clampf((u - 0.15) / 0.80, 0.0, 1.0)
		if i == dead:
			lin = 0.0
		var t: float = thrust[i] + (T_MAX * ((1.0 - THST_EXPO) * lin + THST_EXPO * lin * lin) - thrust[i]) * a
		thrust[i] = t
		var m: Array = MOTORS[i]
		force.z -= t
		moment += Vector3(-m[1] * t, m[0] * t, m[2] * 0.05 * t)
	force += -va * 0.15 - va * va.length() * 0.02
	moment -= st.omega * 0.004


func _plane(st: VehState, pwm: PackedInt32Array, dt: float, va: Vector3) -> void:
	var a := clampf(dt / 0.05, 0.0, 1.0)
	var want := Vector4(_norm(pwm[0]), _norm(pwm[1]), clampf((pwm[2] - 1000.0) / 1000.0, 0.0, 1.0), _norm(pwm[3]))
	if pwm[2] == 0:
		want.z = 0.0
	controls += (want - controls) * a
	force.x += 24.0 * controls.z * clampf(1.0 - va.x / 42.0, 0.0, 1.0)
	var vt := maxf(airspeed, 0.01)
	alpha = atan2(va.z, maxf(va.x, 0.001)) if airspeed > 1.0 else 0.0
	if aero_in_backend or airspeed < 1.0:
		return
	var beta := asin(clampf(va.y / vt, -1.0, 1.0))
	var q := 0.5 * 1.225 * vt * vt * S
	var p_ := st.omega.x * B / (2.0 * vt)
	var q_ := st.omega.y * C / (2.0 * vt)
	var r_ := st.omega.z * B / (2.0 * vt)
	# attached flow blended into a flat plate past ~14 deg
	var sig := 1.0 / (1.0 + exp(-(absf(alpha) - 0.25) * 40.0))
	var cl := (1.0 - sig) * (0.28 + 4.8 * alpha) + sig * 2.0 * signf(alpha) * pow(sin(alpha), 2) * cos(alpha) \
		+ 6.0 * q_ + 0.25 * controls.y * -1.0 * 0.35
	var cd := 0.035 + 0.06 * cl * cl + sig * 1.6 * pow(sin(alpha), 2) + 0.35 * beta * beta
	var ca := cos(alpha)
	var sa := sin(alpha)
	force += q * Vector3(-cd * ca + cl * sa, -0.35 * beta, -cd * sa - cl * ca)
	moment += q * Vector3(
		B * (-0.05 * beta - 0.45 * p_ + 0.10 * r_ + 0.075 * controls.x),
		C * (-0.75 * alpha - 14.0 * q_ + 0.33 * controls.y),
		B * (0.07 * beta - 0.03 * p_ - 0.14 * r_ + 0.025 * controls.w))


func _rover(pwm: PackedInt32Array, dt: float, va: Vector3) -> void:
	var a := clampf(dt / 0.08, 0.0, 1.0)
	controls.w += (_norm(pwm[0]) - controls.w) * a
	controls.z += (_norm(pwm[2]) - controls.z) * a
	force += -va * va.length() * 0.05


func _ground(st: VehState, ground_d: Callable) -> void:
	var steer := controls.w * (0.5 if kind == "rover" else 0.35)
	var at := st.att.transposed()
	for i in contacts.size():
		var r := contacts[i]
		var rn := st.att * r
		var pen: float = st.pd + rn.z - ground_d.call(st.pn + rn.x, st.pe + rn.y)
		if pen <= 0.0:
			continue
		var vc := st.v + st.att * st.omega.cross(r)
		var fn := clampf(k_n * minf(pen, 0.15) + c_n * vc.z, 0.0, 60.0 * mass)
		var dir := Vector3(1, 0, 0)
		if i < front_contacts:
			dir = Vector3(cos(steer), sin(steer), 0)
		var fwd := st.att * dir
		fwd.z = 0.0
		fwd = fwd.normalized()
		var side := Vector3(-fwd.y, fwd.x, 0)
		var f_long := clampf(-c_t * vc.dot(fwd), -mu_long * fn, mu_long * fn)
		if kind == "rover":
			# speed-limited motors: full throttle ~ 8 m/s
			f_long = clampf((controls.z * 8.0 - vc.dot(fwd)) * 14.0, -mu_long * fn, mu_long * fn)
		var f_lat := clampf(-c_t * vc.dot(side), -mu_lat * fn, mu_lat * fn)
		var fb := at * (fwd * f_long + side * f_lat + Vector3(0, 0, -fn))
		force += fb
		moment += r.cross(fb)
