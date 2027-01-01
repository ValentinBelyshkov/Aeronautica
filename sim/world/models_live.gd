## Living models: skinned birds and people. X forward, Y up; a bird's origin is its body, a person's is the ground.
## Clips come from the glb (art/live_*.py) and are mixed here by hand: cheap, and any moment can be asked for.
extends RefCounted


static func make_rig(kind: String, variant: int, _build: Build) -> ModelRig:
	var r: LiveRig = null
	if kind == "bird":
		r = BirdRig.new()
	elif kind == "person":
		r = PersonRig.new()
	if r and not r.setup(kind, variant):
		r.free()
		return null
	return r


class LiveRig extends ModelRig:
	static var _seen := {}             # meshes whose materials are already finished
	var sk: Skeleton3D
	var clips: Array[Animation] = []
	var tracks: Array[PackedInt32Array] = []   # per clip: bone -> rotation track
	var ptrack := PackedInt32Array()   # per clip: position track of the moving bone
	var pbone := -1
	var w := PackedFloat32Array()      # clip weights
	var tm := PackedFloat32Array()     # clip times, 0..1
	var up: Array[Quaternion] = []     # rest rotation of the parent in skeleton space
	var parent := PackedInt32Array()
	var tw := 0.0                      # own clock

	func setup(_kind: String, _v: int) -> bool:
		return false

	func use(file: String, names: Array, mover: String) -> bool:
		var g := ModelRig.load_glb(file)
		if g == null:
			return false
		add_child(g)
		sk = g.find_children("*", "Skeleton3D", true, false)[0]
		var ap: AnimationPlayer = g.find_children("*", "AnimationPlayer", true, false)[0]
		pbone = sk.find_bone(mover)
		for b in sk.get_bone_count():
			var p := sk.get_bone_parent(b)
			parent.append(p)
			up.append(sk.get_bone_global_rest(p).basis.get_rotation_quaternion() if p >= 0 else Quaternion.IDENTITY)
		for n in names:
			var a := ap.get_animation(n) if ap.has_animation(n) else null
			var t := PackedInt32Array()
			t.resize(sk.get_bone_count())
			t.fill(-1)
			var pt := -1
			if a:
				for i in a.get_track_count():
					var b := sk.find_bone(String(a.track_get_path(i).get_concatenated_subnames()))
					if b >= 0 and a.track_get_type(i) == Animation.TYPE_ROTATION_3D:
						t[b] = i
					elif b == pbone and a.track_get_type(i) == Animation.TYPE_POSITION_3D:
						pt = i
			clips.append(a)
			tracks.append(t)
			ptrack.append(pt)
			w.append(0.0)
			tm.append(0.0)
		ap.free()
		for m in g.find_children("*", "MeshInstance3D", true, false):
			if not _seen.has(m.mesh):
				_seen[m.mesh] = true
				for i in m.mesh.get_surface_count():
					finish(m.mesh.surface_get_material(i), m.mesh, i)
		return true

	func finish(_m: Material, _mesh: Mesh, _i: int) -> void:
		pass

	## Weights slide towards one clip
	func go(c: int, rate: float, dt: float) -> void:
		var k := 1.0 - exp(-rate * dt)
		for i in w.size():
			w[i] += ((1.0 if i == c else 0.0) - w[i]) * k

	## Mix of all clips by weight at their times
	func mix() -> void:
		for b in sk.get_bone_count():
			var q := Quaternion.IDENTITY
			var s := 0.0
			for c in clips.size():
				if w[c] < 0.004 or clips[c] == null or tracks[c][b] < 0:
					continue
				s += w[c]
				var r := clips[c].rotation_track_interpolate(tracks[c][b], tm[c] * clips[c].length)
				q = r if s == w[c] else q.slerp(r, w[c] / s)
			if s > 0.0:
				sk.set_bone_pose_rotation(b, q)
		var p := Vector3.ZERO
		var sp := 0.0
		for c in clips.size():
			if w[c] >= 0.004 and clips[c] and ptrack[c] >= 0:
				p += clips[c].position_track_interpolate(ptrack[c], tm[c] * clips[c].length) * w[c]
				sp += w[c]
		if sp > 0.0:
			sk.set_bone_pose_position(pbone, p / sp)

	## Extra turn of a bone about model axes, as if its parents were at rest
	func turn(b: int, axis: Vector3, a: float) -> void:
		if b >= 0 and absf(a) > 1e-4:
			var u := up[b]
			sk.set_bone_pose_rotation(b, u.inverse() * Quaternion(axis, a) * u * sk.get_bone_pose_rotation(b))


