// Photograph of a tree for the far version (art/world_bake.gd): colour with the shade inside the crown, or normals.
shader_type spatial;
render_mode unshaded, cull_disabled, fog_disabled, shadows_disabled;
uniform sampler2D tex_a : source_color, filter_linear_mipmap, repeat_disable;
uniform sampler2D tex_n : filter_linear_mipmap, repeat_disable;
uniform bool bake_normal = false;
varying vec3 n;
varying vec3 t;
varying vec3 b;
vec3 as_is(vec3 c) { return mix(pow((c + 0.055) / 1.055, vec3(2.4)), c / 12.92, lessThan(c, vec3(0.04045))); }
void vertex() { n = NORMAL; t = TANGENT; b = BINORMAL; }
void fragment() {
	vec4 a = texture(tex_a, UV);
	if (a.a < 0.42) discard;
	vec3 m = texture(tex_n, UV).xyz;
	vec2 x = (m.xy * 2.0 - 1.0) * 0.6;
	vec3 w = normalize(n + t * x.x + b * x.y);
	ALBEDO = bake_normal ? as_is(vec3(w.x * 0.5 + 0.5, w.y * 0.5 + 0.5, w.z * 0.5 + 0.5)) : a.rgb * (0.88 + 0.24 * COLOR.a) * mix(0.42, 1.0, COLOR.b);
}
