// Single blades with painted colours, or scanned plants cut out by the alpha of their picture (scan).
// Vertex colour: r height along the blade, g tone, b dry.
shader_type spatial;
render_mode cull_disabled, diffuse_burley;
uniform vec3 wind = vec3(1.0, 0.0, 0.3);
uniform float sway = 1.0;
uniform float reach = 80.0;            // metres: the grass shrinks to nothing here
uniform float share = 1.0;             // of that distance, by kind
uniform sampler2D leaf_a : source_color, filter_linear_mipmap_anisotropic, repeat_disable;
uniform vec3 grade = vec3(1.0);
uniform bool scan = false;
uniform sampler2D macro : filter_linear_mipmap, repeat_enable;
varying vec4 k;                        // as COLOR, but a = 1 - distance share
varying vec3 tint;
float h2(vec2 p) { uvec2 q = uvec2(ivec2(floor(p * 16.0))) * uvec2(1597334673u, 3812015801u); return float(((q.x ^ q.y) * 1597334673u) >> 8u) / 16777215.0; }
void vertex() {
	vec3 o = MODEL_MATRIX[3].xyz;
	float d = distance(o.xz, MAIN_CAM_INV_VIEW_MATRIX[3].xz);
	float own = h2(o.xz);
	float end = reach * share, size = 1.0 - smoothstep(end * (0.45 + 0.25 * own), end * (0.75 + 0.25 * own), d);
	vec3 w = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	vec4 m = textureLod(macro, o.xz / 97.0, 0.0), g = textureLod(macro, o.xz / 620.0, 0.0);
	k = vec4(COLOR.rgb, COLOR.a);
	float hgt = w.y - o.y;
	w.y = o.y + hgt * size * (0.72 + 0.7 * m.g);
	w.xz = mix(o.xz, w.xz, size);
	// gusts run over the field: a wide front and small ripples behind it
	float along = dot(w.xz, wind.xy), across = dot(w.xz, vec2(-wind.y, wind.x));
	float front = textureLod(macro, vec2(along - TIME * 6.5, across * 0.6) / 64.0, 0.0).r;
	front = smoothstep(0.35, 0.8, front);
	float bend = hgt * hgt * 3.2 * wind.z * sway;
	float rip = sin(TIME * 3.3 - along * 2.1 + own * 4.0) * 0.28 + sin(TIME * 7.1 + own * 30.0) * 0.10;
	w.xz += wind.xy * bend * (0.25 + 1.5 * front + rip * (0.4 + front)) + vec2(-wind.y, wind.x) * bend * rip * 0.35;
	w.y -= bend * front * 0.35;
	VERTEX = transpose(mat3(MODEL_MATRIX)) * (w - o) / dot(MODEL_MATRIX[0].xyz, MODEL_MATRIX[0].xyz);
	tint = mix(vec3(0.82, 0.93, 0.80), vec3(1.18, 1.08, 0.86), g.r) * (0.80 + 0.40 * m.r) * (0.92 + 0.16 * own);
	k.b = max(k.b, step(1.0 - smoothstep(0.52, 0.85, g.g) * 0.55, fract(own * 7.0 + COLOR.g * 3.0)));
}
void fragment() {
	float up = k.r;
	vec3 c;
	if (scan) {
		// small copies of the picture lose thin blades: the limit goes down with the distance
		vec4 t = texture(leaf_a, UV);
		if (t.a < mix(0.45, 0.25, smoothstep(2.0, 28.0, -VERTEX.z))) discard;
		c = mix(t.rgb * grade * tint, vec3(0.085, 0.110, 0.034) * tint * (0.6 + 0.5 * up), 0.15 + 0.6 * smoothstep(5.0, 32.0, -VERTEX.z));      // far tufts melt into the meadow
	} else {
		c = mix(vec3(0.046, 0.062, 0.018), mix(vec3(0.088, 0.116, 0.036), vec3(0.128, 0.146, 0.054), k.g), up);
		c = mix(c, mix(vec3(0.18, 0.145, 0.075), vec3(0.32, 0.27, 0.155), up) * (0.75 + 0.5 * k.g), k.b) * tint;
	}
	ALBEDO = c;
	if (!FRONT_FACING) NORMAL = -NORMAL;
	AO = mix(scan ? 0.6 : 0.35, 1.0, clamp(up * 1.5, 0.0, 1.0));
	AO_LIGHT_AFFECT = 0.5;
	BACKLIGHT = c * vec3(0.95, 1.05, 0.55) * 0.7 * up;
	ROUGHNESS = 0.7;
	SPECULAR = 0.2;
}
