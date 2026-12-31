// What bad radio does to the picture. digital = 0: snow, lost colour, torn lines, ghost. digital = 1: blocks and smears.
shader_type canvas_item;
uniform sampler2D screen : hint_screen_texture, filter_linear;
uniform float q = 1.0;             // 1 clean, 0 nothing
uniform float digital = 0.0;
uniform float ghost = 0.0;
uniform float tick = 0.0;
float h1(float n) { return fract(sin(n) * 43758.5453); }
float h2(vec2 p) { return fract(sin(dot(p, vec2(12.9898, 78.233))) * 43758.5453); }
void fragment() {
	vec2 uv = SCREEN_UV;
	float bad = 1.0 - q;
	vec3 c;
	float t = floor(tick * 30.0);
	if (digital < 0.5) {
		float line = floor(uv.y * 480.0);
		float roll = smoothstep(0.80, 1.0, bad);
		uv.y = fract(uv.y + roll * tick * 0.35);
		float tear = step(1.0 - bad * bad * 0.5, h2(vec2(floor(uv.y * 34.0), t)));
		uv.x += tear * (h2(vec2(line, t)) - 0.5) * 0.12 * bad + (h2(vec2(line, t + 7.0)) - 0.5) * 0.010 * bad * bad + sin(uv.y * 9.0 + tick * 3.0) * 0.006 * roll;
		float soft = mix(0.0006, 0.0022, bad);
		vec3 a = texture(screen, uv).rgb;
		vec3 l = texture(screen, uv - vec2(soft * 1.5, 0.0)).rgb;
		vec3 r = texture(screen, uv + vec2(soft * 1.5, 0.0)).rgb;
		c = vec3(r.r, a.g, l.b) * 0.5 + (l + a + r) / 6.0;
		c = mix(c, c + (texture(screen, uv + vec2(0.022, 0.0)).rgb - 0.35) * 0.45, ghost);
		float y = dot(c, vec3(0.3, 0.59, 0.11));
		c = mix(c, vec3(y), smoothstep(0.35, 0.75, bad));
		float n = h2(floor(SCREEN_UV * vec2(720.0, 480.0)) + t * 1.7);
		float streak = step(1.0 - bad * 0.10, h2(vec2(line, t + 3.0))) * step(h2(vec2(line, t)), fract(SCREEN_UV.x + h1(t + line)));
		c = mix(c, vec3(n), clamp(bad * bad * 0.95 + 0.02, 0.0, 1.0));
		c += streak * 0.55 * bad;
		c *= 0.94 + 0.06 * sin(SCREEN_UV.y * 480.0 * 3.14159);
	} else {
		vec2 blocks = vec2(64.0, 36.0);
		vec2 b = floor(uv * blocks);
		float t8 = floor(tick * 8.0);
		float grp = h2(floor(b / vec2(6.0, 2.0)) + t8);
		float one = h2(b + t8 * 3.1);
		float hit = step(grp * 0.6 + one * 0.4, bad * bad * 1.25);
		vec2 shift = (vec2(h2(b + t8), h2(b + t8 + 5.0)) - 0.5) * 0.16;
		vec2 big = (floor(uv * blocks * mix(8.0, 1.0, smoothstep(0.3, 0.9, bad))) + 0.5) / (blocks * mix(8.0, 1.0, smoothstep(0.3, 0.9, bad)));
		c = texture(screen, mix(uv, big, step(0.25, bad))).rgb;
		vec3 w = texture(screen, (b + 0.5) / blocks + shift).rgb;
		w = mix(w, vec3(0.1, 0.75, 0.25) * dot(w, vec3(0.6)), step(0.93, one));
		c = mix(c, w, hit);
	}
	float dead = step(q, 0.004) * digital;
	COLOR = vec4(mix(c, vec3(0.015, 0.018, 0.022), dead), 1.0);
}
