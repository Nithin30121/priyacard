// One full-screen pass that turns the still painting into a living, flyable sky.

export const VERTEX = /* glsl */ `
attribute vec2 aPos;
void main() { gl_Position = vec4(aPos, 0.0, 1.0); }
`

// ZOOM and PAR must match src/gl/camera.js, FIELD_RANGE must match src/gl/cloudField.js
export const FRAGMENT = /* glsl */ `
precision highp float;

uniform sampler2D uSky;     // the painting
uniform sampler2D uColor;   // blurred painting colour
uniform sampler2D uDepth;   // r = depth map (1 = near), g = lit cloud edges
uniform sampler2D uNoise;   // tileable fbm: r large, g medium, b fine
uniform sampler2D uField;   // per-cloud motion: rg = dx, ba = dy (16-bit, nearest)
uniform sampler2D uCloud;   // per-cloud: r = light, g = depth, b = mist veil
uniform vec2  uFieldSize;   // field grid size in cells

uniform vec2  uRes;         // drawing-buffer size in px
uniform vec2  uView;        // size of the painting visible at rest, in uv
uniform vec2  uFocus;       // camera target, painting uv
uniform vec2  uSway;        // lateral camera drift, uv
uniform float uZoom;        // 0 = full sky, 1 = arrived at the cloud
uniform float uSpeed;       // |dZoom/dt|, for motion blur
uniform float uIdle;        // tiny idle dolly
uniform float uTime;        // seconds
uniform float uMotion;      // 0 when the viewer prefers reduced motion
uniform float uImgAspect;   // painting width / height
uniform float uPortal;      // 0..1 the glide through a cloud to the invitation

const float ZOOM = 2.4;
const float PAR  = 0.42;
const float PI   = 3.14159265;
const vec2  WIND = vec2(1.0, -0.3);            // to the right and slightly up, like the cloud rows
const vec2  SUN  = vec2(0.015, 0.0);           // sun haze in the painting (top-left), uv
const vec2  SUN_DIR = vec2(-0.78, -0.62);      // towards the sun on screen (y down)
const float FIELD_RANGE = 0.07;

vec3 nz(vec2 q)        { return texture2D(uNoise, q).rgb; }
// Each cloud sits at its own distance; a little of the fine depth map keeps its relief.
float depthAt(vec2 t)  { return mix(texture2D(uCloud, t).g, texture2D(uDepth, t).r, 0.3); }
vec3 skyAt(vec2 t)     { return texture2D(uSky, clamp(t, vec2(0.0015), vec2(0.9985))).rgb; }
vec2 iso(vec2 t)       { return t * vec2(uImgAspect, 1.0); }

// Camera scale for a surface at depth d: nearer surfaces grow faster as we fly in.
// Gliding into the cloud: it gently opens out past the screen edges, nearer layers a little
// faster than farther ones (softer still when the viewer prefers reduced motion).
float scaleFor(float d) {
  float rush = uPortal * uPortal * 3.0 * (1.0 + 0.6 * (d - 0.5)) * mix(0.4, 1.0, uMotion);
  return (1.0 + uIdle * (0.6 + d)) * (1.0 + (ZOOM - 1.0) * uZoom * (1.0 + PAR * (d - 0.5))) * (1.0 + rush);
}

vec2 project(vec2 p, vec2 center, float d) {
  return center + (p - 0.5) * uView / scaleFor(d) + uSway * (d - 0.25);
}

float softLightCh(float a, float b) {
  return b < 0.5 ? 2.0 * a * b + a * a * (1.0 - 2.0 * b)
                 : 2.0 * a * (1.0 - b) + sqrt(a) * (2.0 * b - 1.0);
}
vec3 softLight(vec3 a, float b) { return vec3(softLightCh(a.r, b), softLightCh(a.g, b), softLightCh(a.b, b)); }
vec3 screenBlend(vec3 a, vec3 b) { return 1.0 - (1.0 - a) * (1.0 - b); }
float hash(vec2 p) { return fract(sin(dot(p, vec2(12.9898, 78.233))) * 43758.5453); }

// Where this cloud has moved to: 16-bit displacement, filtered by hand for smooth motion.
vec2 decodeField(vec4 c) {
  return (vec2(c.r * 0.99610894 + c.g * 0.00389105, c.b * 0.99610894 + c.a * 0.00389105) - 0.5) * 2.0 * FIELD_RANGE;
}
vec2 fieldAt(vec2 t) {
  vec2 g = t * uFieldSize - 0.5;
  vec2 i0 = floor(g);
  vec2 f = g - i0;
  vec2 inv = 1.0 / uFieldSize;
  vec2 a = decodeField(texture2D(uField, (i0 + vec2(0.5, 0.5)) * inv));
  vec2 b = decodeField(texture2D(uField, (i0 + vec2(1.5, 0.5)) * inv));
  vec2 c = decodeField(texture2D(uField, (i0 + vec2(0.5, 1.5)) * inv));
  vec2 e = decodeField(texture2D(uField, (i0 + vec2(1.5, 1.5)) * inv));
  return mix(mix(a, b, f.x), mix(c, e, f.x), f.y);
}

float mistDensity(vec2 q) {
  return nz(q * 0.32).r * 0.7 + nz(q * 0.8 + 0.21).g * 0.3;
}

void main() {
  vec2 p = vec2(gl_FragCoord.x / uRes.x, 1.0 - gl_FragCoord.y / uRes.y);
  float aspect = uRes.x / uRes.y;
  vec2 center = mix(vec2(0.5), uFocus, uZoom);
  float tm = uTime * uMotion;

  // ---- 2.5D camera: find the painted point this pixel sees, taking its depth into account
  float d = 0.5;
  vec2 t = project(p, center, d);
  d = depthAt(t); t = project(p, center, d);
  d = depthAt(t); t = project(p, center, d);
  d = depthAt(t); t = project(p, center, d);

  // ---- every cloud lives its own life: own drift, bob, breathing, tilt (see cloudField.js)
  vec4 cloud = texture2D(uCloud, t);
  vec2 ts = t - fieldAt(t);

  // its edges churn and billow; its sunlit, cauliflower rims more than its shadowed body
  float rim = texture2D(uDepth, ts).g;
  vec2 q = iso(ts);
  vec2 warp = vec2(nz(q * 1.2 - WIND * tm * 0.008).r,
                   nz(q * 1.2 + vec2(0.41, 0.73) - WIND * tm * 0.007).r) - 0.5;
  warp += (nz(q * 2.8 + vec2(0.17, 0.29) - WIND * tm * 0.012).gr - 0.5) * 0.5;
  vec2 tw = ts + warp * vec2(0.015 / uImgAspect, 0.015) * mix(0.55, 1.35, rim) * uMotion;
  vec3 col = skyAt(tw);

  // sunlight wanders across the clouds one at a time
  float light = (cloud.r * 255.0 - 128.0) / 500.0;
  col *= 1.0 + light;
  col = mix(col, col * vec3(1.05, 0.99, 0.92), clamp(light * 12.0, 0.0, 1.0) * 0.6);

  // ---- a gentle softening while we move (never a smear)
  if (uSpeed > 0.02) {
    vec2 streak = (p - 0.5) * uView / scaleFor(d) * min(uSpeed, 1.5) * 0.03 * (1.0 + 0.6 * uPortal);
    vec3 acc = col;
    for (int i = 1; i <= 8; i++) acc += skyAt(tw - streak * float(i) / 8.0);
    col = acc / 9.0;
  }

  // ---- fine cloud texture that resolves as we get close
  float zz = uZoom * uZoom;
  if (zz > 0.002) {
    vec2 dq = iso(tw);
    float fine = nz(dq * 3.2 - WIND * tm * 0.004).b * 0.65 + nz(dq * 7.5 + 0.3).g * 0.35;
    col = softLight(col, 0.5 + (fine - 0.5) * 0.42 * zz);
  }

  // ---- aerial perspective: farther clouds sit in a little more haze
  vec3 base = texture2D(uColor, t).rgb;
  col = mix(col, base * 1.06 + vec3(0.02, 0.0, 0.035), (1.0 - d) * 0.14);

  // ---- intro: each cloud emerges from the mist in its own time
  col = mix(col, mix(base, vec3(1.0, 0.9, 0.9), 0.55), cloud.b * 0.85);

  // ---- veils of mist between us and the clouds; we fly through them when zooming
  // max(): sin(PI) is a hair below zero in float maths, and pow() of a negative is NaN
  float bell = pow(max(sin(PI * clamp(uZoom, 0.0, 1.0)), 0.0), 1.3);
  // gliding in, the veils drift slowly past us, each layer at its own pace
  float travel = uZoom * 0.9 + uPortal * 1.2 + tm * 0.002;
  vec2 sp = (p - 0.5) * vec2(aspect, 1.0);
  vec2 pan = (center - 0.5) * vec2(uImgAspect, 1.0) * 1.3;
  for (int i = 0; i < 3; i++) {
    float fi = float(i);
    float cyc = fi / 3.0 + 0.2 - travel;
    float D = fract(cyc);                       // 0 = at the camera, 1 = far away
    float dist = 0.12 + D * 1.1;
    float fade = smoothstep(0.0, 0.22, D) * (1.0 - smoothstep(0.7, 1.0, D));
    vec2 fq = sp * dist * 1.6 + pan + vec2(0.37, 0.59) * (fi + floor(cyc) * 3.0) - WIND * tm * 0.012;
    float n  = mistDensity(fq);
    float nl = mistDensity(fq + SUN_DIR * 0.08);
    float thick = max(bell, uPortal * 0.9);
    float thr = mix(0.58, 0.36, thick);
    float dens = smoothstep(thr, thr + 0.32, n);
    float lit = clamp(0.55 + (n - nl) * 3.5, 0.0, 1.0);   // brighter on the side facing the sun
    vec3 shade = mix(base, vec3(0.9, 0.76, 0.9), 0.4);
    vec3 glow = vec3(1.0, 0.91, 0.87);
    col = mix(col, mix(shade, glow, lit * 0.8), dens * fade * mix(0.16, 0.7, thick));
  }
  // inside the cloud everything turns to soft, bright diffuse light
  col = mix(col, mix(base, vec3(1.0, 0.9, 0.9), 0.6), bell * 0.38);

  // ---- sunlight from the upper left, with slow shafts
  vec2 sunP = (SUN - center - uSway * -0.25) / uView * scaleFor(0.0) + 0.5;
  vec2 dv = (p - sunP) * vec2(aspect, 1.0);
  float r = length(dv);
  float sunGlow = exp(-r * r * 4.5) * 0.28 + exp(-r * 7.0) * 0.08;
  float shafts = nz(vec2(atan(dv.y, dv.x) * 0.9, tm * 0.005)).g;
  shafts = smoothstep(0.5, 0.82, shafts) * exp(-r * 1.5) * smoothstep(0.03, 0.3, r) * 0.16;
  float catchLight = mix(0.5, 1.0, smoothstep(0.35, 0.75, dot(col, vec3(0.333))));
  col = screenBlend(col, vec3(1.0, 0.9, 0.78) * (sunGlow + shafts * catchLight) * mix(1.0, 0.55, uZoom));

  vec2 rel = (p - 0.5) * vec2(aspect, 1.0);
  float rr = length(rel);

  // ---- grade: soft violet vignette, deep-blue base, fine grain against banding
  float vig = smoothstep(1.1, 0.25, length((p - vec2(0.5, 0.44)) * vec2(1.0, 0.92)));
  col *= mix(vec3(0.8, 0.72, 0.94), vec3(1.0), vig);
  col = mix(col, col * vec3(0.82, 0.8, 1.1), smoothstep(0.62, 1.0, p.y) * 0.35);

  // ---- inside the cloud: the screen slowly fills with soft white, pink and lavender mist
  // (the invitation scene starts under exactly this mist, see .portal-mist)
  float whiteout = smoothstep(0.32, 0.95, uPortal);
  if (whiteout > 0.0) {
    float swirl = nz(rel * 0.8 + vec2(uTime * 0.05, -uTime * 0.03)).r - 0.5;
    vec3 mist = mix(vec3(1.0, 0.973, 0.98), vec3(0.98, 0.86, 0.914), smoothstep(0.05, 0.5, rr));
    mist = mix(mist, vec3(0.882, 0.804, 0.949), smoothstep(0.35, 0.85, rr));
    mist *= 1.0 + swirl * 0.06;
    col = mix(col, mist, whiteout);
  }
  col += (hash(gl_FragCoord.xy + fract(uTime * 7.0) * 91.0) - 0.5) * (2.5 / 255.0);

  gl_FragColor = vec4(col, 1.0);
}
`
