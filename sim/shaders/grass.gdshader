shader_type spatial;
render_mode cull_disabled;
uniform float flower = 0.0;
varying float tip;
varying float tone;
void vertex() {
	tip = VERTEX.y / 0.32;
	vec3 w = (MODEL_MATRIX * vec4(0.0, 0.0, 0.0, 1.0)).xyz;
	tone = fract(sin(dot(w.xz, vec2(12.98, 78.23))) * 43758.5);
	float gust = smoothstep(0.1, 0.9, 0.5 + 0.5 * sin(TIME * 0.9 - w.x * 0.11 - w.z * 0.05 + sin(w.z * 0.07) * 2.0));
	float s = (sin(TIME * 1.7 + w.x * 0.35 + w.z * 0.27) * 0.03 + 0.07 * gust + sin(TIME * 5.1 + w.x * 3.0) * 0.012);
	VERTEX.x += s * tip * tip;
	VERTEX.z += s * 0.4 * tip * tip;
	NORMAL = vec3(0.0, 1.0, 0.0);
}
void fragment() {
	NORMAL = normalize((VIEW_MATRIX * vec4(0.0, 1.0, 0.0, 0.0)).xyz);   // both faces lit like the ground
	ALBEDO = mix(vec3(0.10, 0.145, 0.04), mix(vec3(0.21, 0.29, 0.08), vec3(0.36, 0.33, 0.15), tone * tone), tip);
	ALBEDO *= mix(0.55, 1.12, clamp(tip, 0.0, 1.0));        // darker at the roots
	if (flower > 0.5 && COLOR.r > 0.5) ALBEDO = tone > 0.62 ? vec3(0.80, 0.62, 0.06) : (tone > 0.3 ? vec3(0.8) : vec3(0.42, 0.22, 0.55));
	BACKLIGHT = ALBEDO * 0.5 * tip;
	ROUGHNESS = 0.8; SPECULAR = 0.2;
}
