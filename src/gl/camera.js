// Camera maths shared by the shader (see skyShader.js) and the tap handling.

export const ZOOM = 2.4 // how far we fly in (scale at mid depth)
export const PAR = 0.42 // how much nearer cloud banks out-grow farther ones while flying
export const OVERSIZE = 1.1 // the resting view shows 1/1.1 of the painting, leaving room to drift

const clamp = (v, lo, hi) => Math.min(hi, Math.max(lo, v))
const lerp = (a, b, k) => a + (b - a) * k

/** Portion of the painting (in uv) visible at rest for a canvas of this aspect ratio. */
export function viewFor(canvasAspect, imgAspect) {
  if (canvasAspect < imgAspect) return [canvasAspect / imgAspect / OVERSIZE, 1 / OVERSIZE]
  return [1 / OVERSIZE, imgAspect / canvasAspect / OVERSIZE]
}

export function scaleFor(depth, zoom, idle = 0) {
  return (1 + idle * (0.6 + depth)) * (1 + (ZOOM - 1) * zoom * (1 + PAR * (depth - 0.5)))
}

/**
 * Turn a tap at screen point p (0..1) into the painting point to fly to,
 * given the current camera. Clamped so the painting always covers the screen.
 */
export function focusForTap(p, cam) {
  const { zoom, focus, view, sway, idle } = cam
  const d = 0.5
  const s = scaleFor(d, zoom, idle)
  const target = [0, 1].map((i) => {
    const center = lerp(0.5, focus[i], zoom)
    return center + (p[i] - 0.5) * (view[i] / s) + sway[i] * (d - 0.25)
  })
  const sFar = scaleFor(0, 1)
  return target.map((v, i) => {
    const room = Math.max(0, 0.5 - view[i] / (2 * sFar) - 0.014)
    return 0.5 + clamp(v - 0.5, -room, room)
  })
}
