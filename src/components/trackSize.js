/**
 * Keeps `ref.current` up to date with the size `el` is laid out at ({ width, height }, in CSS
 * pixels), so an animation drawing every frame never has to measure the page: asking for a size in
 * the middle of a frame makes the browser work out the page's style and layout again on the spot.
 * Returns the clean-up.
 */
export function trackSize(el, ref) {
  ref.current = { width: el.clientWidth, height: el.clientHeight }
  if (!window.ResizeObserver) {
    const onResize = () => {
      ref.current = { width: el.clientWidth, height: el.clientHeight }
    }
    window.addEventListener('resize', onResize)
    return () => window.removeEventListener('resize', onResize)
  }
  const observer = new ResizeObserver(([entry]) => {
    ref.current = { width: entry.contentRect.width, height: entry.contentRect.height }
  })
  observer.observe(el)
  return () => observer.disconnect()
}
