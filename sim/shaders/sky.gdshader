shader_type sky;
uniform float cloud_cover = 0.45;
uniform float haze = 0.3;
uniform int octaves = 6;
// integer hash: the usual fract() one differs between neighbouring cells on some video cards and leaves seams
float h2(vec2 p) { uvec2 q = uvec2(ivec2(p)) * uvec2(1597334673u, 3812015801u); return float(((q.x ^ q.y) * 1597334673u) >> 8u) / 16777215.0; }
float vn(vec2 p) {
	vec2 i = floor(p), f = fract(p); f = f * f * f * (f * (f * 6.0 - 15.0) + 10.0);
	return mix(mix(h2(i), h2(i + vec2(1, 0)), f.x), mix(h2(i + vec2(0, 1)), h2(i + vec2(1, 1)), f.x), f.y);
}
float fbm(vec2 p) { float a = 0.5, s = 0.0; for (int i = 0; i < octaves; i++) { s += a * vn(p); p = mat2(vec2(1.62, 1.22), vec2(-1.22, 1.62)) * p + 13.7; a *= 0.5; } return s; }
void sky() {
	vec3 sun = LIGHT0_ENABLED ? LIGHT0_DIRECTION : vec3(0.0, 1.0, 0.0);
	float up = max(EYEDIR.y, 0.0), se = clamp(sun.y, -0.1, 1.0);
	float day = smoothstep(-0.08, 0.25, se), low = 1.0 - smoothstep(0.05, 0.45, se);
	vec3 zen = mix(vec3(0.02, 0.03, 0.07), vec3(0.09, 0.24, 0.56), day);
	vec3 hor = mix(vec3(0.06, 0.07, 0.11), vec3(0.55, 0.68, 0.82), day);
	float mu = max(dot(EYEDIR, sun), 0.0);
	hor = mix(hor, vec3(0.95, 0.52, 0.25), low * day * (0.35 + 0.65 * pow(mu, 3.0)));
	vec3 c = mix(hor, zen, pow(up, mix(0.45, 0.75, haze)));
	c += vec3(1.0, 0.82, 0.6) * (pow(mu, 350.0) * 1.6 + pow(mu, 12.0) * 0.16) * day;
	c += vec3(1.0, 0.93, 0.8) * smoothstep(0.99985, 0.99993, mu) * 14.0;
	if (EYEDIR.y > 0.015) {
		vec2 uv = EYEDIR.xz / (EYEDIR.y + 0.08) * 1.15;
		// thin high clouds behind the cumulus
		vec2 hv = EYEDIR.xz / (EYEDIR.y + 0.25) * vec2(0.7, 2.2) + 7.0;
		float ci = smoothstep(0.48, 0.85, fbm(hv)) * smoothstep(0.03, 0.35, EYEDIR.y) * 0.38 * (0.3 + cloud_cover);
		c = mix(c, mix(vec3(0.95, 0.96, 1.0), vec3(1.0, 0.62, 0.42), low) * mix(0.1, 1.0, day), ci);
		float d = fbm(uv + 3.0), cov = 1.0 - cloud_cover;
		float a = smoothstep(cov * 0.75 + 0.12, cov * 0.75 + 0.42, d);
		float lit = clamp((d - fbm(uv + 3.0 + sun.xz * 0.16)) * 2.6 + 0.62, 0.0, 1.0);
		vec3 cl = mix(vec3(0.42, 0.47, 0.55), mix(vec3(1.0, 0.98, 0.95), vec3(1.0, 0.72, 0.5), low), lit) * mix(0.12, 1.0, day);
		cl += vec3(1.0, 0.75, 0.5) * pow(mu, 8.0) * (1.0 - a) * 0.6 * day;      // bright rim near the sun
		c = mix(c, cl, a * smoothstep(0.015, 0.2, EYEDIR.y) * 0.92);
	}
	if (EYEDIR.y < 0.0) c = mix(hor, vec3(0.13, 0.14, 0.1) * day, smoothstep(0.0, 0.25, -EYEDIR.y));
	COLOR = c;
}
