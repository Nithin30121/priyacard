import { useEffect, useRef, useState } from 'react'
import { createPictureRenderer } from '../gl/createPictureRenderer'
import { FRAME_GAP } from './frameGap'
import { trackSize } from './trackSize'

// Setting up a living picture is heavy work for a phone: its pictures decoded, uploaded to the
// graphics card and its shaders built. So the pictures are decoded on the browser's own decoding
// threads, and the living pictures are set up one at a time, each when the browser has a moment to
// spare, never all at once in the middle of an animation (as the card arrives, or a page turns).
let queue = Promise.resolve()
const spareMoment = () =>
  new Promise((resolve) =>
    window.requestIdleCallback ? requestIdleCallback(() => resolve(), { timeout: 500 }) : setTimeout(resolve, 60),
  )
function inTurn(task) {
  const turn = queue.then(spareMoment).then(task)
  queue = turn.catch(() => {})
  return turn
}

// A picture decoded away from the page's own work, as it is to be used (`exact`: the stored values
// of a motion map, untouched by colour management). Falls back on an <img>.
async function decode(src, exact) {
  if (window.createImageBitmap) {
    try {
      const blob = await (await fetch(src)).blob()
      return await createImageBitmap(blob, {
        premultiplyAlpha: 'none',
        colorSpaceConversion: exact ? 'none' : 'default',
      })
    } catch {
      // (the <img> below)
    }
  }
  const img = new Image()
  img.src = src
  await img.decode()
  return img
}

/**
 * Brings parts of a still picture to life (moving water, flowers in the breeze) with one of the
 * shaders in pictureShaders.js. It is a canvas laid exactly over the picture's <img> (give it the
 * same sizing class) that draws only what moves. It animates only while `active`, and shows
 * nothing until its first frame is ready, so the still picture is always there underneath. It is
 * set up when first `warm` (its page about to be seen) or `active`, whichever comes first.
 * `wind` (optional) is a Framer Motion value from 0 (calm) to 1 (a gust). `controlRef`
 * (optional) is given `ripple(clientX, clientY, strength)`, which starts rings spreading from that
 * point on the screen (for shaders that draw them), and `rippleAt(u, v, strength)`, the same at a
 * place on the picture (fractions of its width and height). `style` (optional) places a canvas
 * that covers only part of the picture.
 */
export default function LivingPicture({ src, mapSrc, fragment, active, warm, wind, className, style, controlRef }) {
  const canvasRef = useRef(null)
  const rendererRef = useRef(null)
  const sizeRef = useRef(null)
  const [wanted, setWanted] = useState(false)
  const [ready, setReady] = useState(false)
  const [drawn, setDrawn] = useState(false)
  // how many times the browser has given its drawing back (see below)
  const [restored, setRestored] = useState(0)

  useEffect(() => {
    if (warm || active) setWanted(true)
  }, [warm, active])

  useEffect(() => trackSize(canvasRef.current, sizeRef), [])

  // A phone may take back the graphics card's memory while the card is out of sight (another app in
  // front, as Android does): the drawing is lost, and the still picture shows on its own. Once the
  // card is back in front the browser gives it back, and it is set up again.
  useEffect(() => {
    const canvas = canvasRef.current
    const onLost = (e) => {
      e.preventDefault() // (asks for it back)
      rendererRef.current = null // (already gone: nothing of it to let go of)
      setReady(false)
      setDrawn(false)
    }
    const onRestored = () => setRestored((n) => n + 1)
    canvas.addEventListener('webglcontextlost', onLost)
    canvas.addEventListener('webglcontextrestored', onRestored)
    return () => {
      canvas.removeEventListener('webglcontextlost', onLost)
      canvas.removeEventListener('webglcontextrestored', onRestored)
    }
  }, [])

  useEffect(() => {
    if (!wanted) return
    let cancelled = false
    let raf = 0
    const fail = (err) => {
      console.warn(err)
      rendererRef.current?.dispose()
      rendererRef.current = null
    }
    // once its shaders are built (asked each frame, without waiting on them), it is ready to draw
    const whenBuilt = () => {
      const renderer = rendererRef.current
      if (cancelled || !renderer) return
      try {
        if (!renderer.built()) {
          raf = requestAnimationFrame(whenBuilt)
          return
        }
      } catch (err) {
        fail(err)
        return
      }
      setReady(true)
      if (controlRef) {
        controlRef.current = {
          ripple(clientX, clientY, strength = 1) {
            const r = canvasRef.current?.getBoundingClientRect()
            if (!r || !rendererRef.current) return
            const u = (clientX - r.left) / r.width
            const v = (clientY - r.top) / r.height
            if (u >= 0 && u <= 1 && v >= 0 && v <= 1) rendererRef.current.addRipple(u, v, strength)
          },
          rippleAt(u, v, strength = 1) {
            rendererRef.current?.addRipple(u, v, strength)
          },
        }
      }
    }
    inTurn(async () => {
      if (cancelled) return
      const [image, map] = await Promise.all([decode(src, false), decode(mapSrc, true)])
      if (cancelled) return
      rendererRef.current = createPictureRenderer(canvasRef.current, image, map, fragment)
      // (uploaded: the graphics card has its own copies now)
      image.close?.()
      map.close?.()
    })
      .then(whenBuilt)
      .catch(fail)
    return () => {
      cancelled = true
      cancelAnimationFrame(raf)
      rendererRef.current?.dispose()
      rendererRef.current = null
      if (controlRef) controlRef.current = null
    }
  }, [wanted, src, mapSrc, fragment, controlRef, restored])

  useEffect(() => {
    const renderer = rendererRef.current
    if (!ready || !active || !renderer) return
    let raf = 0
    let first = true
    let last = 0
    const frame = (now) => {
      raf = requestAnimationFrame(frame)
      if (document.hidden || now - last < FRAME_GAP) return
      last = now
      renderer.resize(sizeRef.current.width, sizeRef.current.height)
      renderer.render(now / 1000, wind ? wind.get() : 0)
      if (first) {
        first = false
        setDrawn(true)
      }
    }
    raf = requestAnimationFrame(frame)
    return () => cancelAnimationFrame(raf)
  }, [ready, active, wind])

  return (
    <canvas
      ref={canvasRef}
      className={className}
      style={{ ...style, opacity: drawn ? 1 : 0 }}
      aria-hidden="true"
    />
  )
}
