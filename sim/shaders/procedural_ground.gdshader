// Ground of the test range out of PBR sets: meadow, bare earth, a runway and a concrete pad.
// Every set is two textures: _a colour + height, _n normal xy + roughness + occlusion (packed by art/world.py).
// The sets are mixed by height, shown with two random shifts so that the tile is not seen, and blended to a larger scale far away.
shader_type spatial;
render_mode diffuse_burley;
uniform int detail = 3;                // 0: one sample of everything, 3: all
uniform sampler2D grass_a : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D grass_n : filter_linear_mipmap, repeat_enable;
uniform sampler2D dirt_a : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D dirt_n : filter_linear_mipmap, repeat_enable;
uniform sampler2D asphalt_a : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D asphalt_n : filter_linear_mipmap, repeat_enable;
uniform sampler2D concrete_a : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D concrete_n : filter_linear_mipmap, repeat_enable;
uniform vec4 size_m = vec4(2.0, 2.5, 3.0, 3.5);      // metres in a tile: grass, dirt, asphalt, concrete
uniform vec3 grass_tone : source_color = vec3(1.0);
uniform sampler2D macro : filter_linear_mipmap, repeat_enable;     // four noises
uniform sampler2D wear : filter_linear_mipmap, repeat_enable;      // cracks, sealed joints, stains, chips; 12 m
uniform sampler2D woods : filter_linear, repeat_disable, hint_default_black;       // r: under trees, g: forest too far for trees of its own
uniform float woods_m = 3200.0;        // size of that map
uniform vec2 sun_off = vec2(0.0);      // metres from the shadow of a crown to its tree
uniform float shade_from = 150.0;      // metres: behind this there are no real shadows, woods are shaded by the map
varying vec3 wp;

struct Mat { vec3 c; float h; vec2 n; float r; float ao; };

// integer hash: the usual fract() one differs between neighbouring cells on some video cards and leaves seams
float h2(vec2 p) { uvec2 q = uvec2(ivec2(p)) * uvec2(1597334673u, 3812015801u); return float(((q.x ^ q.y) * 1597334673u) >> 8u) / 16777215.0; }
float box(vec2 p, vec2 b) { vec2 d = abs(p) - b; return max(d.x, d.y); }

// dx, dy: change of p between pixels. Taken outside of all branches, inside they are garbage
Mat get(sampler2D a, sampler2D n, vec2 uv, float size, vec2 dx, vec2 dy, float pick, float far, float far_scale) {
	dx /= size; dy /= size;
	Mat m;
	vec4 ca, cn;
	if (far >= 1.0) {                  // only the larger copy is left
		ca = textureGrad(a, vec2(uv.y, -uv.x) * far_scale + 0.37, vec2(dx.y, -dx.x) * far_scale, vec2(dy.y, -dy.x) * far_scale);
		m.c = ca.rgb; m.h = ca.a; m.n = vec2(0.0); m.r = 0.9; m.ao = 0.9;
		return m;
	}
	if (detail > 0) {
		// every place has its own shift; two are mixed only where they meet
		float l = pick * 8.0, i = floor(l), f = clamp((l - i - 0.3) * 2.5, 0.0, 1.0);
		vec2 oa = uv + sin(vec2(3.0, 7.0) * i) * 0.5, ob = uv + sin(vec2(3.0, 7.0) * (i + 1.0)) * 0.5;
		if (f <= 0.0) { ca = textureGrad(a, oa, dx, dy); cn = textureGrad(n, oa, dx, dy); }
		else if (f >= 1.0) { ca = textureGrad(a, ob, dx, dy); cn = textureGrad(n, ob, dx, dy); }
		else {
			vec4 c1 = textureGrad(a, oa, dx, dy), c2 = textureGrad(a, ob, dx, dy);
			float t = smoothstep(0.0, 1.0, f + 3.0 * f * (1.0 - f) * (c2.a - c1.a));
			ca = mix(c1, c2, t);
			cn = mix(textureGrad(n, oa, dx, dy), textureGrad(n, ob, dx, dy), t);
		}
	} else {
		ca = textureGrad(a, uv, dx, dy);
		cn = textureGrad(n, uv, dx, dy);
	}
	if (far > 0.0) {                   // a larger copy, turned, takes over
		vec2 u2 = vec2(uv.y, -uv.x) * far_scale + 0.37, d2 = vec2(dx.y, -dx.x) * far_scale, e2 = vec2(dy.y, -dy.x) * far_scale;
		ca = mix(ca, textureGrad(a, u2, d2, e2), far);
	}
	m.c = ca.rgb; m.h = ca.a; m.n = cn.xy * 2.0 - 1.0; m.r = cn.z; m.ao = cn.w;
	return m;
}

