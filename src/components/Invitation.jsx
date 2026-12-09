import { useEffect, useRef, useState } from 'react'
import {
  AnimatePresence,
  animate,
  motion,
  useMotionValue,
  useMotionValueEvent,
  useReducedMotion,
  useScroll,
  useSpring,
  useTransform,
} from 'framer-motion'
import invitationUrl from '../assets/invitation.webp'
// The artwork with gentle depth of field (background and foliage softened; the couple, the
// typography and the golden architecture sharp). Made from invitation.webp by
// scripts/make_textures.py, which never modifies the original.
import depthUrl from '../assets/invitation-depth.webp'
import flowersLeftUrl from '../assets/flowers-left.webp'
import flowersRightUrl from '../assets/flowers-right.webp'
// The invitation's own lettering, lifted off the picture line by line so it can be animated
// (made by scripts/make_textures.py; laid over the picture, it is exactly the original).
import letteringLayout from '../assets/invitation-text.json'
// The next page, reached by swiping up: the families and the invitation to the wedding.
import familiesUrl from '../assets/families.webp'
// …the same picture without its wording, which is laid over it as its own layers (made by
// scripts/make_textures.py from the two), so the wording can be animated
import familiesPlainUrl from '../assets/families-plain.webp'
import familiesTextLayout from '../assets/families-text.json'
// where that page's water may move (made by scripts/make_textures.py)
import familiesWaterUrl from '../assets/families-water.png'
import familiesShineUrl from '../assets/families-shine.webp'
import familiesShineGlowUrl from '../assets/families-shine-glow.webp'
// The third page: the schedule of the wedding festivities, and what on it moves (its pool,
// its flowers in the breeze and its floating lotus; made by scripts/make_textures.py).
import festivitiesUrl from '../assets/festivities.webp'
import festivitiesMotionUrl from '../assets/festivities-motion.png'
// where the invitation's flowers may sway in the breeze (made by scripts/make_textures.py)
import invitationMotionUrl from '../assets/invitation-motion.png'
// The fourth page: the wedding ceremony itself…
import ceremonyUrl from '../assets/ceremony.webp'
// …built up from its own layers so each can move on its own (made by scripts/make_textures.py;
// stacked, they are exactly the picture): the backdrop, with everything in front of it taken
// away, then back to front the arch, the water, the lotus flowers on it and the couple, and the
// wording as light on the backdrop
import ceremonyBackdropUrl from '../assets/ceremony-backdrop.webp'
import ceremonyLayout from '../assets/ceremony-layers.json'
import ceremonyTextLayout from '../assets/ceremony-text.json'
// …and its lotus layer cut into single flowers, so each can float on its own
import ceremonyLotusLayout from '../assets/ceremony-lotus.json'
// …and the warm light along its arch's rim, lifted off so it can breathe like lamplight
import ceremonyGlowLayout from '../assets/ceremony-arch-glow.json'
// The fifth page: the venue and its location.
import venueUrl from '../assets/venue.webp'
// the venue page in layers: the sky, then the wording and the scene over it
import venueBackdropUrl from '../assets/venue-backdrop.webp'
import venueLayout from '../assets/venue-layers.json'
import venueTextLayout from '../assets/venue-text.json'
import venueFallsMapUrl from '../assets/venue-falls-map.png'
import venueBreezeMapUrl from '../assets/venue-breeze-map.png'
import venueShineUrl from '../assets/venue-plaque-shine.webp'
import venueShineGlowUrl from '../assets/venue-plaque-shine-glow.webp'
import venueLotusLayout from '../assets/venue-lotus.json'
import LivingPicture from './LivingPicture.jsx'
import PetalFall, { WISTERIA } from './PetalFall.jsx'
import PondPetals from './PondPetals.jsx'
import RisingSparkles from './RisingSparkles.jsx'
import { NIGHT_BREEZE, POND, WATERFALL } from '../gl/pictureShaders'

// The night breeze on the festivities page: gusts that build slowly and ease away (0 calm → 1 a
// gust), one cycle every 20 seconds.
const GUSTS = [0.35, 0.7, 0.5, 0.95, 0.55, 0.7, 0.3, 0.35]
const GUST_CYCLE = { duration: 20, ease: 'easeInOut', repeat: Infinity }

// Arrival (about 1 second, so the card is complete 2 seconds after the tap): the card floats
// gently out of the mist and comes softly to rest.
const SETTLE = { duration: 0.95, ease: [0.25, 0.6, 0.3, 1] }
const SOFT_SETTLE = { duration: 0.8, ease: [0.25, 0.6, 0.3, 1] }

// The lettering: "settle and glow". It arrives from close up and very slowly settles into place,
// then a soft glow passes over each name in turn. It is only light, added to the plain sky
// behind it, so it glows out of the sky with nothing dark around it.
const LETTERING_FILES = import.meta.glob('../assets/invitation-text-*.webp', { eager: true, import: 'default' })
const LETTERING = letteringLayout.lines.map((line) => ({
  ...line,
  src: LETTERING_FILES[`../assets/${line.file}`],
  box: {
    left: `${line.x * 100}%`,
    top: `${line.y * 100}%`,
    width: `${line.w * 100}%`,
    height: `${line.h * 100}%`,
  },
}))
// the lotus page's wording, line by line, top to bottom
const FAMILIES_TEXT_FILES = import.meta.glob('../assets/families-text-*.webp', { eager: true, import: 'default' })
const FAMILIES_TEXT = familiesTextLayout.lines.map((line) => ({
  ...line,
  src: FAMILIES_TEXT_FILES[`../assets/${line.file}`],
  box: { left: `${line.x * 100}%`, top: `${line.y * 100}%`, width: `${line.w * 100}%`, height: `${line.h * 100}%` },
}))
// the ceremony page's layers (arch, water, lotus, couple, back to front) and its wording, piece
// by piece, top to bottom, each where it sits on the picture
const CEREMONY_FILES = import.meta.glob('../assets/ceremony-*.webp', { eager: true, import: 'default' })
const placedIn = (files) => (piece) => ({
  ...piece,
  src: files[`../assets/${piece.file}`],
  box: { left: `${piece.x * 100}%`, top: `${piece.y * 100}%`, width: `${piece.w * 100}%`, height: `${piece.h * 100}%` },
})
const placed = placedIn(CEREMONY_FILES)
const CEREMONY_LAYERS = ceremonyLayout.layers.map(placed)
// (it travels with the arch as the page comes and goes)
const CEREMONY_GLOW = { ...placed(ceremonyGlowLayout), name: 'arch' }

