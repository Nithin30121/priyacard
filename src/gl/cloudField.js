// Gives every cloud in the painting a life of its own.
//
// clouds.json (made by scripts/make_textures.py) splits the painting into ~20 clouds.
// Each cloud gets its own drift, bob, breathing, tilt and changing light. Every frame
// those per-cloud motions are blended into a smooth displacement field (soft edges
// between clouds, rigid inside a cloud) that the shader uses to warp the painting.

import cloudMap from '../assets/clouds.json'

/** Largest displacement the field can encode, in uv (must match the shader). */
export const FIELD_RANGE = 0.07

const TAU = Math.PI * 2
const MAX_PER_CELL = 4 // a cell is shared by at most this many clouds
const SOFTNESS = 3.6 // blur of cloud boundaries, in grid cells (~35 px of painting)

function seeded(seed) {
  let s = seed % 2147483647
  return () => {
    s = (s * 16807) % 2147483647
    return (s - 1) / 2147483646
  }
}

const smooth = (x) => {
  const t = Math.min(1, Math.max(0, x))
  return t * t * (3 - 2 * t)
}

/** Soft, normalised membership of each grid cell in each cloud (sparse: up to 4 clouds per cell). */
function memberships(w, h, labels, n) {
  const cells = w * h
  const lab = new Uint8Array(cells)
  for (let i = 0; i < cells; i++) lab[i] = labels.charCodeAt(i) - 65

  const r = Math.ceil(SOFTNESS * 2.5)
  const kern = new Float32Array(2 * r + 1)
  let ks = 0
  for (let i = -r; i <= r; i++) ks += kern[i + r] = Math.exp(-(i * i) / (2 * SOFTNESS * SOFTNESS))
  for (let i = 0; i < kern.length; i++) kern[i] /= ks

  const idx = new Uint8Array(cells * MAX_PER_CELL)
  const wts = new Float32Array(cells * MAX_PER_CELL)

  for (let k = 0; k < n; k++) {
    // bounding box of this cloud, padded by the blur radius
    let x0 = w, y0 = h, x1 = -1, y1 = -1
    for (let y = 0; y < h; y++) {
      for (let x = 0; x < w; x++) {
        if (lab[y * w + x] !== k) continue
        if (x < x0) x0 = x
        if (x > x1) x1 = x
        if (y < y0) y0 = y
        if (y > y1) y1 = y
      }
    }
    if (x1 < 0) continue
    x0 = Math.max(0, x0 - r); y0 = Math.max(0, y0 - r)
    x1 = Math.min(w - 1, x1 + r); y1 = Math.min(h - 1, y1 + r)
    const bw = x1 - x0 + 1
    const bh = y1 - y0 + 1

    // separable gaussian blur of the cloud's mask (edges clamp)
    const tmp = new Float32Array(bw * bh)
    for (let y = 0; y < bh; y++) {
      for (let x = 0; x < bw; x++) {
        let acc = 0
        for (let i = -r; i <= r; i++) {
          const sx = Math.min(w - 1, Math.max(0, x0 + x + i))
          if (lab[(y0 + y) * w + sx] === k) acc += kern[i + r]
        }
        tmp[y * bw + x] = acc
      }
    }
    for (let y = 0; y < bh; y++) {
      for (let x = 0; x < bw; x++) {
        let acc = 0
        for (let i = -r; i <= r; i++) {
          const sy = Math.min(bh - 1, Math.max(0, y + i))
          acc += tmp[sy * bw + x] * kern[i + r]
        }
        if (acc < 0.004) continue
        // keep the strongest MAX_PER_CELL clouds per cell
        const base = ((y0 + y) * w + (x0 + x)) * MAX_PER_CELL
        let slot = -1
        let weakest = Infinity
        for (let j = 0; j < MAX_PER_CELL; j++) {
          if (wts[base + j] === 0) { slot = j; break }
          if (wts[base + j] < weakest) { weakest = wts[base + j]; slot = j }
        }
        if (wts[base + slot] === 0 || acc > weakest) {
          idx[base + slot] = k
          wts[base + slot] = acc
        }
      }
    }
  }

  for (let i = 0; i < cells; i++) {
    let s = 0
    for (let j = 0; j < MAX_PER_CELL; j++) s += wts[i * MAX_PER_CELL + j]
    if (s > 0) for (let j = 0; j < MAX_PER_CELL; j++) wts[i * MAX_PER_CELL + j] /= s
  }
  return { idx, wts }
}

