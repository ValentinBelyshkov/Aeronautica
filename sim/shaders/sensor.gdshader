// Camera imperfections: noise, vignette, exposure gain. A quad that only the sensor camera sees (layer 19).
shader_type spatial;
render_mode unshaded, depth_test_disabled, depth_draw_never, fog_disabled, cull_disabled;
uniform sampler2D scr : hint_screen_texture, filter_linear;
uniform float noise_amp = 0.02;
uniform float vignette = 0.25;
uniform float gain = 1.0;
uniform float seed = 0.0;
float h3(vec3 p) { p = fract(p * 0.1031); p += dot(p, p.zyx + 31.32); return fract((p.x + p.y) * p.z); }
void vertex() { POSITION = vec4(VERTEX.xy * 2.0, 1.0, 1.0); }
void fragment() {
	vec3 c = texture(scr, SCREEN_UV).rgb * gain;
	vec2 q = SCREEN_UV - 0.5;
	c *= 1.0 - vignette * dot(q, q) * 2.0;
	vec3 n = vec3(h3(vec3(FRAGCOORD.xy, seed)), h3(vec3(FRAGCOORD.xy, seed + 7.0)), h3(vec3(FRAGCOORD.xy, seed + 13.0))) - 0.5;
	ALBEDO = max(c + n * noise_amp * (0.35 + sqrt(max(c, vec3(0.0)))), vec3(0.0));
}