// Floating lotus: each flower on the ceremony page's pond bobs, drifts a little to and fro and
// rocks about its base, each in its own time (the two large ones, with their lily pads, more
// slowly and less steeply). How far, in pixels of the picture, becomes a share of each flower's
// own size.
const unit = (i, k) => (((Math.sin((i + 1) * 12.9898 + k * 78.233) * 43758.5453) % 1) + 1) % 1
const CEREMONY_LOTUS = ceremonyLotusLayout.pieces.map((piece, i) => {
  const big = piece.w > 0.15
  const reach = big ? 6 : 3 + 1.5 * Math.min(1, (piece.w * 1125) / 60) // pixels of the picture
  return {
    ...placed(piece),
    float: {
      '--bob': `${(reach / (piece.h * 2000)) * 100}%`,
      '--sway': `${((reach * 0.8) / (piece.w * 1125)) * 100}%`,
      '--tilt': `${big ? 0.7 : 1.8}deg`,
      '--bob-time': `${(big ? 4.2 : 3) + unit(i, 1) * 1.8}s`,
      '--sway-time': `${(big ? 5.6 : 4.2) + unit(i, 2) * 2.4}s`,
      '--bob-delay': `${-unit(i, 3) * 5}s`,
      '--sway-delay': `${-unit(i, 4) * 7}s`,
    },
  }
})
const CEREMONY_TEXT = ceremonyTextLayout.lines.map(placed)

// the venue page's layers (the garden, the pond, the pavilion, the birds, the lotus, the arch and
// the venue's emblem, back to front) over its sky, and its wording, piece by piece, top to bottom
// (the plaque round the QR code as it is, the rest as light), each where it sits on the picture
const VENUE_FILES = import.meta.glob('../assets/venue-*.webp', { eager: true, import: 'default' })
const placedVenue = placedIn(VENUE_FILES)
const VENUE_LAYERS = venueLayout.layers.map(placedVenue)
const VENUE_TEXT = venueTextLayout.lines.map(placedVenue)
const VENUE_PLAQUE = placedVenue(venueTextLayout.plaque)
// the venue page's falling water (the sheet behind the lotus, the cascades beneath it and the
// white water at its foot), drawn flowing over the pavilion
const VENUE_FALLS = placedVenue(venueLayout.falls)
// the venue page's flowers in the breeze (the wisteria on the arch and over the pavilion, the pink
// blossom tree): the top of the page as it shows at rest, drawn swaying over it
const VENUE_BREEZE = placedVenue(venueLayout.breeze)
// Rocking lotus: each lotus flower on the venue page, with its stem, rocks gently about the foot of
// its stem, each in its own time and by its own few degrees, while the lily pads stay where they
// float
const VENUE_LOTUS_REST = placedVenue(venueLotusLayout.rest)
const VENUE_LOTUS = venueLotusLayout.pieces.map((piece, i) => {
  const tilt = 2.8 + unit(i + 40, 5) * 1.2
  return {
    ...placedVenue(piece),
    rock: {
      transformOrigin: `${piece.ox * 100}% ${piece.oy * 100}%`,
      '--tilt': `${tilt.toFixed(2)}deg`,
      '--tilt-2': `${(tilt * 0.45).toFixed(2)}deg`,
      '--rock-time': `${(3.6 + unit(i + 40, 1) * 2.4).toFixed(2)}s`,
      '--rock-time-2': `${(5.8 + unit(i + 40, 2) * 3.2).toFixed(2)}s`,
      '--rock-delay': `${(-unit(i + 40, 3) * 6).toFixed(2)}s`,
      '--rock-delay-2': `${(-unit(i + 40, 4) * 9).toFixed(2)}s`,
    },
  }
})

// Unveiling the ceremony page's wording, each time the page arrives: the peacock feather floats
// down, rocking like a falling leaf, and the ornament beneath it opens out from its middle; "The
// Wedding Ceremony" is written in by a soft sweep from left to right and its ornament opens out;
// the three lines of the request rise one after another; the date appears and the day and the
// time open out to either side of it; last, the ornament beneath them opens out. One entry per
// piece of ceremony-text.json, top to bottom.
const UNVEIL_EASE = [0.25, 0.7, 0.3, 1]
const openOut = (delay) => ({
  from: { opacity: 0, scaleX: 0.15 },
  to: { opacity: 1, scaleX: 1 },
  transition: { duration: 0.9, delay, ease: UNVEIL_EASE },
})
const riseUp = (delay) => ({
  from: { opacity: 0, y: 16 },
  to: { opacity: 1, y: 0 },
  transition: { duration: 0.9, delay, ease: [0.22, 0.6, 0.3, 1] },
})
const slideOut = (x, delay) => ({
  from: { opacity: 0, x },
  to: { opacity: 1, x: '0%' },
  transition: { duration: 0.9, delay, ease: UNVEIL_EASE },
})
const CEREMONY_UNVEIL = [
  {
    from: { opacity: 0, y: '-70%', x: '10%', rotate: -12 },
    to: { opacity: [0, 1, 1], y: '0%', x: ['10%', '-6%', '3%', '0%'], rotate: [-12, 8, -3, 0] },
    transition: { duration: 1.9, delay: 0.15, ease: 'easeInOut', y: { duration: 1.9, delay: 0.15, ease: [0.3, 0.55, 0.4, 1] } },
    origin: '50% 35%',
  },
  openOut(1.0),
  { from: { '--sweep': '100%' }, to: { '--sweep': '0%' }, transition: { duration: 1.6, delay: 0.75, ease: 'easeInOut' }, sweep: true },
  openOut(2.0),
  riseUp(2.2),
  riseUp(2.42),
  riseUp(2.64),
  slideOut('30%', 3.15),
  { from: { opacity: 0, scale: 0.85 }, to: { opacity: 1, scale: 1 }, transition: { duration: 0.8, delay: 2.95, ease: UNVEIL_EASE } },
  slideOut('-30%', 3.15),
  openOut(3.55),
]

