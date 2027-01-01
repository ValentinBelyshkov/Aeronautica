// Shared by the leaves, the bark, the far trees and their label twins: wind, distance fade, label colour.
// wind: direction east and south, strength 0..1. sway: 0 stops everything (datasets do that).
uniform vec3 wind = vec3(1.0, 0.0, 0.3);
uniform float sway = 1.0;
uniform float near_end = 120.0;        // metres: detailed trees up to here, far trees from here
varying vec3 tree_pos;
varying float fade;
#ifdef LABEL
uniform float cls = 12.0;
varying float depth_m;
vec3 label() { return vec3(clamp(depth_m, 0.0, 60000.0), cls / 64.0, (1024.0 + cls) / 2048.0); }
#endif

float hash1(vec2 p) { uvec2 q = uvec2(ivec2(floor(p * 16.0))) * uvec2(1597334673u, 3812015801u); return float(((q.x ^ q.y) * 1597334673u) >> 8u) / 16777215.0; }

// 0 near .. 1 far; the change takes the last tenth of the way
float far_share(vec3 tree, vec3 eye) { return smoothstep(near_end * 0.88, near_end, distance(tree, eye)); }

// Every tree has its own colour: bluish, yellowish, dark, light. The same for the near and the far version
vec3 own_tone(vec3 tree) {
	float a = hash1(tree.xz), b = hash1(tree.zx + 3.7);
	return mix(vec3(0.84, 0.94, 1.06), vec3(1.24, 1.08, 0.84), a) * mix(0.70, 1.18, b);
}

float dither(vec2 frag) { return fract(52.9829189 * fract(dot(floor(frag), vec2(0.06711056, 0.00583715)))); }

// Slow bend of the whole tree, metres at a point that is h metres above the root
vec2 bend(vec3 root, float h, float t) {
	float s = wind.z * sway;
	float gust = 0.55 + 0.45 * sin(t * 0.7 - dot(root.xz, wind.xy) * 0.045 + sin(t * 0.23 + root.x * 0.01) * 1.7);
	float ph = hash1(root.xz) * 6.283;
	float k = h * h * 0.0016;
	return wind.xy * k * s * (0.8 * gust + 0.35 * sin(t * (1.25 + 0.3 * hash1(root.zx)) + ph)) + vec2(-wind.y, wind.x) * k * s * 0.25 * sin(t * 0.95 + ph * 1.7);
}

// The same plus branches and leaves. c: vertex colour (r flutter, g phase)
vec3 sway_at(vec3 w, vec3 root, vec4 c, float reach, float t) {
	float h = max(w.y - root.y, 0.0);
	float s = wind.z * sway;
	vec2 b = bend(root, h, t);
	float ph = c.g * 6.283 + hash1(root.xz) * 6.283;
	float gust = 0.6 + 0.4 * sin(t * 0.9 - dot(w.xz, wind.xy) * 0.09);
	float limb = reach * 0.035 * s * gust;
	vec3 o = vec3(b.x, 0.0, b.y);
	o.y += limb * sin(t * 1.9 + ph);
	o.xz += wind.xy * limb * 0.7 * sin(t * 1.5 + ph * 1.3);
	float f = c.r * 0.045 * s * gust;
	o += f * vec3(sin(t * 6.1 + ph * 3.0 + w.x * 2.0), sin(t * 7.3 + ph * 5.0 + w.z * 2.0), cos(t * 5.3 + ph * 4.0 + w.y * 2.0));
	return o;
}

// Leaves keep their share of the picture in small mipmaps
float cut(sampler2D tex, vec2 uv, float a) {
	vec2 s = vec2(textureSize(tex, 0));
	vec2 dx = dFdx(uv * s), dy = dFdy(uv * s);
	return a * (1.0 + clamp(0.5 * log2(max(dot(dx, dx), dot(dy, dy)) + 1e-6), 0.0, 5.0) * 0.20);
}
