import { useEffect, useRef, useState } from 'react'
import {
  AnimatePresence,
  animate,
  motion,
  useMotionValue,
  useMotionValueEvent,
  useReducedMotion,
  useScroll,
  useTransform,
} from 'framer-motion'
import invitationUrl from '../assets/invitation.webp'
// The artwork with gentle depth of field (background and foliage softened; the couple, the
// typography and the golden architecture sharp). Made from invitation.webp by
// scripts/make_textures.py, which never modifies the original.
import depthUrl from '../assets/invitation-depth.webp'
import flowersLeftUrl from '../assets/flowers-left.webp'
import flowersRightUrl from '../assets/flowers-right.webp'
// The next page, reached by swiping up: the families and the invitation to the wedding.
import familiesUrl from '../assets/families.webp'
// where that page's water may move (made by scripts/make_textures.py)
import familiesWaterUrl from '../assets/families-water.png'
// The third page: the schedule of the wedding festivities, and what on it moves (its pool,
// its flowers in the breeze and its floating lotus; made by scripts/make_textures.py).
import festivitiesUrl from '../assets/festivities.webp'
// …extended with more night sky above and more pool below so it fills any phone screen
import festivitiesTallUrl from '../assets/festivities-tall.webp'
import festivitiesMotionUrl from '../assets/festivities-tall-motion.png'
// The fourth page: the wedding ceremony itself.
import ceremonyUrl from '../assets/ceremony.webp'
// The fifth page: the venue and its location.
import venueUrl from '../assets/venue.webp'
import LivingPicture from './LivingPicture.jsx'
import { NIGHT_BREEZE, POND } from '../gl/pictureShaders'

// The night breeze on the festivities page: gusts that build and ease away (0 calm → 1 a gust),
// one cycle every 13 seconds.
const GUSTS = [0.35, 0.8, 0.5, 1, 0.45, 0.65, 0.25, 0.35]
const GUST_CYCLE = { duration: 13, ease: 'easeInOut', repeat: Infinity }

// Arrival (about 1 second, so the card is complete 2 seconds after the tap): the card floats
// gently out of the mist and comes softly to rest.
const SETTLE = { duration: 0.95, ease: [0.25, 0.6, 0.3, 1] }
const SOFT_SETTLE = { duration: 0.8, ease: [0.25, 0.6, 0.3, 1] }

export { invitationUrl }
/** Each page's artwork, in order (the page backdrop on desktop follows these). */
export const pageArt = [invitationUrl, familiesUrl, festivitiesUrl, ceremonyUrl, venueUrl]
/** Everything the card shows, so it can be decoded before the flight ends. */
export const invitationAssets = [depthUrl, flowersLeftUrl, flowersRightUrl, festivitiesTallUrl, ...pageArt]

/**
 * The destination: the wedding invitation artwork, shown whole, with a little more depth —
 * out-of-focus flowers close to us in the bottom corners and faint golden light falling from
 * the upper right. It mounts under the same mist the cloud flight ends in, then the mist clears
 * while the camera decelerates from close in to the full composition.
 *
 * Once it has settled, swiping up turns to the next pages: the families' invitation (with its
 * gently moving water), the wedding festivities (flowers in the night breeze), the wedding
 * ceremony, then the venue and location.
 */