export function createCloudField(imgW, imgH) {
  const { w, h, labels, clouds } = cloudMap
  const n = clouds.length
  const cells = w * h
  const { idx, wts } = memberships(w, h, labels, n)

  // Each cloud's personality. Nearer clouds travel further, as they would on screen.
  const rand = seeded(1126)
  const people = clouds.map((c) => {
    const g = 0.5 + 0.9 * c.depth
    return {
      cx: c.x * imgW,
      cy: c.y * imgH,
      depth: c.depth,
      // drift along the wind (px): one slow swell plus a quicker eddy
      ax: (8 + 8 * rand()) * g,
      fx1: TAU / (30 + 34 * rand()), px1: rand() * TAU,
      fx2: TAU / (12 + 10 * rand()), px2: rand() * TAU,
      // rise and fall (px)
      ay: (3 + 4 * rand()) * g,
      fy: TAU / (15 + 17 * rand()), py: rand() * TAU,
      // breathing: swelling and settling around its own centre
      k: 0.012 + 0.014 * rand(),
      fk: TAU / (11 + 13 * rand()), pk: rand() * TAU,
      // slow tilt (radians)
      th: 0.004 + 0.007 * rand(),
      fth: TAU / (19 + 23 * rand()), pth: rand() * TAU,
      // sunlight catching it and passing on
      lb: 0.03 + 0.04 * rand(),
      fl: TAU / (9 + 13 * rand()), pl: rand() * TAU,
      // when it emerges from the mist during the intro
      reveal: rand(),
    }
  })

  const motion = new Float32Array(n * 6)
  const field = new Uint8Array(cells * 4) // rg = dx, ba = dy (16-bit each)
  const info = new Uint8Array(cells * 4) // r = light, g = cloud depth, b = mist veil
  const cellW = imgW / w
  const cellH = imgH / h

  const enc16 = (v, out, o) => {
    const u = Math.round(Math.min(1, Math.max(0, v / FIELD_RANGE * 0.5 + 0.5)) * 65535)
    out[o] = u >> 8
    out[o + 1] = u & 255
  }

  return {
    w,
    h,
    field,
    info,
    /** time in seconds, motion 0..1 (0 = reduced motion), intro 0..1 (1 = finished) */
    update(time, motionAmt, intro) {
      const t = time * motionAmt
      for (let i = 0; i < n; i++) {
        const p = people[i]
        const e = smooth((intro - 0.5 * p.reveal) / 0.5)
        const settle = (1 - e) * (1 - e)
        const o = i * 6
        motion[o] = p.ax * (0.7 * Math.sin(p.fx1 * t + p.px1) + 0.3 * Math.sin(p.fx2 * t + p.px2)) - settle * 12 * (0.5 + p.depth)
        motion[o + 1] = p.ay * Math.sin(p.fy * t + p.py) + settle * 10 * (0.5 + p.depth)
        motion[o + 2] = p.k * (0.5 + 0.5 * Math.sin(p.fk * t + p.pk)) * motionAmt
        motion[o + 3] = p.th * Math.sin(p.fth * t + p.pth) * motionAmt
        motion[o + 4] = p.lb * Math.sin(p.fl * t + p.pl) * motionAmt
        motion[o + 5] = 1 - e
      }

      for (let y = 0; y < h; y++) {
        const py = (y + 0.5) * cellH
        for (let x = 0; x < w; x++) {
          const px = (x + 0.5) * cellW
          const c = y * w + x
          let dx = 0, dy = 0, lb = 0, dep = 0, veil = 0
          for (let j = 0; j < MAX_PER_CELL; j++) {
            const wt = wts[c * MAX_PER_CELL + j]
            if (wt === 0) break
            const k = idx[c * MAX_PER_CELL + j]
            const p = people[k]
            const o = k * 6
            const rx = px - p.cx
            const ry = py - p.cy
            const s = motion[o + 2]
            const th = motion[o + 3]
            dx += wt * (motion[o] + s * rx - th * ry)
            dy += wt * (motion[o + 1] + s * ry + th * rx)
            lb += wt * motion[o + 4]
            veil += wt * motion[o + 5]
            dep += wt * p.depth
          }
          enc16(dx / imgW, field, c * 4)
          enc16(dy / imgH, field, c * 4 + 2)
          info[c * 4] = Math.round(Math.min(255, Math.max(0, 128 + lb * 500)))
          info[c * 4 + 1] = Math.round(dep * 255)
          info[c * 4 + 2] = Math.round(Math.min(1, veil) * 255)
          info[c * 4 + 3] = 255
        }
      }
    },
  }
}
