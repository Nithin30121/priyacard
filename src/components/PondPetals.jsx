import { useEffect, useRef } from 'react'
import { FRAME_GAP } from './frameGap'
import { trackSize } from './trackSize'
import { COLORS, petalSprite } from './PetalFall.jsx'

// Petals coming down onto the lotus pond, seen from above: each one drifts down on the breeze,
// tumbling and out of focus while it is still near us, shrinking and sharpening as it falls
// away towards the water, its shadow gathering beneath it. It settles on the surface with a ring
// spreading out from it (`onLand`), floats there a while, slowly drifting, and fades away.

// open water where a petal may come down (fractions of the picture): clear of the wording, the
// lily pads, the feather, the stones and the petals already painted on the pond, and a little in
// from the picture's edges (a petal drifts on the water before it fades)
const SPOTS = [
  [0.528, 0.104], [0.578, 0.174], [0.836, 0.079], [0.442, 0.154], [0.477, 0.06], [0.869, 0.03],
  [0.877, 0.13], [0.391, 0.041], [0.902, 0.722], [0.889, 0.444], [0.89, 0.612], [0.865, 0.559],
  [0.856, 0.354], [0.873, 0.232], [0.872, 0.672], [0.852, 0.295], [0.135, 0.686], [0.174, 0.606],
  [0.878, 0.815], [0.765, 0.813], [0.849, 0.867], [0.711, 0.77],
]

const FALL = [3.4, 4.4] // seconds from first sight to touching the water
const AFLOAT = [10, 14] // seconds on the water before it has faded away
const EVERY = [3.6, 6.4] // seconds between petals
const FIRST = 1.2 // seconds before the first one
const MOST = 6 // petals at once
const SIZE = 0.044 // a petal on the water, as a fraction of the picture's width
const HIGH = 0.64 // how high a petal starts, as a fraction of our own height above the water
const LANDING = 0.75 // how strong a ring a petal makes (a touch makes 1)
const PETAL = 69 // a petal's length in its sprite's pixels
const ASPECT = 2000 / 1125 // the picture's height / width

const rand = (a, b) => a + Math.random() * (b - a)

function makePetal(taken) {
  let spot = SPOTS[Math.floor(Math.random() * SPOTS.length)]
  for (let i = 0; i < 8; i++) {
    // never on top of a petal still there
    if (taken.every(([u, v]) => Math.hypot(u - spot[0], (v - spot[1]) * 1.78) > 0.12)) break
    spot = SPOTS[Math.floor(Math.random() * SPOTS.length)]
  }
  return {
    u: spot[0],
    v: spot[1],
    age: 0,
    fall: rand(...FALL),
    afloat: rand(...AFLOAT),
    look: Math.floor(Math.random() * COLORS.length),
    size: SIZE * rand(0.85, 1.15),
    // carried in on the breeze from the left (in picture widths)
    fromX: -rand(0.08, 0.15),
    fromY: rand(-0.06, 0.03),
    sway: rand(0.01, 0.02),
    swayRate: rand(1.4, 2.2),
    swayPhase: rand(0, Math.PI * 2),
    angle: rand(0, Math.PI * 2),
    spin: rand(-1.2, 1.2), // radians per second, easing to nothing as it lands
    flipRate: rand(2, 3.4),
    flipPhase: rand(0, Math.PI * 2),
    // drifting on the water (picture widths and radians per second)
    driftX: rand(0.0015, 0.004),
    driftY: rand(-0.002, 0.003),
    turn: rand(-0.08, 0.08),
    landed: false,
  }
}

function shadowSprite() {
  const S = 64
  const c = document.createElement('canvas')
  c.width = c.height = S
  const g = c.getContext('2d')
  const grad = g.createRadialGradient(S / 2, S / 2, 0, S / 2, S / 2, S / 2)
  grad.addColorStop(0, 'rgba(28, 4, 38, 0.9)')
  grad.addColorStop(1, 'rgba(28, 4, 38, 0)')
  g.fillStyle = grad
  g.fillRect(0, 0, S, S)
  return c
}

/**
 * A canvas filling the lotus page's picture frame (the picture is centred in it, as large as it
 * fits) where petals come down onto the water while `active`. `onLand(u, v, strength)` is called as each one
 * touches the water, at its place on the picture (fractions of its width and height).
 */
