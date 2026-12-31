## Basic 2D lidar SLAM: a levelled 360 degree scan is matched against a map built on the way.
## No loop closure: the drift that the report shows is real and is what a baseline should show.
class_name LidarSlam
extends RefCounted

const N := 480
const CELL := 0.25
const BEAMS := 120

var max_range := 35.0
var sigma := 0.03
var gyro_bias := 0.002                 # rad/s
var pose := Vector3.ZERO               # east, north, yaw (counter-clockwise from east)
var ok := false
var rng := RandomNumberGenerator.new()
var quality := 0.0
var hits := 0
var grid := PackedFloat32Array()
var center := Vector2.ZERO
var _vel := Vector2.ZERO
var _t := -1.0
var _yaw_true := 0.0
var _last_map := Vector3(1e9, 0, 0)
var started := false


func start(e: float, n: float, yaw: float) -> void:
	grid.resize(N * N)
	grid.fill(0.0)
	center = Vector2(e, n)
	pose = Vector3(e, n, yaw)
	_yaw_true = yaw
	_vel = Vector2.ZERO
	_t = -1.0
	_last_map = Vector3(1e9, 0, 0)
	started = true
	ok = false


func update(t: float, origin: Vector3, yaw: float, space: PhysicsDirectSpaceState3D) -> void:
	var dt := t - _t if _t >= 0.0 else 0.1
	_t = t
	var pts := PackedVector2Array()        # in the sensor frame
	for i in BEAMS:
		var b := TAU * i / BEAMS
		var a := yaw + b
		var q := PhysicsRayQueryParameters3D.create(origin, origin + Vector3(cos(a), 0, -sin(a)) * max_range, 3)
		var h := space.intersect_ray(q)
		if not h.is_empty():
			var d := origin.distance_to(h["position"]) + rng.randfn(0.0, sigma)
			pts.append(Vector2(cos(b), sin(b)) * d)
	hits = pts.size()
	# prediction: gyro for the heading, constant velocity for the position
	var p := pose
	p.z += wrapf(yaw - _yaw_true, -PI, PI) + gyro_bias * dt
	_yaw_true = yaw
	p.x += _vel.x * dt
	p.y += _vel.y * dt
	if hits < 12:
		ok = false                        # nothing to hold on to: coast
		pose = p
		_vel *= 0.98
		return
	if _last_map.x < 1e8:
		var best := _score(p, pts)
		var sxy := 0.4
		var sa := 0.03
		while sxy > 0.015:
			var moved := false
			for d in [Vector3(sxy, 0, 0), Vector3(-sxy, 0, 0), Vector3(0, sxy, 0), Vector3(0, -sxy, 0), Vector3(0, 0, sa), Vector3(0, 0, -sa)]:
				var s := _score(p + d, pts)
				if s > best + 1e-5:
					best = s
					p += d
					moved = true
			if not moved:
				sxy *= 0.5
				sa *= 0.5
		quality = best
		ok = best > 0.25
	else:
		ok = true
		quality = 1.0
	if ok:
		var v := (Vector2(p.x, p.y) - Vector2(pose.x, pose.y)) / maxf(dt, 0.02)
		_vel = _vel.lerp(v, 0.5) if _last_map.x < 1e8 else Vector2.ZERO
	pose = p
	if ok and (Vector2(p.x - _last_map.x, p.y - _last_map.y).length() > 0.25 or absf(p.z - _last_map.z) > 0.06):
		_insert(p, pts)
		_last_map = p


func _score(p: Vector3, pts: PackedVector2Array) -> float:
	var c := cos(p.z)
	var s := sin(p.z)
	var ox := (p.x - center.x) / CELL + N * 0.5
	var oy := (p.y - center.y) / CELL + N * 0.5
	c /= CELL
	s /= CELL
	var sum := 0.0
	for q in pts:
		var x := ox + q.x * c - q.y * s
		var y := oy + q.x * s + q.y * c
		var ix := int(x)
		var iy := int(y)
		if ix < 0 or iy < 0 or ix >= N - 1 or iy >= N - 1:
			continue
		var fx := x - ix
		var fy := y - iy
		var i := iy * N + ix
		sum += (grid[i] * (1.0 - fx) + grid[i + 1] * fx) * (1.0 - fy) + (grid[i + N] * (1.0 - fx) + grid[i + N + 1] * fx) * fy
	return sum / pts.size()


func _insert(p: Vector3, pts: PackedVector2Array) -> void:
	var c := cos(p.z)
	var s := sin(p.z)
	for q in pts:
		var x := (p.x + q.x * c - q.y * s - center.x) / CELL + N * 0.5
		var y := (p.y + q.x * s + q.y * c - center.y) / CELL + N * 0.5
		var ix := int(x)
		var iy := int(y)
		if ix < 1 or iy < 1 or ix >= N - 2 or iy >= N - 2:
			continue
		for dy in range(-1, 3):
			for dx in range(-1, 3):
				var r2 := pow(ix + dx - x, 2) + pow(iy + dy - y, 2)
				var i := (iy + dy) * N + ix + dx
				grid[i] = maxf(grid[i], minf(1.0, grid[i] * 0.6 + 0.55 * exp(-r2 * 0.9)))


func map_image() -> Image:
	var b := PackedByteArray()
	b.resize(N * N)
	for i in N * N:
		b[i] = int(grid[i] * 255.0)
	var im := Image.create_from_data(N, N, false, Image.FORMAT_L8, b)
	im.flip_y()
	return im
