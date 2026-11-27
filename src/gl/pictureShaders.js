// Shaders that bring parts of a still picture to life. Each one draws over the picture's own
// <img> and only where its motion map says something may move (that is its alpha), so everything
// else stays the browser's crisp, untouched pixels.
//
// Shared inputs: uImage the picture, uMap its motion map (made by scripts/make_textures.py),
// uTime in seconds, uAspect the picture's height / width, uWind 0 (calm) to 1 (a gust).

const COMMON = /* glsl */ `
#ifdef GL_FRAGMENT_PRECISION_HIGH
precision highp float;
#else
precision mediump float;
#endif
varying vec2 vUv;
uniform sampler2D uImage;
uniform sampler2D uMap;
uniform float uTime;
uniform float uAspect;
uniform float uWind;

float hash(vec2 p) {
  vec3 p3 = fract(vec3(p.xyx) * 0.1031);
  p3 += dot(p3, p3.yzx + 33.33);
  return fract((p3.x + p3.y) * p3.z);
}

float noise(vec2 p) {
  vec2 i = floor(p);
  vec2 f = fract(p);
  vec2 u = f * f * (3.0 - 2.0 * f);
  return mix(mix(hash(i), hash(i + vec2(1.0, 0.0)), u.x),
             mix(hash(i + vec2(0.0, 1.0)), hash(i + vec2(1.0, 1.0)), u.x), u.y);
}

float luma(vec3 c) {
  return dot(c, vec3(0.299, 0.587, 0.114));
}

// how much brighter a point is than its surroundings (small glints, not broad light)
float standout(vec2 uv, float lum, float reach) {
  vec2 o = vec2(reach, reach / uAspect);
  float around = 0.25 * (luma(texture2D(uImage, uv + vec2(o.x, 0.0)).rgb)
                       + luma(texture2D(uImage, uv - vec2(o.x, 0.0)).rgb)
                       + luma(texture2D(uImage, uv + vec2(0.0, o.y)).rgb)
                       + luma(texture2D(uImage, uv - vec2(0.0, o.y)).rgb));
  return lum - around;
}
`

/** The lotus page: its sunlit pond swaying, glinting, with rings spreading from the feather.
 *  Map: r = how freely the water may move. */
export const POND = /* glsl */ `${COMMON}
// a slowly drifting field of small sideways shifts: broad swells, smaller ripples on top
vec2 flow(vec2 p, float t) {
  vec2 a = vec2(noise(p * 2.6 + vec2(t * 0.09, t * 0.05)),
                noise(p * 2.6 + vec2(7.3 - t * 0.06, 2.1 + t * 0.08))) - 0.5;
  vec2 b = vec2(noise(p * 6.5 + vec2(3.7 - t * 0.21, t * 0.15)),
                noise(p * 6.5 + vec2(9.2 + t * 0.17, 4.4 + t * 0.19))) - 0.5;
  vec2 c = vec2(noise(p * 15.0 + vec2(t * 0.42, 1.3 - t * 0.33)),
                noise(p * 15.0 + vec2(5.1 - t * 0.37, t * 0.4))) - 0.5;
  return a + b * 0.55 + c * 0.35;
}

void main() {
  float t = uTime;
  vec2 p = vec2(vUv.x, vUv.y * uAspect);       // square units: 1 = the picture's width
  float w = texture2D(uMap, vUv).r;

  // the water sways gently
  vec2 shift = flow(p, t) * vec2(0.0105, 0.0078);

  // rings spreading slowly from where the feather's quill rests on the water
  vec2 rc = vec2(0.84, 1.573);
  vec2 rd = p - rc;
  float r = length(rd);
  float ring = sin(r * 190.0 - t * 1.6);
  float env = smoothstep(0.025, 0.07, r) * (1.0 - smoothstep(0.11, 0.24, r));
  shift += rd / max(r, 1e-3) * ring * env * 0.0022;

  vec2 uv = clamp(vUv + shift * w, vec2(0.0), vec2(1.0));
  vec3 col = texture2D(uImage, uv).rgb;

  // the golden glints twinkle as the surface moves: only small bright points, never the
  // broad sunbeams
  float lum = luma(col);
  float glint = smoothstep(0.06, 0.25, standout(uv, lum, 0.008)) * smoothstep(0.02, 0.3, col.r - col.b);
  float twinkle = noise(p * 42.0 + vec2(t * 0.8, -t * 0.65));
  col *= 1.0 + glint * (twinkle - 0.42) * 0.9 * w;

  // a faint web of moving light across the water, brighter where the sun falls
  float n1 = noise(p * 9.0 + vec2(t * 0.32, t * 0.2));
  float n2 = noise(p * 11.5 + vec2(4.0 - t * 0.27, t * 0.24));
  float web = 1.0 - smoothstep(0.0, 0.07, abs(n1 - n2));
  col += web * w * (0.025 + 0.07 * lum) * vec3(1.0, 0.84, 0.64);

  // a soft glint on the crests of the rings
  col += pow(max(ring, 0.0), 6.0) * env * w * 0.05 * vec3(1.0, 0.9, 0.75);

  gl_FragColor = vec4(col * w, w); // premultiplied: only the water is drawn
}
`

