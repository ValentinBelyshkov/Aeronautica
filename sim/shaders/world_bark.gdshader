shader_type spatial;
#include "res://shaders/world_tree.gdshaderinc"
uniform sampler2D tex_a : source_color, filter_linear_mipmap_anisotropic;      // colour, height
uniform sampler2D tex_n : filter_linear_mipmap_anisotropic;      // normal xy, roughness, occlusion
uniform float foot_dark = 0.0;         // old birches are black at the bottom
varying float up_m;
void vertex() {
	vec3 root = MODEL_MATRIX[3].xyz;
	vec3 w = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	tree_pos = root;
	fade = far_share(root, MAIN_CAM_INV_VIEW_MATRIX[3].xyz);
	vec3 o = sway_at(w, root, COLOR, length(w.xz - root.xz), TIME);
	VERTEX += transpose(mat3(MODEL_MATRIX)) * o / dot(MODEL_MATRIX[0].xyz, MODEL_MATRIX[0].xyz);
	if (fade > 0.5) VERTEX = vec3(0.0);            // half way to the far version the wood goes, hidden by the leaves
	up_m = w.y - root.y;
}
void fragment() {
	vec4 a = texture(tex_a, UV), n = texture(tex_n, UV);
	float low = exp(-max(up_m, 0.0) / 0.35);
	vec3 c = a.rgb * (0.85 + 0.3 * hash1(tree_pos.zx));
	c = mix(c, vec3(0.045, 0.04, 0.035) * (0.5 + a.a), foot_dark * smoothstep(0.35, 0.75, exp(-max(up_m, 0.0) / 1.1) + (a.a - 0.5) * 0.7));
	c = mix(c, vec3(0.05, 0.062, 0.022) * (0.6 + a.a), low * 0.7);
	ALBEDO = c * mix(0.75, 1.0, COLOR.b);
	NORMAL_MAP = vec3(n.xy, 1.0);
	ROUGHNESS = n.z;
	SPECULAR = 0.3;
	AO = n.w * COLOR.b * (1.0 - 0.5 * low);
	AO_LIGHT_AFFECT = 0.2;
}
