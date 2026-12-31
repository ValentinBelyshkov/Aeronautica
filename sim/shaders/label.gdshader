// Ground truth pass: R = instance / 1024, G = class / 64, B = depth / max_depth. Rendered to an HDR viewport.
shader_type spatial;
render_mode unshaded, cull_disabled, fog_disabled, shadows_disabled;
uniform float inst = 0.0;
uniform float cls = 0.0;
uniform float label_max_depth = 1000.0;
varying float depth_m;
void vertex() { depth_m = -(MODELVIEW_MATRIX * vec4(VERTEX, 1.0)).z; }
void fragment() { ALBEDO = vec3(inst / 1024.0, cls / 64.0, clamp(depth_m / label_max_depth, 0.0, 1.0)); }
