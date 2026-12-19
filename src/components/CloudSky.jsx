import { useCallback, useEffect, useRef, useState } from 'react'
import {
  AnimatePresence,
  animate,
  motion,
  useMotionValue,
  useReducedMotion,
  useSpring,
  useTransform,
} from 'framer-motion'
import skyUrl from '../assets/sky.webp'
import colorUrl from '../assets/sky-color.png'
import depthUrl from '../assets/sky-depth.png'
import noiseUrl from '../assets/noise.png'
import { createSkyRenderer } from '../gl/createSkyRenderer'
import { createCloudField } from '../gl/cloudField'
import { OVERSIZE, ZOOM, focusForTap, viewFor } from '../gl/camera'
import { FRAME_GAP } from './frameGap'
import { phoneTilt } from './phoneTilt'

const INTRO = { duration: 3.4, ease: [0.16, 1, 0.3, 1] }
// Clouds emerge from the mist one by one and settle into place.
const EMERGE = { duration: 5, ease: [0.3, 0.6, 0.35, 1] }

// The journey: one tap, a calm glide into the cloud, and the card has settled 2 seconds later.
// About 1 second drifting forward into the cloud's soft mist (easing in and out, never
// lurching), then about 1 second for the invitation to float into place (see Invitation.jsx).
const LUNGE = { duration: 1.05, ease: [0.42, 0, 0.58, 1] }
const PORTAL = { duration: 1.1, ease: [0.4, 0, 0.55, 1] }
// Even gentler for viewers who prefer reduced motion.
const SOFT_LUNGE = { duration: 0.8, ease: 'easeInOut' }
const SOFT_PORTAL = { duration: 0.9, ease: 'easeInOut' }
// Hand over to the invitation once the mist has all but filled the screen.
const ARRIVE_AT = 0.85

// The greeting over the clouds: each line drifts softly into focus as the sky opens, one after
// another. It fades away the moment a cloud is tapped, so the flight is through clear sky.
const GREETING = {
  hidden: {},
  shown: { transition: { delayChildren: 1.1, staggerChildren: 0.32 } },
  gone: { opacity: 0, y: -12, scale: 1.04, transition: { duration: 0.45, ease: [0.4, 0, 0.6, 1] } },
}
const GREETING_LINE = {
  hidden: { opacity: 0, y: 12, filter: 'blur(6px)' },
  shown: {
    opacity: 1,
    y: 0,
    filter: 'blur(0px)',
    transition: { duration: 1.5, ease: [0.22, 0.6, 0.3, 1] },
    // once a line is in focus, take the blur off altogether, so the line is drawn as plain text
    transitionEnd: { filter: 'none' },
  },
}
const GREETING_LINE_SOFT = {
  hidden: { opacity: 0 },
  shown: { opacity: 1, transition: { duration: 1.2, ease: 'easeOut' } },
}
const GREETING_TEXT = 'With hearts full of love, Priyanka and Vamshi'
// The names are all in about 3.6 seconds after the greeting begins (1.1 + 3 × 0.32 + 1.5); should
// their animation never report that it has finished, taps are let through at the latest by now.
const NAMES_AT_LATEST = 7000

const MAX_DPR = 2
const clamp = (v, lo, hi) => Math.min(hi, Math.max(lo, v))

function loadImage(src) {
  return new Promise((resolve, reject) => {
    const img = new Image()
    img.decoding = 'async'
    img.onload = () => resolve(img)
    img.onerror = reject
    img.src = src
  })
}

/**
 * The living cloudscape. Tapping any cloud launches the camera through it at speed;
 * `onArrive` fires as the screen fills with mist, so the invitation can take over.
 */
