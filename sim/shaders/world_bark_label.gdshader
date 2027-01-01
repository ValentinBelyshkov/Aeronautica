shader_type spatial;
render_mode unshaded, fog_disabled, shadows_disabled;
#define LABEL
#include "res://shaders/world_tree.gdshaderinc"
void vertex() {
	vec3 root = MODEL_MATRIX[3].xyz;
	vec3 w = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	tree_pos = root;
	fade = far_share(root, MAIN_CAM_INV_VIEW_MATRIX[3].xyz);
	vec3 o = sway_at(w, root, COLOR, length(w.xz - root.xz), TIME);
	VERTEX += transpose(mat3(MODEL_MATRIX)) * o / dot(MODEL_MATRIX[0].xyz, MODEL_MATRIX[0].xyz);
	if (fade > 0.5) VERTEX = vec3(0.0);            // half way to the far version the wood goes, hidden by the leaves
	depth_m = -(MODELVIEW_MATRIX * vec4(VERTEX, 1.0)).z;
}
void fragment() { ALBEDO = label(); }
