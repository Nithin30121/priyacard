import { useEffect, useRef } from 'react'
import { FRAME_GAP } from './frameGap'
import { trackSize } from './trackSize'

// Soft pink petals drifting down: each sways from side to side, turns and tumbles as it falls
// (its width shrinking and growing as it flips over), carried a little to one side by the breeze.
// Nearer petals are larger, faster and a little out of focus; farther ones small and slow.
// The same fall, in other colours, brings lilac wisteria petals down on the venue page.

export const COLORS = [
  // [base, middle, tip]: the pinks of the card's own blossoms, pale enough to show on its sky
  ['#ec6f9c', '#ffbfd3', '#ffffff'],
  ['#e45e92', '#ffadc8', '#fff4f8'],
  ['#f28bb0', '#ffd0df', '#ffffff'],
]
// the fine edge that keeps a pale petal readable against the sky, and the deeper shade of its far
// side
const PINK_TINT = { edge: 'rgba(196, 58, 112, 0.45)', back: 'rgba(120, 30, 70, 0.18)' }

// the wisteria's lilacs, for the venue page's purple sky
export const WISTERIA = {
  colors: [
    ['#7d5cc0', '#b497e6', '#e6d9fb'],
    ['#9474d0', '#c4abef', '#f0e8ff'],
    ['#a776cc', '#d3b2ee', '#f6ebff'],
  ],
  tint: { edge: 'rgba(92, 52, 150, 0.45)', back: 'rgba(60, 30, 110, 0.18)' },
}

// one petal drawn into a small canvas: a rounded teardrop with a little notch at its tip
export function petalSprite(colors, blur, back, tint = PINK_TINT) {
  const S = 96
  const c = document.createElement('canvas')
  c.width = c.height = S
  const g = c.getContext('2d')
  g.translate(S / 2, S / 2)
  if (blur) g.filter = `blur(${blur}px)`
  const r = S * 0.36
  g.beginPath()
  g.moveTo(0, r)                                               // base
  g.bezierCurveTo(r * 0.95, r * 0.45, r * 0.85, -r * 0.75, r * 0.18, -r * 0.92)
  g.quadraticCurveTo(0, -r * 0.72, -r * 0.18, -r * 0.92)      // the notch
  g.bezierCurveTo(-r * 0.85, -r * 0.75, -r * 0.95, r * 0.45, 0, r)
  const grad = g.createLinearGradient(0, r, 0, -r)
  grad.addColorStop(0, colors[0])
  grad.addColorStop(0.45, colors[1])
  grad.addColorStop(1, colors[2])
  g.fillStyle = grad
  g.fill()
  // a fine edge (rose on the pink petals), so a pale petal still reads against the sky
  g.lineWidth = S * 0.025
  g.strokeStyle = tint.edge
  g.stroke()
  // the far side of a petal is a touch deeper; a soft sheen on the near side
  if (back) {
    g.globalCompositeOperation = 'source-atop'
    g.fillStyle = tint.back
    g.fillRect(-S, -S, 2 * S, 2 * S)
  } else {
    g.globalCompositeOperation = 'source-atop'
    const sheen = g.createRadialGradient(-r * 0.25, -r * 0.1, 0, -r * 0.25, -r * 0.1, r * 0.8)
    sheen.addColorStop(0, 'rgba(255,255,255,0.35)')
    sheen.addColorStop(1, 'rgba(255,255,255,0)')
    g.fillStyle = sheen
    g.fillRect(-S, -S, 2 * S, 2 * S)
  }
  return c
}

// where along the top petals start, as shares of the width: anywhere, or above the flowers they
// fall from (one of these spans, chosen at random)
const EVERYWHERE = [[0, 1]]

function makePetal(w, h, scatter, looks, scale, from) {
  const depth = Math.random() // 0 far … 1 near
  const [x0, x1] = from[Math.floor(Math.random() * from.length)]
  return {
    depth,
    x: (x0 + Math.random() * (x1 - x0)) * w,
    y: scatter ? Math.random() * h * 1.1 - h * 0.1 : -30 - Math.random() * h * 0.3,
    size: (14 + Math.pow(depth, 1.5) * 26) * scale,  // css px
    fall: 26 + depth * 46,                           // px per second
    swayAmp: 14 + Math.random() * 26,
    swayRate: 0.5 + Math.random() * 0.7,
    swayPhase: Math.random() * Math.PI * 2,
    spin: (Math.random() - 0.5) * 1.6,               // radians per second
    angle: Math.random() * Math.PI * 2,
    flipRate: 1.2 + Math.random() * 2.2,
    flipPhase: Math.random() * Math.PI * 2,
    look: Math.floor(Math.random() * looks),
    alpha: 0.75 + Math.random() * 0.25 - depth * 0.15,
  }
}