// Unveiling the venue page's wording, each time the page arrives, in the same spirit: the peacock
// feather floats down like a falling leaf and the ornament beneath it opens out; "Venue &
// Location" is written in by a soft sweep and its ornament opens out; the venue's golden emblem
// rises; the pin drops in with a small bounce; the venue's name, two lines, and its city rise one
// after another; the ornament beneath them opens out; last, the plaque round the QR code opens
// out. One entry per piece of venue-text.json, top to bottom, then the emblem and the plaque.
const VENUE_UNVEIL = [
  CEREMONY_UNVEIL[0],
  openOut(1.0),
  CEREMONY_UNVEIL[2],
  openOut(2.0),
  {
    from: { opacity: 0, y: '-70%' },
    to: { opacity: [0, 1, 1, 1], y: ['-70%', '0%', '-14%', '0%'] },
    transition: { duration: 0.85, delay: 2.6, times: [0, 0.55, 0.78, 1], ease: ['easeIn', 'easeOut', 'easeIn'] },
  },
  riseUp(2.9),
  riseUp(3.12),
  riseUp(3.34),
  openOut(3.7),
]
const VENUE_EMBLEM_UNVEIL = {
  from: { opacity: 0, y: 22 },
  to: { opacity: 1, y: 0 },
  transition: { duration: 1.1, delay: 2.15, ease: [0.22, 0.6, 0.3, 1] },
}
const VENUE_PLAQUE_UNVEIL = {
  from: { opacity: 0, scale: 0.86 },
  to: { opacity: 1, scale: 1 },
  transition: { duration: 0.95, delay: 4.0, ease: UNVEIL_EASE },
}
// a glint of light sweeping across the plaque's gold (its frame, the QR code and its words) every
// few seconds, once it has been unveiled, shaped by it as the shine on "Wedding" is by its letters
const VENUE_SHINE = [
  ['invite__shine invite__shine--glow', venueShineGlowUrl],
  ['invite__shine', venueShineUrl],
].map(([className, url]) => ({ className, mask: { WebkitMaskImage: `url(${url})`, maskImage: `url(${url})` } }))
// a few lilac petals drifting down from the wisteria: from above the arch's two sides, small (as a
// wisteria's petals are), in a lighter breeze than the invitation's, so those from the right stay
// on the page a while
const VENUE_PETALS_FROM = [[-0.04, 0.3], [0.55, 0.95]]
const VENUE_SHINE_TIMING = { duration: 1.7, ease: 'easeInOut', repeat: Infinity, repeatDelay: 5, delay: 5.3 }

// Pop-up book: as the ceremony page comes and goes, its layers move at their own speeds, the
// nearer the faster. The backdrop and its wording go with the page, then the arch, the water, the
// couple and, nearest of all, the lotus. Each lags behind as the page arrives and runs ahead as it
// leaves (by these shares of the picture's height), then springs into its place once the page
// has settled.
// the five pages, by number: each has a resting place for a swipe
const PAGE_STOPS = [0, 1, 2, 3, 4]

const POP = { arch: [5, -3], water: [9, -6], couple: [13, -9], lotus: [20, -14] }
// The venue page, the same way: the sky, its wording and the venue's emblem go with the page; then
// the garden, the pond, the pavilion, its birds (a touch behind it) and, nearest of all, the
// lotus. The arch, hanging over the wording, runs ahead instead: it drops into place from above
// and settles like a garland
const VENUE_POP = { arch: [-5, 3], garden: [5, -3], water: [8, -5], pavilion: [11, -7], birds: [12, -8], lotus: [18, -12] }
const POP_SPRING = { stiffness: 140, damping: 16, mass: 1 }

// Rise from the water: each line of the lotus page's wording floats up and settles, top to
// bottom, whenever the page arrives
const RISE_FROM = { opacity: 0, y: 26, scaleY: 0.85 }
const RISE_TO = { opacity: 1, y: 0, scaleY: 1 }
const RISE = { duration: 1.1, ease: [0.22, 0.6, 0.3, 1] }
const RISE_DELAY = 0.15
const RISE_STAGGER = 0.24

// Gold shimmer: once the wording has risen, a band of warm light sweeps across "Wedding" (the
// last line) every few seconds, shaped by its letters (families-shine.webp, which covers the top
// of that line: the word, not the ornament beneath it)
const WEDDING = familiesTextLayout.lines[familiesTextLayout.lines.length - 1]
const SHINE_BOX = {
  left: `${WEDDING.x * 100}%`,
  top: `${WEDDING.y * 100}%`,
  width: `${WEDDING.w * 100}%`,
  height: `${WEDDING.h * (236 / 346) * 100}%`,
}
const SHINE_MASK = { WebkitMaskImage: `url(${familiesShineUrl})`, maskImage: `url(${familiesShineUrl})` }
const SHINE_GLOW_MASK = { WebkitMaskImage: `url(${familiesShineGlowUrl})`, maskImage: `url(${familiesShineGlowUrl})` }
const SHINE_DELAY = RISE_DELAY + (familiesTextLayout.lines.length - 1) * RISE_STAGGER + RISE.duration + 0.3
const SHINE = { duration: 1.9, ease: 'easeInOut', repeat: Infinity, repeatDelay: 4.5, delay: SHINE_DELAY }

