import { useEffect, useRef, useState } from 'react'
import { createPictureRenderer } from '../gl/createPictureRenderer'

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
 * Brings parts of a still picture to life (moving water, flowers in the breeze) with one of the
 * shaders in pictureShaders.js. It is a canvas laid exactly over the picture's <img> (give it the
 * same sizing class) that draws only what moves. It animates only while `active`, and shows
 * nothing until its first frame is ready, so the still picture is always there underneath.
 * `wind` (optional) is a Framer Motion value from 0 (calm) to 1 (a gust). `controlRef`
 * (optional) is given `ripple(clientX, clientY, strength)`, which starts rings spreading from that
 * point on the screen (for shaders that draw them), and `rippleAt(u, v, strength)`, the same at a
 * place on the picture (fractions of its width and height). `style` (optional) places a canvas
 * that covers only part of the picture.
 */
export default function LivingPicture({ src, mapSrc, fragment, active, wind, className, style, controlRef }) {
  const canvasRef = useRef(null)
  const rendererRef = useRef(null)
  const [ready, setReady] = useState(false)
  const [drawn, setDrawn] = useState(false)

  useEffect(() => {
    let cancelled = false
    Promise.all([loadImage(src), loadImage(mapSrc)])
      .then(([image, map]) => {
        if (cancelled) return
        try {
          rendererRef.current = createPictureRenderer(canvasRef.current, image, map, fragment)
        } catch (err) {
          console.warn(err)
        }
        if (rendererRef.current) {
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
      })
      .catch(() => {})
    return () => {
      cancelled = true
      rendererRef.current?.dispose()
      rendererRef.current = null
      if (controlRef) controlRef.current = null
    }
  }, [src, mapSrc, fragment, controlRef])

  useEffect(() => {
    const renderer = rendererRef.current
    if (!ready || !active || !renderer) return
    let raf = 0
    let first = true
    const frame = (now) => {
      raf = requestAnimationFrame(frame)
      if (document.hidden) return
      renderer.resize()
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
