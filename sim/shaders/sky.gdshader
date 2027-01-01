// Sky: a photographed one (HDRI turned to the sun) or a computed one: scattering in the air, cirrus and lit cumulus.
shader_type sky;
uniform float cloud_cover = 0.45;
uniform float cloud_seed = 0.0;
uniform float haze = 0.3;
uniform int octaves = 6;
uniform sampler2D hdri : filter_linear_mipmap, repeat_enable, hint_default_black;
uniform float hdri_mix = 0.0;
uniform float hdri_turn = 0.0;         // radians
uniform float hdri_gain = 1.0;
const float PI_ = 3.14159265;
// integer hash: the usual fract() one differs between neighbouring cells on some video cards and leaves seams
float h2(vec2 p) { uvec2 q = uvec2(ivec2(p)) * uvec2(1597334673u, 3812015801u); return float(((q.x ^ q.y) * 1597334673u) >> 8u) / 16777215.0; }
float vn(vec2 p) {
	vec2 i = floor(p), f = fract(p); f = f * f * f * (f * (f * 6.0 - 15.0) + 10.0);
	return mix(mix(h2(i), h2(i + vec2(1, 0)), f.x), mix(h2(i + vec2(0, 1)), h2(i + vec2(1, 1)), f.x), f.y);
}
float fbm(vec2 p, int o) { float a = 0.5, s = 0.0; for (int i = 0; i < o; i++) { s += a * vn(p); p = mat2(vec2(1.62, 1.22), vec2(-1.22, 1.62)) * p + 13.7; a *= 0.5; } return s; }
// heaps with soft edges: large shape minus billows
float heap(vec2 p, int o) {
	float big = fbm(p * 0.55, 3);
	float bil = 0.0, a = 0.5;
	vec2 q = p * 1.9;
	for (int i = 1; i < o; i++) { bil += a * (1.0 - abs(vn(q) * 2.0 - 1.0)); q = mat2(vec2(1.62, 1.22), vec2(-1.22, 1.62)) * q + 7.3; a *= 0.5; }
	return big * 1.15 - 0.34 * (1.0 - bil);
}
vec3 air(vec3 d, vec3 sun, float day) {
	// optical depths after Preetham's model, simplified: Rayleigh and Mie with the length of the way through the air
	vec3 br = vec3(5.8, 13.5, 33.1) * 1e-3 * 8.4, bm = vec3(1.0) * mix(0.018, 0.20, haze * haze);
	float z = max(d.y, 0.0), zs = max(sun.y, -0.06) + 0.06;
	float way = 1.0 / (z + 0.15 * pow(0.065 + z * 1.6, 1.253) + 0.012), sway_ = 1.0 / (zs + 0.03);
	vec3 ext = exp(-(br + bm) * way), lit = exp(-(br * 0.9 + bm * 0.6) * min(sway_, 16.0));
	float mu = dot(d, sun), g = 0.78;
	float pr = 0.0596831 * (1.0 + mu * mu), pm = 0.0795775 * (1.0 - g * g) / pow(1.0 + g * g - 2.0 * g * mu, 1.5);
	vec3 s = (br * pr + bm * pm) / (br + bm) * (1.0 - ext) * lit * 21.0;
	s += (1.0 - ext) * mix(vec3(0.020, 0.032, 0.060), vec3(0.11, 0.15, 0.21), smoothstep(0.0, 0.35, zs));       // light scattered many times
	return s * day;
}
void sky() {
	vec3 sun = LIGHT0_ENABLED ? LIGHT0_DIRECTION : vec3(0.0, 1.0, 0.0);
	float se = clamp(sun.y, -0.1, 1.0), day = smoothstep(-0.10, 0.06, se), low = 1.0 - smoothstep(0.05, 0.45, se);
	vec3 d = normalize(vec3(EYEDIR.x, max(EYEDIR.y, 0.0), EYEDIR.z));
	vec3 c;
	if (hdri_mix > 0.5) {
		float a = atan(EYEDIR.x, -EYEDIR.z) + hdri_turn;
		c = textureLod(hdri, vec2(a / (2.0 * PI_) + 0.5, min(acos(clamp(EYEDIR.y, -1.0, 1.0)) / PI_ * float(textureSize(hdri, 0).x) * 0.5 / float(textureSize(hdri, 0).y), 0.998)), 0.0).rgb * hdri_gain;
	} else {
		float mu = max(dot(d, sun), 0.0);
		c = air(d, sun, day);
		vec3 white = mix(vec3(1.0, 0.975, 0.94), vec3(1.0, 0.60, 0.34), low * low);
		float veil = smoothstep(0.55, 1.0, cloud_cover);
		if (!AT_CUBEMAP_PASS) c += white * smoothstep(0.999945, 0.99997, mu) * 60.0 * day * (1.0 - veil);
		if (EYEDIR.y > 0.01) {
			vec2 off = vec2(cloud_seed * 1.37, cloud_seed * 0.71);
			vec2 hv = d.xz / (d.y + 0.25);
			hv = vec2(hv.x * 0.8 + hv.y * 0.6, (hv.y * 0.8 - hv.x * 0.6) * 2.6) + off + fbm(hv * 1.5 + off, 3) * 0.9;
			float ci = smoothstep(0.42, 0.95, fbm(hv, octaves)) * smoothstep(0.02, 0.30, d.y) * 0.45 * (0.35 + cloud_cover);
			c = mix(c, white * mix(0.05, 1.05, day), ci);
			vec2 uv = d.xz / (d.y + 0.06) * 1.25 + off;
			float cov = mix(0.60, 0.05, cloud_cover), n = heap(uv, octaves);
			float a = smoothstep(cov, cov + 0.16, n);
			if (a > 0.002) {
				vec2 st = sun.xz / max(length(sun.xz), 0.05) * mix(0.10, 0.05, se);
				float dep = 0.0;
				for (int i = 1; i <= 4; i++) dep += max(heap(uv + st * float(i), 4) - cov, 0.0);
				float thick = max(n - cov, 0.0);
				float lit = exp(-dep * 2.3), base = exp(-thick * 2.2);
				vec3 amb = mix(vec3(0.30, 0.36, 0.45), vec3(0.34, 0.31, 0.34), low) * mix(0.05, 1.0, day) * mix(1.0, 0.72, veil);
				vec3 cl = amb * (0.55 + 0.65 * base) + white * lit * mix(0.95, 0.5, veil) * day * (0.75 + 0.9 * pow(mu, 10.0) * base);
				a *= smoothstep(0.01, 0.10, EYEDIR.y);
				cl = mix(cl, c, clamp((1.0 - smoothstep(0.0, 0.32, d.y)) * (0.45 + 0.5 * haze), 0.0, 0.92));       // the far ones drown in the air
				c = mix(c, cl, min(a, 0.97));
			}
		}
	}
	if (EYEDIR.y < 0.0) c = mix(c, vec3(0.105, 0.115, 0.070) * day, smoothstep(0.0, 0.10, -EYEDIR.y));
	COLOR = c;
}