// An energetic pull-in: each line snaps in from large to its place with a little bounce, one
// after another in quick succession, then a glow sweeps over the names.
const PULL_FROM = 1.7 // how large each line starts
const PULL_DELAY = 0.35 // seconds after the card arrives
const PULL_STAGGER = 0.12
const PULL_SPRING = { type: 'spring', stiffness: 190, damping: 15, mass: 0.9 }
const PULL_FADE = { duration: 0.45, ease: 'easeOut' }
const LETTERING_SOFT = { duration: 1.2, delay: 0.3, ease: 'easeOut' }
const GLOW_START = 1.7 // as the last line lands
const GLOW = { duration: 1.8, times: [0, 0.4, 1], ease: 'easeInOut' }
const GLOW_STAGGER = 0.35

// After the titles land, the camera never quite stops: a very slow push-in and drift across the
// scene (picture, flowers and titles together) over a long, gentle loop.
const DRIFT = {
  scale: [1, 1.05, 1.08, 1.045, 1],
  x: ['0%', '-1.2%', '0.6%', '1.3%', '0%'],
  y: ['0%', '-0.8%', '-1.3%', '-0.4%', '0%'],
}
const DRIFT_LOOP = { duration: 30, delay: 2.6, ease: 'easeInOut', repeat: Infinity }

