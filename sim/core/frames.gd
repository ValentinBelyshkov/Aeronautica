## Conversions between the axes of the autopilot and of Godot.
##
##   autopilot   world: north, east, down      body: forward, right, down
##   Godot       world: X east, Y up, Z south  vehicle node: X forward, Y left, Z up
class_name Frames
extends RefCounted


## Point given as metres east, north and up.
static func enu(east: float, north: float, up: float) -> Vector3:
	return Vector3(east, up, -north)


static func from_ned(v: Vector3) -> Vector3:
	return Vector3(v.y, -v.z, -v.x)


static func to_ned(v: Vector3) -> Vector3:
	return Vector3(-v.z, v.x, -v.y)


## Attitude of the autopilot (columns: forward, right, down in NED) as the basis of a vehicle node.
static func vehicle_basis(att: Basis) -> Basis:
	return Basis(from_ned(att.x), from_ned(-att.y), from_ned(-att.z))


## The reverse of vehicle_basis.
static func attitude(b: Basis) -> Basis:
	return Basis(to_ned(b.x), -to_ned(b.y), -to_ned(b.z))


## Vehicle node basis from an attitude given in east, north, up axes.
static func from_enu_basis(b: Basis) -> Basis:
	return Basis(enu(b.x.x, b.x.y, b.x.z), enu(b.y.x, b.y.y, b.y.z), enu(b.z.x, b.z.y, b.z.z))


## Basis of a camera on a vehicle node: where it looks and where the top of the picture is, in the axes of the node.
static func camera(view: Vector3, top: Vector3) -> Basis:
	return Basis.looking_at(view, top)