/**
 * A full-size canvas of falling petals, laid over a page. Petals fall only while `active`
 * (and the tab is visible); they fade in when they start. `palette` gives their colours (the pink
 * blossoms' by default, or WISTERIA), `scale` their size, and `from` the spans of the top they
 * start from.
 */
export default function PetalFall({
  active,
  count = 26,
  breeze = 14,
  palette = null,
  scale = 1,
  from = EVERYWHERE,
  className,
}) {
  const canvasRef = useRef(null)
  const stateRef = useRef(null)
  // its size on the page, kept up to date (so drawing a frame never has to measure the page)
  const sizeRef = useRef(null)
  useEffect(() => trackSize(canvasRef.current, sizeRef), [])

  useEffect(() => {
    const canvas = canvasRef.current
    const ctx = canvas.getContext('2d')
    const colors = palette ? palette.colors : COLORS
    const tint = palette ? palette.tint : PINK_TINT
    const sprites = colors.map((c) => ({
      front: petalSprite(c, 0, false, tint),
      back: petalSprite(c, 0, true, tint),
      soft: petalSprite(c, 3, false, tint), // nearest petals, out of focus
    }))
    stateRef.current = { ctx, sprites, petals: null, w: 0, h: 0, dpr: 1 }
    return () => {
      stateRef.current = null
    }
  }, [palette])

  useEffect(() => {
    const st = stateRef.current
    const canvas = canvasRef.current
    if (!active || !st || !canvas) return
    let raf = 0
    let last = 0
    let shown = 0 // the whole layer fades in
    const spawn = (w, h, scatter) => makePetal(w, h, scatter, st.sprites.length, scale, from)

    const resize = () => {
      const dpr = Math.min(window.devicePixelRatio || 1, 2)
      const { width: w, height: h } = sizeRef.current
      if (w !== st.w || h !== st.h || dpr !== st.dpr) {
        st.w = w
        st.h = h
        st.dpr = dpr
        canvas.width = Math.round(w * dpr)
        canvas.height = Math.round(h * dpr)
        if (!st.petals) st.petals = Array.from({ length: count }, () => spawn(w, h, true))
      }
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
      shown = Math.min(1, shown + dt / 1.6)
      const { ctx, sprites, w, h, dpr } = st
      ctx.setTransform(1, 0, 0, 1, 0, 0)
      ctx.clearRect(0, 0, canvas.width, canvas.height)
      const t = now / 1000
      for (const p of st.petals) {
        p.y += p.fall * dt
        p.x += breeze * (0.4 + p.depth) * dt
        p.angle += p.spin * dt
        if (p.y > h + 40 || p.x > w + 60) Object.assign(p, spawn(w, h, false))
        const sway = Math.sin(t * p.swayRate + p.swayPhase) * p.swayAmp
        const flip = Math.cos(t * p.flipRate + p.flipPhase)        // turning over
        const s = sprites[p.look]
        const img = p.depth > 0.82 ? s.soft : flip < 0 ? s.back : s.front
        const size = p.size * dpr
        const cos = Math.cos(p.angle)
        const sin = Math.sin(p.angle)
        const sx = Math.max(0.28, Math.abs(flip)) * size / 96
        const sy = (0.85 + 0.15 * Math.abs(Math.sin(t * p.flipRate * 0.5 + p.flipPhase))) * size / 96
        ctx.setTransform(cos * sx, sin * sx, -sin * sy, cos * sy, (p.x + sway) * dpr, p.y * dpr)
        ctx.globalAlpha = p.alpha * shown
        ctx.drawImage(img, -48, -48)
      }
    }
    raf = requestAnimationFrame(frame)
    return () => cancelAnimationFrame(raf)
  }, [active, count, breeze, scale, from])

  return <canvas ref={canvasRef} className={className} aria-hidden="true" />
}
