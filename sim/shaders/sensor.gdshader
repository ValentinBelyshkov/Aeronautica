// Camera imperfections over the finished picture: motion blur, defocus, white balance, vignette, noise.
// Blur is symmetric around the middle of the exposure, so the labels stay in the centre of the smear.
shader_type canvas_item;
render_mode unshaded, blend_disabled;
uniform sampler2D scr : hint_screen_texture, repeat_disable, filter_linear;
uniform float noise_amp = 0.02;
uniform float vignette = 0.25;
uniform vec3 balance = vec3(1.0);
uniform vec2 motion = vec2(0.0);          // length of the smear, pixels
uniform float defocus = 0.0;              // radius, pixels
uniform float seed = 0.0;
float h3(vec3 p) { p = fract(p * 0.1031); p += dot(p, p.zyx + 31.32); return fract((p.x + p.y) * p.z); }
vec3 lin(vec3 c) { return c * c * (c * 0.305306 + 0.682171) + c * 0.012523; }
void fragment() {
	vec3 c = vec3(0.0);
	if (length(motion) + defocus > 0.05) {
		for (int i = 0; i < 32; i++) {
			float k = (float(i) + 0.5) / 32.0, a = float(i) * 2.39996;
			vec2 o = motion * (fract(float(i) * 0.61803) - 0.5) + vec2(cos(a), sin(a)) * sqrt(k) * defocus;
			c += lin(texture(scr, SCREEN_UV + o * SCREEN_PIXEL_SIZE).rgb) / 32.0;
		}
	} else c = lin(texture(scr, SCREEN_UV).rgb);
	vec2 q = SCREEN_UV - 0.5;
	c *= balance * (1.0 - vignette * dot(q, q) * 2.0);
	c = max(1.055 * pow(max(c, vec3(0.0)), vec3(0.416667)) - 0.055, vec3(0.0));
	vec3 n = vec3(h3(vec3(FRAGCOORD.xy, seed)), h3(vec3(FRAGCOORD.xy, seed + 7.0)), h3(vec3(FRAGCOORD.xy, seed + 13.0))) - 0.5;
	COLOR = vec4(c + n * noise_amp * (0.35 + sqrt(c)), 1.0);
}
