// Twigs on cards: crown normals with the relief of the leaves, light from behind, wind.
shader_type spatial;
render_mode cull_disabled, diffuse_burley;
#include "res://shaders/world_tree.gdshaderinc"
uniform sampler2D tex_a : source_color, filter_linear_mipmap_anisotropic, repeat_disable;     // colour, alpha
uniform sampler2D tex_n : filter_linear_mipmap, repeat_disable;                 // normal xy, roughness
uniform vec3 tone : source_color = vec3(1.0);
uniform float through = 0.8;
void vertex() {
	vec3 root = MODEL_MATRIX[3].xyz;
	vec3 w = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	tree_pos = root;
	fade = far_share(root, MAIN_CAM_INV_VIEW_MATRIX[3].xyz);
	vec3 o = sway_at(w, root, COLOR, length(w.xz - root.xz), TIME);
	VERTEX += transpose(mat3(MODEL_MATRIX)) * o / dot(MODEL_MATRIX[0].xyz, MODEL_MATRIX[0].xyz);
}
void fragment() {
	vec4 t = texture(tex_a, UV);
	if (cut(tex_a, UV, t.a) < 0.42 || dither(FRAGCOORD.xy) < fade) discard;
	vec3 n = texture(tex_n, UV).xyz;
	vec3 c = t.rgb * tone * own_tone(tree_pos) * (0.88 + 0.24 * COLOR.a);
	float deep = COLOR.b;
	ALBEDO = c * mix(0.62, 1.0, deep);
	AO = mix(0.35, 1.0, deep);
	AO_LIGHT_AFFECT = 0.35;
	NORMAL_MAP = vec3(n.xy, 1.0);
	NORMAL_MAP_DEPTH = 0.8;
	if (!FRONT_FACING) NORMAL = -NORMAL;          // the crown decides where the light comes from, not the side of the card
	BACKLIGHT = c * vec3(0.95, 1.08, 0.55) * through * deep;
	ROUGHNESS = 0.55 + 0.45 * n.z;
	SPECULAR = 0.14;
}
