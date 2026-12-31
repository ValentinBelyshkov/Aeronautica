shader_type spatial;
render_mode cull_disabled, diffuse_lambert_wrap;
uniform sampler2D tex : source_color, filter_linear_mipmap, repeat_disable;
uniform float sway = 1.0;
varying vec3 vn;
void vertex() {
	vec3 w = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	float g = 0.55 + 0.45 * sin(TIME * 0.5 + w.x * 0.03 + w.z * 0.02);
	float a = VERTEX.y * 0.006 * g * sway;
	VERTEX.x += sin(TIME * 1.1 + w.x * 0.2) * a + sin(TIME * 3.7 + w.x * 2.1 + w.y * 1.7) * 0.025 * g * sway;
	VERTEX.z += cos(TIME * 0.9 + w.z * 0.2) * a + sin(TIME * 3.1 + w.z * 2.3 + w.y) * 0.02 * g * sway;
	vn = normalize(MODELVIEW_NORMAL_MATRIX * NORMAL);
}
void fragment() {
	vec4 t = texture(tex, UV);
	ALBEDO = t.rgb * COLOR.rgb;
	ALPHA = t.a;
	ALPHA_SCISSOR_THRESHOLD = 0.4;
	NORMAL = normalize(vn);          // crown normals: soft light over the whole crown instead of separate cards
	BACKLIGHT = t.rgb * COLOR.rgb * vec3(0.55, 0.6, 0.25);
	ROUGHNESS = 0.85; SPECULAR = 0.15;
}
