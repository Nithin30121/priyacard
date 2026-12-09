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
// ripples started by a touch: xy = where (square units), z = when (seconds, as uTime), w = how
// strong (0 = none)
uniform vec4 uRipples[6];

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

/** The lotus page: its sunlit pond swaying, glinting, with rings spreading from the feather and
 *  the lily pads, lotus flowers and the feather itself bobbing on it.
 *  Map: r = how freely the water may move, g = something floating (and the water right around
 *  it, which moves with it), b = that piece's own timing (1 = the feather). */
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
  vec3 m = texture2D(uMap, vUv).rgb;
  float w = m.r;
  float fl = m.g;

  // the lily pads and lotus flowers bob on the water, each in its own time: drifting a little
  // to and fro as the pond moves under them, rising and settling (catching a little more of
  // the sun as they rise)
  float ph = m.b * 6.2832;
  float rise = sin(t * 0.83 + ph * 1.7);
  vec2 bob = vec2(sin(t * 0.47 + ph) * 0.0068 + rise * 0.0014,
                  (cos(t * 0.39 + ph * 1.3) * 0.006 - rise * 0.0016) / uAspect);

  // the peacock feather, long and light, rocks slowly about its middle as the water lifts and
  // lets it down, drifting a little to and fro
  if (m.b > 0.99) {
    vec2 mid = vec2(0.536, 1.473);
    float tilt = sin(t * 0.41 + 0.8) * 0.011 + sin(t * 0.67 + 2.1) * 0.004;
    rise = sin(t * 0.58 + 0.4);
    vec2 d = (p - mid) / (1.0 + rise * 0.005);
    vec2 src = mid + vec2(cos(tilt) * d.x + sin(tilt) * d.y, cos(tilt) * d.y - sin(tilt) * d.x)
              + vec2(sin(t * 0.33 + 1.0) * 0.0032, cos(t * 0.27 + 2.4) * 0.0028);
    bob = vec2(src.x - p.x, (src.y - p.y) / uAspect);
  }

  // the water sways gently
  vec2 shift = flow(p, t) * vec2(0.0105, 0.0078);

  // rings spreading slowly from where the feather's quill rests on the water
  vec2 rc = vec2(0.84, 1.573);
  vec2 rd = p - rc;
  float r = length(rd);
  float ring = sin(r * 190.0 - t * 1.6);
  float env = smoothstep(0.025, 0.07, r) * (1.0 - smoothstep(0.11, 0.24, r));
  shift += rd / max(r, 1e-3) * ring * env * 0.0022;

  // rings spreading from wherever the water was touched, fading as they widen
  float crest = 0.0;
  float trough = 0.0;
  for (int i = 0; i < 6; i++) {
    vec4 rp = uRipples[i];
    if (rp.w <= 0.0) continue;
    float age = t - rp.z;
    if (age < 0.0 || age > 4.0) continue;
    vec2 dv = p - rp.xy;
    float dist = length(dv);
    float x = dist - age * 0.16;                   // the ring front widens steadily
    float band = exp(-x * x / 0.0024) * (1.0 - age / 4.0) * (1.0 - age / 4.0) * rp.w;
    float wave = sin(x * 150.0) * band;
    shift += dv / max(dist, 1e-3) * wave * 0.009;
    crest += max(wave, 0.0);
    trough += max(-wave, 0.0);
  }

  vec2 uv = clamp(vUv + mix(shift * w, bob, fl), vec2(0.0), vec2(1.0));
  vec3 col = texture2D(uImage, uv).rgb;
  col *= 1.0 + rise * 0.045 * fl * (1.0 - w);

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
  // and on the touch ripples' crests
  col += crest * w * 0.22 * vec3(1.0, 0.9, 0.78);
  col *= 1.0 - trough * w * 0.1;

  float a = max(w, fl);
  gl_FragColor = vec4(col * a, a); // premultiplied: only the water and what floats on it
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

  // --- flowers and leaves in the breeze, blowing from the left. Each spray moves as one piece,
  // never wobbling within itself: a lean that grows with each gust and a slow, even sway that
  // passes across the vines as a long, gentle wave, the tips moving most (the map's g)
  float phase = dot(p, vec2(2.6, 1.6));
  float sway = sin(t * 1.15 - phase) * 0.72 + sin(t * 0.62 - phase * 0.5 + 1.3) * 0.28;
  vec2 lean = vec2(1.0, 0.22) * (wind * 0.75 + sway * (0.4 + 0.6 * wind));
  vec2 shift = m.g * lean * 0.0088;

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

/** The invitation's breeze: its flowers swaying (just as NIGHT_BREEZE's) and Radha's dupatta,
 *  its sheer loose end lifting and rippling, light sliding over its folds.
 *  Map: g = how freely each flower and leaf may sway, r = the dupatta's fabric, b = how freely
 *  each part of it may move (most at its loose end, none where it lies on her shoulder and arm). */
