shader_type spatial;
render_mode unshaded, fog_disabled, shadows_disabled;
uniform sampler2D tex_a : source_color, filter_linear_mipmap;
uniform float foot_dark = 0.0;
uniform bool bake_normal = false;
varying vec3 n;
varying float up_m;
vec3 as_is(vec3 c) { return mix(pow((c + 0.055) / 1.055, vec3(2.4)), c / 12.92, lessThan(c, vec3(0.04045))); }
void vertex() { n = NORMAL; up_m = VERTEX.y; }
void fragment() {
	vec4 a = texture(tex_a, UV);
	vec3 c = mix(a.rgb, vec3(0.045, 0.04, 0.035), foot_dark * smoothstep(0.35, 0.75, exp(-max(up_m, 0.0) / 1.1) + (a.a - 0.5) * 0.7));
	ALBEDO = bake_normal ? as_is(normalize(n) * 0.5 + 0.5) : c * 0.85 * mix(0.55, 1.0, COLOR.b);
}
