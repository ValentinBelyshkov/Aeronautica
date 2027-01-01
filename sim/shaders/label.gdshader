// Ground truth pass, rendered to an HDR viewport: R = metres along the optical axis (0 = sky), G = class / 64,
// B = code / 2048, where code is the instance of an object or 1024 + class of the scenery.
shader_type spatial;
render_mode unshaded, cull_disabled, fog_disabled, shadows_disabled;
uniform float inst = 0.0;
uniform float cls = 0.0;
// leaves and nets: points where the alpha of the texture is below the threshold belong to what is behind. 0 = solid
uniform sampler2D alpha_tex : filter_linear_mipmap, repeat_disable, hint_default_white;
uniform float alpha_cut = 0.0;
varying float depth_m;
void vertex() { depth_m = -(MODELVIEW_MATRIX * vec4(VERTEX, 1.0)).z; }
void fragment() {
	if (alpha_cut > 0.0 && texture(alpha_tex, UV).a < alpha_cut) discard;
	ALBEDO = vec3(clamp(depth_m, 0.0, 60000.0), cls / 64.0, (inst > 0.5 ? inst : 1024.0 + cls) / 2048.0);
}
