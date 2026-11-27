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
 * `wind` (optional) is a Framer Motion value from 0 (calm) to 1 (a gust).
 */
export default function LivingPicture({ src, mapSrc, fragment, active, wind, className }) {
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
        if (rendererRef.current) setReady(true)
      })
      .catch(() => {})
    return () => {
      cancelled = true
      rendererRef.current?.dispose()
      rendererRef.current = null
    }
  }, [src, mapSrc, fragment])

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
      style={{ opacity: drawn ? 1 : 0 }}
      aria-hidden="true"
    />
  )
}
