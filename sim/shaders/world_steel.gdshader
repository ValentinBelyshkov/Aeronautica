// Painted steel out of two PBR sets, paint and rust. Vertex colour: r occlusion, g worn edge, b rust, a dirt. UV in metres, UV2 = markings.
shader_type spatial;
render_mode diffuse_burley;
uniform sampler2D paint_a : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D paint_n : filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D rust_a : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D rust_n : filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D marks : filter_linear_mipmap_anisotropic, repeat_disable;
uniform sampler2D macro : filter_linear_mipmap, repeat_enable;
uniform vec2 size_m = vec2(2.0, 2.0);
uniform vec3 tint : source_color = vec3(0.1, 0.2, 0.35);
uniform float age = 0.5;               // 0 new .. 1 old
uniform float metal = 0.0;             // 1: bare galvanised instead of paint
uniform float seed = 0.0;
uniform float number = 0.0;            // row of the number on the door
uniform float stripes = 0.0;           // colour change along z: windsock pole
uniform sampler2D dust : source_color, filter_linear_mipmap, repeat_enable, hint_default_white;
varying vec3 lp;
varying float up_n;
void vertex() { lp = VERTEX; up_n = NORMAL.y; }
void fragment() {
	vec2 uv = UV + seed * vec2(3.7, 1.9);
	vec4 a = texture(paint_a, uv / size_m.x), n = texture(paint_n, uv / size_m.x);
	vec4 m = texture(macro, uv / vec2(3.1, 3.1)), w = texture(macro, vec2(uv.x / 1.3, uv.y / 9.0));
	vec3 base = tint;
	if (stripes > 0.0) base = mix(vec3(0.72), tint, step(0.5, fract(lp.y / stripes)));
	vec3 c = base * mix(a.rgb * 1.25, vec3(1.0), 0.25);
	c = mix(c, vec3(dot(c, vec3(0.3, 0.5, 0.2))) + 0.05, age * 0.18 * m.r);                  // faded
	float mark = 0.0;
	if (UV2.x > 0.0) {
		vec2 u = UV2;
		if (u.x > 0.0 && u.x < 1.0 && u.y > 0.0 && u.y < 1.0) {
			if (u.x > 0.51 && u.y < 0.49) { if (u.y > 0.125) u.y = 0.999; else u.y += number * 0.1172; }
			mark = texture(marks, u).r;
		}
	}
	c = mix(c, vec3(0.74, 0.74, 0.71), mark * smoothstep(0.30, 0.55, m.b * 0.6 + a.a * 0.3 + 0.28 - age * 0.10));
	float rough = clamp(n.z + 0.12 * (1.0 - age), 0.15, 1.0);
	float me = 0.0;
	if (metal > 0.5) { c = vec3(0.50, 0.51, 0.52) * (0.65 + 0.5 * a.r) * (0.8 + 0.4 * m.b); me = 0.75; rough = 0.42 + 0.25 * m.r; }
	// rust where the paint is thin: edges, the bottom, dents; runs down in streaks
	float r = COLOR.b * 0.85 + COLOR.g * 0.20 * m.b + 0.34 * (m.g - 0.5) + 0.38 * (w.b - 0.5) + (age - 0.5) * 0.55 - 0.16;
	r = smoothstep(0.34, 0.50, r + 0.22 * (a.a - 0.5) + 0.16 * (m.b - 0.5));
	if (r > 0.004) {
		vec4 ra = texture(rust_a, uv / size_m.y), rn = texture(rust_n, uv / size_m.y);
		float halo = smoothstep(0.0, 0.5, r);
		c = mix(c, c * vec3(0.72, 0.52, 0.38), halo * 0.8);
		float t = smoothstep(0.35, 0.8, r + (ra.a - 0.5) * 0.4);
		c = mix(c, ra.rgb, t); rough = mix(rough, rn.z, t); n.xy = mix(n.xy, rn.xy, t); me *= 1.0 - t;
	}
	float run = smoothstep(0.52, 0.85, w.b * 0.7 + w.r * 0.4) * (0.25 + 0.75 * COLOR.b) * age;
	c = mix(c, c * vec3(0.62, 0.45, 0.34), run * 0.6);
	float d = clamp(COLOR.a * (0.35 + 0.9 * m.r) * (0.35 + age) + max(up_n, 0.0) * 0.35 * m.g, 0.0, 0.85);
	c = mix(c, vec3(0.135, 0.110, 0.078), d * 0.62); rough = mix(rough, 0.95, d * 0.7); me *= 1.0 - d * 0.6;
	ALBEDO = c;
	NORMAL_MAP = vec3(n.xy, 1.0);
	NORMAL_MAP_DEPTH = 1.0;
	ROUGHNESS = rough; METALLIC = me; SPECULAR = 0.5;
	AO = COLOR.r * n.w; AO_LIGHT_AFFECT = 0.45;
}