## s: speed, climb (m/s), bank (rad, + is right wing down). Without them the bird alternates flapping and gliding by itself.
class BirdRig extends LiveRig:
	enum {FLAP, CLIMB, GLIDE, SOAR, DIVE, BRAKE}
	const RATE := [4.4, 2.9, 3.9, 2.1]              # wing beats per second
	const FLAPS := [2.6, 5.0, 9.0, 2.4]             # typical seconds of flapping, then of gliding
	const GLIDES := [1.8, 2.2, 0.7, 5.0]
	const CRUISE := [14.0, 11.0, 11.0, 13.0]
	var v := 0
	var phase := 0.0
	var gliding := false
	var left := 1.0
	var bank := 0.0
	var look := 0.0
	var b_root := -1
	var b_neck := -1
	var b_head := -1
	var b_tail := -1
	var b_wing := [-1, -1]
	var b_hand := [-1, -1]
	var b_leg := [-1, -1]
	var rng := RandomNumberGenerator.new()

	func setup(_kind: String, vi: int) -> bool:
		v = posmod(vi, 4)
		if not use("live_bird_%d" % v, ["flap", "climb", "glide", "soar", "dive", "brake"], "root"):
			return false
		b_root = sk.find_bone("root")
		b_neck = sk.find_bone("neck")
		b_head = sk.find_bone("head")
		b_tail = sk.find_bone("tail")
		b_wing = [sk.find_bone("humerus_L"), sk.find_bone("humerus_R")]
		b_hand = [sk.find_bone("hand_L"), sk.find_bone("hand_R")]
		b_leg = [sk.find_bone("leg_L"), sk.find_bone("leg_R")]
		rng.seed = get_instance_id()
		phase = rng.randf()
		tw = rng.randf() * 100.0
		w[GLIDE] = 1.0
		_apply(0.0)
		return true

	func finish(m: Material, _mesh: Mesh, _i: int) -> void:
		if m is BaseMaterial3D:
			var n: String = m.resource_name
			if n != "eye" and n != "horn":
				m.metallic_specular = [0.28, 0.28, 0.40, 0.28][v]     # keratin barbs scatter, they do not shine
			if n == "eye":                  # a soft glint; a sharp mirror would show the horizon as a line
				m.metallic_specular = 0.3
			if n == "body":                 # light that comes round through loose plumage
				m.backlight_enabled = true
				m.backlight = [Color(0.05, 0.05, 0.05), Color(0.10, 0.10, 0.10), Color(0.05, 0.05, 0.05), Color(0.11, 0.085, 0.06)][v]
			if n == "feather":              # sun and sky shine through the vanes
				m.backlight_enabled = true
				m.backlight = [Color(0.26, 0.255, 0.24), Color(0.42, 0.42, 0.41), Color(0.15, 0.14, 0.135), Color(0.42, 0.34, 0.25)][v]
				m.disable_receive_shadows = true      # the two sides of a vane are half a millimetre apart

	func animate(s: Dictionary, dt: float) -> void:
		tw += dt
		var climb: float = s.get("climb", 0.0)
		var speed: float = s.get("speed", CRUISE[v])
		left -= dt
		if left <= 0.0:
			gliding = not gliding
			left = (GLIDES[v] if gliding else FLAPS[v]) * rng.randf_range(0.5, 1.6)
		var c := FLAP
		if climb < -7.0 or (climb < -4.0 and speed > CRUISE[v] * 1.6):
			c = DIVE
		elif speed < CRUISE[v] * 0.3 and s.has("speed"):
			c = BRAKE
		elif climb > 1.6 and v != 3:
			c = CLIMB
		elif climb < -0.8:
			c = GLIDE
		elif climb > 0.4 and v == 3 and climb < 4.0:
			c = SOAR
		elif climb > 1.6:
			c = CLIMB
		elif gliding:
			c = SOAR if v == 3 or (v == 1 and s.has("bank") and absf(s["bank"]) > 0.25) else GLIDE
		go(c, 5.0, dt)
		phase = fposmod(phase + dt * RATE[v] * (1.0 + 0.22 * w[CLIMB] + 0.12 * w[BRAKE] + 0.03 * sin(tw * 0.7)), 1.0)
		tm[FLAP] = phase
		tm[CLIMB] = phase
		tm[BRAKE] = phase
		tm[GLIDE] = fposmod(tw / 4.0, 1.0)
		tm[SOAR] = fposmod(tw / 6.0, 1.0)
		tm[DIVE] = fposmod(tw, 1.0)
		var b: float = s.get("bank", 0.10 * sin(tw * 0.43) * (1.0 + 2.0 * w[SOAR]))
		var rate := (b - bank) / maxf(dt, 1e-3)
		bank += (b - bank) * (1.0 - exp(-6.0 * dt))
		look = 0.35 * sin(tw * 0.61) * maxf(0.0, sin(tw * 0.23))
		_apply(clampf(rate * 0.02, -0.12, 0.12))

	func _apply(roll: float) -> void:
		mix()
		var x := Vector3(1, 0, 0)
		turn(b_root, x, bank)
		turn(b_neck, x, -bank * 0.35)          # the head stays level
		turn(b_head, x, -bank * 0.40)
		turn(b_head, Vector3.UP, look - bank * 0.25)
		turn(b_tail, x, -bank * 0.25 + roll)
		for i in 2:                            # the outer wing holds more lift
			turn(b_wing[i], x, (roll + bank * 0.05))

	func pose(r: RandomNumberGenerator) -> void:
		for i in w.size():
			w[i] = 0.0
			tm[i] = r.randf()
		phase = r.randf()
		tm[FLAP] = phase
		tm[CLIMB] = phase
		tm[BRAKE] = phase
		var k := r.randf()
		var c := FLAP if k < 0.36 else CLIMB if k < 0.50 else GLIDE if k < 0.68 else SOAR if k < 0.86 else DIVE if k < 0.93 else BRAKE
		w[c] = 1.0
		var c2: int = [CLIMB, GLIDE, DIVE, FLAP, GLIDE, FLAP][c]
		w[c2] = r.randf() * (0.6 if r.randf() < 0.6 else 0.0)
		bank = clampf(r.randfn(0.0, 0.32), -1.1, 1.1)
		look = r.randfn(0.0, 0.3)
		_apply(r.randf_range(-0.12, 0.12))
		turn(b_root, Vector3(0, 0, 1), r.randfn(-0.35 if c == DIVE else 0.0, 0.14))
		for i in 2:
			var g := -1.0 if i == 0 else 1.0
			turn(b_hand[i], Vector3.UP, g * r.randfn(0.0, 0.06))
			turn(b_wing[i], Vector3(0, 0, 1), r.randfn(0.0, 0.06))
			if r.randf() < 0.15:
				turn(b_leg[i], Vector3(0, 0, 1), r.randf_range(0.2, 1.1))


