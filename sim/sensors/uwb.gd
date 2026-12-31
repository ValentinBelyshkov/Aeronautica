## UWB positioning: noisy ranges to anchors, longer ranges and losses behind obstacles, Gauss-Newton solution.
class_name UwbNav
extends RefCounted

var sigma := 0.10              # m, direct view
var nlos_bias := 0.6           # m, mean extra path behind an obstacle
var nlos_drop := 0.35          # share of ranges lost behind an obstacle
var max_range := 120.0
var rng := RandomNumberGenerator.new()
var ranges := []               # last cycle: [distance or -1, line of sight]
var pos := Vector3.ZERO        # estimate, godot coordinates
var valid := false
var residual := 0.0
var used := 0


func update(truth: Vector3, anchors: Array[Vector3], space: PhysicsDirectSpaceState3D) -> void:
	ranges.clear()
	var a: Array[Vector3] = []
	var r := PackedFloat64Array()
	for p in anchors:
		var d := truth.distance_to(p)
		var q := PhysicsRayQueryParameters3D.create(truth, p, 3)
		var los := space.intersect_ray(q).is_empty()
		var m := d + rng.randfn(0.0, sigma)
		if not los:
			m += absf(rng.randfn(nlos_bias, nlos_bias * 0.5))
		if d > max_range or (not los and rng.randf() < nlos_drop):
			ranges.append([-1.0, los])
			continue
		ranges.append([m, los])
		a.append(p)
		r.append(m)
	used = a.size()
	if used < 4:
		valid = false
		return
	var x := pos if valid else truth.lerp(_mean(a), 0.5)
	for it in 8:
		# normal equations with a Huber weight against ranges through walls
		var h := Basis(Vector3.ZERO, Vector3.ZERO, Vector3.ZERO)
		var g := Vector3.ZERO
		for i in used:
			var u := x - a[i]
			var l := maxf(u.length(), 0.01)
			u /= l
			var e := r[i] - l
			var w := 1.0 if absf(e) < 0.25 else 0.25 / absf(e)
			h.x += u * u.x * w
			h.y += u * u.y * w
			h.z += u * u.z * w
			g += u * e * w
		h.x.x += 1e-3; h.y.y += 1e-3; h.z.z += 1e-3
		var dx := h.inverse() * g
		x += dx.limit_length(20.0)
		if dx.length() < 1e-3:
			break
	residual = 0.0
	for i in used:
		residual += pow(r[i] - x.distance_to(a[i]), 2)
	residual = sqrt(residual / used)
	pos = x
	valid = true


static func _mean(a: Array[Vector3]) -> Vector3:
	var s := Vector3.ZERO
	for p in a:
		s += p
	return s / a.size()