Mat over(Mat a, Mat b, float w, float soft) {      // b lies on a where w and the heights say so
	float t = clamp((w * (1.0 + soft) - soft * 0.5 + (b.h - a.h) * 0.5 * (1.0 - abs(w * 2.0 - 1.0)) - 0.5) / soft + 0.5, 0.0, 1.0);
	a.c = mix(a.c, b.c, t); a.h = mix(a.h, b.h, t); a.n = mix(a.n, b.n, t); a.r = mix(a.r, b.r, t); a.ao = mix(a.ao, b.ao, t);
	return a;
}

// how much of a pixel a line covers: thin lines fade with the distance instead of breaking into dots
float thin(float d, float half_w, float aa) { return clamp((half_w + aa - d) / (2.0 * aa), 0.0, 1.0) * min(1.0, half_w / aa); }

void vertex() { wp = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz; }

void fragment() {
	vec2 p = wp.xz, dx = dFdx(p), dy = dFdy(p);
	float px = max(length(vec2(dx.x, dy.x)), 0.005), py = max(length(vec2(dx.y, dy.y)), 0.005);
	float dist = length(VERTEX);
	float far = smoothstep(25.0, 140.0, dist);
	vec4 m1 = texture(macro, p / 620.0), m2 = texture(macro, p / 97.0 + 0.31), m3 = texture(macro, p / 17.0);
	vec4 b0 = texture(macro, p / 29.0 + 0.17);
	float pick = b0.r;
	float spec = 0.4, lump = 0.0;
	vec2 q = p - vec2(-60.0, 0.0);                // runway 12 x 260 m along north
	float rw = box(q, vec2(6.0, 130.0)), pad = box(p, vec2(7.0));
	float hard = min(rw, pad);
	Mat m = Mat(vec3(0.0), 0.0, vec2(0.0), 1.0, 1.0);
	if (hard > -0.5) {
		m = get(grass_a, grass_n, p / size_m.x, size_m.x, dx, dy, pick, far, 0.19);
		// colour of the meadow in large: lush, yellow, mown strips, dark hollows
		vec3 tone = mix(vec3(0.92, 1.10, 0.95), vec3(1.42, 1.36, 1.15), smoothstep(0.25, 0.75, m1.r * 0.6 + m2.g * 0.4));
		tone *= mix(vec3(1.0), vec3(1.35, 1.16, 0.90), smoothstep(0.55, 0.85, m2.r) * 0.75);
		tone *= 0.74 + 0.52 * mix(m3.r, m2.a, far);
		float out_ = smoothstep(60.0, 260.0, max(abs(p.x) - 70.0, abs(p.y) - 130.0));
		// the slopes: hay meadows, rough dark pasture, pale dry tops with borders between them
		float kind = m1.b * 0.62 + m2.r * 0.30 + m3.g * 0.08;
		tone = mix(tone, tone * vec3(0.62, 0.68, 0.72), out_ * smoothstep(0.50, 0.56, kind));
		tone = mix(tone, tone * vec3(1.32, 1.18, 1.05), out_ * (1.0 - smoothstep(0.40, 0.45, kind)));
		// tussocks: from 20 m on single blades are not seen, but their groups are
		if (detail > 0) {
			vec4 b1 = textureGrad(macro, p.yx * 0.1276 + 0.6, dx.yx * 0.1276, dy.yx * 0.1276);
			lump = b0.g * 0.55 + b1.r * 0.45;
			tone *= 1.0 + (0.42 - 0.16 * far) * (smoothstep(0.22, 0.78, lump) - 0.5);
			tone = mix(tone, tone * vec3(1.45, 1.22, 0.95), smoothstep(0.58, 0.80, b1.b * 0.6 + b0.a * 0.4) * (0.7 - 0.4 * far));
			m.n += (vec2(b1.r - 0.5, b1.a - 0.5) * 0.8 + (b0.ga - 0.5) * 0.5) * smoothstep(6.0, 35.0, dist);
		}
		m.c *= tone * grass_tone;
		spec = 0.13;
		vec2 wd = texture(woods, p / woods_m + 0.5).rg;
		float fl = smoothstep(0.15, 0.75, wd.r + (m3.a - 0.5) * 0.45);
		m.c = mix(m.c, mix(vec3(0.030, 0.026, 0.014), vec3(0.036, 0.046, 0.018), smoothstep(0.4, 0.65, m3.b)) * (0.6 + 0.8 * lump + m.h * 0.3), fl * 0.88);
		m.c *= 1.0 - 0.5 * smoothstep(0.1, 0.6, texture(woods, (p + sun_off) / woods_m + 0.5).r) * smoothstep(shade_from * 0.85, shade_from, dist);
		float can = smoothstep(0.35, 0.65, wd.g + (m3.r - 0.5) * 0.3);
		m.c = mix(m.c, mix(vec3(0.018, 0.030, 0.014), vec3(0.050, 0.068, 0.024), smoothstep(0.25, 0.75, lump)) * (0.7 + 0.6 * m2.a), can);
		m.n += (m3.ga - 0.5) * 1.6 * can;
		// bare places, ruts of the car on both sides of the runway, trodden edge of the hard surfaces
		float w = smoothstep(0.66, 0.84, m2.b * 0.35 + m1.g * 0.45 + m3.g * 0.22 + 0.02);
		vec2 lq = abs(q) - vec2(8.0, 120.0);
		float loop = abs(length(max(lq, 0.0)) + min(max(lq.x, lq.y), 0.0));
		float ra = max(max(px, py), 0.12), rut = (1.0 - smoothstep(0.22 - ra, 0.22 + ra, abs(loop - 0.78))) * min(1.0, 0.3 / ra);
		w = max(w, rut * (0.42 + 0.55 * m3.b));
		w = max(w, (1.0 - smoothstep(0.0, 0.9, hard)) * (0.35 + 0.6 * m3.a));
		if (w > 0.01) {
			Mat d = get(dirt_a, dirt_n, p / size_m.y, size_m.y, dx, dy, m3.b, far, 0.23);
			d.c *= (0.72 + 0.5 * m2.a) * mix(1.0, 0.8, rut);
			m = over(m, d, w, 0.25);
		}
	}
	if (hard < 0.6) {
		vec4 we = textureGrad(wear, p / 12.0, dx / 12.0, dy / 12.0), we2 = textureGrad(wear, p.yx / 7.3 + 0.21, dx.yx / 7.3, dy.yx / 7.3);
		float edge = hard + (m3.b - 0.5) * 0.35 * step(rw, pad) + (we.a - 0.5) * 0.12;
		Mat s = Mat(vec3(0.0), 0.0, vec2(0.0), 1.0, 1.0);
		float paint = 0.0;
		vec3 ink = vec3(0.68);
		float worn = smoothstep(0.30, 0.62, we.a * 0.65 + m3.b * 0.45);
		if (rw < 0.6) {
			s = get(asphalt_a, asphalt_n, p / size_m.z, size_m.z, dx, dy, m3.g, smoothstep(30.0, 160.0, dist), 0.27);
			s.c *= 0.78 + 0.42 * m2.g + 0.20 * (m3.r - 0.5);
			s.c = mix(s.c, vec3(dot(s.c, vec3(0.33))) * 1.22, 0.5 * m2.b);               // bleached by the sun
			s.c *= 1.0 - 0.16 * (1.0 - smoothstep(0.0, 0.06, abs(abs(q.x) - 2.0) - 0.01));        // joints of the paver lanes
			// repairs: rectangles of fresh asphalt with a bitumen seam
			vec2 cell = vec2(5.0, 13.0), id = floor(q / cell), lc = fract(q / cell) * cell - cell * 0.5;
			float r1 = h2(id + 40.0), tar = 0.0;
			if (r1 > 0.72) {
				float b = box(lc - vec2(h2(id + 3.0) - 0.5, h2(id + 5.0) * 6.0 - 3.0), vec2(0.7 + 1.1 * h2(id + 7.0), 1.0 + 2.4 * h2(id + 9.0))) + (we2.a - 0.5) * 0.05;
				float inside = 1.0 - smoothstep(-0.01, 0.01, b);
				s.c = mix(s.c, s.c * mix(vec3(0.50), vec3(0.70), h2(id + 11.0)), inside);
				float seam = thin(abs(b + 0.01), 0.035, max(max(px, py) * 0.8, 0.012));
				s.c = mix(s.c, vec3(0.014), seam * 0.85); tar = seam;
				we.r *= 1.0 - inside; we.g *= 1.0 - inside;
			}
			// tyres: dark stripes where the aircraft touch down, fainter along the middle
			vec2 td = (abs(q) - vec2(1.25, 92.0)) / vec2(0.55, 20.0);
			float zone = exp(-td.y * td.y) + 0.08;
			float lane = exp(-td.x * td.x) + 0.25 * exp(-q.x * q.x / 3.0);
			float streak = textureGrad(macro, vec2(q.x * 0.33, q.y * 0.0065), dx * vec2(0.33, 0.0065), dy * vec2(0.33, 0.0065)).b * 0.7 + textureGrad(macro, vec2(q.x * 0.11 + 0.4, q.y * 0.003), dx * vec2(0.11, 0.003), dy * vec2(0.11, 0.003)).r * 0.5;
			float rubber = clamp(zone * lane * smoothstep(0.42, 0.75, streak) * 1.1, 0.0, 0.85);
			// white lines
			float aa = px, ay = py;
			float cl = (1.0 - smoothstep(-aa, aa, abs(q.x) - 0.12)) * (1.0 - smoothstep(-ay, ay, abs(fract(q.y / 12.0) * 12.0 - 3.3) - 3.3));
			cl = max(cl, 1.0 - smoothstep(-aa, aa, abs(abs(q.x) - 5.6) - 0.08));
			cl = max(cl, (1.0 - smoothstep(-ay, ay, abs(abs(q.y) - 122.0) - 4.0)) * (1.0 - smoothstep(-aa, aa, abs(fract(q.x / 1.4) * 1.4 - 0.35) - 0.35)) * step(abs(q.x), 4.9));
			paint = cl * mix(0.35, 0.95, worn) * (1.0 - 0.55 * smoothstep(60.0, 220.0, dist)) * smoothstep(0.02, 0.35, 1.0 - we.r) * (1.0 - 0.35 * s.h);
			s.c = mix(s.c, ink, paint); s.r = mix(s.r, 0.62, paint);
			s.c = mix(s.c, vec3(0.016, 0.016, 0.017), rubber); s.r = mix(s.r, 0.55, rubber);
			float off_ = 1.0 - smoothstep(45.0, 170.0, dist);
			s.c = mix(s.c, vec3(0.013), we.g * 0.85 * (0.35 + 0.65 * off_)); tar = max(tar, we.g);
			s.r = mix(s.r, 0.72, tar); s.n *= 1.0 - 0.5 * tar;
			spec = mix(0.30, 0.10, tar);
			s.c *= 1.0 - 0.8 * we.r * (1.0 - far); s.ao *= 1.0 - 0.6 * we.r;
			s.c *= 1.0 - 0.28 * we2.b * m2.a;
		}
		if (pad < 0.6) {
			vec2 slab = floor(p / 3.5 + 0.5), lp = (fract(p / 3.5 + 0.5) - 0.5) * 3.5;      // joint lines at 0 of lp +- 1.75
			s = get(concrete_a, concrete_n, p / size_m.w + vec2(h2(slab), h2(slab + 9.0)), size_m.w, dx, dy, 0.0, 0.0, 0.3);
			s.c *= (0.62 + 0.18 * h2(slab + 3.0)) * (0.88 + 0.24 * m3.r) * vec3(1.0, 0.985, 0.95);
			float jd = min(1.75 - abs(lp.x), 1.75 - abs(lp.y)) + (we2.a - 0.5) * 0.012;
			float joint = 1.0 - smoothstep(0.006, 0.013, jd);
			float soil = (1.0 - smoothstep(0.0, 0.16, jd)) * smoothstep(0.35, 0.7, m3.a);
			float crack = we.r * step(0.45, h2(slab + 8.0)) * (1.0 - joint);
			// paint: circle, H, corner marks
			float r = length(p), aa = max(px, py);
			float ring = 1.0 - smoothstep(-aa, aa, abs(r - 2.6) - 0.12);
			float hh = max((1.0 - smoothstep(-aa, aa, abs(abs(p.x) - 0.7) - 0.14)) * step(abs(p.y), 1.25), (1.0 - smoothstep(-aa, aa, abs(p.y) - 0.14)) * step(abs(p.x), 0.7));
			vec2 cp = abs(p) - 6.55;
			float corner = (1.0 - smoothstep(-aa, aa, abs(max(cp.x, cp.y)) - 0.06)) * step(-1.6, min(cp.x, cp.y));
			float ok = mix(0.25, 0.93, worn) * (1.0 - crack) * (1.0 - joint);
			s.c = mix(s.c, vec3(0.62, 0.27, 0.012), max(ring, corner) * ok);
			s.c = mix(s.c, vec3(0.70), hh * ok);
			s.r = mix(s.r, 0.58, max(max(ring, hh), corner) * ok);
			// oil and soot around the middle, dirt in the joints
			float oil = max(we2.b * (1.0 - smoothstep(1.0, 5.5, r)), 0.30 * smoothstep(0.5, 0.9, m3.r) * (1.0 - smoothstep(0.5, 3.0, r)));
			s.c *= mix(vec3(1.0), vec3(0.34, 0.32, 0.30), oil); s.r = mix(s.r, 0.45, oil * 0.8);
			s.c = mix(s.c, vec3(0.07, 0.062, 0.035), soil * 0.7);
			s.c *= (1.0 - 0.85 * joint) * (1.0 - 0.7 * crack); s.ao *= (1.0 - 0.8 * joint) * (1.0 - 0.6 * crack);
		}
		float in_ = 1.0 - smoothstep(-0.04, 0.05, edge);
		m.c = mix(m.c, s.c, in_); m.n = mix(m.n, s.n, in_); m.r = mix(m.r, s.r, in_); m.ao = mix(m.ao, s.ao, in_);
	}
	vec3 nw = normalize((INV_VIEW_MATRIX * vec4(NORMAL, 0.0)).xyz);
	nw = normalize(nw + vec3(m.n.x, 0.0, -m.n.y) * 1.1);
	NORMAL = normalize((VIEW_MATRIX * vec4(nw, 0.0)).xyz);
	ALBEDO = m.c;
	ROUGHNESS = clamp(mix(m.r, 1.0, 0.6 * far), 0.05, 1.0);      // far away the relief is in the roughness
	SPECULAR = spec;
	AO = m.ao;
	AO_LIGHT_AFFECT = 0.3;
}