export { invitationUrl }
/** Each page's artwork, in order (the page backdrop on desktop follows these). */
export const pageArt = [invitationUrl, familiesUrl, festivitiesUrl, ceremonyUrl, venueUrl]
/** Everything the card shows, so it can be decoded before the flight ends. */
export const invitationAssets = [
  depthUrl,
  flowersLeftUrl,
  flowersRightUrl,
  ...LETTERING.map((l) => l.src),
  familiesPlainUrl,
  ...FAMILIES_TEXT.map((l) => l.src),
  familiesShineUrl,
  familiesShineGlowUrl,
  ceremonyBackdropUrl,
  ...CEREMONY_LAYERS.filter((l) => l.name !== 'lotus').map((l) => l.src),
  ...CEREMONY_LOTUS.map((l) => l.src),
  CEREMONY_GLOW.src,
  ...CEREMONY_TEXT.map((l) => l.src),
  venueBackdropUrl,
  ...VENUE_LAYERS.map((l) => l.src),
  ...VENUE_TEXT.map((l) => l.src),
  VENUE_PLAQUE.src,
  VENUE_FALLS.src,
  venueFallsMapUrl,
  VENUE_BREEZE.src,
  venueBreezeMapUrl,
  venueShineUrl,
  venueShineGlowUrl,
  VENUE_LOTUS_REST.src,
  ...VENUE_LOTUS.map((l) => l.src),
  ...pageArt,
]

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
  // a piece of the venue page's wording, unveiled as the page arrives (simply there for reduced
  // motion)
  const venueUnveiled = (piece, unveil, className) =>
    reduce ? (
      <img key={piece.file} className={className} src={piece.src} alt="" draggable="false" style={piece.box} />
    ) : (
      <motion.img
        key={piece.file}
        className={[className, unveil.sweep && 'invite__sweep'].filter(Boolean).join(' ') || undefined}
        src={piece.src}
        alt=""
        draggable="false"
        style={{ ...piece.box, transformOrigin: unveil.origin ?? '50% 50%' }}
        initial={unveil.from}
        animate={venueShown ? unveil.to : unveil.from}
        transition={venueShown ? unveil.transition : { duration: 0 }}
      />
    )
  // the venue page's layers that move by themselves (for all but reduced motion): the pavilion,
  // its waterfall pouring down with a soft white sparkle; the lotus, each flower rocking on the
  // water; both while the page can be seen
  const venueMoving = (layer) => {
    if (layer.name === 'pavilion')
      return (
        <>
          <img className="invite__scene-pavilion" src={layer.src} alt="" draggable="false" style={layer.box} />
          <LivingPicture
            className="invite__living invite__falls"
            style={VENUE_FALLS.box}
            src={VENUE_FALLS.src}
            mapSrc={venueFallsMapUrl}
            fragment={WATERFALL}
            active={venueInView}
          />
        </>
      )
    if (layer.name === 'lotus')
      return (
        <>
          <img className="invite__scene-lotus" src={VENUE_LOTUS_REST.src} alt="" draggable="false" style={VENUE_LOTUS_REST.box} />
          {VENUE_LOTUS.map((piece) => (
            <div key={piece.file} className="invite__rock" style={{ ...piece.box, ...piece.rock }}>
              <img src={piece.src} alt="" draggable="false" />
            </div>
          ))}
        </>
      )
    return null
  }
  const scrollRef = useRef(null)
  const pageRef = useRef(0)
  // Scrolling is held until the card has come to rest, so the arrival is never interrupted.
  const [ready, setReady] = useState(false)
  const [scrolled, setScrolled] = useState(false)
  // the lotus page is at least partly on screen (its water only moves while it can be seen)
  const [lotusInView, setLotusInView] = useState(false)
  // the invitation page is at least partly on screen (its petals only fall while it can be seen)
  const [inviteInView, setInviteInView] = useState(true)
  const [festivitiesInView, setFestivitiesInView] = useState(false)
  const [ceremonyInView, setCeremonyInView] = useState(false)
  const [venueInView, setVenueInView] = useState(false)
  const [venueSettled, setVenueSettled] = useState(false)
  // the lotus page's wording rises from the water on each arrival; it goes back under (out of
  // sight) once the page is fully off screen, so it is ready to rise again
  const [familiesShown, setFamiliesShown] = useState(false)
  // the same for the ceremony page's wording, which is unveiled on each arrival
  const [ceremonyShown, setCeremonyShown] = useState(false)
  const [venueShown, setVenueShown] = useState(false)
  // how many pages lie fully covered, a page or more under the one in view: those are not drawn
  // at all (the page just under stays drawn, ready to be uncovered by a swipe back)
  const [buried, setBuried] = useState(0)
  const turned = (i, extra) =>
    ['invite__page', extra, buried > i && 'invite__page--buried'].filter(Boolean).join(' ')

  // touching the pond on the lotus page: rings spread from the spot. A tap or click makes a full
  // ripple; dragging makes smaller ones along the way; on a computer the mouse just passing over
  // the water leaves a soft trail.
  const pondRef = useRef(null)
  const lastRipple = useRef({ x: 0, y: 0, t: 0 })
  const touchPond = (e, strength) => {
    pondRef.current?.ripple(e.clientX, e.clientY, strength)
    lastRipple.current = { x: e.clientX, y: e.clientY, t: performance.now() }
  }
  const onPondDown = (e) => touchPond(e, 1)
  const onPondMove = (e) => {
    const hover = e.pointerType === 'mouse' && !e.buttons
    const { x, y, t } = lastRipple.current
    const gap = performance.now() - t
    const far = Math.hypot(e.clientX - x, e.clientY - y)
    if (hover ? gap > 200 && far > 36 : gap > 110 && far > 26) touchPond(e, hover ? 0.35 : 0.7)
  }
  // a petal settling on the pond rings the water too
  const landPetal = (u, v, strength) => pondRef.current?.rippleAt(u, v, strength)

  // the breeze, while a page with flowers in it can be seen (the invitation, the festivities, the
  // venue)
  const breezy = inviteInView || festivitiesInView || venueInView
  const wind = useMotionValue(GUSTS[0])
  useEffect(() => {
    if (reduce || !breezy) return
    const gusts = animate(wind, GUSTS, GUST_CYCLE)
    return () => gusts.stop()
  }, [reduce, breezy, wind])

  // Tilt depth on the invitation: tilting the phone (or moving the mouse on a computer) shifts
  // the titles, the falling petals and the nearest flowers against the picture behind them,
  // the nearer the more, so the page feels layered. -1 … 1 each way, eased by a spring.
  const tiltX = useMotionValue(0)
  const tiltY = useMotionValue(0)
  const tx = useSpring(tiltX, { stiffness: 45, damping: 14 })
  const ty = useSpring(tiltY, { stiffness: 45, damping: 14 })
  const titlesX = useTransform(tx, (v) => v * 7)
  const titlesY = useTransform(ty, (v) => v * 5)
  const petalsX = useTransform(tx, (v) => v * 12)
  const petalsY = useTransform(ty, (v) => v * 8)
  const nearX = useTransform(tx, (v) => v * 20)
  const nearY = useTransform(ty, (v) => v * 13)
  useEffect(() => {
    const el = scrollRef.current
    if (reduce || !inviteInView || !el) return
    const clamp = (v) => Math.max(-1, Math.min(1, v))
    let base = null
    // the phone's tilt, measured from how it is being held (which slowly becomes the new rest)
    const onTilt = (e) => {
      if (e.gamma == null || e.beta == null) return
      if (!base) base = { g: e.gamma, b: e.beta }
      base.g += (e.gamma - base.g) * 0.01
      base.b += (e.beta - base.b) * 0.01
      tiltX.set(clamp((e.gamma - base.g) / 16))
      tiltY.set(clamp((e.beta - base.b) / 16))
    }
    const onPointer = (e) => {
      if (e.pointerType !== 'mouse') return
      const r = el.getBoundingClientRect()
      tiltX.set(clamp(((e.clientX - r.left) / r.width) * 2 - 1))
      tiltY.set(clamp(((e.clientY - r.top) / r.height) * 2 - 1))
    }
    const onLeave = () => {
      tiltX.set(0)
      tiltY.set(0)
    }
    window.addEventListener('deviceorientation', onTilt)
    el.addEventListener('pointermove', onPointer)
    el.addEventListener('pointerleave', onLeave)
    return () => {
      window.removeEventListener('deviceorientation', onTilt)
      el.removeEventListener('pointermove', onPointer)
      el.removeEventListener('pointerleave', onLeave)
    }
  }, [reduce, inviteInView, tiltX, tiltY])

  // how far down the pages we are: 0 = the invitation, 1 = the lotus page, 2 = the festivities
  const { scrollY } = useScroll({ container: scrollRef })
  const at = useTransform(scrollY, (y) => y / Math.max(1, scrollRef.current?.clientHeight || 1))
  useMotionValueEvent(at, 'change', (v) => {
    if (v > 0.03) setScrolled(true)
    setBuried(Math.max(0, Math.ceil(v - 1.05)))
    setLotusInView(v > 0.001 && v < 1.999)
    setInviteInView(v < 0.999)
    setFestivitiesInView(v > 1.001 && v < 2.999)
    setCeremonyInView(v > 2.001 && v < 3.999)
    setVenueInView(v > 3.001)
    setVenueSettled(v > 3.995)
    if (v > 0.55 && v < 1.45) setFamiliesShown(true)
    else if (v < 0.2 || v > 1.8) setFamiliesShown(false)
    if (v > 2.55 && v < 3.45) setCeremonyShown(true)
    else if (v < 2.2 || v > 3.8) setCeremonyShown(false)
    if (v > 3.55) setVenueShown(true)
    else if (v < 3.2) setVenueShown(false)
    const page = Math.round(v)
    if (page !== pageRef.current) {
      pageRef.current = page
      onPage?.(page)
    }
  })

  // Depth while turning each page: the page being left stays pinned where it is and dims a
  // little as the next one slides up over it (the first page's near flowers keep pace with the
  // finger); the page arriving eases from slightly close up into place as it rises. The pinning
  // is the browser's own (position: sticky), so the pages move exactly with the finger.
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
      <section className={turned(0)} role="img" aria-label="The Wedding of Priyanka and Vamshi Krishna">
        <div className="invite__depth">
          {/* the slow camera drift over the whole scene; none for reduced motion */}
          <motion.div
            className="invite__drift"
            animate={reduce ? undefined : DRIFT}
            transition={DRIFT_LOOP}
          >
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
              {/* its flowers swaying in the breeze: the vines down the pillar, the blossoms along
                  the balcony, the bush in the corner; still for reduced motion */}
              {!reduce && (
                <LivingPicture
                  className="invite__art invite__living"
                  src={depthUrl}
                  mapSrc={invitationMotionUrl}
                  fragment={NIGHT_BREEZE}
                  active={inviteInView}
                  wind={wind}
                />
              )}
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
              {/* the lettering, its light glowing out of the sky: each line pulls in from large */}
              <motion.div
                className="invite__layer invite__lettering invite__lettering--light"
                style={{ x: titlesX, y: titlesY }}
                aria-hidden="true"
              >
                {LETTERING.map((line, i) => (
                  <motion.img
                    key={line.file}
                    src={line.src}
                    alt=""
                    draggable="false"
                    style={line.box}
                    initial={reduce ? { opacity: 0 } : { opacity: 0, scale: PULL_FROM }}
                    animate={reduce ? { opacity: 1 } : { opacity: 1, scale: 1 }}
                    transition={
                      reduce
                        ? LETTERING_SOFT
                        : {
                            scale: { ...PULL_SPRING, delay: PULL_DELAY + i * PULL_STAGGER },
                            opacity: { ...PULL_FADE, delay: PULL_DELAY + i * PULL_STAGGER },
                          }
                    }
                  />
                ))}
              </motion.div>
              {/* then a soft glow passes over each name (light added over the picture) */}
              {!reduce && (
                <motion.div
                  className="invite__layer invite__lettering invite__glow"
                  style={{ x: titlesX, y: titlesY }}
                  aria-hidden="true"
                >
                  {LETTERING.filter((line) => line.name).map((line, i) => (
                    <motion.img
                      key={line.file}
                      src={line.src}
                      alt=""
                      draggable="false"
                      style={line.box}
                      initial={{ opacity: 0 }}
                      animate={{ opacity: [0, 0.95, 0] }}
                      transition={{ ...GLOW, delay: GLOW_START + i * GLOW_STAGGER }}
                    />
                  ))}
                </motion.div>
              )}
            </motion.div>
          </motion.div>
        </div>
        <motion.div className="invite__shade" style={{ opacity: invite.shade }} aria-hidden="true" />

        {/* petals drifting down through the scene, behind the flowers nearest to us */}
        {!reduce && (
          <motion.div className="invite__petals" style={{ x: petalsX, y: petalsY }}>
            <PetalFall className="invite__petals" active={inviteInView} />
          </motion.div>
        )}

        {/* a quiet cue that there is more below, gone once the page has been turned */}
        <AnimatePresence>
          {ready && !scrolled && (
            <motion.div
              key="next"
              className="hint hint--next"
              initial={{ opacity: 0, y: 8 }}
              animate={{ opacity: 1, y: 0, transition: { delay: reduce ? 1 : 3.4, duration: 0.9 } }}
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

      {/* out-of-focus flowers right in front of us; being nearer, they glide a little further
          than the card as we arrive. Not pinned with the first page: they keep pace with the
          finger, riding up just above the next page as it covers the first. */}
      <motion.div
        className="invite__foreground"
        style={{ x: nearX, y: nearY }}
        initial={{ scale: reduce ? 1.03 : 1.25 }}
        animate={{ scale: 1 }}
        transition={reduce ? SOFT_SETTLE : SETTLE}
        aria-hidden="true"
      >
        <img className="invite__near invite__near--left" src={flowersLeftUrl} alt="" draggable="false" />
        <img className="invite__near invite__near--right" src={flowersRightUrl} alt="" draggable="false" />
      </motion.div>

      <section
        className={turned(1, 'invite__page--families')}
        role="img"
        aria-label="Son of Tony and Pepper. Daughter of Thor and Alex. We joyfully invite you to the Wedding."
        onPointerDown={reduce ? undefined : onPondDown}
        onPointerMove={reduce ? undefined : onPondMove}
      >
        <div className="invite__depth">
          <div className="invite__fill" style={{ backgroundImage: `url(${familiesPlainUrl})` }} aria-hidden="true" />
          <motion.div className="invite__frame" style={{ scale: lotus.scale, opacity: lotus.opacity }}>
            <img className="invite__art" src={familiesPlainUrl} alt="" draggable="false" />
            {/* the pond's water gently moving and glinting, beneath the wording too; still for
                reduced motion */}
            {!reduce && (
              <LivingPicture
                className="invite__art invite__living"
                src={familiesPlainUrl}
                mapSrc={familiesWaterUrl}
                fragment={POND}
                active={lotusInView}
                controlRef={pondRef}
              />
            )}
            {/* the wording, as light on the water: each line rises from the water as the page
                arrives (simply there for reduced motion) */}
            <div className="invite__layer invite__lettering invite__lettering--light" aria-hidden="true">
              {FAMILIES_TEXT.map((line, i) =>
                reduce ? (
                  <img key={line.file} src={line.src} alt="" draggable="false" style={line.box} />
                ) : (
                  <motion.img
                    key={line.file}
                    src={line.src}
                    alt=""
                    draggable="false"
                    style={{ ...line.box, transformOrigin: '50% 100%' }}
                    initial={RISE_FROM}
                    animate={familiesShown ? RISE_TO : RISE_FROM}
                    transition={familiesShown ? { ...RISE, delay: RISE_DELAY + i * RISE_STAGGER } : { duration: 0 }}
                  />
                ),
              )}
              {/* a gold shimmer sweeping across "Wedding" once the wording has risen */}
              {!reduce &&
                familiesShown &&
                [
                  ['invite__shine invite__shine--glow', SHINE_GLOW_MASK],
                  ['invite__shine', SHINE_MASK],
                ].map(([className, mask]) => (
                  <motion.div
                    key={className}
                    className={className}
                    style={{ ...SHINE_BOX, ...mask }}
                    initial={{ backgroundPosition: '100% 0%' }}
                    animate={{ backgroundPosition: '0% 0%' }}
                    transition={SHINE}
                  />
                ))}
            </div>
            {/* petals coming down onto the pond, each with a ring where it lands */}
            {!reduce && <PondPetals className="invite__petals" active={lotusInView} onLand={landPetal} />}
          </motion.div>
        </div>
        <motion.div className="invite__shade" style={{ opacity: lotus.shade }} aria-hidden="true" />
      </section>

      <section
        className={turned(2, 'invite__page--festivities')}
        role="img"
        aria-label="Wedding Festivities. Haldi: 15 May 2027, 10:00 AM. Mehendi: 15 May 2027, 4:00 PM. Sangeet: 15 May 2027, 7:00 PM. Wedding: 16 May 2027, 3:00 PM."
      >
        <div className="invite__depth">
          <div className="invite__fill" style={{ backgroundImage: `url(${festivitiesUrl})` }} aria-hidden="true" />
          <motion.div className="invite__frame" style={{ scale: festivities.scale, opacity: festivities.opacity }}>
            <img className="invite__art" src={festivitiesUrl} alt="" draggable="false" />
            {/* the flowers swaying in the night breeze, the pool rippling under the moon and the
                lotus bobbing on it; all still for reduced motion */}
            {!reduce && (
              <LivingPicture
                className="invite__art invite__living"
                src={festivitiesUrl}
                mapSrc={festivitiesMotionUrl}
                fragment={NIGHT_BREEZE}
                active={festivitiesInView}
                wind={wind}
              />
            )}
          </motion.div>
        </div>
        <motion.div className="invite__shade" style={{ opacity: festivities.shade }} aria-hidden="true" />
      </section>

      <section
        className={turned(3, 'invite__page--ceremony')}
        role="img"
        aria-label="The Wedding Ceremony. We request the honour of your gracious presence as we tie the knot. Sunday, 16 May 2027, 3:00 PM."
      >
        <div className="invite__depth">
          <div className="invite__fill" style={{ backgroundImage: `url(${ceremonyUrl})` }} aria-hidden="true" />
          <motion.div className="invite__frame" style={{ scale: ceremony.scale, opacity: ceremony.opacity }}>
            <img className="invite__art" src={ceremonyBackdropUrl} alt="" draggable="false" />
            {/* the wording, as light on the backdrop, unveiled piece by piece as the page arrives
                (simply there for reduced motion) */}
            <div className="invite__layer invite__lettering invite__lettering--light" aria-hidden="true">
              {CEREMONY_TEXT.map((piece, i) => {
                const unveil = CEREMONY_UNVEIL[i] ?? riseUp(2.2 + i * 0.2)
                return reduce ? (
                  <img key={piece.file} src={piece.src} alt="" draggable="false" style={piece.box} />
                ) : (
                  <motion.img
                    key={piece.file}
                    className={unveil.sweep ? 'invite__sweep' : undefined}
                    src={piece.src}
                    alt=""
                    draggable="false"
                    style={{ ...piece.box, transformOrigin: unveil.origin ?? '50% 50%' }}
                    initial={unveil.from}
                    animate={ceremonyShown ? unveil.to : unveil.from}
                    transition={ceremonyShown ? unveil.transition : { duration: 0 }}
                  />
                )
              })}
            </div>
            {/* the arch, the water, the lotus and the couple, back to front, each coming and
                going at its own speed like the layers of a pop-up book */}
            <div
              className={`invite__layer invite__scene${ceremonyInView && !reduce ? ' invite__scene--live' : ''}`}
              aria-hidden="true"
            >
              {CEREMONY_LAYERS.map((layer) => (
                <PopLayer key={layer.name} layer={layer} at={at} page={3} reduce={reduce}>
                  {/* the lotus, flower by flower, floating on the water while the page can be
                      seen; still for reduced motion */}
                  {layer.name === 'lotus' &&
                    CEREMONY_LOTUS.map((piece) => (
                      <div key={piece.file} className="invite__float" style={{ ...piece.box, ...piece.float }}>
                        <img src={piece.src} alt="" draggable="false" />
                      </div>
                    ))}
                </PopLayer>
              ))}
            </div>
            {/* the warm light along the arch's rim slowly brightening and dimming, like lamplight,
                while the page can be seen (none for reduced motion) */}
            {!reduce && (
              <div
                className={`invite__layer invite__scene invite__scene--light${ceremonyInView ? ' invite__scene--live' : ''}`}
                aria-hidden="true"
              >
                <PopLayer layer={CEREMONY_GLOW} at={at} page={3} reduce={reduce}>
                  <img className="invite__lamplight" src={CEREMONY_GLOW.src} alt="" draggable="false" style={CEREMONY_GLOW.box} />
                </PopLayer>
              </div>
            )}
            {/* tiny specks of golden light rising through the arch around the couple */}
            {!reduce && <RisingSparkles className="invite__petals invite__sparkles" active={ceremonyInView} />}
          </motion.div>
        </div>
        <motion.div className="invite__shade" style={{ opacity: ceremony.shade }} aria-hidden="true" />
      </section>

      <section
        className="invite__page invite__page--venue"
        role="img"
        aria-label="Venue and Location. The Windsong Estate Wedding Center, Bangalore, Karnataka. Scan for location."
      >
        <div className="invite__fill" style={{ backgroundImage: `url(${venueUrl})` }} aria-hidden="true" />
        <motion.div className="invite__frame" style={{ scale: venue.scale, opacity: venue.opacity }}>
          <img className="invite__art" src={venueBackdropUrl} alt="" draggable="false" />
          {/* the wording on the sky, unveiled piece by piece as the page arrives: the plaque round
              the QR code as it is, the rest as light */}
          <div className="invite__layer invite__lettering" aria-hidden="true">
            {venueUnveiled(VENUE_PLAQUE, VENUE_PLAQUE_UNVEIL)}
            {!reduce &&
              venueShown &&
              VENUE_SHINE.map(({ className, mask }) => (
                <motion.div
                  key={className}
                  className={className}
                  style={{ ...VENUE_PLAQUE.box, ...mask }}
                  initial={{ backgroundPosition: '100% 0%' }}
                  animate={{ backgroundPosition: '0% 0%' }}
                  transition={VENUE_SHINE_TIMING}
                />
              ))}
          </div>
          <div className="invite__layer invite__lettering invite__lettering--light" aria-hidden="true">
            {VENUE_TEXT.map((piece, i) => venueUnveiled(piece, VENUE_UNVEIL[i] ?? riseUp(2.9 + i * 0.2)))}
          </div>
          {/* the garden, the pond, the pavilion, the birds, the lotus, the arch and the emblem,
              back to front, each coming at its own speed like the layers of a pop-up book (the
              emblem goes with the wording) */}
          <div
            className={`invite__layer invite__scene${venueInView && !reduce ? ' invite__scene--live' : ''}`}
            aria-hidden="true"
          >
            {VENUE_LAYERS.map((layer) =>
              VENUE_POP[layer.name] ? (
                <PopLayer key={layer.name} layer={layer} pop={VENUE_POP[layer.name]} at={at} page={4} reduce={reduce}>
                  {!reduce && venueMoving(layer)}
                </PopLayer>
              ) : (
                <div key={layer.name} className="invite__scene-plane">
                  {layer.name === 'emblem' ? (
                    venueUnveiled(layer, VENUE_EMBLEM_UNVEIL, 'invite__scene-emblem')
                  ) : (
                    <img className={`invite__scene-${layer.name}`} src={layer.src} alt="" draggable="false" style={layer.box} />
                  )}
                </div>
              ),
            )}
            {/* the wisteria and blossoms swaying in the breeze, once the page has settled (the
                arch and the pavilion are still while it does: it fades in after them, and goes
                as soon as the page moves); none for reduced motion */}
            {!reduce && (
              <div className={`invite__scene-plane invite__breeze${venueSettled ? ' invite__breeze--on' : ''}`}>
                <LivingPicture
                  className="invite__living invite__falls"
                  style={VENUE_BREEZE.box}
                  src={VENUE_BREEZE.src}
                  mapSrc={venueBreezeMapUrl}
                  fragment={NIGHT_BREEZE}
                  active={venueSettled}
                  wind={wind}
                />
              </div>
            )}
          </div>
          {/* a few wisteria petals drifting down over it all; none for reduced motion */}
          {!reduce && (
            <PetalFall
              className="invite__petals"
              active={venueInView}
              count={14}
              breeze={8}
              palette={WISTERIA}
              scale={0.85}
              from={VENUE_PETALS_FROM}
            />
          )}
        </motion.div>
      </section>

      {/* where a swipe comes to rest: the top of each page (the pages themselves are pinned, so
          they cannot mark it) */}
      {PAGE_STOPS.map((i) => (
        <div key={i} className="invite__stop" style={{ top: `${i * 100}cqh` }} aria-hidden="true" />
      ))}
    </div>
  )
}

