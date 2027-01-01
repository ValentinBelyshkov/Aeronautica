// A tree far away: one card that mixes the three nearest of 64 photographs (octahedral impostor), lit by its normals.
shader_type spatial;
render_mode cull_disabled, diffuse_burley;
#include "res://shaders/world_tree.gdshaderinc"
uniform sampler2D tex_a : source_color, filter_linear_mipmap, repeat_disable;
uniform sampler2D tex_n : filter_linear_mipmap, repeat_disable;
uniform vec3 tone : source_color = vec3(1.0);
uniform float through = 0.8;
uniform float dim = 0.8;               // the shade twigs throw on each other, the near version gets it from the shadow map
varying mat3 to_view;
uniform float slim = 1.0;               // width of the card: narrow trees need no wide empty one
uniform vec4 ball = vec4(0.0, 5.0, 0.0, 5.0);          // centre and radius of the tree
const float N = 8.0;
varying flat vec2 f0;
varying flat vec2 f1;
varying flat vec2 f2;
varying flat vec3 mixw;
varying vec2 uv0;
varying vec2 uv1;
varying vec2 uv2;
vec3 dir_of(vec2 g) {                  // the same map as Foliage.view_dir
	vec2 e = g / (N - 1.0) * 2.0 - 1.0;
	vec2 p = vec2(e.x + e.y, e.x - e.y) * 0.5;
	return normalize(vec3(p.x, 1.0 - abs(p.x) - abs(p.y), p.y));
}
vec2 grid_of(vec3 d) {
	d.y = max(d.y, 0.0);
	vec2 p = d.xz / (abs(d.x) + abs(d.y) + abs(d.z));
	return (vec2(p.x + p.y, p.x - p.y) * 0.5 + 0.5) * (N - 1.0);
}
void frame_axes(vec3 d, out vec3 x, out vec3 y) {
	x = abs(d.y) > 0.999 ? vec3(1.0, 0.0, 0.0) : normalize(cross(vec3(0.0, 1.0, 0.0), d));
	y = cross(d, x);
}
vec2 on_frame(vec3 p, vec3 v, vec3 d) {      // where the line of sight through p meets the plane of the picture
	vec3 x, y;
	frame_axes(d, x, y);
	vec3 q = p - v * (dot(p, d) / max(dot(v, d), 0.2));
	return vec2(dot(q, x), -dot(q, y)) / ball.w * 0.5 + 0.5;
}
void vertex() {
	vec3 root = MODEL_MATRIX[3].xyz;
	tree_pos = root;
	vec3 eye = MAIN_CAM_INV_VIEW_MATRIX[3].xyz;
	fade = far_share(root, eye);
	mat3 m = mat3(MODEL_MATRIX);
	vec3 sq = vec3(dot(m[0], m[0]), dot(m[1], m[1]), dot(m[2], m[2]));
	bool ortho = PROJECTION_MATRIX[3][3] > 0.5;
	vec3 wc = root + m * ball.xyz;
	vec3 to_eye = ortho ? INV_VIEW_MATRIX[2].xyz : INV_VIEW_MATRIX[3].xyz - wc;
	vec3 v = normalize(transpose(m) * to_eye / sq);         // in the axes of the tree
	vec3 x, y;
	frame_axes(v, x, y);
	vec2 k = (UV * 2.0 - 1.0) * vec2(slim, 1.0);
	vec3 p = (x * k.x - y * k.y) * ball.w;
	vec3 vp = ortho ? v : normalize(transpose(m) * (INV_VIEW_MATRIX[3].xyz - wc) / sq - p);
	vec2 g = clamp(grid_of(v), vec2(0.0), vec2(N - 1.001));
	vec2 c = floor(g), f = g - c;
	f0 = c;
	f1 = c + vec2(1.0, 1.0);
	f2 = c + (f.x > f.y ? vec2(1.0, 0.0) : vec2(0.0, 1.0));
	mixw = vec3(1.0 - max(f.x, f.y), min(f.x, f.y), abs(f.x - f.y));
	uv0 = on_frame(p, vp, dir_of(f0));
	uv1 = on_frame(p, vp, dir_of(f1));
	uv2 = on_frame(p, vp, dir_of(f2));
	VERTEX = ball.xyz + p;
	if (ortho) VERTEX -= v * ball.w * 0.35;        // the shadow starts behind the tree, or it would fall on the card itself
	vec2 b = bend(root, max((m * VERTEX).y, 0.0), TIME);
	VERTEX += transpose(m) * vec3(b.x, 0.0, b.y) / sq;
	if (fade <= 0.0) VERTEX = vec3(0.0) / 0.0;       // the detailed tree is there

	to_view = mat3(VIEW_MATRIX) * mat3(normalize(m[0]), normalize(m[1]), normalize(m[2]));
}
vec2 cell(vec2 f, vec2 uv) { return (f + clamp(uv, 0.006, 0.994)) / N; }
void fragment() {
	vec2 a0 = cell(f0, uv0), a1 = cell(f1, uv1), a2 = cell(f2, uv2);
	vec4 t = texture(tex_a, a0) * mixw.x + texture(tex_a, a1) * mixw.y + texture(tex_a, a2) * mixw.z;
	if (cut(tex_a, a0, t.a) < 0.36 || dither(FRAGCOORD.xy) >= fade) discard;
	vec3 n = texture(tex_n, a0).xyz * mixw.x + texture(tex_n, a1).xyz * mixw.y + texture(tex_n, a2).xyz * mixw.z;
	vec3 c = t.rgb * tone * own_tone(tree_pos) * dim;
	ALBEDO = c;
	NORMAL = normalize(to_view * (n * 2.0 - 1.0));
	float lum = dot(t.rgb, vec3(0.33));
	AO = clamp(0.45 + lum * 12.0, 0.0, 1.0);
	AO_LIGHT_AFFECT = 0.25;
	BACKLIGHT = c * vec3(0.95, 1.08, 0.55) * through * 0.7;
	ROUGHNESS = 0.85;
	SPECULAR = 0.12;
}
