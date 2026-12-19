import { useEffect, useRef } from 'react'
import { FRAME_GAP } from './frameGap'
import { trackSize } from './trackSize'

// Tiny specks of golden light drifting up through the ceremony page's arch, around the couple:
// each one rises slowly from low in the picture, swaying a little, twinkling as it goes, and
// fades away before it reaches the wording. Some are nearer (larger, softer), most far and fine.
// (Another page can give its own `config`, as the invitation does for the lotus.)

const CEREMONY = {
  most: 34, // specks at once
  first: 10, // already rising when the page arrives
  born: { u: [0.1, 0.9], v: [0.58, 0.94] }, // where they appear (fractions of the picture)
  rise: [0.018, 0.042], // picture heights per second
  life: [5, 9], // seconds
  size: [0.004, 0.0095], // a speck's glow radius, as a fraction of the picture's width
  sway: [0.004, 0.014], // how far each sways to and fro (fractions of the picture's width)
  gone: [0.32, 0.46], // fading out as they rise between these heights (clear of the wording)
}
const ASPECT = 2000 / 1125 // the picture's height / width
const GOLDS = ['255, 220, 150', '255, 238, 196', '255, 200, 128']

const rand = (a, b) => a + Math.random() * (b - a)

function makeSpeck(cfg, aged) {
  const life = rand(...cfg.life)
  const near = Math.random() < 0.18
  return {
    u: rand(...cfg.born.u),
    v: rand(...cfg.born.v),
    age: aged ? rand(0, life * 0.7) : 0,
    life,
    rise: rand(...cfg.rise) * (near ? 1.35 : 1),
    size: rand(...cfg.size) * (near ? 1.8 : 1),
    bright: near ? rand(0.35, 0.55) : rand(0.55, 1),
    sway: rand(...cfg.sway),
    swayRate: rand(0.5, 1.1),
    swayPhase: rand(0, Math.PI * 2),
    twinkleRate: rand(2.2, 4.5),
    twinklePhase: rand(0, Math.PI * 2),
    look: Math.floor(Math.random() * GOLDS.length),
  }
}

function glowSprite(rgb) {
  const S = 64
  const c = document.createElement('canvas')
  c.width = c.height = S
  const g = c.getContext('2d')
  const grad = g.createRadialGradient(S / 2, S / 2, 0, S / 2, S / 2, S / 2)
  grad.addColorStop(0, `rgba(255, 252, 240, 1)`)
  grad.addColorStop(0.18, `rgba(${rgb}, 0.85)`)
  grad.addColorStop(0.45, `rgba(${rgb}, 0.25)`)
  grad.addColorStop(1, `rgba(${rgb}, 0)`)
  g.fillStyle = grad
  g.fillRect(0, 0, S, S)
  return c
}

const smooth = (a, b, x) => {
  const k = Math.min(1, Math.max(0, (x - a) / (b - a)))
  return k * k * (3 - 2 * k)
}

/**
 * A canvas filling a page's picture frame (the picture is centred in it, as large as it fits)
 * where golden specks rise while `active`. Give it a "screen" blend: it only adds light.
 * `config` (optional, the same object from render to render): where they rise and how, as
 * CEREMONY above; the ceremony page's own unless given.
 */
export default function RisingSparkles({ active, className, config = CEREMONY }) {
  const canvasRef = useRef(null)
  const stateRef = useRef(null)
  // its size on the page, kept up to date (so drawing a frame never has to measure the page)
  const sizeRef = useRef(null)
  useEffect(() => trackSize(canvasRef.current, sizeRef), [])

  useEffect(() => {
    const ctx = canvasRef.current.getContext('2d')
    stateRef.current = { ctx, sprites: GOLDS.map(glowSprite), specks: [], w: 0, h: 0, dpr: 1 }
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
    const cfg = config
    if (!st.specks.length) for (let i = 0; i < cfg.first; i++) st.specks.push(makeSpeck(cfg, true))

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
      const { ctx, sprites, w, h, dpr } = st

      // a steady stream: on average as many born as fade away
      const born = (cfg.most / ((cfg.life[0] + cfg.life[1]) / 2)) * dt
      if (st.specks.length < cfg.most && Math.random() < born) st.specks.push(makeSpeck(cfg, false))

      ctx.setTransform(1, 0, 0, 1, 0, 0)
      ctx.clearRect(0, 0, canvas.width, canvas.height)
      ctx.globalCompositeOperation = 'lighter'
      // the picture, centred in the page as large as it fits (as the page lays it out)
      const aw = Math.min(w, h / ASPECT)
      const ax = (w - aw) / 2
      const ay = (h - aw * ASPECT) / 2
      for (const p of st.specks) {
        p.age += dt
        const v = p.v - p.rise * p.age
        const u = p.u + Math.sin(t * p.swayRate + p.swayPhase) * p.sway
        const fade = smooth(0, 1.2, p.age) * smooth(p.life, p.life - 2, p.age) * smooth(cfg.gone[0], cfg.gone[1], v)
        const twinkle = 0.6 + 0.4 * Math.sin(t * p.twinkleRate + p.twinklePhase)
        const alpha = p.bright * fade * twinkle
        if (alpha <= 0.01) continue
        const r = p.size * aw * dpr
        ctx.globalAlpha = alpha
        ctx.drawImage(sprites[p.look], (ax + u * aw) * dpr - r, (ay + v * aw * ASPECT) * dpr - r, r * 2, r * 2)
      }
      ctx.globalAlpha = 1
      st.specks = st.specks.filter((p) => p.age < p.life && p.v - p.rise * p.age > cfg.gone[0])
    }
    raf = requestAnimationFrame(frame)
    return () => cancelAnimationFrame(raf)
  }, [active, config])

  return <canvas ref={canvasRef} className={className} aria-hidden="true" />
}