export default function PondPetals({ active, onLand, className }) {
  const canvasRef = useRef(null)
  const stateRef = useRef(null)
  // its size on the page, kept up to date (so drawing a frame never has to measure the page)
  const sizeRef = useRef(null)
  useEffect(() => trackSize(canvasRef.current, sizeRef), [])
  const onLandRef = useRef(onLand)

  useEffect(() => {
    onLandRef.current = onLand
  })

  useEffect(() => {
    const ctx = canvasRef.current.getContext('2d')
    const sprites = COLORS.map((c) => ({ front: petalSprite(c, 0, false), soft: petalSprite(c, 3, false) }))
    stateRef.current = { ctx, sprites, shadow: shadowSprite(), petals: [], next: FIRST, w: 0, h: 0, dpr: 1 }
    return () => {
      stateRef.current = null
    }
  }, [])

  useEffect(() => {
    const st = stateRef.current
    const canvas = canvasRef.current
    if (!active || !st || !canvas) return
    let raf = 0
    let last = 0

    const resize = () => {
      const dpr = Math.min(window.devicePixelRatio || 1, 2)
      const { width: w, height: h } = sizeRef.current
      if (w !== st.w || h !== st.h || dpr !== st.dpr) {
        st.w = w
        st.h = h
        st.dpr = dpr
        canvas.width = Math.round(w * dpr)
        canvas.height = Math.round(h * dpr)
      }
    }

    const draw = (img, x, y, angle, sx, sy, alpha) => {
      const { ctx } = st
      const cos = Math.cos(angle)
      const sin = Math.sin(angle)
      ctx.setTransform(cos * sx, sin * sx, -sin * sy, cos * sy, x, y)
      ctx.globalAlpha = alpha
      ctx.drawImage(img, -img.width / 2, -img.height / 2)
    }

    const frame = (now) => {
      raf = requestAnimationFrame(frame)
      if (document.hidden) {
        last = 0
        return
      }
      if (last && now - last < FRAME_GAP) return
      resize()
      const dt = last ? Math.min((now - last) / 1000, 0.05) : 0
      last = now
      const t = now / 1000
      const { ctx, sprites, shadow, w, h, dpr } = st

      st.next -= dt
      if (st.next <= 0) {
        if (st.petals.length < MOST) st.petals.push(makePetal(st.petals.map((p) => [p.u, p.v])))
        st.next = rand(...EVERY)
      }

      ctx.setTransform(1, 0, 0, 1, 0, 0)
      ctx.clearRect(0, 0, canvas.width, canvas.height)
      // the picture, centred in the page as large as it fits (as the page lays it out); petals
      // may drift in from beyond it
      const aw = Math.min(w, h / ASPECT)
      const ax = (w - aw) / 2
      const ay = (h - aw * ASPECT) / 2
      const px = aw * dpr // one picture width, in canvas pixels
      const X = (x) => (ax + x * aw) * dpr // picture widths from its left / top edge, in canvas pixels
      const Y = (y) => (ay + y * aw) * dpr
      for (const p of st.petals) {
        p.age += dt
        const s = sprites[p.look]
        const length = p.size * px

        if (p.age < p.fall) {
          // coming down: far above the water it is large, blurred and tumbling
          const k = p.age / p.fall
          const height = HIGH * (1 - k)
          const near = 1 / (1 - height) // how much larger it looks for being nearer
          const e = k * (2 - k)
          const x = p.u + p.fromX * (1 - e) + Math.sin(t * p.swayRate + p.swayPhase) * p.sway * (1 - k)
          const y = p.v * ASPECT + p.fromY * (1 - e)
          const angle = p.angle + p.spin * p.fall * (k - (k * k) / 2)
          const tumble = Math.pow(1 - k, 0.7) * 0.55 * (0.5 + 0.5 * Math.cos(t * p.flipRate + p.flipPhase))
          const alpha = Math.min(1, p.age / 0.6)
          // its shadow on the water, gathering beneath it as it comes down (the sun is up to
          // the right)
          const sh = (length * 1.25) / shadow.width
          draw(shadow, X(p.u - 0.05 * height), Y(p.v * ASPECT + 0.06 * height), 0, sh, sh * 0.8, 0.28 * k * k * alpha)
          const sc = (length * near) / PETAL
          const soft = Math.min(1, Math.max(0, (near - 1.3) / 0.9))
          if (soft > 0) draw(s.soft, X(x), Y(y), angle, sc * (1 - tumble), sc, alpha * soft)
          if (soft < 1) draw(s.front, X(x), Y(y), angle, sc * (1 - tumble), sc, alpha * (1 - soft))
        } else {
          if (!p.landed) {
            p.landed = true
            p.angle += (p.spin * p.fall) / 2
            onLandRef.current?.(p.u, p.v, LANDING)
          }
          // afloat: drifting slowly, turning a little, rising and settling with the water
          const a = p.age - p.fall
          const x = p.u + p.driftX * a
          const y = p.v * ASPECT + p.driftY * a
          const bob = 1 + 0.025 * Math.sin(a * 1.6)
          const fade = Math.min(1, Math.max(0, (p.afloat - a) / 3))
          const sc = (length * bob) / PETAL
          draw(s.front, X(x), Y(y), p.angle + p.turn * a, sc, sc, fade * fade * (3 - 2 * fade))
        }
      }
      st.petals = st.petals.filter((p) => p.age < p.fall + p.afloat)
    }
    raf = requestAnimationFrame(frame)
    return () => cancelAnimationFrame(raf)
  }, [active])

  return <canvas ref={canvasRef} className={className} aria-hidden="true" />
}