export default function CloudSky({ onArrive }) {
  const reduce = useReducedMotion()
  const reduceRef = useRef(reduce)
  reduceRef.current = reduce
  const arriveRef = useRef(onArrive)
  arriveRef.current = onArrive

  const hostRef = useRef(null)
  const canvasRef = useRef(null)
  const camRef = useRef({ view: [0.75, 0.9], sway: [0, 0], idle: 0 })

  // Camera: zoom progress + the painting point we fly to (uv). Start inside the mist and pull back.
  const z = useMotionValue(reduce ? 0 : 0.34)
  const intro = useMotionValue(reduce ? 1 : 0)
  const fx = useMotionValue(0.5)
  const fy = useMotionValue(0.5)
  // The high-speed flight through the cloud, 0 → 1.
  const portal = useMotionValue(0)
  // Mouse / tilt parallax, smoothed.
  const pxRaw = useMotionValue(0)
  const pyRaw = useMotionValue(0)
  const px = useSpring(pxRaw, { stiffness: 30, damping: 16, mass: 1 })
  const py = useSpring(pyRaw, { stiffness: 30, damping: 16, mass: 1 })

  const [mode, setMode] = useState('loading') // 'loading' | 'gl' | 'fallback'
  const [launched, setLaunched] = useState(false)
  const [ripples, setRipples] = useState([])
  const launchedRef = useRef(false)

  // Show the names only once their script font is ready (or after a short wait), so they never
  // appear in a stand-in font first.
  const [fontReady, setFontReady] = useState(false)
  useEffect(() => {
    let done = false
    const ready = () => {
      if (!done) {
        done = true
        setFontReady(true)
      }
    }
    const timer = setTimeout(ready, 1500)
    document.fonts?.load('1em "Great Vibes"').then(ready, ready) ?? ready()
    return () => {
      done = true
      clearTimeout(timer)
    }
  }, [])

  // Taps, clicks and Enter do nothing until the names have appeared (the last of them has come
  // into focus), so the greeting is always read before the journey can begin.
  const [namesShown, setNamesShown] = useState(false)
  const greetingOn = mode !== 'loading' && fontReady
  useEffect(() => {
    if (!greetingOn) return undefined
    // only a safety net, should the names' animation never report that it has finished
    const timer = setTimeout(() => setNamesShown(true), NAMES_AT_LATEST)
    return () => clearTimeout(timer)
  }, [greetingOn])

  // ---- WebGL render loop
  useEffect(() => {
    const canvas = canvasRef.current
    const host = hostRef.current
    let cancelled = false
    let raf = 0
    let renderer = null
    let clouds = null
    let tick = 0
    let images = null
    let imgAspect = 941 / 1671
    let time = 0
    let last = 0
    let prevZ = z.get()
    let prevP = portal.get()
    let speed = 0
    const maxDpr = Math.min(window.devicePixelRatio || 1, MAX_DPR)
    let dpr = maxDpr
    let frames = 0
    let spent = 0
    let calm = 0
    let shown = false

    const resize = () => {
      const cw = host.clientWidth || 1
      const ch = host.clientHeight || 1
      const w = Math.round(cw * dpr)
      const h = Math.round(ch * dpr)
      if (canvas.width !== w || canvas.height !== h) {
        canvas.width = w
        canvas.height = h
      }
      camRef.current.view = viewFor(cw / ch, imgAspect)
    }

    const frame = (now) => {
      raf = requestAnimationFrame(frame)
      if (last && now - last < FRAME_GAP) return
      const gap = last ? (now - last) / 1000 : 1 / 60
      const dt = Math.min(gap, 0.1)
      last = now

      // Adaptive resolution, checked about twice a second: draw fewer pixels when frames run
      // long (under ~40fps), and step back up after a few seconds of smooth running.
      // Pauses (a hidden tab, a busy main thread) say nothing about the GPU, so they are ignored.
      if (gap < 0.2 && !document.hidden) {
        frames += 1
        spent += gap
      }
      if (spent > 0.5) {
        const avg = spent / frames
        if (avg > 0.025) {
          calm = 0
          dpr = Math.max(1, dpr - 0.35)
        } else if (avg < 0.019 && ++calm >= 6) {
          calm = 0
          dpr = Math.min(maxDpr, dpr + 0.35)
        }
        frames = 0
        spent = 0
      }
      resize()

      const motion = reduceRef.current ? 0 : 1
      time += dt
      const zv = z.get()
      const pv = portal.get()
      // how fast the camera is travelling: drives a gentle motion softening
      const inst = (Math.abs(zv - prevZ) + Math.abs(pv - prevP) * 1.6) / Math.max(dt, 1e-3)
      prevZ = zv
      prevP = pv
      speed += (inst - speed) * 0.25

      // A camera that is never perfectly still: slow lateral drift plus mouse / tilt.
      const sway = [
        (Math.sin(time * 0.09) * 0.0035 + Math.sin(time * 0.031 + 1.3) * 0.0025) * motion + px.get() * 0.009,
        Math.cos(time * 0.07) * 0.0028 * motion + py.get() * 0.006,
      ]
      const idle = 0.014 * (0.5 + 0.5 * Math.sin(time * 0.055)) * motion
      camRef.current.sway = sway
      camRef.current.idle = idle

      // Clouds move slowly, so recomputing their motion every other frame is plenty.
      tick = (tick + 1) % 2
      if (tick === 0) clouds.update(time, motion, intro.get())
      renderer.render({
        cloudsChanged: tick === 0,
        view: camRef.current.view,
        focus: [fx.get(), fy.get()],
        sway,
        zoom: zv,
        portal: pv,
        speed: motion ? speed : 0,
        idle,
        time,
        motion,
      })
      if (!shown) {
        shown = true
        setMode('gl')
      }
    }

    const start = () => {
      try {
        clouds = clouds || createCloudField(images.sky.naturalWidth, images.sky.naturalHeight)
        clouds.update(time, reduceRef.current ? 0 : 1, intro.get())
        renderer = createSkyRenderer(canvas, images, clouds)
      } catch (err) {
        console.warn(err)
        renderer = null
      }
      if (!renderer) {
        setMode('fallback')
        return
      }
      last = 0
      raf = requestAnimationFrame(frame)
    }

    const onLost = (e) => {
      e.preventDefault()
      cancelAnimationFrame(raf)
      renderer = null
    }
    const onRestored = () => images && !cancelled && start()
    canvas.addEventListener('webglcontextlost', onLost)
    canvas.addEventListener('webglcontextrestored', onRestored)

    Promise.all([skyUrl, colorUrl, depthUrl, noiseUrl].map(loadImage))
      .then(([sky, color, depth, noise]) => {
        if (cancelled) return
        images = { sky, color, depth, noise }
        imgAspect = sky.naturalWidth / sky.naturalHeight
        start()
      })
      .catch(() => !cancelled && setMode('fallback'))

    return () => {
      cancelled = true
      cancelAnimationFrame(raf)
      canvas.removeEventListener('webglcontextlost', onLost)
      canvas.removeEventListener('webglcontextrestored', onRestored)
      renderer?.dispose()
    }
  }, [fx, fy, intro, portal, px, py, z])

  // ---- Intro: drift backwards out of the mist once the sky is ready
  useEffect(() => {
    if (mode === 'loading' || reduce) return undefined
    const pull = animate(z, 0, INTRO)
    const emerge = animate(intro, 1, EMERGE)
    return () => {
      pull.stop()
      emerge.stop()
    }
  }, [intro, mode, reduce, z])

  // ---- Hand over to the invitation once the mist has filled the screen
  useEffect(() => {
    let done = false
    return portal.on('change', (v) => {
      if (!done && v >= ARRIVE_AT) {
        done = true
        arriveRef.current?.()
      }
    })
  }, [portal])

  // ---- Tilt parallax on phones that expose orientation without a permission prompt (Android)
  useEffect(() => {
    if (reduce) return undefined
    const onTilt = (e) => {
      const tilt = phoneTilt(e)
      if (!tilt) return
      pxRaw.set(clamp(tilt.lean / 30, -1, 1))
      pyRaw.set(clamp((tilt.tip - 50) / 30, -1, 1))
    }
    window.addEventListener('deviceorientation', onTilt)
    return () => window.removeEventListener('deviceorientation', onTilt)
  }, [pxRaw, pyRaw, reduce])

  // ---- Launch: fly through the tapped cloud to the invitation
  const launch = useCallback(
    (clientX, clientY) => {
      if (launchedRef.current) return
      launchedRef.current = true
      setLaunched(true)

      const r = hostRef.current.getBoundingClientRect()
      const x = clientX - r.left
      const y = clientY - r.top
      const p = [x / r.width, y / r.height]
      setRipples([{ id: 1, x, y }])

      // the exact point of the painting under the finger
      const zv = z.get()
      const target =
        mode === 'fallback'
          ? p
          : focusForTap(p, {
              zoom: zv,
              focus: [fx.get(), fy.get()],
              view: camRef.current.view,
              sway: camRef.current.sway,
              idle: camRef.current.idle,
            })

      const lunge = reduce ? SOFT_LUNGE : LUNGE
      if (zv < 0.002) {
        fx.set(target[0])
        fy.set(target[1])
      } else {
        animate(fx, target[0], lunge)
        animate(fy, target[1], lunge)
      }
      animate(z, 1, lunge)
      animate(portal, 1, reduce ? SOFT_PORTAL : PORTAL)
    },
    [fx, fy, mode, portal, reduce, z],
  )

  const onKeyDown = (e) => {
    if (e.key === 'Enter' || e.key === ' ') {
      e.preventDefault()
      if (!namesShown) return
      const r = hostRef.current.getBoundingClientRect()
      launch(r.left + r.width / 2, r.top + r.height * 0.42)
    }
  }

  const onPointerMove = (e) => {
    if (e.pointerType !== 'mouse' || reduce) return
    const r = hostRef.current.getBoundingClientRect()
    pxRaw.set(clamp(((e.clientX - r.left) / r.width) * 2 - 1, -1, 1))
    pyRaw.set(clamp(((e.clientY - r.top) / r.height) * 2 - 1, -1, 1))
  }
  const onPointerLeave = (e) => {
    if (e.pointerType !== 'mouse') return
    pxRaw.set(0)
    pyRaw.set(0)
  }

  // Fallback (no WebGL): a plain eased zoom of the painting into a mist.
  const posterScale = useTransform(z, (v) => OVERSIZE * (1 + (ZOOM - 1) * v))
  const posterOriginX = useTransform(fx, (v) => `${v * 100}%`)
  const posterOriginY = useTransform(fy, (v) => `${v * 100}%`)
  const fallbackMist = useTransform(portal, [0.4, 0.95], [0, 1])

  return (
    <div
      ref={hostRef}
      className="sky-canvas"
      data-mode={mode}
      data-zoomed={launched}
      data-ready={namesShown}
      role="button"
      tabIndex={0}
      aria-label={`${GREETING_TEXT}. Fly through the clouds to the wedding invitation`}
      aria-disabled={!namesShown}
      onClick={(e) => namesShown && launch(e.clientX, e.clientY)}
      onKeyDown={onKeyDown}
      onPointerMove={onPointerMove}
      onPointerLeave={onPointerLeave}
    >
      <motion.img
        className="sky-poster"
        src={skyUrl}
        alt=""
        draggable="false"
        style={
          mode === 'fallback'
            ? { scale: posterScale, originX: posterOriginX, originY: posterOriginY }
            : { scale: OVERSIZE }
        }
      />
      <canvas ref={canvasRef} className="sky-gl" aria-hidden="true" />
      {mode === 'fallback' && <motion.div className="portal-mist" style={{ opacity: fallbackMist }} />}

      <AnimatePresence>
        {ripples.map((r) => (
          <motion.span
            key={r.id}
            className="ripple"
            style={{ left: r.x, top: r.y }}
            initial={{ scale: 0.2, opacity: 0.7 }}
            animate={{ scale: 2.6, opacity: 0 }}
            transition={{ duration: 0.9, ease: [0.2, 0.8, 0.3, 1] }}
            onAnimationComplete={() => setRipples([])}
          />
        ))}
      </AnimatePresence>

      <AnimatePresence>
        {!launched && greetingOn && (
          <motion.div
            key="greeting"
            className="greeting"
            variants={GREETING}
            initial="hidden"
            animate="shown"
            exit={reduce ? { opacity: 0, transition: { duration: 0.4 } } : 'gone'}
            aria-hidden="true"
          >
            {[
              ['greeting__lead', 'with hearts full of love'],
              ['greeting__name', 'Priyanka'],
              ['greeting__and', 'and'],
              ['greeting__name', 'Vamshi'],
            ].map(([cls, text], i, lines) => (
              <motion.span
                key={text}
                className={cls}
                variants={reduce ? GREETING_LINE_SOFT : GREETING_LINE}
                // the last name in focus: from now on a tap anywhere starts the journey
                onAnimationComplete={i === lines.length - 1 ? () => setNamesShown(true) : undefined}
              >
                {text}
              </motion.span>
            ))}
          </motion.div>
        )}
      </AnimatePresence>

      {/* the cue to tap, only once tapping works */}
      <AnimatePresence>
        {!launched && namesShown && (
          <motion.div
            key="start"
            className="hint"
            initial={{ opacity: 0, y: 8 }}
            animate={{ opacity: 1, y: 0, transition: { delay: 0.15, duration: 1 } }}
            exit={{ opacity: 0, y: -6, transition: { duration: 0.25 } }}
            aria-hidden="true"
          >
            <span className="hint__dot" />
            <span className="hint__touch">tap any cloud</span>
            <span className="hint__mouse">click any cloud</span>
          </motion.div>
        )}
      </AnimatePresence>

      <motion.div
        className="veil"
        initial={{ opacity: 1 }}
        animate={{ opacity: mode === 'loading' ? 1 : 0 }}
        transition={{ duration: 1.1, ease: 'easeOut' }}
      />
    </div>
  )
}