## A human moved by rules, not by clips, so any rigged character fits: bones are found by name, limbs are aimed by direction
## and the feet by two-bone IK (a foot on the ground moves back exactly as fast as the body moves forward: no sliding).
## s: speed m/s, sit bool, look (optional point in world coordinates to watch). Left is -Z.
class PersonRig extends LiveRig:
	# role -> names after lowercasing and dropping everything but letters and digits; sides are written as l/r below
	const MAP := {
		"hips": ["hips", "pelvis", "hip", "spine"], "spine": ["spine", "spine1", "spine01", "spine001", "abdomen", "torso"],
		"chest": ["chest", "spine2", "spine02", "spine002", "upperchest", "spine3", "spine03", "spine003"],
		"neck": ["neck", "neck1", "neck01", "spine004"], "head": ["head", "spine006"]}
	const SIDED := {
		"clav": ["shoulder", "clavicle", "collarbone"], "uarm": ["arm", "upperarm", "uparm", "upperarm01"], "farm": ["forearm", "lowerarm", "lowerarm01"],
		"hand": ["hand", "wrist"], "thigh": ["upleg", "thigh", "upperleg", "upperleg01"], "shin": ["leg", "calf", "shin", "lowerleg", "lowerleg01"],
		"foot": ["foot", "ankle"], "toe": ["toebase", "toe", "toes", "ball"]}
	const FILES := "live_person_%d"
	var id := {}                       # role (sided ones end with _l or _r) -> bone
	var sides: Array = [{}, {}]        # the same bones per side without string work
	var rest_r: Array[Quaternion] = [] # rest rotation of every bone in rig space
	var rest_l: Array[Quaternion] = [] # rest rotation in the parent
	var now: Array[Quaternion] = []
	var delta: Array[Quaternion] = []  # wanted turn from rest in rig space, for driven bones
	var driven := PackedByteArray()
	var inv := Transform3D()           # rig space -> space of the hips' parent
	var hip := Vector3.ZERO
	var leg := [0.43, 0.43, 0.09]      # thigh, shin, ankle height
	var hipz := 0.09
	var hipd := 0.0                    # hip joint below the hips bone
	var d_arm := [Vector3.DOWN, Vector3.DOWN]
	var d_fore := [Vector3.DOWN, Vector3.DOWN]
	var d_thigh := [Vector3.DOWN, Vector3.DOWN]
	var d_shin := [Vector3.DOWN, Vector3.DOWN]
	var phase := 0.0
	var v := 0.0                       # smoothed speed
	var run := 0.0
	var sit := 0.0
	var up_look := 0.0                 # 0..1 looking at the sky
	var shade := 0.0                   # 0..1 a hand over the eyes
	var yaw := 0.0
	var pitch := 0.0
	var rng := RandomNumberGenerator.new()
	var _a := Vector3.ZERO             # results of _foot
	var _p := 0.0
	var _t := 0.0
	var _up_goal := 0.0
	var _up_left := 6.0

	func setup(_kind: String, vi: int) -> bool:
		var g: Node3D = null
		for f in [FILES % posmod(vi, 4), FILES % 0]:
			g = ModelRig.load_glb(f)
			if g:
				break
		if g == null:
			return false
		add_child(g)
		for ap in g.find_children("*", "AnimationPlayer", true, false):
			ap.free()
		sk = g.find_children("*", "Skeleton3D", true, false)[0]
		if not _map():
			return false
		_fit(g)
		_measure()
		for m in g.find_children("*", "MeshInstance3D", true, false):
			if not _seen.has(m.mesh):
				_seen[m.mesh] = true
				for i in m.mesh.get_surface_count():
					var mt: Material = m.mesh.surface_get_material(i)
					if mt is BaseMaterial3D and ("skin" in mt.resource_name.to_lower()):
						mt.subsurf_scatter_enabled = false      # its first frame froze the program for 3 s
						mt.subsurf_scatter_skin_mode = true
						mt.subsurf_scatter_strength = 0.12
		rng.seed = get_instance_id()
		tw = rng.randf() * 100.0
		phase = rng.randf()
		_solve()
		return true

	static func _norm(n: String) -> String:
		var o := ""
		for c in n.to_lower().replace("mixamorig", "").replace("bip01", "").replace("def-", "").replace("org-", "").replace("left", "l_").replace("right", "r_"):
			o += c if (c >= "a" and c <= "z") or (c >= "0" and c <= "9") else "_"
		return o

	func _map() -> bool:
		var plain := {}
		var side := [{}, {}]
		for b in sk.get_bone_count():
			var n := _norm(sk.get_bone_name(b))
			var parts := Array(n.split("_", false))
			var s := -1
			if "l" in parts:
				s = 0
				parts.erase("l")
			elif "r" in parts:
				s = 1
				parts.erase("r")
			var key := "".join(parts)
			if s < 0:
				if not plain.has(key):
					plain[key] = b
			elif not side[s].has(key):
				side[s][key] = b
		for k in MAP:
			for n in MAP[k]:
				if plain.has(n) and not plain[n] in id.values():
					id[k] = plain[n]
					break
		for s in 2:
			for k in SIDED:
				for n in SIDED[k]:
					if side[s].has(n):
						id[k + ["_l", "_r"][s]] = side[s][n]
						sides[s][k] = side[s][n]
						break
			for k in ["uarm", "farm", "hand", "thigh", "shin", "foot"]:
				if not sides[s].has(k):
					push_warning("person rig: no bone for %s in %s" % [k, sk.get_parent().name])
					return false
		return id.has("hips") and id.has("head")

	func _at(b: int) -> Transform3D:          # rest of a bone in rig space
		return _rel(sk) * sk.get_bone_global_rest(b)

	func _rel(n: Node3D) -> Transform3D:
		var t := Transform3D.IDENTITY
		while n != self:
			t = n.transform * t
			n = n.get_parent()
		return t

	## Turns the character to face +X, puts it on the ground and brings a wrongly scaled one to human height
	func _fit(g: Node3D) -> void:
		var l := _at(sides[0]["thigh"]).origin
		var r := _at(sides[1]["thigh"]).origin
		var right := r - l
		right.y = 0.0
		g.rotate_y(right.signed_angle_to(Vector3(0, 0, 1), Vector3.UP))
		var h := _at(id["head"]).origin.y - minf(_at(sides[0]["foot"]).origin.y, _at(sides[1]["foot"]).origin.y)
		if h < 1.1 or h > 1.75:
			g.scale *= 1.43 / h
		var low := INF
		for s in 2:
			low = minf(low, _at(sides[s]["toe"] if sides[s].has("toe") else sides[s]["foot"]).origin.y)
		for m in g.find_children("*", "MeshInstance3D", true, false):
			var at := _rel(m)
			if m.skin:                          # a skinned mesh stands where its bones hold it, whatever its node says
				var b: int = m.skin.get_bind_bone(0) if m.skin.get_bind_name(0).is_empty() else sk.find_bone(m.skin.get_bind_name(0))
				at = _at(b) * m.skin.get_bind_pose(0)
			var bb: AABB = at * m.mesh.get_aabb()
			if bb.size.y > 1.2:
				low = bb.position.y
		var c := _at(id["hips"]).origin
		g.position -= Vector3(c.x, low, c.z)

	func _measure() -> void:
		var n := sk.get_bone_count()
		var base := _rel(sk).basis.get_rotation_quaternion()
		driven.resize(n)
		for b in n:
			var p := sk.get_bone_parent(b)
			rest_l.append(sk.get_bone_rest(b).basis.get_rotation_quaternion())
			rest_r.append((rest_r[p] if p >= 0 else base) * rest_l[b])
			now.append(rest_r[b])
			delta.append(Quaternion.IDENTITY)
			parent.append(p)
		for k in id:
			driven[id[k]] = 1
		for s in 2:
			driven[sides[s]["hand"]] = 0
		var hb: int = id["hips"]
		var hp := sk.get_bone_parent(hb)
		inv = (_rel(sk) * (sk.get_bone_global_rest(hp) if hp >= 0 else Transform3D.IDENTITY)).affine_inverse()
		hip = _at(hb).origin
		for s in 2:
			var q: Dictionary = sides[s]
			var t := _at(q["thigh"]).origin
			var k := _at(q["shin"]).origin
			var a := _at(q["foot"]).origin
			d_thigh[s] = (k - t).normalized()
			d_shin[s] = (a - k).normalized()
			d_arm[s] = (_at(q["farm"]).origin - _at(q["uarm"]).origin).normalized()
			d_fore[s] = (_at(q["hand"]).origin - _at(q["farm"]).origin).normalized()
			leg = [t.distance_to(k), k.distance_to(a), a.y]
			hipz = absf(t.z)
			hipd = hip.y - t.y
			_fingers(s)

	## Flat hands of a reference pose become relaxed ones
	func _fingers(s: int) -> void:
		var hand: int = sides[s]["hand"]
		var ix := -1
		var pk := -1
		for c in sk.get_bone_children(hand):
			var n := sk.get_bone_name(c).to_lower()
			if "index" in n:
				ix = c
			elif "pinky" in n or "little" in n:
				pk = c
		if ix < 0 or pk < 0:
			return
		var across := (_at(pk).origin - _at(ix).origin).normalized() * (1.0 if s == 0 else -1.0)
		for b in sk.get_bone_count():
			var n := sk.get_bone_name(b).to_lower()
			var up_b := b
			while up_b >= 0 and up_b != hand:
				up_b = sk.get_bone_parent(up_b)
			if b == hand or up_b != hand or "thumb" in n:
				continue
			var u := rest_r[sk.get_bone_parent(b)]
			sk.set_bone_pose_rotation(b, u.inverse() * Quaternion(across, 0.30) * u * rest_l[b])

	func animate(s: Dictionary, dt: float) -> void:
		tw += dt
		var goal: float = s.get("speed", 0.0)
		v += (goal - v) * (1.0 - exp(-8.0 * dt))
		if goal > 0.05:
			v = maxf(v, goal * 0.6)
		run = move_toward(run, 1.0 if goal > 2.5 else 0.0, dt * 2.5)
		sit = move_toward(sit, 1.0 if s.get("sit", false) else 0.0, dt * 1.5)
		phase = fposmod(phase + goal / _stride(goal) * dt, 1.0) if goal > 0.05 else phase
		_up_left -= dt
		if _up_left <= 0.0:                     # now and then the sky is worth a look
			_up_goal = 0.0 if _up_goal > 0.0 else rng.randf_range(0.6, 1.0)
			_up_left = rng.randf_range(2.5, 5.0) if _up_goal > 0.0 else rng.randf_range(5.0, 16.0)
			if _up_goal > 0.0 and rng.randf() < 0.35:
				_up_goal += 1.0                    # with a hand against the sun
		var still := 1.0 - smoothstep(0.1, 0.6, v)
		var k := 1.0 - exp(-3.5 * dt)
		up_look += (minf(_up_goal if _up_goal <= 1.0 else _up_goal - 1.0, 1.0) * still - up_look) * k
		shade += ((1.0 if _up_goal > 1.0 else 0.0) * still * (1.0 - sit) - shade) * k
		var ly := 0.45 * sin(tw * 0.31) * sin(tw * 0.83 + 1.0) * (0.35 + 0.65 * still)
		var lp := 0.05 * sin(tw * 0.57)
		if s.has("look") and is_inside_tree():
			var d: Vector3 = to_local(s["look"]) - Vector3(0, hip.y + 0.7, 0)
			ly = clampf(atan2(-d.z, d.x), -1.2, 1.2)
			lp = clampf(atan2(d.y, Vector2(d.x, d.z).length()), -0.5, 1.0)
		yaw += (ly - yaw) * k
		pitch += (lp - pitch) * k
		_solve()

	func pose(r: RandomNumberGenerator) -> void:
		tw = r.randf() * 100.0
		phase = r.randf()
		var k := r.randf()
		sit = 1.0 if k > 0.92 else 0.0
		v = 0.0 if k < 0.35 or sit > 0.0 else r.randf_range(0.7, 1.9) if k < 0.78 else r.randf_range(2.6, 4.5)
		run = 1.0 if v > 2.5 else 0.0
		up_look = r.randf() if v == 0.0 and r.randf() < 0.5 else 0.0
		shade = 1.0 if up_look > 0.5 and r.randf() < 0.35 and sit == 0.0 else 0.0
		yaw = clampf(r.randfn(0.0, 0.4), -1.1, 1.1)
		pitch = r.randfn(0.0, 0.1)
		_solve()

	## Two steps, metres
	func _stride(s: float) -> float:
		var walk := 1.16 * sqrt(maxf(s, 0.15))
		return lerpf(walk, 1.25 * sqrt(maxf(s, 0.15)) + 0.12 * maxf(s - 2.5, 0.0), run) * (leg[0] + leg[1]) / 0.86

	static func _bell(x: float) -> float:
		return sin(PI * clampf(x, 0.0, 1.0))

	## Ankle position and foot pitch (toes up is +) at a moment of the step; results in _a, _p and _t (toe pitch)
	func _foot(ph: float, moving: float) -> void:
		var duty := lerpf(0.62, 0.36, run)
		var len := _stride(v) * duty
		var a0 := lerpf(0.34, 0.06, run) * moving
		var a1 := lerpf(0.80, 1.0, run) * moving
		var x0 := lerpf(0.10, 0.06, run)
		if ph < duty:
			var u := ph / duty
			_p = a0 * (1.0 - smoothstep(0.0, 0.16, u)) - a1 * pow(smoothstep(0.50, 1.0, u), 1.4)
			_t = maxf(_p, 0.0)
			_roll(x0 + len * (0.5 - u), _p)
		else:
			var w2 := (ph - duty) / (1.0 - duty)
			var e := w2 * w2 * (3.0 - 2.0 * w2)
			_roll(x0 - len * 0.5, -a1)
			var from := _a
			_roll(x0 + len * 0.5, a0)
			_a = from.lerp(_a, lerpf(w2, e, 0.75))
			_a.y += lerpf(0.055, 0.20, run) * moving * sin(PI * pow(w2, 0.8))
			_p = lerpf(-a1, a0, smoothstep(0.0, 0.85, w2)) - run * 0.5 * _bell(w2 * 1.5)
			_t = lerpf(0.0, _p, smoothstep(0.0, 0.3, w2))

	## The foot rolls over the heel (toes up) or over the ball (heel up) while that point stays on the ground
	func _roll(x: float, p: float) -> void:
		var px := -0.055 if p > 0.0 else 0.125
		var ax := -px
		var ay: float = leg[2] - (0.0 if p > 0.0 else 0.012)
		_a = Vector3(x - 0.125 + px + ax * cos(p) - ay * sin(p), leg[2] - ay + ax * sin(p) + ay * cos(p), 0.0)

	func _put(b: int, q: Quaternion) -> void:
		delta[b] = q

	static func _arc(a: Vector3, b: Vector3) -> Quaternion:
		return Quaternion(a, b) if a.dot(b) > -0.9999 else Quaternion(Vector3(0, 0, 1), PI)

	func _solve() -> void:
		var z := Vector3(0, 0, 1)
		var y := Vector3.UP
		var x := Vector3(1, 0, 0)
		var mv := smoothstep(0.05, 0.6, v) * (1.0 - sit)
		var still := 1.0 - mv
		var breath := sin(tw * 1.55)
		var shift := sin(tw * 0.37) * 0.6 + sin(tw * 0.23 + 1.3) * 0.4       # weight from one leg to the other
		var c := cos(TAU * phase)
		var full: float = leg[0] + leg[1]
		# --- feet
		var ank := [Vector3.ZERO, Vector3.ZERO]
		var fp := [0.0, 0.0]
		var tp := [0.0, 0.0]
		var top: float = full + leg[2] - lerpf(0.010, 0.055, run * mv) + 0.008 * absf(shift) * still
		for s in 2:
			var sg := -1.0 if s == 0 else 1.0
			_foot(fposmod(phase + 0.5 * s, 1.0), mv)
			var st := Vector3(-0.02 + 0.03 * sg, leg[2], 0.0)
			_a = st.lerp(_a, mv)
			_a.z = sg * lerpf(0.115, lerpf(0.07, 0.035, run), mv)
			if sit > 0.0:
				_a = _a.lerp(Vector3(0.42 + 0.03 * sg, leg[2], sg * 0.13), sit)
			ank[s] = _a
			fp[s] = _p * mv
			tp[s] = _t * mv
			var ph := fposmod(phase + 0.5 * s, 1.0)
			if mv > 0.0 and ph < lerpf(0.62, 0.36, run):        # a loaded leg cannot be longer than it is
				var dx: float = _a.x
				var reach := sqrt(maxf(full * full * 0.992 - dx * dx, 0.1)) + _a.y
				var h := clampf(0.5 + 0.5 * (top - reach) / 0.03, 0.0, 1.0)
				top = lerpf(top, reach, h * mv) - 0.03 * h * (1.0 - h) * mv
		top += run * mv * -0.035 * cos(2.0 * TAU * (phase - 0.18))
		var py := lerpf(top, 0.50, sit)
		var pz := shift * 0.035 * still * (1.0 - sit) - 0.018 * mv * (1.0 - run * 0.6) * sin(TAU * (phase + 0.02))
		# --- trunk
		var tilt := lerpf(0.0, lerpf(-0.03, -0.16, run), mv) - 0.02 * still
		var q_h := Quaternion(y, 0.10 * c * mv) * Quaternion(x, (0.045 * sin(TAU * phase) * mv - shift * 0.05 * still * (1.0 - sit))) * Quaternion(z, tilt * 0.5 + 0.10 * sit)
		var lean := tilt + 0.014 * breath * still + 0.13 * up_look - 0.04 * sit
		var q_s := Quaternion(y, -0.02 * c * mv) * Quaternion(x, shift * 0.03 * still) * Quaternion(z, lean * 0.8)
		var q_c := Quaternion(y, lerpf(-0.10, -0.20, run) * c * mv + yaw * 0.18) * Quaternion(x, shift * 0.035 * still) * Quaternion(z, lean)
		var hp := Vector3(0.0, py + hipd, pz)
		sk.set_bone_pose_position(id["hips"], inv * hp)
		_put(id["hips"], q_h)
		if id.has("spine"):
			_put(id["spine"], q_s)
		if id.has("chest"):
			_put(id["chest"], q_c)
		var face := Quaternion(y, yaw) * Quaternion(z, pitch + 0.75 * up_look - 0.02 + 0.01 * breath)
		if id.has("neck"):
			_put(id["neck"], q_c.slerp(face, 0.45))
		_put(id["head"], face)
		# --- legs
		for s in 2:
			var q: Dictionary = sides[s]
			var sg := -1.0 if s == 0 else 1.0
			var j := hp + q_h * Vector3(0.0, -hipd, sg * hipz)
			var to: Vector3 = ank[s] - j
			var d := clampf(to.length(), 0.25, full * 0.999)
			to = to.normalized()
			var ca := clampf((leg[0] * leg[0] + d * d - leg[1] * leg[1]) / (2.0 * leg[0] * d), -1.0, 1.0)
			var fwd := Vector3(1.0, 0.0, sg * 0.10)
			fwd = (fwd - to * fwd.dot(to)).normalized()
			var th := to * ca + fwd * sqrt(1.0 - ca * ca)
			var knee: Vector3 = j + th * leg[0]
			var sh: Vector3 = (j + to * d - knee).normalized()
			var out := Quaternion(y, -sg * 0.10)
			_put(q["thigh"], _arc(out * d_thigh[s], th) * out)
			_put(q["shin"], _arc(out * d_shin[s], sh) * out)
			_put(q["foot"], out * Quaternion(z, fp[s]))
			if q.has("toe"):
				_put(q["toe"], out * Quaternion(z, tp[s]))
			# --- arms swing against the legs
			var sw := (c if s == 0 else -c) * -1.0
			var a := lerpf(0.03 + 0.02 * shift * sg, 0.02 + lerpf(0.34, 0.62, run) * sw, mv)
			var bend := lerpf(0.20 + 0.02 * breath, lerpf(0.26 + 0.16 * maxf(sw, 0.0), 1.50 + 0.25 * sw, run), mv)
			var ab := lerpf(0.13 + 0.008 * breath, lerpf(0.11, 0.16, run), mv)
			if run * mv > 0.0:
				a -= 0.25 * run * mv
			a = lerpf(a, 0.24, sit)
			bend = lerpf(bend, 1.10, sit)
			var ua := Vector3(sin(a), -cos(a), sg * ab).normalized()
			var fa := Vector3(sin(a + bend), -cos(a + bend), sg * lerpf(ab * 0.35, -0.22, run * mv)).normalized()
			if s == 1 and shade > 0.001:                       # a hand over the eyes
				ua = ua.slerp(Vector3(0.66, 0.42, 0.62).normalized(), shade)
				fa = fa.slerp(Vector3(-0.10, 0.50, -0.86).normalized(), shade)
			ua = q_c * ua
			fa = q_c * fa
			if q.has("clav"):
				_put(q["clav"], q_c * Quaternion(x, -sg * (0.012 * breath + (0.25 * shade if s == 1 else 0.0))))
			_put(q["uarm"], _arc(q_c * d_arm[s], ua) * q_c)
			_put(q["farm"], _arc(q_c * d_fore[s], fa) * q_c)
		# --- down the tree
		var base := _rel(sk).basis.get_rotation_quaternion()
		for b in now.size():
			var pr: Quaternion = now[parent[b]] if parent[b] >= 0 else base
			if driven[b]:
				now[b] = delta[b] * rest_r[b]
				sk.set_bone_pose_rotation(b, pr.inverse() * now[b])
			else:
				now[b] = pr * rest_l[b]
