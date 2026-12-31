## Video and control radio between the pilot and the vehicle: free-space loss, antennas, shadow behind terrain
## and buildings, fading. Trees are not counted. The result drives the picture noise and the loss of control.
class_name RadioLink
extends RefCounted

# freq MHz, power mW, sens: dBm where the picture falls apart, good: dBm of a clean picture, lat: ms
const VIDEO := {
	"analog": {"title": "Аналог 5,8 ГГц", "freq": 5800.0, "mw": 400.0, "good": -72.0, "sens": -92.0, "digital": false, "lat": 0.0},
	"digital": {"title": "Цифра 5,8 ГГц", "freq": 5800.0, "mw": 700.0, "good": -82.0, "sens": -89.0, "digital": true, "lat": 30.0},
	"digital24": {"title": "Цифра 2,4 ГГц", "freq": 2400.0, "mw": 500.0, "good": -84.0, "sens": -92.0, "digital": true, "lat": 60.0},
	"analog12": {"title": "Аналог 1,2 ГГц", "freq": 1250.0, "mw": 800.0, "good": -74.0, "sens": -94.0, "digital": false, "lat": 0.0},
	"ideal": {"title": "Без помех", "freq": 5800.0, "mw": 1e6, "good": -400.0, "sens": -500.0, "digital": false, "lat": 0.0},
}
const CONTROL := {"freq": 2400.0, "mw": 100.0, "sens": -108.0, "good": -100.0}
const POWERS := [25.0, 100.0, 200.0, 400.0, 800.0, 1600.0, 2500.0]

var video := "analog"
var mw := 400.0
var noise_db := 0.0                 # interference around: raises the noise floor
var control_loss := false           # lost control really cuts the sticks

var rssi := -40.0
var rc_rssi := -40.0
var quality := 1.0                  # 1 clean, 0 no picture
var rc_quality := 1.0
var shadow_db := 0.0
var shadow_by := ""                 # what stands in the way
var dist := 0.0
var _t := 0.0
var _fade := 0.0
var _slow := 0.0
var _rng := RandomNumberGenerator.new()
var _sh := 0.0


func set_video(v: String) -> void:
	video = v
	mw = VIDEO[v]["mw"]


static func dbm(m: float) -> float:
	return 10.0 * log(m) / log(10.0)


## Free-space path loss, dB
static func fspl(d_m: float, mhz: float) -> float:
	return 20.0 * log(maxf(d_m, 1.0) / 1000.0) / log(10.0) + 20.0 * log(mhz) / log(10.0) + 32.44


## Knife edge (ITU-R P.526): h is how far the edge stands above the line of sight
static func knife(h: float, d1: float, d2: float, mhz: float) -> float:
	var lam := 299.8 / mhz
	var v := h * sqrt(2.0 * (d1 + d2) / (lam * maxf(d1, 0.5) * maxf(d2, 0.5)))
	if v < -0.78:
		return 0.0
	return 6.9 + 20.0 * log(sqrt((v - 0.1) * (v - 0.1) + 1.0) + v - 0.1) / log(10.0)


## Range at which the picture is lost in the open, m
func open_range() -> float:
	var s: Dictionary = VIDEO[video]
	if video == "ideal":
		return INF
	var budget := dbm(mw) + 4.0 - (float(s["sens"]) + noise_db)
	return 1000.0 * pow(10.0, (budget - 32.44 - 20.0 * log(s["freq"]) / log(10.0)) / 20.0)


## Loss by obstacles for one frequency. Terrain by its profile, buildings and containers by rays.
func _shadow(a: Vector3, b: Vector3, mhz: float, world: SimWorld, space: PhysicsDirectSpaceState3D) -> float:
	var d := a.distance_to(b)
	if d < 3.0:
		return 0.0
	var worst := 0.0
	shadow_by = ""
	var n := clampi(int(d / 12.0), 6, 60)
	for i in range(1, n):
		var u := i / float(n)
		var p := a.lerp(b, u)
		var h := world.height_at(p.x, -p.z) - p.y
		var l := knife(h, d * u, d * (1.0 - u), mhz)
		if h > -0.3 and l > worst:
			worst = l
			shadow_by = "рельеф"
	var q := PhysicsRayQueryParameters3D.create(a, b, 2)
	var hit := space.intersect_ray(q)
	if not hit.is_empty():
		var p: Vector3 = hit["position"]
		var top := p.y
		for k in 14:                    # how much higher must the ray go to pass over
			var up := pow(1.45, k) * 0.7
			var q2 := PhysicsRayQueryParameters3D.create(a, p.lerp(p + Vector3(0, up, 0), 1.0) + (p - a).normalized() * 1.5, 2)
			top = p.y + up
			if space.intersect_ray(q2).is_empty():
				break
		var l := maxf(knife(top - p.y, a.distance_to(p), b.distance_to(p), mhz), 16.0)
		if l > worst:
			shadow_by = "здание" if world.zone != "range" else "контейнер"
		worst += l
	return minf(worst, 60.0)


## Quality at a point without fading, for the map
func static_quality(a: Vector3, b: Vector3, world: SimWorld, space: PhysicsDirectSpaceState3D) -> float:
	var s: Dictionary = VIDEO[video]
	var p := dbm(mw) + 4.0 - fspl(a.distance_to(b), s["freq"]) - _shadow(a, b, s["freq"], world, space)
	return clampf((p - float(s["sens"]) - noise_db) / (float(s["good"]) - float(s["sens"])), 0.0, 1.0)


## a: pilot's antenna, b: vehicle, up: its vertical axis
func update(dt: float, a: Vector3, b: Vector3, up: Vector3, world: SimWorld, space: PhysicsDirectSpaceState3D) -> void:
	_t += dt
	var s: Dictionary = VIDEO[video]
	dist = a.distance_to(b)
	if _t > 0.1:                        # rays ten times a second, fading every frame
		_t = 0.0
		_sh = _shadow(a, b, s["freq"], world, space)
		var by := shadow_by
		var rc_sh := _shadow(a, b, CONTROL["freq"], world, space)
		shadow_by = by
		rc_rssi = dbm(CONTROL["mw"]) + 4.0 - fspl(dist, CONTROL["freq"]) - rc_sh
	shadow_db = lerpf(shadow_db, _sh, clampf(dt * 6.0, 0.0, 1.0))
	# antenna pattern: a whip has a hole along its axis
	var c := absf((b - a).normalized().dot(up)) if dist > 1.0 else 0.0
	var ant := -18.0 * pow(c, 6.0)
	# reflections: deeper and faster fading in the shadow and low over the ground
	var k := clampf(shadow_db / 14.0, 0.0, 1.0) * 5.0 + clampf(1.0 - (b.y - world.height_at(b.x, -b.z)) / 12.0, 0.0, 1.0) * clampf(dist / 300.0, 0.0, 1.0) * 4.0 + 0.8
	_fade = lerpf(_fade, _rng.randfn(0.0, 1.0), clampf(dt * 14.0, 0.0, 1.0))
	_slow = lerpf(_slow, _rng.randfn(0.0, 1.0), clampf(dt * 1.5, 0.0, 1.0))
	rssi = minf(dbm(mw) + 4.0 - fspl(dist, s["freq"]) - shadow_db + ant + k * (_fade * 1.6 + _slow * 2.0), -20.0)
	var floor_: float = float(s["sens"]) + noise_db
	quality = clampf((rssi - floor_) / (float(s["good"]) - float(s["sens"])), 0.0, 1.0)
	rc_quality = clampf((rc_rssi - noise_db - float(CONTROL["sens"])) / 8.0, 0.0, 1.0)