export const INVITATION_BREEZE = /* glsl */ `${COMMON}
void main() {
  float t = uTime;
  vec2 p = vec2(vUv.x, vUv.y * uAspect);       // square units: 1 = the picture's width
  vec3 m = texture2D(uMap, vUv).rgb;
  float wind = uWind;

  // --- flowers and leaves in the breeze, blowing from the left (as NIGHT_BREEZE)
  float phase = dot(p, vec2(2.6, 1.6));
  float sway = sin(t * 1.15 - phase) * 0.72 + sin(t * 0.62 - phase * 0.5 + 1.3) * 0.28;
  vec2 lean = vec2(1.0, 0.22) * (wind * 0.75 + sway * (0.4 + 0.6 * wind));
  vec2 shift = m.g * lean * 0.0088;

  // --- the dupatta: soft folds running down it, away from her shoulder, the cloth rising and
  // falling across them as they pass, and the whole loose end lifting a little to the right as
  // the breeze swells and settling again (in square units, then into the picture's own)
  vec2 down = vec2(0.5, 0.866);
  vec2 across = vec2(down.y, -down.x);
  float fold = dot(p, down) * 95.0 - t * 1.7 + noise(p * 9.0 + t * 0.2) * 2.0;
  float swell = sin(t * 0.55 + 0.7) * 0.6 + sin(t * 0.93 + 2.0) * 0.4;
  vec2 cloth = across * sin(fold) * 0.0024 * (0.7 + 0.3 * noise(p * 7.0 - t * 0.3))
             + vec2(0.8, -0.35) * (swell * (0.45 + 0.55 * wind) + wind * 0.4) * 0.0045;
  shift += m.b * vec2(cloth.x, cloth.y / uAspect);

  vec2 uv = clamp(vUv - shift, vec2(0.0), vec2(1.0));
  vec3 col = texture2D(uImage, uv).rgb;

  // light sliding slowly down the fabric's folds as they move
  float sheen = sin(dot(p, down) * 38.0 - t * 1.1 + noise(p * 6.0 - t * 0.15) * 2.5);
  col *= 1.0 + m.r * (smoothstep(0.3, 1.0, sheen) * 0.07 - 0.015);

  float a = smoothstep(0.0, 0.06, max(m.r, max(m.g, m.b)));
  gl_FragColor = vec4(col * a, a);           // premultiplied: only the moving parts are drawn
}
`

/** The venue page's waterfall: the sheet pouring from the pavilion's lip, the thin cascades from
 *  under the lily pads, and the white water where they meet the pond.
 *  Map: r = falling water, g = the white water at its foot, b = how far the falling water slides
 *  (none at the lip, so the stone above is never drawn down into it). */
export const WATERFALL = /* glsl */ `${COMMON}
// now and then, in a few places, a point of light flashes and fades (p in cells, t in seconds)
float twinkle(vec2 p, float t) {
  vec2 cell = floor(p);
  float h = hash(cell);
  vec2 at = vec2(hash(cell + 7.13), hash(cell + 3.71)) - 0.5;
  float d = length(fract(p) - 0.5 - at * 0.5);
  float beat = fract(t * (0.3 + 0.35 * h) + h * 11.0);
  float flash = smoothstep(0.0, 0.06, beat) * (1.0 - smoothstep(0.06, 0.32, beat));
  float point = smoothstep(0.13, 0.0, d) + 0.35 * smoothstep(0.38, 0.0, d);
  return flash * point * step(0.62, hash(cell + 1.37));
}

void main() {
  vec4 m = texture2D(uMap, vUv);
  float fall = m.r;
  float foam = m.g;
  float a = max(fall, foam);
  if (a < 0.004) {
    gl_FragColor = vec4(0.0);
    return;
  }
  vec2 sq = vec2(vUv.x, vUv.y * uAspect); // square units: 1 = the width of the falls

  // the water itself pouring down: two copies of it, half a beat apart, each sliding a little way
  // down while it fades in and out, so the water streams on and never jumps back; each strand
  // a little out of step with its neighbours, so the whole sheet never pulses as one
  float t = uTime * 1.7 + noise(vec2(vUv.x * 22.0, 3.7)) * 2.0;
  float p1 = fract(t);
  float p2 = fract(t + 0.5);
  float w1 = 1.0 - abs(2.0 * p1 - 1.0);
  float reach = 0.12 * m.b;
  vec3 c1 = texture2D(uImage, vUv - vec2(0.0, (p1 - 0.5) * reach)).rgb;
  vec3 c2 = texture2D(uImage, vUv - vec2(0.0, (p2 - 0.5) * reach)).rgb;
  vec3 col = mix(c2, c1, w1);
  float lum = luma(col);

  // light running quickly down the bright strands
  float run = noise(vec2(sq.x * 64.0, sq.y * 9.0 - uTime * 6.0)) * 0.6
            + noise(vec2(sq.x * 38.0 + 7.0, sq.y * 5.0 - uTime * 4.2)) * 0.4;
  col += vec3(0.95, 0.98, 1.0) * smoothstep(0.58, 0.9, run) * smoothstep(0.42, 0.85, lum) * 0.2 * fall;

  // the white water at its foot, churning
  float churn = noise(vec2(sq.x * 46.0 + uTime * 0.6, sq.y * 28.0 - uTime * 1.6))
              * noise(vec2(sq.x * 30.0 - uTime * 0.5, sq.y * 18.0 + uTime * 1.1));
  col += vec3(1.0) * smoothstep(0.2, 0.55, churn) * smoothstep(0.35, 0.75, lum) * 0.22 * foam;

  // and a soft white sparkle here and there on it
  float glint = twinkle(sq * 24.0, uTime) + twinkle(sq * 34.0 + 17.0, uTime * 1.2);
  col += vec3(1.0, 0.99, 0.96) * glint * smoothstep(0.45, 0.85, lum) * 0.85;

  a = smoothstep(0.0, 0.08, a);
  gl_FragColor = vec4(min(col, 1.0) * a, a); // premultiplied: only the water is drawn
}
`