export default function Invitation({ onSettled, onPage }) {
  const reduce = useReducedMotion()
  const scrollRef = useRef(null)
  const pageRef = useRef(0)
  // Scrolling is held until the card has come to rest, so the arrival is never interrupted.
  const [ready, setReady] = useState(false)
  const [scrolled, setScrolled] = useState(false)
  // the lotus page is at least partly on screen (its water only moves while it can be seen)
  const [lotusInView, setLotusInView] = useState(false)
  const [festivitiesInView, setFestivitiesInView] = useState(false)

  // the breeze, while the festivities page can be seen
  const wind = useMotionValue(GUSTS[0])
  useEffect(() => {
    if (reduce || !festivitiesInView) return
    const gusts = animate(wind, GUSTS, GUST_CYCLE)
    return () => gusts.stop()
  }, [reduce, festivitiesInView, wind])

  // how far down the pages we are: 0 = the invitation, 1 = the lotus page, 2 = the festivities
  const { scrollY } = useScroll({ container: scrollRef })
  const at = useTransform(scrollY, (y) => y / Math.max(1, scrollRef.current?.clientHeight || 1))
  useMotionValueEvent(at, 'change', (v) => {
    if (v > 0.03) setScrolled(true)
    setLotusInView(v > 0.001 && v < 1.999)
    setFestivitiesInView(v > 1.001 && v < 2.999)
    const page = Math.round(v)
    if (page !== pageRef.current) {
      pageRef.current = page
      onPage?.(page)
    }
  })

  // Depth while turning each page: the page being left falls behind more slowly (the first
  // page's near flowers keep pace with the finger) and dims a little; the page arriving eases
  // from slightly close up into place as it rises.
  const invite = usePageDepth(at, 0, reduce)
  const lotus = usePageDepth(at, 1, reduce)
  const festivities = usePageDepth(at, 2, reduce)
  const ceremony = usePageDepth(at, 3, reduce)
  const venue = usePageDepth(at, 4, reduce)

  const settle = () => {
    setReady(true)
    // so the arrow keys, space and page down turn the page straight away
    scrollRef.current?.focus({ preventScroll: true })
    onSettled?.()
  }

  return (
    <div
      ref={scrollRef}
      className="invite"
      data-ready={ready}
      role="region"
      aria-label="Wedding invitation"
      tabIndex={0}
    >
      <section className="invite__page" role="img" aria-label="The Wedding of Priyanka and Vamshi Krishna">
        <motion.div className="invite__depth" style={{ y: invite.y }}>
          {/* the artwork softly extended to fill any screen shape, so nothing is ever cropped */}
          <div className="invite__fill" style={{ backgroundImage: `url(${invitationUrl})` }} aria-hidden="true" />

          <motion.div
            className="invite__frame"
            initial={{ scale: reduce ? 1.02 : 1.1 }}
            animate={{ scale: 1 }}
            transition={reduce ? SOFT_SETTLE : SETTLE}
            onAnimationComplete={settle}
          >
            <img className="invite__art" src={depthUrl} alt="" draggable="false" />
            {/* faint golden light falling from the upper right, through the flowers to the couple */}
            <div className="invite__layer invite__rays" aria-hidden="true" />
            {/* a softened copy on top that dissolves away as we arrive: the picture comes into focus */}
            <motion.img
              className="invite__art invite__art--soft"
              src={depthUrl}
              alt=""
              draggable="false"
              aria-hidden="true"
              initial={{ opacity: reduce ? 0.6 : 1 }}
              animate={{ opacity: 0 }}
              transition={{ duration: reduce ? 0.6 : 0.8, delay: reduce ? 0 : 0.08, ease: [0.4, 0, 0.3, 1] }}
            />
          </motion.div>
        </motion.div>
        <motion.div className="invite__shade" style={{ opacity: invite.shade }} aria-hidden="true" />

        {/* out-of-focus flowers right in front of us; being nearer, they glide a little further
            than the card as we arrive */}
        <motion.div
          className="invite__foreground"
          initial={{ scale: reduce ? 1.03 : 1.25 }}
          animate={{ scale: 1 }}
          transition={reduce ? SOFT_SETTLE : SETTLE}
          aria-hidden="true"
        >
          <img className="invite__near invite__near--left" src={flowersLeftUrl} alt="" draggable="false" />
          <img className="invite__near invite__near--right" src={flowersRightUrl} alt="" draggable="false" />
        </motion.div>

        {/* a quiet cue that there is more below, gone once the page has been turned */}
        <AnimatePresence>
          {ready && !scrolled && (
            <motion.div
              key="next"
              className="hint hint--next"
              initial={{ opacity: 0, y: 8 }}
              animate={{ opacity: 1, y: 0, transition: { delay: 1, duration: 0.9 } }}
              exit={{ opacity: 0, transition: { duration: 0.3 } }}
              aria-hidden="true"
            >
              <span className="hint__chevron" />
              <span className="hint__touch">swipe up</span>
              <span className="hint__mouse">scroll</span>
            </motion.div>
          )}
        </AnimatePresence>

        {/* the same white, pink and lavender mist the flight ends in, clearing away */}
        <motion.div
          className="portal-mist"
          initial={{ opacity: 1 }}
          animate={{ opacity: 0 }}
          transition={{ duration: reduce ? 0.6 : 0.75, ease: [0.45, 0, 0.35, 1] }}
        />
      </section>

      <section
        className="invite__page invite__page--families"
        role="img"
        aria-label="Son of Tony and Pepper. Daughter of Thor and Alex. We joyfully invite you to the Wedding."
      >
        <motion.div className="invite__depth" style={{ y: lotus.y }}>
          <div className="invite__fill" style={{ backgroundImage: `url(${familiesUrl})` }} aria-hidden="true" />
          <motion.div className="invite__frame" style={{ scale: lotus.scale, opacity: lotus.opacity }}>
            <img className="invite__art" src={familiesUrl} alt="" draggable="false" />
            {/* the pond's water gently moving and glinting; still for reduced motion */}
            {!reduce && (
              <LivingPicture
                className="invite__art invite__living"
                src={familiesUrl}
                mapSrc={familiesWaterUrl}
                fragment={POND}
                active={lotusInView}
              />
            )}
          </motion.div>
        </motion.div>
        <motion.div className="invite__shade" style={{ opacity: lotus.shade }} aria-hidden="true" />
      </section>

      <section
        className="invite__page invite__page--festivities invite__page--cover"
        role="img"
        aria-label="Wedding Festivities. Haldi: 15 May 2027, 10:00 AM. Mehendi: 15 May 2027, 4:00 PM. Sangeet: 15 May 2027, 7:00 PM. Wedding: 16 May 2027, 3:00 PM."
      >
        <motion.div className="invite__depth" style={{ y: festivities.y }}>
          <div className="invite__fill" style={{ backgroundImage: `url(${festivitiesUrl})` }} aria-hidden="true" />
          <motion.div className="invite__frame" style={{ scale: festivities.scale, opacity: festivities.opacity }}>
            <img className="invite__art" src={festivitiesTallUrl} alt="" draggable="false" />
            {/* the flowers swaying in the night breeze, the pool rippling under the moon and the
                lotus bobbing on it; all still for reduced motion */}
            {!reduce && (
              <LivingPicture
                className="invite__art invite__living"
                src={festivitiesTallUrl}
                mapSrc={festivitiesMotionUrl}
                fragment={NIGHT_BREEZE}
                active={festivitiesInView}
                wind={wind}
              />
            )}
          </motion.div>
        </motion.div>
        <motion.div className="invite__shade" style={{ opacity: festivities.shade }} aria-hidden="true" />
      </section>

      <section
        className="invite__page invite__page--ceremony"
        role="img"
        aria-label="The Wedding Ceremony. We request the honour of your gracious presence as we tie the knot. Sunday, 16 May 2027, 3:00 PM."
      >
        <motion.div className="invite__depth" style={{ y: ceremony.y }}>
          <div className="invite__fill" style={{ backgroundImage: `url(${ceremonyUrl})` }} aria-hidden="true" />
          <motion.div className="invite__frame" style={{ scale: ceremony.scale, opacity: ceremony.opacity }}>
            <img className="invite__art" src={ceremonyUrl} alt="" draggable="false" />
          </motion.div>
        </motion.div>
        <motion.div className="invite__shade" style={{ opacity: ceremony.shade }} aria-hidden="true" />
      </section>

      <section
        className="invite__page invite__page--venue"
        role="img"
        aria-label="Venue and Location. The Windsong Estate Wedding Center, Bangalore, Karnataka. Scan for location."
      >
        <div className="invite__fill" style={{ backgroundImage: `url(${venueUrl})` }} aria-hidden="true" />
        <motion.div className="invite__frame" style={{ scale: venue.scale, opacity: venue.opacity }}>
          <img className="invite__art" src={venueUrl} alt="" draggable="false" />
        </motion.div>
      </section>
    </div>
  )
}

/**
 * The scroll-linked depth of page `i`, given `at` (how many pages down we are). Arriving (from
 * i-1 to i) its artwork eases from slightly close up into place; leaving (from i to i+1) it
 * slides behind more slowly than the finger and dims a little.
 */
function usePageDepth(at, i, reduce) {
  return {
    scale: useTransform(at, [i - 1, i], [reduce ? 1 : 1.06, 1]),
    opacity: useTransform(at, [i - 1, i - 0.15], [reduce ? 1 : 0.4, 1]),
    y: useTransform(at, [i, i + 1], ['0%', reduce ? '0%' : '36%']),
    shade: useTransform(at, [i, i + 1], [0, reduce ? 0 : 0.4]),
  }
}
