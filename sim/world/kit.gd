## Builds a model out of primitives: one mesh, one surface per material. No asset files needed.
class_name Kit
extends RefCounted

var _st := {}                  # material -> SurfaceTool


static func mat(c: Color, rough := 0.7, metal := 0.0, emit := 0.0) -> StandardMaterial3D:
	var m := StandardMaterial3D.new()
	m.albedo_color = c
	m.roughness = rough
	m.metallic = metal
	if emit > 0.0:
		m.emission_enabled = true
		m.emission = c
		m.emission_energy_multiplier = emit
	return m


func add(m: Material, mesh: Mesh, t: Transform3D) -> void:
	if not _st.has(m):
		_st[m] = SurfaceTool.new()
	_st[m].append_from(mesh, 0, t)


func box(m: Material, pos: Vector3, size: Vector3, rot := Vector3.ZERO) -> void:
	var b := BoxMesh.new()
	b.size = size
	add(m, b, Transform3D(Basis.from_euler(rot), pos))


## Cylinder or cone from a to b
func rod(m: Material, a: Vector3, b: Vector3, ra: float, rb := -1.0, seg := 14) -> void:
	var c := CylinderMesh.new()
	c.bottom_radius = ra
	c.top_radius = ra if rb < 0.0 else rb
	c.height = a.distance_to(b)
	c.radial_segments = seg
	c.rings = 0
	var y := (b - a).normalized()
	var x := y.cross(Vector3(0, 0, 1) if absf(y.z) < 0.9 else Vector3(1, 0, 0)).normalized()
	add(m, c, Transform3D(Basis(x, y, x.cross(y)), (a + b) * 0.5))


func ball(m: Material, pos: Vector3, scale: Vector3, seg := 16) -> void:
	var s := SphereMesh.new()
	s.radius = 0.5
	s.height = 1.0
	s.radial_segments = seg
	s.rings = seg / 2
	add(m, s, Transform3D(Basis.from_scale(scale), pos))


## Simplified versions for the distance
static func with_lods(m: ArrayMesh) -> ArrayMesh:
	var im := ImporterMesh.new()
	for i in m.get_surface_count():
		im.add_surface(Mesh.PRIMITIVE_TRIANGLES, m.surface_get_arrays(i), [], {}, m.surface_get_material(i))
	im.generate_lods(60.0, 0.0, [])
	return im.get_mesh()


func build() -> ArrayMesh:
	var out := ArrayMesh.new()
	for m in _st:
		_st[m].commit(out)
		out.surface_set_material(out.get_surface_count() - 1, m)
	return out
