// How a phone is being held, from its 'deviceorientation' events. (Android phones send these
// unasked; an iPhone only once the page asks leave to, which the card never does, so there the
// card is never tilted.)
//
// The events' own angles can't be used as they are. Held upright, as a phone mostly is to be
// looked at, `gamma` (its lean to the side) leaps between +90° and −90° at the smallest tremor of
// the hand, `beta` with it: upright is where those two angles stop making sense. Which way is up,
// as the phone sees it, never leaps, so the lean and the tip are worked out from that, and as the
// screen is turned (on its side, the phone's sides are the screen's top and bottom).

const RAD = Math.PI / 180

/**
 * The phone's tilt from a 'deviceorientation' event, in degrees: `lean`, how far it leans to the
 * right, as the screen is seen (0 = level), and `tip`, how far its top is tipped up towards us
 * (0 = lying flat, 90 = upright). null if the event has no angles.
 */
export function phoneTilt(event) {
  if (event.beta == null || event.gamma == null) return null
  const b = event.beta * RAD
  const g = event.gamma * RAD
  // which way is up, in the phone's own terms (x to its right, y to its top, z out of its screen)…
  let x = -Math.cos(b) * Math.sin(g)
  let y = Math.sin(b)
  const z = Math.cos(b) * Math.cos(g)
  // …and in the screen's, as it is turned
  const turn = (screen.orientation?.angle ?? window.orientation ?? 0) * RAD
  if (turn) {
    const c = Math.cos(turn)
    const s = Math.sin(turn)
    ;[x, y] = [c * x - s * y, s * x + c * y]
  }
  return { lean: Math.asin(Math.max(-1, Math.min(1, -x))) / RAD, tip: Math.atan2(y, z) / RAD }
}

/** How far angle `a` is from angle `b`, in degrees, the shorter way round (−180 … 180). */
export const angleFrom = (a, b) => ((((a - b) % 360) + 540) % 360) - 180
