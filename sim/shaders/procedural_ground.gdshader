// Meadow, dirt and a runway without any texture files.
shader_type spatial;
render_mode cull_disabled;
uniform int octaves = 5;
varying vec3 wp;
// integer hash: the usual fract() one differs between neighbouring cells on some video cards and leaves seams
float h2(vec2 p) { uvec2 q = uvec2(ivec2(p)) * uvec2(1597334673u, 3812015801u); return float(((q.x ^ q.y) * 1597334673u) >> 8u) / 16777215.0; }
float vn(vec2 p) {
	vec2 i = floor(p), f = fract(p); f = f * f * (3.0 - 2.0 * f);
	return mix(mix(h2(i), h2(i + vec2(1, 0)), f.x), mix(h2(i + vec2(0, 1)), h2(i + vec2(1, 1)), f.x), f.y);
}
float fbm(vec2 p) { float a = 0.5, s = 0.0; for (int i = 0; i < octaves; i++) { s += a * vn(p); p = p * 2.03 + 17.1; a *= 0.5; } return s; }
float box(vec2 p, vec2 b) { vec2 d = abs(p) - b; return max(d.x, d.y); }
void vertex() { wp = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz; }
void fragment() {
	vec2 p = wp.xz;
	float big = fbm(p * 0.008), mid = fbm(p * 0.09), fine = fbm(p * 1.7);
	float near = exp(-length(VERTEX) * 0.012);
	vec3 g = mix(vec3(0.075, 0.13, 0.035), vec3(0.20, 0.235, 0.075), big);
	g = mix(g, vec3(0.27, 0.25, 0.11), smoothstep(0.55, 0.8, mid) * 0.6);
	g *= 0.72 + 0.55 * mix(0.5, fine, near);
	vec3 dirt = vec3(0.25, 0.19, 0.125) * (0.7 + 0.6 * fine);
	g = mix(g, dirt, smoothstep(0.64, 0.74, fbm(p * 0.035 + 40.0)) * 0.8);
	float rough = 0.95;
	// runway: 12 x 260 m along north, west of the start point; centre line and threshold marks
	vec2 q = p - vec2(-60.0, 0.0);
	float edge = box(q, vec2(6.0, 130.0)) + (fine - 0.5) * 0.35;
	vec3 asph = vec3(0.075, 0.078, 0.082) * (0.75 + 0.5 * fine) * (0.85 + 0.3 * mid);
	float line = step(abs(q.x), 0.12) * step(fract(q.y / 12.0), 0.55);
	line = max(line, step(abs(abs(q.x) - 5.6), 0.08));
	line = max(line, step(abs(abs(q.y) - 122.0), 4.0) * step(fract(q.x / 1.4), 0.5) * step(abs(q.x), 4.9));
	asph = mix(asph, vec3(0.62) * (0.7 + 0.4 * fine), line * 0.85);
	float rw = 1.0 - smoothstep(-0.05, 0.25, edge);
	// start pad: concrete 14 x 14 m with a circle
	float pad = 1.0 - smoothstep(-0.02, 0.06, box(p, vec2(7.0)));
	float r = length(p);
	vec3 con = vec3(0.21, 0.205, 0.195) * (0.62 + 0.5 * fine) * (0.7 + 0.6 * mid);
	vec2 slab = floor(p / 3.5 + 0.5);
	con *= 0.86 + 0.28 * h2(slab + 3.0);
	float crack = abs(fbm(p * 0.9 + 9.0) - 0.5);
	con *= mix(0.5, 1.0, smoothstep(0.0, 0.012, crack + step(h2(slab + 8.0), 0.55)));
	con = mix(con, vec3(0.05, 0.05, 0.048), smoothstep(0.62, 0.8, fbm(p * 0.55 + 20.0)) * 0.6);   // stains
	con *= 1.0 - 0.35 * max(step(abs(fract(p.x / 3.5) - 0.5), 0.006), step(abs(fract(p.y / 3.5) - 0.5), 0.006));
	float worn = smoothstep(0.30, 0.52, fine * 0.6 + mid * 0.4);
	con = mix(con, vec3(0.70, 0.33, 0.03), step(abs(r - 2.6), 0.1) * mix(0.35, 0.95, worn));
	con = mix(con, vec3(0.62), mix(0.35, 0.95, worn) * max(step(abs(abs(p.x) - 0.7), 0.13) * step(abs(p.y), 1.2), step(abs(p.y), 0.13) * step(abs(p.x), 0.7)));
	g = mix(g, asph, rw); g = mix(g, con, pad);
	rough = mix(rough, 0.82, max(rw, pad));
	// small bumps close to the camera, puddles of gloss on the asphalt
	vec3 bump = vec3(dFdx(fine), dFdy(fine), 0.0) * near * mix(0.9, 0.35, max(rw, pad));
	NORMAL = normalize(NORMAL - clamp(bump, vec3(-0.35), vec3(0.35)));
	rough = mix(rough, 0.45, rw * smoothstep(0.58, 0.72, mid));
	ALBEDO = g; ROUGHNESS = rough; SPECULAR = 0.25;
}