/** One layer of a page built up from layers, moving at its own speed as page `page` comes and
 *  goes (see POP), and still for reduced motion. `children`, if any, are shown in place of the
 *  layer's picture (the same picture in pieces). */
function PopLayer({ layer, pop = POP[layer.name], at, page, reduce, children }) {
  const [come, go] = reduce ? [0, 0] : pop
  const lag = useTransform(at, [page - 1, page, page + 1], [come, 0, go])
  const settle = useSpring(lag, POP_SPRING)
  const y = useTransform(settle, (v) => `${v}%`)
  return (
    <motion.div className="invite__scene-plane" style={{ y }}>
      {children || (
        <img className={`invite__scene-${layer.name}`} src={layer.src} alt="" draggable="false" style={layer.box} />
      )}
    </motion.div>
  )
}

/**
 * The scroll-linked depth of page `i`, given `at` (how many pages down we are). Arriving (from
 * i-1 to i) its artwork eases from slightly close up into place; leaving (from i to i+1) it
 * stays pinned and dims a little as the next page covers it. Only scale and opacity are set
 * here: where the pages are is left entirely to the browser's own scrolling.
 */
function usePageDepth(at, i, reduce) {
  return {
    scale: useTransform(at, [i - 1, i], [reduce ? 1 : 1.06, 1]),
    opacity: useTransform(at, [i - 1, i - 0.15], [reduce ? 1 : 0.4, 1]),
    shade: useTransform(at, [i, i + 1], [0, reduce ? 0 : 0.4]),
  }
}
