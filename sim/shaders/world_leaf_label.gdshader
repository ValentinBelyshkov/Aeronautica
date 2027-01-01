// Twin of world_leaf.gdshader for the label camera: same wind, same holes. Output as in label.gdshader.
shader_type spatial;
render_mode unshaded, cull_disabled, fog_disabled, shadows_disabled;
#define LABEL
#include "res://shaders/world_tree.gdshaderinc"
uniform sampler2D tex_a : filter_linear_mipmap_anisotropic, repeat_disable;
void vertex() {
	vec3 root = MODEL_MATRIX[3].xyz;
	vec3 w = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	tree_pos = root;
	fade = far_share(root, MAIN_CAM_INV_VIEW_MATRIX[3].xyz);
	vec3 o = sway_at(w, root, COLOR, length(w.xz - root.xz), TIME);
	VERTEX += transpose(mat3(MODEL_MATRIX)) * o / dot(MODEL_MATRIX[0].xyz, MODEL_MATRIX[0].xyz);
	depth_m = -(MODELVIEW_MATRIX * vec4(VERTEX, 1.0)).z;
}
void fragment() {
	if (cut(tex_a, UV, texture(tex_a, UV).a) < 0.42 || dither(FRAGCOORD.xy) < fade) discard;
	ALBEDO = label();
}