/** The festivities page at night: flowers swaying in the breeze, the pool rippling under the
 *  moonlight, lotus flowers bobbing on it.
 *  Map: r = the pool, g = flowers and leaves (brighter = freer to move), b = floating lotus. */
export const NIGHT_BREEZE = /* glsl */ `${COMMON}
void main() {
  float t = uTime;
  vec2 p = vec2(vUv.x, vUv.y * uAspect);       // square units: 1 = the picture's width
  vec3 m = texture2D(uMap, vUv).rgb;
  float wind = uWind;

  // --- flowers and leaves in the breeze, blowing from the left: a lean that grows with each
  // gust, and a sway that travels across the picture so neighbouring sprigs move a little out
  // of step, with petals and leaves trembling on top
  float phase = p.x * 5.0 + p.y * 3.0 + noise(p * 3.0) * 2.5;
  float sway = sin(t * 1.3 - phase) * 0.65 + sin(t * 2.2 - phase * 1.6 + 1.3) * 0.3;
  vec2 lean = vec2(1.0, 0.3) * (wind * 0.7 + sway * (0.35 + 0.65 * wind));
  vec2 flutter = vec2(noise(p * 24.0 + vec2(t * 1.7, t * 0.9)),
                      noise(p * 24.0 + vec2(7.0 - t * 1.4, t * 1.2))) - 0.5;
  vec2 shift = m.g * (lean * 0.009 + flutter * 0.0034 * (0.6 + wind));

  // --- the pool: soft rows of ripples that make the moonlight's reflection shimmer; the
  // breeze ruffles it a little more
  float rows = sin(p.y * 330.0 - t * 2.1 + noise(p * vec2(6.0, 24.0) + t * 0.25) * 5.0);
  float drift = noise(p * vec2(5.0, 38.0) + vec2(t * 0.35, -t * 0.22)) - 0.5;
  vec2 ripple = vec2(rows * 0.0014 + drift * 0.0055,
                     (noise(p * vec2(9.0, 46.0) - t * 0.3) - 0.5) * 0.0012);
  shift += m.r * ripple * (0.75 + 0.5 * wind);

  // --- lotus floating on the water, rising and settling with it
  float ph = noise(p * 5.0) * 6.2832;
  shift += m.b * vec2(sin(t * 0.8 + ph) * 0.0011, sin(t * 1.1 + ph) * 0.0016) * (0.8 + 0.4 * wind);

  vec2 uv = clamp(vUv - shift, vec2(0.0), vec2(1.0));
  vec3 col = texture2D(uImage, uv).rgb;

  // the moonlit reflections glint as the pool moves
  float lum = luma(col);
  float glint = smoothstep(0.08, 0.3, standout(uv, lum, 0.006));
  float twinkle = noise(p * vec2(30.0, 60.0) + vec2(t * 0.9, -t * 0.5));
  col *= 1.0 + glint * (twinkle - 0.4) * 0.8 * m.r;

  float a = smoothstep(0.0, 0.06, max(m.r, max(m.g, m.b)));
  gl_FragColor = vec4(col * a, a);           // premultiplied: only the moving parts are drawn
}
`
