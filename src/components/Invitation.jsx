import { memo, startTransition, useCallback, useEffect, useRef, useState } from 'react'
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
// The artwork without its lettering, and the same in layers (the sky, then the bushes, the pillar,
// Radha, the balcony and Krishna). Made from invitation.webp by scripts/make_textures.py, which
// never modifies the original.
import invitationPlainUrl from '../assets/invitation-plain.webp'
import invitationBackdropUrl from '../assets/invitation-backdrop.webp'
// how near the sky is to the palace and the couple (its alpha), so it can keep still with them
import invitationSkyNearUrl from '../assets/invitation-sky-near.png'
// the soft light of the lotus between Radha's and Krishna's hands (made by scripts/make_textures.py)
import invitationLotusGlowUrl from '../assets/invitation-lotus-glow.webp'
// the dark smoky haze painted behind the wording, as a colour to darken the sky by (the same)
import invitationHazeUrl from '../assets/invitation-haze.webp'
// the gold of the pillar and the balcony, and its soft halo, for a glint sliding down them (the same)
import invitationPillarShineUrl from '../assets/invitation-pillar-shine.webp'
import invitationPillarShineGlowUrl from '../assets/invitation-pillar-shine-glow.webp'
import invitationLayout from '../assets/invitation-layers.json'
import flowersLeftUrl from '../assets/flowers-left.webp'
import flowersRightUrl from '../assets/flowers-right.webp'
// The invitation's own lettering, lifted off the picture line by line so it can be animated
// (made by scripts/make_textures.py; laid over the picture, it is exactly the original).
import letteringLayout from '../assets/invitation-text.json'
// The next page, reached by swiping up: the families and the invitation to the wedding. Its
// picture (families.webp) without its wording, which is laid over it as its own layers (made by
// scripts/make_textures.py from the two), so the wording can be animated
import familiesPlainUrl from '../assets/families-plain.webp'
import familiesTextLayout from '../assets/families-text.json'
// …built up from its own layers so each can move on its own (made by
// scripts/make_families_layers.py; stacked, they are exactly the picture): the pond alone, and over
// it the petals floating on it, the lily pads and lotus flowers, the stones and the peacock feather
import familiesBackdropUrl from '../assets/families-backdrop.webp'
import familiesLayout from '../assets/families-layers.json'
// where that page's water may move: all of the pond, as everything on it is a layer of its own
import familiesPondUrl from '../assets/families-pond.png'
import familiesShineUrl from '../assets/families-shine.webp'
import familiesShineGlowUrl from '../assets/families-shine-glow.webp'
// The third page: the schedule of the wedding festivities…
import festivitiesUrl from '../assets/festivities.webp'
// …built up from its own layers so each can move on its own (made by scripts/make_festivities.py;
// stacked, they are exactly the picture): the sky, the wording and the events' pictures on it,
// then back to front the pillar with its steps, the pond, Krishna, the swan, the lotus, Radha and
// the flowers out of focus in the bottom corners
import festivitiesBackdropUrl from '../assets/festivities-backdrop.webp'
import festivitiesLayout from '../assets/festivities-layers.json'
import festivitiesTextLayout from '../assets/festivities-text.json'
// the gold of the turmeric beside the Haldi, for a glint across it (made by scripts/make_festivities.py)
import festivitiesTurmericShineUrl from '../assets/festivities-icon-1-shine.webp'
import festivitiesTurmericGlowUrl from '../assets/festivities-icon-1-shine-glow.webp'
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
import venueShineUrl from '../assets/venue-code-shine.webp'
import venueShineGlowUrl from '../assets/venue-code-shine-glow.webp'
import venueLotusLayout from '../assets/venue-lotus.json'
// The sixth page: a marble terrace by a lake at sunset, the palace across the water…
import lakesideUrl from '../assets/lakeside.webp'
// …built up from its own layers so each can move on its own (made by scripts/make_lakeside.py from
// the hand-made layers for it; stacked, they are the picture): the sky, then back to front the
// lake with the palace and the hills, the terrace, the sun low behind the leaves, the flowering
// vines framing it all and the sun's glow and rays over them
import lakesideBackdropUrl from '../assets/lakeside-backdrop.webp'
import lakesideLayout from '../assets/lakeside-layers.json'
// …and what moves on it at rest: the lake rippling, the flowers in the breeze and the lotus in the
// golden bowl (made by scripts/make_lakeside.py)
import lakesideLivingMapUrl from '../assets/lakeside-living-map.png'
// …and its wording, the RSVP, piece by piece, with its "RSVP NOW" button (made by the same script)
import lakesideTextLayout from '../assets/lakeside-text.json'
import LivingPicture from './LivingPicture.jsx'
import PetalFall, { WISTERIA } from './PetalFall.jsx'
import PondPetals from './PondPetals.jsx'
import RisingSparkles from './RisingSparkles.jsx'
import { angleFrom, phoneTilt } from './phoneTilt'
import { INVITATION_BREEZE, NIGHT_BREEZE, POND, WATERFALL } from '../gl/pictureShaders'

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
// the lotus page's wording, line by line, top to bottom (the parents' names lettered in by
// scripts/make_wording.py, as are the festivities page's events and the ceremony's day and time)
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
// The invitation in layers, back to front: the bushes along the bottom, the pillar with its vines,
// Radha, the balcony (in front of her below its rail) and Krishna, over the sky
const INVITATION_FILES = import.meta.glob('../assets/invitation-{bushes,pillar,radha,balcony,krishna}.webp', {
  eager: true,
  import: 'default',
})
const INVITATION_LAYERS = invitationLayout.layers.map(placedIn(INVITATION_FILES))
// The lotus between their hands glowing: its light, where it sits on the picture, and the tiny
// specks of golden light rising from it, past Radha's fingers, fading before her wrist (see
// RisingSparkles for what each setting means)
const LOTUS_GLOW = placedIn({})(invitationLayout.lotus).box
// The dark smoky haze behind the wording, where it sits on the picture, and how it gathers in
// behind the lettering as the lines pull in: fading in while it draws in a little from larger,
// about the middle of the wording
// A glint of light sliding down the gilded pillar and the carved balcony every few seconds, once
// the page has settled, shaped by their gold (as the shine on the venue page's QR code)
const PILLAR_SHINE_BOX = placedIn({})(invitationLayout.pillarShine).box
const PILLAR_SHINE = [
  ['invite__shine invite__shine--down invite__shine--glow', invitationPillarShineGlowUrl],
  ['invite__shine invite__shine--down', invitationPillarShineUrl],
].map(([className, url]) => ({ className, mask: { WebkitMaskImage: `url(${url})`, maskImage: `url(${url})` } }))
const PILLAR_SHINE_TIMING = { duration: 2.6, ease: 'easeInOut', repeat: Infinity, repeatDelay: 6, delay: 2 }
const HAZE = placedIn({})(invitationLayout.haze)
const HAZE_ORIGIN = `${(HAZE.x + HAZE.w / 2) * 100}% ${(HAZE.y + HAZE.h / 2) * 100}%`
const HAZE_FROM = 1.12
const HAZE_IN = {
  opacity: { duration: 1.6, delay: 0.25, ease: 'easeOut' },
  scale: { duration: 2.2, delay: 0.25, ease: [0.22, 1, 0.36, 1] },
}
const LOTUS_SPARKLES = {
  most: 12,
  first: 4,
  born: { u: [0.61, 0.7], v: [0.765, 0.782] },
  rise: [0.008, 0.016],
  life: [3, 5.5],
  size: [0.0045, 0.01],
  sway: [0.002, 0.007],
  gone: [0.66, 0.72],
}
const CEREMONY_LAYERS = ceremonyLayout.layers.map(placed)
// (it travels with the arch as the page comes and goes)
const CEREMONY_GLOW = { ...placed(ceremonyGlowLayout), name: 'arch' }

// Floating lotus: each flower on the ceremony page's pond bobs, drifts a little to and fro and
// rocks about its base, each in its own time (the two large ones, with their lily pads, more
// slowly and less steeply). How far, in pixels of the picture, becomes a share of each flower's
// own size.
const unit = (i, k) => (((Math.sin((i + 1) * 12.9898 + k * 78.233) * 43758.5453) % 1) + 1) % 1
const floating = (piece, i, big) => {
  const reach = big ? 6 : 3 + 1.5 * Math.min(1, (piece.w * 1125) / 60) // pixels of the picture
  return {
    '--bob': `${(reach / (piece.h * 2000)) * 100}%`,
    '--sway': `${((reach * 0.8) / (piece.w * 1125)) * 100}%`,
    '--tilt': `${big ? 0.7 : 1.8}deg`,
    '--bob-time': `${(big ? 4.2 : 3) + unit(i, 1) * 1.8}s`,
    '--sway-time': `${(big ? 5.6 : 4.2) + unit(i, 2) * 2.4}s`,
    '--bob-delay': `${-unit(i, 3) * 5}s`,
    '--sway-delay': `${-unit(i, 4) * 7}s`,
  }
}
const CEREMONY_LOTUS = ceremonyLotusLayout.pieces.map((piece, i) => ({
  ...placed(piece),
  float: floating(piece, i, piece.w > 0.15),
}))
const CEREMONY_TEXT = ceremonyTextLayout.lines.map(placed)

// the lotus page's layers on its pond, back to front, each where it sits on the picture: the
// petals floating on it, one by one; the lily pads, pad by pad, with the clover between them and
// each lotus flower resting on its pad; the stones; the peacock feather
const FAMILIES_FILES = import.meta.glob(
  ['../assets/families-{clover,stones,feather}.webp', '../assets/families-{petal,pad,flower}-*.webp'],
  { eager: true, import: 'default' },
)
const placedFamilies = placedIn(FAMILIES_FILES)
const FAMILIES_LAYERS = Object.fromEntries(familiesLayout.layers.map((layer) => [layer.name, placedFamilies(layer)]))
const FAMILIES_CLOVER = placedFamilies(familiesLayout.lotus.clover)
// Floating lily pads: each pad (or clump of pads) bobs, drifts a little to and fro and turns a
// little about its middle, each in its own time (the large ones more slowly and less steeply), as
// the ceremony page's lotus do; a lotus flower rides on its pad and rocks gently on it about its
// heart, in its own time again. The pads with a flower come last, so no other pad covers a flower.
const FAMILIES_PADS = familiesLayout.lotus.pads
  .map((pad, i) => {
    const flower = pad.flower && {
      src: FAMILIES_FILES[`../assets/${pad.flower.file}`],
      // (where it sits on its pad, as a share of the pad)
      box: {
        left: `${((pad.flower.x - pad.x) / pad.w) * 100}%`,
        top: `${((pad.flower.y - pad.y) / pad.h) * 100}%`,
        width: `${(pad.flower.w / pad.w) * 100}%`,
        height: `${(pad.flower.h / pad.h) * 100}%`,
      },
      rock: {
        transformOrigin: `${pad.flower.ox * 100}% ${pad.flower.oy * 100}%`,
        '--tilt': `${(1.6 + unit(i + 80, 5) * 0.8).toFixed(2)}deg`,
        '--tilt-2': `${(0.8 + unit(i + 80, 6) * 0.4).toFixed(2)}deg`,
        '--rock-time': `${(4.4 + unit(i + 80, 7) * 1.8).toFixed(2)}s`,
        '--rock-time-2': `${(6.8 + unit(i + 80, 8) * 2.6).toFixed(2)}s`,
        '--rock-delay': `${(-unit(i + 80, 9) * 6).toFixed(2)}s`,
        '--rock-delay-2': `${(-unit(i + 80, 10) * 9).toFixed(2)}s`,
      },
    }
    return { ...placedFamilies(pad), float: floating(pad, i + 80, pad.w > 0.15), flower }
  })
  .sort((a, b) => Boolean(a.flower) - Boolean(b.flower))
// Drifting petals: each petal floating on the pond drifts slowly a few pixels (of the picture)
// this way and that and turns a little, each its own way and in its own time
const FAMILIES_PETALS = familiesLayout.petals.map((petal, i) => {
  const reach = 3 + unit(i + 100, 1) * 2.5
  const way = unit(i + 100, 2) * Math.PI * 2
  return {
    ...placedFamilies(petal),
    drift: {
      '--dx': `${((reach * Math.cos(way)) / (petal.w * 1125)) * 100}%`,
      '--dy': `${((reach * Math.sin(way)) / (petal.h * 2000)) * 100}%`,
      '--turn': `${(5 + unit(i + 100, 3) * 5).toFixed(2)}deg`,
      '--drift-time': `${(7 + unit(i + 100, 4) * 5).toFixed(2)}s`,
      '--turn-time': `${(5.5 + unit(i + 100, 5) * 4).toFixed(2)}s`,
      '--drift-delay': `${(-unit(i + 100, 6) * 12).toFixed(2)}s`,
      '--turn-delay': `${(-unit(i + 100, 7) * 10).toFixed(2)}s`,
    },
  }
})
// The peacock feather on the water: it rocks slowly about its middle, and rises and settles a
// little (a few pixels of the picture) as the water lifts it
const FAMILIES_FEATHER_DRIFT = {
  '--dx': `${(1.5 / 748) * 100}%`,
  '--dy': `${(2.5 / 363) * 100}%`,
  '--lift': 1.01,
  '--turn': '0.9deg',
  '--drift-time': '5.8s',
  '--turn-time': '8.6s',
  '--drift-delay': '-2.1s',
  '--turn-delay': '-5.3s',
}

// the festivities page's layers (the pillar, the pond, Krishna, the swan, the lotus, Radha and the
// flowers out of focus, back to front) over its sky, and its wording, piece by piece, top to
// bottom, with the events' pictures, each where it sits on the picture
const FESTIVITIES_FILES = import.meta.glob('../assets/festivities-*.webp', { eager: true, import: 'default' })
const placedFestivities = placedIn(FESTIVITIES_FILES)
const FESTIVITIES_LAYERS = festivitiesLayout.layers.map(placedFestivities)
const FESTIVITIES_TEXT = festivitiesTextLayout.lines.map(placedFestivities)
const FESTIVITIES_ICONS = festivitiesTextLayout.icons.map(placedFestivities)
// Floating lotus and swan: each lotus on the festivities page's pond (the two with their lily pads
// more slowly and less steeply) bobs, drifts a little to and fro and rocks about its base, each in
// its own time, as on the ceremony page; the swan rides the water more gently still. The lotus on
// the ledge stays put.
const FESTIVITIES_LOTUS = festivitiesLayout.lotus.map((piece, i) => ({
  ...placedFestivities(piece),
  float: floating(piece, i + 20, piece.w > 0.09),
}))
const FESTIVITIES_SWAN_FLOAT = {
  '--bob': `${(2.5 / 144) * 100}%`,
  '--sway': `${(2 / 106) * 100}%`,
  '--tilt': '0.8deg',
  '--bob-time': '4.6s',
  '--sway-time': '6.4s',
  '--bob-delay': '-1.3s',
  '--sway-delay': '-2.9s',
}
// Twinkling stars: a few of the stars in the open sky of the festivities page (pixels of the
// picture), each brightening softly and dimming again now and then, in its own time
const FESTIVITIES_STARS = [
  [133, 42], [637, 38], [38, 262], [68, 468], [785, 372], [56, 643],
  [81, 974], [822, 1086], [1035, 906], [653, 1223], [453, 1254], [502, 1452],
].map(([x, y], i) => ({
  left: `${(x / 1125) * 100}%`,
  top: `${(y / 2000) * 100}%`,
  '--twinkle-time': `${(5.5 + unit(i + 60, 1) * 5).toFixed(2)}s`,
  '--twinkle-delay': `${(-unit(i + 60, 2) * 10).toFixed(2)}s`,
}))
// Living pictures beside the events: the mehendi pattern turns very slowly about its middle (the
// point it turns from); the turmeric has a glint of gold sweeping across it every few seconds,
// shaped by its bowl and the turmeric heaped in it (as the shine on the venue page's QR code)
const FESTIVITIES_ICON_LIFE = {
  mehendi: { className: 'invite__icon--spin', origin: '49.2% 49.4%' },
}
const TURMERIC_SHINE = [
  ['invite__shine invite__shine--glow', festivitiesTurmericGlowUrl],
  ['invite__shine', festivitiesTurmericShineUrl],
].map(([className, url]) => ({ className, mask: { WebkitMaskImage: `url(${url})`, maskImage: `url(${url})` } }))

// the venue page's layers (the garden, the pond, the pavilion, the birds, the lotus, the arch and
// the venue's emblem, back to front) over its sky, and its wording, piece by piece, top to bottom
// (the QR code as it is, the rest as light), each where it sits on the picture
const VENUE_FILES = import.meta.glob('../assets/venue-*.webp', { eager: true, import: 'default' })
const placedVenue = placedIn(VENUE_FILES)
const VENUE_LAYERS = venueLayout.layers.map(placedVenue)
const VENUE_TEXT = venueTextLayout.lines.map(placedVenue)
const VENUE_CODE = placedVenue(venueTextLayout.code)
// where a tap opens the map: the code and its caption
const VENUE_LINK_BOX = placedIn({})(venueTextLayout.link).box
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
// the lakeside page's layers (the lake, the terrace, the sun, the flowers and the sun's glow, back
// to front) over its sky, each where it sits on the picture
const LAKESIDE_FILES = import.meta.glob('../assets/lakeside-*.webp', { eager: true, import: 'default' })
const LAKESIDE_LAYERS = lakesideLayout.layers.map(placedIn(LAKESIDE_FILES))
// the sun's glow is over all the rest, even what moves at rest (the page, drawn moving, under it)
const LAKESIDE_GLOW = LAKESIDE_LAYERS.find((layer) => layer.name === 'glow')
const LAKESIDE_BELOW = LAKESIDE_LAYERS.filter((layer) => layer !== LAKESIDE_GLOW)
const LAKESIDE_LIVING = placedIn(LAKESIDE_FILES)(lakesideLayout.living)
// the RSVP on its sky, piece by piece, top to bottom, and the button under it: the button's picture
// (with its shadow round it) placed on the button itself, the part that takes a tap
const LAKESIDE_TEXT = lakesideTextLayout.lines.map(placedIn(LAKESIDE_FILES))
const LAKESIDE_BUTTON = placedIn(LAKESIDE_FILES)(lakesideTextLayout.button)
const LAKESIDE_LINK_BOX = placedIn({})(lakesideTextLayout.link).box
const LAKESIDE_BUTTON_ART = (({ button: b, link: l }) => ({
  left: `${((b.x - l.x) / l.w) * 100}%`,
  top: `${((b.y - l.y) / l.h) * 100}%`,
  width: `${(b.w / l.w) * 100}%`,
  height: `${(b.h / l.h) * 100}%`,
}))(lakesideTextLayout)
// where "RSVP NOW" leads: the RSVP form (opened in a new tab, so the card stays open behind it)
const LAKESIDE_RSVP_LINK =
  'https://docs.google.com/forms/d/e/1FAIpQLSeQ7ABRQuJK7EfUMqUNgQNALAv09-07-U8dXN_LlgGhTfErPw/viewform?usp=publish-editor'
// a glint of gold sweeping across the button's rim and letters every few seconds, once it has been
// unveiled (as across the venue page's QR code)
const LAKESIDE_SHINE = [
  ['invite__shine invite__shine--glow', LAKESIDE_FILES['../assets/lakeside-rsvp-shine-glow.webp']],
  ['invite__shine', LAKESIDE_FILES['../assets/lakeside-rsvp-shine.webp']],
].map(([className, url]) => ({ className, mask: { WebkitMaskImage: `url(${url})`, maskImage: `url(${url})` } }))
// The glow breathes and its rays drift slowly to and fro, about the sun
const LAKESIDE_SUN_ORIGIN = `${((lakesideLayout.sun.x - LAKESIDE_GLOW.x) / LAKESIDE_GLOW.w) * 100}% ${
  ((lakesideLayout.sun.y - LAKESIDE_GLOW.y) / LAKESIDE_GLOW.h) * 100
}%`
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
// The ceremony, festivities and venue pages' wording unveils quicker than first timed: each piece
// starts, and moves, in this share of the time
const QUICKER = 0.55
const quicker = (unveil) => {
  const scaled = (t) => ({
    ...t,
    ...(t.duration != null && { duration: t.duration * QUICKER }),
    ...(t.delay != null && { delay: t.delay * QUICKER }),
  })
  const transition = scaled(unveil.transition)
  // (and the timings given property by property)
  for (const [key, value] of Object.entries(transition))
    if (value && typeof value === 'object' && !Array.isArray(value)) transition[key] = scaled(value)
  return { ...unveil, transition }
}
const CEREMONY_REVEAL = CEREMONY_TEXT.map((_, i) => quicker(CEREMONY_UNVEIL[i] ?? riseUp(2.2 + i * 0.2)))

// Unveiling the venue page's wording, each time the page arrives, in the same spirit: the peacock
// feather floats down like a falling leaf and the ornament beneath it opens out; "Venue &
// Location" is written in by a soft sweep and its ornament opens out; the venue's golden emblem
// rises; the pin drops in with a small bounce; the venue's name and its city rise one after the
// other; the ornament beneath them opens out; last, the QR code opens out and "Scan for Location"
// rises under it. One entry per piece of venue-text.json, top to bottom, then the emblem and the
// code.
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
  riseUp(3.15),
  openOut(3.5),
  riseUp(4.2),
]
const VENUE_EMBLEM_UNVEIL = quicker({
  from: { opacity: 0, y: 22 },
  to: { opacity: 1, y: 0 },
  transition: { duration: 1.1, delay: 2.15, ease: [0.22, 0.6, 0.3, 1] },
})
const VENUE_CODE_UNVEIL = quicker({
  from: { opacity: 0, scale: 0.86 },
  to: { opacity: 1, scale: 1 },
  transition: { duration: 0.95, delay: 3.8, ease: UNVEIL_EASE },
})
const VENUE_REVEAL = VENUE_TEXT.map((_, i) => quicker(VENUE_UNVEIL[i] ?? riseUp(2.9 + i * 0.2)))
// where the QR code leads (the venue's place on the map): a tap on the code goes there too, as a
// guest reading the card on their phone cannot scan the code on its own screen
const VENUE_MAP_LINK =
  'https://www.google.com/maps/search/?api=1&query=The+Bliss+at+Aubrey%2C+4381+US-377%2C+Aubrey%2C+TX+76227'
// a glint of light sweeping across the QR code's gold every
// few seconds, once it has been unveiled, shaped by it as the shine on "Wedding" is by its letters
const VENUE_SHINE = [
  ['invite__shine invite__shine--glow', venueShineGlowUrl],
  ['invite__shine', venueShineUrl],
].map(([className, url]) => ({ className, mask: { WebkitMaskImage: `url(${url})`, maskImage: `url(${url})` } }))
// a few lilac petals drifting down from the wisteria: from above the arch's two sides, small (as a
// wisteria's petals are), in a lighter breeze than the invitation's, so those from the right stay
// on the page a while
const VENUE_PETALS_FROM = [[-0.04, 0.3], [0.55, 0.95]]
// (the band of light, slanted and on a ground 2.6 times the code's width, still lit a strip of the
// code's left edge at 100% and of its lower right corner at 0%: it waits from 125% and stops at -25%,
// wholly off the code, so nothing shows before the code is unveiled or between glints; at the
// speed and every 6.7 seconds as before)
const VENUE_SHINE_FROM = { backgroundPosition: '125% 0%' }
const VENUE_SHINE_TO = { backgroundPosition: '-25% 0%' }
const VENUE_SHINE_TIMING = { duration: 2.55, ease: 'easeInOut', repeat: Infinity, repeatDelay: 4.15, delay: 4.7 * QUICKER }

// Unveiling the festivities page's wording, each time the page arrives: the ornament at the top
// draws out to either side from the flower at its middle; "Wedding" and "Festivities" are written
// in by a soft sweep from left to right; the ornament beneath them draws out; then event by event,
// its picture pops up with a small bounce, its name, date and time rise, and the divider beneath
// draws out from its flower (the last one the closing ornament). When each piece of
// festivities-text.json starts, top to bottom (seconds after the page arrives, before all of it
// is quickened by QUICKER):
const FESTIVITIES_UNVEIL_AT = [0.1, 0.4, 0.9, 1.6, 2.0, 2.3, 2.5, 2.8, 3.0, 3.3, 3.5, 3.8]
const drawOut = ([l, r], delay) => {
  const flower = `inset(-30% ${((1 - r) * 100).toFixed(1)}% -30% ${(l * 100).toFixed(1)}%)`
  return {
    from: { opacity: 0, clipPath: flower },
    to: { opacity: [0, 1, 1], clipPath: [flower, flower, 'inset(-30% 0% -30% 0%)'] },
    transition: { duration: 1.5, delay, times: [0, 0.3, 1], ease: UNVEIL_EASE },
  }
}
const sweepIn = (delay) => ({
  from: { '--sweep': '100%' },
  to: { '--sweep': '0%' },
  transition: { duration: 1.4, delay, ease: 'easeInOut' },
  sweep: true,
})
const popIn = (delay) => ({
  from: { opacity: 0, scale: 0.55 },
  to: { opacity: 1, scale: [0.55, 1.1, 0.97, 1] },
  transition: {
    opacity: { duration: 0.3, delay },
    scale: { duration: 0.8, delay, times: [0, 0.5, 0.78, 1], ease: 'easeOut' },
  },
})
// Unveiling the lakeside page's RSVP, each time the page arrives, in the same spirit: the lotus
// draws out along its lines; "KINDLY REPLY" draws out from its words along the lines either side;
// "RSVP" is written in by a soft sweep; the divider beneath draws out from its flower; the
// invitation to reply rises, line by line; the button comes up, and the glint begins to cross it;
// last, the closing divider draws out. When each piece of lakeside-text.json starts, top to bottom
// (seconds after the page arrives, before all of it is quickened by QUICKER), and the button:
const LAKESIDE_UNVEIL_AT = [0.1, 0.4, 0.85, 1.75, 2.05, 2.25, 2.45, 3.45]
const LAKESIDE_REVEAL = lakesideTextLayout.lines.map((piece, i) => {
  const at = LAKESIDE_UNVEIL_AT[i] ?? 2 + i * 0.2
  if (piece.flower) return quicker(drawOut(piece.flower, at))
  return quicker(piece.sweep ? sweepIn(at) : riseUp(at))
})
const LAKESIDE_BUTTON_UNVEIL = quicker({
  from: { opacity: 0, y: 14, scale: 0.94 },
  to: { opacity: 1, y: 0, scale: 1 },
  transition: { duration: 0.95, delay: 2.85, ease: UNVEIL_EASE },
})
const LAKESIDE_SHINE_TIMING = { duration: 2.2, ease: 'easeInOut', repeat: Infinity, repeatDelay: 4.6, delay: 4.1 * QUICKER }
const FESTIVITIES_UNVEIL = festivitiesTextLayout.lines.map((piece, i) => {
  const at = FESTIVITIES_UNVEIL_AT[i] ?? 2 + i * 0.2
  if (piece.flower) return quicker(drawOut(piece.flower, at))
  return quicker(i < 3 ? sweepIn(at) : riseUp(at))
})
// each event's picture just before its name
const FESTIVITIES_ICON_UNVEIL = festivitiesTextLayout.icons.map((icon) =>
  quicker(popIn((FESTIVITIES_UNVEIL_AT[icon.row] ?? 2) - 0.1)),
)
const TURMERIC_SHINE_TIMING = { duration: 1.4, ease: 'easeInOut', repeat: Infinity, repeatDelay: 6.5, delay: 2.8 * QUICKER }

// Pop-up book: as the ceremony page comes and goes, its layers move at their own speeds, the
// nearer the faster. The backdrop and its wording go with the page, then the arch, the water, the
// couple and, nearest of all, the lotus. Each lags behind as the page arrives and runs ahead as it
// leaves (by these shares of the picture's height), then springs into its place once the page
// has settled.
// the six pages, by number: each has a resting place for a swipe
const PAGE_STOPS = [0, 1, 2, 3, 4, 5]

const POP = { arch: [5, -3], water: [9, -6], couple: [13, -9], lotus: [20, -14] }
// The venue page, the same way: the sky, its wording and the venue's emblem go with the page; then
// the garden, the pond, the pavilion, its birds (a touch behind it) and, nearest of all, the
// lotus. The arch, hanging over the wording, runs ahead instead: it drops into place from above
// and settles like a garland
const VENUE_POP = { arch: [-5, 3], garden: [5, -3], water: [8, -5], pavilion: [11, -7], birds: [12, -8], lotus: [18, -12] }
// The festivities page, the same way: the sky and its wording go with the page; then the pillar
// with its vines and steps and the lotus on the ledge (the farthest, so the least), the pond (a
// little more, the steps going on under it), Krishna, the swan, the lotus on the water, Radha and,
// nearest of all, the flowers out of focus in the bottom corners
const FESTIVITIES_POP = {
  pillar: [4, -3],
  ledge: [4, -3],
  water: [5.5, -4],
  krishna: [9, -6],
  swan: [10, -7],
  lotus: [12, -8],
  radha: [14, -10],
  near: [20, -14],
}
// The lotus page, the same way: the pond and its wording go with the page; then the petals
// floating on it, the lily pads and lotus flowers (going on above the top, so none is ever cut
// off as they come), the peacock feather and, nearest of all, the stones
const FAMILIES_POP = { petals: [6, -4], lotus: [9, -6], feather: [12, -8], stones: [16, -11] }
// The lakeside page, the same way: the sky, the sun and its glow go with the page; then the lake
// with the palace, the terrace and, nearest of all, the flowers framing it
const LAKESIDE_POP = { lake: [4, -3], terrace: [8, -5], flowers: [15, -10] }
// a few pink petals drifting down from the flowers along the top
const LAKESIDE_PETALS_FROM = [[0, 0.75], [0.82, 1]]
const POP_SPRING = { stiffness: 140, damping: 16, mass: 1 }

// Pop-up book on the first page, gently: as the clouds clear, the whole picture settles into place
// from a touch closer, and within it its layers glide the last little way each at its own speed:
// the pillar and its balcony from the right with Radha leaning over it, the bushes up from below
// and, last, Krishna forward, so their hands meet at the lotus as all comes to rest. As the page
// is swiped away they part a little again, like a pop-up book closing. Only a little either way
// (a few percent), and easing to a stop with no overshoot: further, and the gaps they open show
// what is painted behind them.
// `from`: where each starts (shares of the picture, and its size), after `delay` seconds; `away`:
// how far it has parted (percent, and its size) once the next page has covered it. Krishna grows
// from about his own middle.
const INVITE_ARRIVE_FROM = 1.04
const INVITE_ARRIVE = { duration: 2.4, delay: 0.15, ease: [0.22, 0.61, 0.36, 1] }
const PALACE_POP = { from: { x: '2%' }, delay: 0.3, away: { x: 2 } }
const INVITATION_POP = {
  pillar: PALACE_POP,
  radha: PALACE_POP,
  balcony: PALACE_POP,
  bushes: { from: { y: '2.5%' }, delay: 0.45, away: { y: 2.5 } },
  krishna: { from: { y: '1.8%', scale: 0.98 }, delay: 0.6, away: { y: 1.5, scale: 0.985 }, origin: '48% 87%' },
}
// (each as slow as the picture's own settling, starting a little after it)
const ARRIVE = { duration: 2.4, ease: [0.22, 0.61, 0.36, 1] }
// Tilt depth within the picture: as a camera focused on the couple, so tilting the phone slides
// the open sky behind them the other way (pixels, at the fullest tilt; up and down a little
// less), while the lettering, the petals and the out-of-focus flowers in front move with it. The
// palace, the couple and the bushes hold still together (painted as one, they have nothing
// behind their edges to show), and so does the sky right round them, their glow in it; the sky
// beyond slides, the two meeting softly.
const SKY_DEPTH = -8

// Rise from the water: each line of the lotus page's wording floats up and settles, top to
// bottom, whenever the page arrives
const RISE_FROM = { opacity: 0, y: 26, scaleY: 0.85 }
const RISE_TO = { opacity: 1, y: 0, scaleY: 1 }
const RISE = { duration: 0.8, ease: [0.22, 0.6, 0.3, 1] }
const RISE_DELAY = 0.1
const RISE_STAGGER = 0.1      // (twelve lines, all up in two seconds)

// Gold shimmer: once the wording has risen, a band of warm light sweeps across "Circle of
// Promises" (the last line) every few seconds, shaped by its letters (families-shine.webp, made
// with them by scripts/make_wording.py, which covers the top of that line, 236 pixels of the
// picture's 2000: the words, not the ornament beneath them)
const WEDDING = familiesTextLayout.lines[familiesTextLayout.lines.length - 1]
const SHINE_BOX = {
  left: `${WEDDING.x * 100}%`,
  top: `${WEDDING.y * 100}%`,
  width: `${WEDDING.w * 100}%`,
  height: `${(236 / 2000) * 100}%`,
}
const SHINE_MASK = { WebkitMaskImage: `url(${familiesShineUrl})`, maskImage: `url(${familiesShineUrl})` }
const SHINE_GLOW_MASK = { WebkitMaskImage: `url(${familiesShineGlowUrl})`, maskImage: `url(${familiesShineGlowUrl})` }
const SHINE_DELAY = RISE_DELAY + (familiesTextLayout.lines.length - 1) * RISE_STAGGER + RISE.duration + 0.3
// (from 112% to -12%: wholly off the words, so no glint rests on the C before they rise or on
// their ends between sweeps; at the speed and every 6.4 seconds as before)
const SHINE_FROM = { backgroundPosition: '112% 0%' }
const SHINE_TO = { backgroundPosition: '-12% 0%' }
const SHINE = { duration: 2.36, ease: 'easeInOut', repeat: Infinity, repeatDelay: 4.04, delay: SHINE_DELAY - 0.23 }

// A gentle pull-in: each line eases in from a little larger to its place, with no bounce, one
// after another in quick succession, then a glow sweeps over the names.
const PULL_FROM = 1.18 // how large each line starts
const PULL_DELAY = 0.2 // seconds after the card arrives
const PULL_STAGGER = 0.08
const PULL_SPRING = { type: 'spring', stiffness: 150, damping: 24, mass: 0.9 }
const PULL_FADE = { duration: 0.3, ease: 'easeOut' }
const LETTERING_SOFT = { duration: 1.2, delay: 0.3, ease: 'easeOut' }
const GLOW_START = 1.15 // as the last line lands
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
// (and at rest while the page is covered, starting again from here when it is uncovered)
const DRIFT_AT_REST = { scale: 1, x: '0%', y: '0%' }
const AT_ONCE = { duration: 0 }

/** Each page's whole picture, softly extended round it to fill the screen (see PageFill). */
const pageFills = [invitationUrl, familiesPlainUrl, festivitiesUrl, ceremonyUrl, venueUrl, lakesideUrl]
/** Everything the card shows, page by page. */
const cardPictures = [
  invitationBackdropUrl,
  ...INVITATION_LAYERS.map((layer) => layer.src),
  invitationPlainUrl,
  invitationSkyNearUrl,
  invitationLotusGlowUrl,
  invitationHazeUrl,
  invitationPillarShineUrl,
  invitationPillarShineGlowUrl,
  flowersLeftUrl,
  flowersRightUrl,
  ...LETTERING.map((l) => l.src),
  familiesPlainUrl,
  familiesBackdropUrl,
  ...FAMILIES_PETALS.map((l) => l.src),
  FAMILIES_CLOVER.src,
  ...FAMILIES_PADS.flatMap((l) => (l.flower ? [l.src, l.flower.src] : [l.src])),
  FAMILIES_LAYERS.stones.src,
  FAMILIES_LAYERS.feather.src,
  ...FAMILIES_TEXT.map((l) => l.src),
  familiesShineUrl,
  familiesShineGlowUrl,
  festivitiesBackdropUrl,
  ...FESTIVITIES_LAYERS.filter((l) => l.name !== 'lotus').map((l) => l.src),
  ...FESTIVITIES_LOTUS.map((l) => l.src),
  ...FESTIVITIES_TEXT.map((l) => l.src),
  ...FESTIVITIES_ICONS.map((l) => l.src),
  ceremonyBackdropUrl,
  ...CEREMONY_LAYERS.filter((l) => l.name !== 'lotus').map((l) => l.src),
  ...CEREMONY_LOTUS.map((l) => l.src),
  CEREMONY_GLOW.src,
  ...CEREMONY_TEXT.map((l) => l.src),
  venueBackdropUrl,
  ...VENUE_LAYERS.map((l) => l.src),
  ...VENUE_TEXT.map((l) => l.src),
  VENUE_CODE.src,
  VENUE_FALLS.src,
  venueFallsMapUrl,
  VENUE_BREEZE.src,
  venueBreezeMapUrl,
  venueShineUrl,
  venueShineGlowUrl,
  VENUE_LOTUS_REST.src,
  ...VENUE_LOTUS.map((l) => l.src),
  lakesideBackdropUrl,
  ...LAKESIDE_LAYERS.map((l) => l.src),
  LAKESIDE_LIVING.src,
  lakesideLivingMapUrl,
  ...LAKESIDE_TEXT.map((l) => l.src),
  LAKESIDE_BUTTON.src,
  ...pageFills,
]
/** All of it, each picture once (the lotus page's plain picture is one of its layers and also
 * its fill), so it can be decoded before the flight ends. */
export const invitationAssets = [...new Set(cardPictures)]

/**
 * A page's picture carried out to the edges of any screen: its blurred copy behind it, and, on a
 * screen wider than the picture (a computer's), a softly blurred reflection of each of its sides
 * right beside it, so the scene seems to go on past its edges (see .invite__mirror).
 */
function PageFill({ src }) {
  const picture = { backgroundImage: `url(${src})` }
  return (
    <>
      <div className="invite__fill" style={picture} aria-hidden="true" />
      <div className="invite__mirror invite__mirror--left" style={picture} aria-hidden="true" />
      <div className="invite__mirror invite__mirror--right" style={picture} aria-hidden="true" />
    </>
  )
}

/**
 * Its children, drawn again only when one of `unless` (everything in them that can change) has
 * changed. Each page of the card is wrapped in one, so it is drawn again only when something on it
 * changes, not every time any page comes or goes: drawing the whole card again, several times in
 * each swipe, made a page turn catch for a moment on a phone. Nothing is drawn until `when`.
 */
const Unchanged = memo(
  function Unchanged({ when = true, children }) {
    return when ? children : null
  },
  (before, now) =>
    before.when === now.when &&
    before.unless.length === now.unless.length &&
    before.unless.every((value, i) => Object.is(value, now.unless[i])),
)

/**
 * The destination: the wedding invitation artwork, shown whole, with a little more depth —
 * out-of-focus flowers close to us in the bottom corners and faint golden light falling from
 * the upper right. It mounts under the same mist the cloud flight ends in, then the mist clears
 * while the camera decelerates from close in to the full composition.
 *
 * Once it has settled, swiping up turns to the next pages: the families' invitation (with its
 * gently moving water), the wedding festivities (built up from its layers), the wedding
 * ceremony, the venue and location, then the lakeside at sunset.
 */
export default function Invitation({ onSettled }) {
  const reduce = useReducedMotion()
  // a piece of a page's wording, unveiled as the page arrives (when `shown`; simply there for
  // reduced motion)
  const unveiled = (shown, piece, unveil, className) =>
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
        animate={shown ? unveil.to : unveil.from}
        transition={shown ? unveil.transition : { duration: 0 }}
      />
    )
  const venueUnveiled = (piece, unveil, className) => unveiled(venueShown, piece, unveil, className)
  // a picture beside an event on the festivities page: popping up as its line arrives, then living
  // (turning, beating or catching a glint) while the page can be seen; still for reduced motion
  const festivitiesIcon = (piece, i) => {
    if (reduce) return <img key={piece.file} src={piece.src} alt="" draggable="false" style={piece.box} />
    const { className, origin } = FESTIVITIES_ICON_LIFE[piece.name] ?? {}
    const unveil = FESTIVITIES_ICON_UNVEIL[i]
    return (
      <motion.div
        key={piece.file}
        className="invite__icon"
        style={piece.box}
        initial={unveil.from}
        animate={festivitiesShown ? unveil.to : unveil.from}
        transition={festivitiesShown ? unveil.transition : { duration: 0 }}
      >
        <img className={className} src={piece.src} alt="" draggable="false" style={{ transformOrigin: origin }} />
        {piece.name === 'haldi' &&
          festivitiesShown &&
          TURMERIC_SHINE.map(({ className: shine, mask }) => (
            <motion.div
              key={shine}
              className={shine}
              style={{ inset: 0, ...mask }}
              initial={{ backgroundPosition: '100% 0%' }}
              animate={{ backgroundPosition: '0% 0%' }}
              transition={TURMERIC_SHINE_TIMING}
            />
          ))}
      </motion.div>
    )
  }
  // the festivities page's layers that move by themselves (for all but reduced motion), while the
  // page can be seen: the lotus on the water, flower by flower, and the swan, floating
  const festivitiesFloating = (layer) => {
    if (layer.name === 'lotus')
      return FESTIVITIES_LOTUS.map((piece) => (
        <div key={piece.file} className="invite__float" style={{ ...piece.box, ...piece.float }}>
          <img src={piece.src} alt="" draggable="false" />
        </div>
      ))
    if (layer.name === 'swan')
      return (
        <div className="invite__float" style={{ ...layer.box, ...FESTIVITIES_SWAN_FLOAT }}>
          <img src={layer.src} alt="" draggable="false" />
        </div>
      )
    return null
  }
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
            warm={furthest >= 3}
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
  // Scrolling is held until the card has come to rest, so the arrival is never interrupted.
  const [ready, setReady] = useState(false)
  // the first page's layers have glided into place, and it is not being swiped away: only then
  // do its flowers sway (drawn over the picture as it rests)
  const [inviteArrived, setInviteArrived] = useState(false)
  const [inviteStill, setInviteStill] = useState(true)
  const breezeOn = inviteArrived && inviteStill
  const [scrolled, setScrolled] = useState(false)
  // the lotus page is at least partly on screen (its water only moves while it can be seen)
  const [lotusInView, setLotusInView] = useState(false)
  // the invitation page is at least partly on screen (its petals only fall while it can be seen)
  const [inviteInView, setInviteInView] = useState(true)
  const [festivitiesInView, setFestivitiesInView] = useState(false)
  const [ceremonyInView, setCeremonyInView] = useState(false)
  const [venueInView, setVenueInView] = useState(false)
  const [venueSettled, setVenueSettled] = useState(false)
  const [lakesideInView, setLakesideInView] = useState(false)
  const [lakesideSettled, setLakesideSettled] = useState(false)
  const [lakesideShown, setLakesideShown] = useState(false)
  // the furthest page come to rest on: the moving pictures of the page after it are set up while
  // it is looked at, so they are ready by the time that page is reached
  const [furthest, setFurthest] = useState(0)
  // How many of the pages are put together. Only the first two at first: the rest, a page at a
  // time once the card has arrived, whenever the browser has a moment, so putting them together
  // never holds up the arrival (they are two swipes away). Swiping on sooner puts them together
  // as they are needed.
  const [built, setBuilt] = useState(2)
  // the lotus page's wording rises from the water on each arrival; it goes back under (out of
  // sight) once the page is fully off screen, so it is ready to rise again
  const [familiesShown, setFamiliesShown] = useState(false)
  // the same for the ceremony page's wording, which is unveiled on each arrival
  const [festivitiesShown, setFestivitiesShown] = useState(false)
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
  const landPetal = useCallback((u, v, strength) => pondRef.current?.rippleAt(u, v, strength), [])

  // the breeze, while flowers it moves are drawn (the invitation's, the venue's and the
  // lakeside's, each once its page has settled): only then, as its gusts keep the page busy
  // every frame
  const breezy = breezeOn || venueSettled || lakesideSettled
  const wind = useMotionValue(GUSTS[0])
  useEffect(() => {
    if (reduce || !breezy) return
    const gusts = animate(wind, GUSTS, GUST_CYCLE)
    return () => gusts.stop()
  }, [reduce, breezy, wind])

  // the next page put together, once the card has arrived (straight away for reduced motion, where
  // nothing arrives) and the browser has a moment, a little at a time between the frames of
  // whatever is moving
  useEffect(() => {
    if (!(inviteArrived || reduce) || built >= 6) return
    const next = () => startTransition(() => setBuilt((was) => Math.min(6, was + 1)))
    if (window.requestIdleCallback) {
      const id = requestIdleCallback(next, { timeout: 400 })
      return () => cancelIdleCallback(id)
    }
    const timer = setTimeout(next, 100)
    return () => clearTimeout(timer)
  }, [inviteArrived, reduce, built])

  // Tilt depth on the invitation: tilting the phone (or moving the mouse on a computer) shifts
  // the titles, the falling petals and the nearest flowers one way and the open sky behind the
  // couple the other, the nearer or farther the more, so the page feels layered.
  // -1 … 1 each way, eased by a spring.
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
  const skyX = useTransform(tx, (v) => v * SKY_DEPTH)
  const skyY = useTransform(ty, (v) => v * SKY_DEPTH * 0.7)
  useEffect(() => {
    const el = scrollRef.current
    if (reduce || !inviteInView || !el) return
    const clamp = (v) => Math.max(-1, Math.min(1, v))
    let rest = null
    // the phone's tilt, measured from how it is being held (which slowly becomes the new rest)
    const onTilt = (e) => {
      const tilt = phoneTilt(e)
      if (!tilt) return
      if (!rest) rest = { ...tilt }
      rest.lean += angleFrom(tilt.lean, rest.lean) * 0.01
      rest.tip += angleFrom(tilt.tip, rest.tip) * 0.01
      tiltX.set(clamp(angleFrom(tilt.lean, rest.lean) / 16))
      tiltY.set(clamp(angleFrom(tilt.tip, rest.tip) / 16))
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
    setInviteStill(v < 0.003)
    setFestivitiesInView(v > 1.001 && v < 2.999)
    setCeremonyInView(v > 2.001 && v < 3.999)
    setVenueInView(v > 3.001 && v < 4.999)
    setVenueSettled(v > 3.995 && v < 4.005)
    setLakesideInView(v > 4.001)
    setLakesideSettled(v > 4.995)
    const page = Math.round(v)
    if (Math.abs(v - page) < 0.005) setFurthest((was) => Math.max(was, page))
    if (v > 0.001) setBuilt((was) => Math.max(was, Math.min(6, Math.floor(v) + 3)))
    if (v > 4.55) setLakesideShown(true)
    else if (v < 4.2) setLakesideShown(false)
    if (v > 0.55 && v < 1.45) setFamiliesShown(true)
    else if (v < 0.2 || v > 1.8) setFamiliesShown(false)
    if (v > 1.55 && v < 2.45) setFestivitiesShown(true)
    else if (v < 1.2 || v > 2.8) setFestivitiesShown(false)
    if (v > 2.55 && v < 3.45) setCeremonyShown(true)
    else if (v < 2.2 || v > 3.8) setCeremonyShown(false)
    if (v > 3.55 && v < 4.45) setVenueShown(true)
    else if (v < 3.2 || v > 4.8) setVenueShown(false)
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
  const lakeside = usePageDepth(at, 5, reduce)

  const settle = () => {
    setReady(true)
    // so the arrow keys, space and page down turn the page straight away
    scrollRef.current?.focus({ preventScroll: true })
    onSettled?.()
  }
  // the card is ready to be swiped once it has arrived (its layers may still be settling)
  const settleRef = useRef(settle)
  settleRef.current = settle
  useEffect(() => {
    const t = setTimeout(() => settleRef.current(), (reduce ? SOFT_SETTLE : SETTLE).duration * 1000)
    return () => clearTimeout(t)
  }, [reduce])

  return (
    <div
      ref={scrollRef}
      className="invite"
      data-ready={ready}
      role="region"
      aria-label="Wedding invitation"
      tabIndex={0}
    >
      <section className={turned(0)} role="img" aria-label="The Timeless Union of Priyanka and Vamshi">
        <Unchanged unless={[reduce, breezeOn, inviteInView]}>
          <div className="invite__depth">
            {/* the slow camera drift over the whole scene, while the page can be seen (it keeps the
                page busy every frame); none for reduced motion */}
            <motion.div
              className="invite__drift"
              animate={reduce ? undefined : inviteInView ? DRIFT : DRIFT_AT_REST}
              transition={inviteInView ? DRIFT_LOOP : AT_ONCE}
            >
              {/* the artwork softly extended to fill any screen shape, so nothing is ever cropped */}
              <PageFill src={invitationUrl} />

              <motion.div
                className="invite__frame"
                initial={{ scale: reduce ? 1.02 : INVITE_ARRIVE_FROM }}
                animate={{ scale: 1 }}
                transition={reduce ? SOFT_SETTLE : INVITE_ARRIVE}
              >
                {/* the picture in layers: the sky, sliding a little as the phone tilts ... */}
                <motion.img
                  className="invite__art"
                  src={invitationBackdropUrl}
                  alt=""
                  draggable="false"
                  style={{ x: skyX, y: skyY }}
                />
                {/* ... but right round the palace and the couple, keeping still with them */}
                <img
                  className="invite__art invite__art--near"
                  src={invitationBackdropUrl}
                  alt=""
                  draggable="false"
                  aria-hidden="true"
                  style={{ '--near': `url(${invitationSkyNearUrl})` }}
                />
                {/* ... coming into focus as we arrive (a softened copy of it, dissolving away) ... */}
                <motion.img
                  className="invite__art invite__art--soft"
                  src={invitationBackdropUrl}
                  alt=""
                  draggable="false"
                  aria-hidden="true"
                  style={{ x: skyX, y: skyY }}
                  initial={{ opacity: reduce ? 0.6 : 1 }}
                  animate={{ opacity: 0 }}
                  transition={{ duration: reduce ? 0.6 : 0.8, delay: reduce ? 0 : 0.08, ease: [0.4, 0, 0.3, 1] }}
                />
                {/* ... darkened behind the wording by its smoky haze, which gathers in as the
                    lettering pulls in and moves with it as the phone tilts ("multiply": it only
                    darkens the sky) ... */}
                <motion.div
                  className="invite__layer invite__haze"
                  aria-hidden="true"
                  style={{ x: titlesX, y: titlesY, transformOrigin: HAZE_ORIGIN }}
                  initial={reduce ? { opacity: 0 } : { opacity: 0, scale: HAZE_FROM }}
                  animate={reduce ? { opacity: 1 } : { opacity: 1, scale: 1 }}
                  transition={reduce ? LETTERING_SOFT : HAZE_IN}
                >
                  <img src={invitationHazeUrl} alt="" draggable="false" style={HAZE.box} />
                </motion.div>
                {/* ... then the bushes, the pillar, Radha, the balcony and Krishna, back to front, each
                    gliding gently into its place on the picture */}
                <div className="invite__layer invite__scene" aria-hidden="true">
                  {INVITATION_LAYERS.map((layer) => (
                    <ArrivingLayer
                      key={layer.name}
                      layer={layer}
                      pop={INVITATION_POP[layer.name]}
                      at={at}
                      reduce={reduce}
                      onArrived={layer.name === 'krishna' ? () => setInviteArrived(true) : undefined}
                    />
                  ))}
                  {/* its flowers swaying in the breeze: the vines down the pillar, the blossoms along
                      the balcony, the bush in the corner; and Radha's dupatta lifting and rippling. Drawn over the picture as it rests, so only
                      once the layers have settled, and gone the moment the page moves; still for
                      reduced motion */}
                  {!reduce && (
                    <div className={`invite__scene-plane invite__breeze${breezeOn ? ' invite__breeze--on' : ''}`}>
                      <LivingPicture
                        className="invite__living invite__falls"
                        style={{ left: 0, top: 0, width: '100%', height: '100%' }}
                        src={invitationPlainUrl}
                        mapSrc={invitationMotionUrl}
                        fragment={INVITATION_BREEZE}
                        active={inviteInView && breezeOn}
                        wind={wind}
                      />
                    </div>
                  )}
                  {/* the lotus between their hands glowing softly, swelling and fading like a slow
                      breath, tiny specks of golden light rising from it: once the page has settled,
                      and gone the moment it moves (as the breeze); none for reduced motion */}
                  {!reduce && (
                    <div className={`invite__scene-plane invite__lotus invite__breeze${breezeOn ? ' invite__breeze--on' : ''}`}>
                      <img className="invite__lotus-glow" src={invitationLotusGlowUrl} alt="" draggable="false" style={LOTUS_GLOW} />
                      <RisingSparkles
                        className="invite__lotus-sparkles"
                        active={inviteInView && breezeOn}
                        config={LOTUS_SPARKLES}
                      />
                    </div>
                  )}
                  {/* a glint sliding down the gilded pillar and the balcony now and then, once the page
                      has settled (gone the moment it moves); none for reduced motion */}
                  {!reduce && (
                    <div className={`invite__scene-plane invite__breeze${breezeOn ? ' invite__breeze--on' : ''}`}>
                      {breezeOn &&
                        PILLAR_SHINE.map(({ className, mask }) => (
                          <motion.div
                            key={className}
                            className={className}
                            style={{ ...PILLAR_SHINE_BOX, ...mask }}
                            initial={{ backgroundPosition: '0% 100%' }}
                            animate={{ backgroundPosition: '0% 0%' }}
                            transition={PILLAR_SHINE_TIMING}
                          />
                        ))}
                    </div>
                  )}
                </div>
                {/* faint golden light falling from the upper right, through the flowers to the couple */}
                <div className="invite__layer invite__rays" aria-hidden="true" />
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
        </Unchanged>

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
      <Unchanged unless={[reduce]}>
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
      </Unchanged>

      <section
        className={turned(1, 'invite__page--families')}
        role="img"
        aria-label="Our Families. Son of Yellambhai Jayasimha Reddy and Smt. Dattasri. Daughter of Kondeti Gopala Krishna and Smt. Durga Vani. We joyfully invite you to the Circle of Promises."
        onPointerDown={reduce ? undefined : onPondDown}
        onPointerMove={reduce ? undefined : onPondMove}
      >
        <Unchanged unless={[reduce, lotusInView, familiesShown, inviteArrived]}>
          <div className="invite__depth">
            <PageFill src={familiesPlainUrl} />
            <motion.div className="invite__frame" style={{ scale: lotus.scale, opacity: lotus.opacity }}>
              <img className="invite__art" src={familiesBackdropUrl} alt="" draggable="false" />
              {/* the pond's water gently moving and glinting, beneath everything on it and the wording
                  too; still for reduced motion */}
              {!reduce && (
                <LivingPicture
                  className="invite__art invite__living"
                  src={familiesBackdropUrl}
                  mapSrc={familiesPondUrl}
                  fragment={POND}
                  warm={inviteArrived}
                  active={lotusInView}
                  controlRef={pondRef}
                />
              )}
              {/* on the pond, back to front: the petals floating on it, drifting; the lily pads
                  floating, each lotus flower rocking on its pad; the stones; the peacock feather
                  rocking on the water; each coming and going at its own speed like the layers of a
                  pop-up book (all resting in place for reduced motion) */}
              <div
                className={`invite__layer invite__scene${lotusInView && !reduce ? ' invite__scene--live' : ''}`}
                aria-hidden="true"
              >
                <PopLayer layer={{ name: 'petals' }} pop={FAMILIES_POP.petals} at={at} page={1} reduce={reduce}>
                  {FAMILIES_PETALS.map((petal) => (
                    <div key={petal.file} className="invite__afloat" style={{ ...petal.box, ...petal.drift }}>
                      <img src={petal.src} alt="" draggable="false" />
                    </div>
                  ))}
                </PopLayer>
                <PopLayer layer={{ name: 'lotus' }} pop={FAMILIES_POP.lotus} at={at} page={1} reduce={reduce}>
                  <img src={FAMILIES_CLOVER.src} alt="" draggable="false" style={FAMILIES_CLOVER.box} />
                  {FAMILIES_PADS.map((pad) => (
                    <div key={pad.file} className="invite__pad" style={{ ...pad.box, ...pad.float }}>
                      <div>
                        <img src={pad.src} alt="" draggable="false" />
                        {pad.flower && (
                          <div className="invite__rock" style={{ ...pad.flower.box, ...pad.flower.rock }}>
                            <img src={pad.flower.src} alt="" draggable="false" />
                          </div>
                        )}
                      </div>
                    </div>
                  ))}
                </PopLayer>
                <PopLayer layer={FAMILIES_LAYERS.stones} pop={FAMILIES_POP.stones} at={at} page={1} reduce={reduce} />
                <PopLayer layer={FAMILIES_LAYERS.feather} pop={FAMILIES_POP.feather} at={at} page={1} reduce={reduce}>
                  <div className="invite__afloat" style={{ ...FAMILIES_LAYERS.feather.box, ...FAMILIES_FEATHER_DRIFT }}>
                    <img src={FAMILIES_LAYERS.feather.src} alt="" draggable="false" />
                  </div>
                </PopLayer>
              </div>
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
                {/* a gold shimmer sweeping across "Circle of Promises" once the wording has risen */}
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
                      initial={SHINE_FROM}
                      animate={SHINE_TO}
                      transition={SHINE}
                    />
                  ))}
              </div>
              {/* petals coming down onto the pond, each with a ring where it lands */}
              {!reduce && <PondPetals className="invite__petals" active={lotusInView} onLand={landPetal} />}
            </motion.div>
          </div>
          <motion.div className="invite__shade" style={{ opacity: lotus.shade }} aria-hidden="true" />
        </Unchanged>
      </section>

      <section
        className={turned(2, 'invite__page--festivities')}
        role="img"
        aria-label="Wedding Festivities. Mehendi: 9 February 2027, 6:00 PM onwards. Haldi: 10 February 2027, 6:00 AM onwards. Pellikoduku Pellikuthuru: 10 February 2027, 11:30 AM onwards. Wedding: 11 February 2027, 9:18 AM onwards."
      >
        <Unchanged when={built > 2} unless={[reduce, festivitiesInView, festivitiesShown]}>
          <div className="invite__depth">
            <PageFill src={festivitiesUrl} />
            <motion.div className="invite__frame" style={{ scale: festivities.scale, opacity: festivities.opacity }}>
              <img className="invite__art" src={festivitiesBackdropUrl} alt="" draggable="false" />
              {/* the wording on the sky and the events' pictures beside it, unveiled piece by piece as
                  the page arrives; a few stars twinkling in the open sky while the page can be seen
                  (none for reduced motion) */}
              <div
                className={`invite__layer invite__lettering${festivitiesInView && !reduce ? ' invite__lettering--live' : ''}`}
                aria-hidden="true"
              >
                {!reduce && FESTIVITIES_STARS.map((star) => <span key={star.left + star.top} className="invite__star" style={star} />)}
                {FESTIVITIES_TEXT.map((piece, i) => unveiled(festivitiesShown, piece, FESTIVITIES_UNVEIL[i]))}
                {FESTIVITIES_ICONS.map(festivitiesIcon)}
              </div>
              {/* back to front: the pillar and its steps, the pond, the lotus on the ledge, Krishna,
                  the swan, the lotus on the water, Radha and the flowers out of focus nearest us,
                  each coming and going at its own speed like the layers of a pop-up book */}
              <div
                className={`invite__layer invite__scene${festivitiesInView && !reduce ? ' invite__scene--live' : ''}`}
                aria-hidden="true"
              >
                {FESTIVITIES_LAYERS.map((layer) => (
                  <PopLayer key={layer.name} layer={layer} pop={FESTIVITIES_POP[layer.name]} at={at} page={2} reduce={reduce}>
                    {!reduce && festivitiesFloating(layer)}
                  </PopLayer>
                ))}
              </div>
            </motion.div>
          </div>
          <motion.div className="invite__shade" style={{ opacity: festivities.shade }} aria-hidden="true" />
        </Unchanged>
      </section>

      <section
        className={turned(3, 'invite__page--ceremony')}
        role="img"
        aria-label="The Wedding Ceremony. We request the honour of your gracious presence as we tie the knot. Thursday, 11 February 2027, 9:18 AM."
      >
        <Unchanged when={built > 3} unless={[reduce, ceremonyInView, ceremonyShown]}>
          <div className="invite__depth">
            <PageFill src={ceremonyUrl} />
            <motion.div className="invite__frame" style={{ scale: ceremony.scale, opacity: ceremony.opacity }}>
              <img className="invite__art" src={ceremonyBackdropUrl} alt="" draggable="false" />
              {/* the wording, as light on the backdrop, unveiled piece by piece as the page arrives
                  (simply there for reduced motion) */}
              <div className="invite__layer invite__lettering invite__lettering--light" aria-hidden="true">
                {CEREMONY_TEXT.map((piece, i) => {
                  const unveil = CEREMONY_REVEAL[i]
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
        </Unchanged>
      </section>

      <section
        className={turned(4, 'invite__page--venue')}
        role="group"
        aria-label="Venue and Location. The Bliss at Aubrey, Aubrey, Texas, USA. Scan or tap the QR code for the location."
      >
        <Unchanged when={built > 4} unless={[reduce, venueInView, venueShown, venueSettled, furthest >= 3]}>
          <PageFill src={venueUrl} />
          <motion.div className="invite__frame" style={{ scale: venue.scale, opacity: venue.opacity }}>
            <img className="invite__art" src={venueBackdropUrl} alt="" draggable="false" />
            {/* the wording on the sky, unveiled piece by piece as the page arrives: the QR code as
                it is, the rest as light */}
            <div className="invite__layer invite__lettering" aria-hidden="true">
              {venueUnveiled(VENUE_CODE, VENUE_CODE_UNVEIL)}
              {!reduce &&
                venueShown &&
                VENUE_SHINE.map(({ className, mask }) => (
                  <motion.div
                    key={className}
                    className={className}
                    style={{ ...VENUE_CODE.box, ...mask }}
                    initial={VENUE_SHINE_FROM}
                    animate={VENUE_SHINE_TO}
                    transition={VENUE_SHINE_TIMING}
                  />
                ))}
            </div>
            <div className="invite__layer invite__lettering invite__lettering--light" aria-hidden="true">
              {VENUE_TEXT.map((piece, i) => venueUnveiled(piece, VENUE_REVEAL[i]))}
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
                    warm={furthest >= 3}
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
            {/* the QR code (or its caption), tapped: the venue's place on the map, where the code leads */}
            <div className="invite__layer invite__links">
              <a
                className="invite__map"
                href={VENUE_MAP_LINK}
                target="_blank"
                rel="noopener noreferrer"
                style={VENUE_LINK_BOX}
                aria-label="Open The Bliss at Aubrey in Google Maps"
              />
            </div>
          </motion.div>
          <motion.div className="invite__shade" style={{ opacity: venue.shade }} aria-hidden="true" />
        </Unchanged>
      </section>

      <section
        className={turned(5, 'invite__page--lakeside')}
        role="group"
        aria-label="Kindly reply. RSVP. Please let us know if you will be joining our celebration."
      >
        <Unchanged when={built > 5} unless={[reduce, lakesideInView, lakesideShown, lakesideSettled, furthest >= 4]}>
          <PageFill src={lakesideUrl} />
          <motion.div className="invite__frame" style={{ scale: lakeside.scale, opacity: lakeside.opacity }}>
            <img className="invite__art" src={lakesideBackdropUrl} alt="" draggable="false" />
            {/* the RSVP, lettered as the card's other pages are, painted on the sky, unveiled piece
                by piece as the page arrives */}
            <div className="invite__layer invite__lettering" aria-hidden="true">
              {LAKESIDE_TEXT.map((piece, i) => unveiled(lakesideShown, piece, LAKESIDE_REVEAL[i]))}
            </div>
            {/* back to front over the sky: the lake with the palace, the terrace, the sun behind the
                leaves and the flowers, each coming at its own speed like the layers of a pop-up book */}
            <div
              className={`invite__layer invite__scene${lakesideInView && !reduce ? ' invite__scene--live' : ''}`}
              aria-hidden="true"
            >
              {LAKESIDE_BELOW.map((layer) =>
                LAKESIDE_POP[layer.name] ? (
                  <PopLayer key={layer.name} layer={layer} pop={LAKESIDE_POP[layer.name]} at={at} page={5} reduce={reduce} />
                ) : (
                  <div key={layer.name} className="invite__scene-plane">
                    <img className={`invite__scene-${layer.name}`} src={layer.src} alt="" draggable="false" style={layer.box} />
                  </div>
                ),
              )}
              {/* once the page has settled: the lake rippling, the sun's path on it glinting, the
                  flowers swaying in the breeze and the lotus bobbing in the golden bowl (gone as soon
                  as the page moves); none for reduced motion */}
              {!reduce && (
                <div className={`invite__scene-plane invite__breeze${lakesideSettled ? ' invite__breeze--on' : ''}`}>
                  <LivingPicture
                    className="invite__living invite__falls"
                    style={LAKESIDE_LIVING.box}
                    src={LAKESIDE_LIVING.src}
                    mapSrc={lakesideLivingMapUrl}
                    fragment={NIGHT_BREEZE}
                    warm={furthest >= 4}
                    active={lakesideSettled}
                    wind={wind}
                  />
                </div>
              )}
              {/* the sun's glow over it all, breathing, its rays drifting slowly */}
              <div className="invite__scene-plane">
                <img
                  className="invite__scene-glow"
                  src={LAKESIDE_GLOW.src}
                  alt=""
                  draggable="false"
                  style={{ ...LAKESIDE_GLOW.box, transformOrigin: LAKESIDE_SUN_ORIGIN }}
                />
              </div>
            </div>
            {/* a few petals drifting down over it all; none for reduced motion */}
            {!reduce && (
              <PetalFall
                className="invite__petals"
                active={lakesideInView}
                count={12}
                breeze={10}
                scale={0.85}
                from={LAKESIDE_PETALS_FROM}
              />
            )}
            {/* "RSVP NOW", over it all: coming up last as the page arrives, a glint of gold crossing
                it every few seconds, pressing in a little when tapped */}
            <div className="invite__layer invite__links">
              <motion.a
                className="invite__rsvp"
                href={LAKESIDE_RSVP_LINK || undefined}
                target="_blank"
                rel="noopener noreferrer"
                style={LAKESIDE_LINK_BOX}
                aria-label="RSVP now"
                initial={reduce ? false : LAKESIDE_BUTTON_UNVEIL.from}
                animate={reduce || lakesideShown ? LAKESIDE_BUTTON_UNVEIL.to : LAKESIDE_BUTTON_UNVEIL.from}
                transition={lakesideShown ? LAKESIDE_BUTTON_UNVEIL.transition : { duration: 0 }}
              >
                <span className="invite__rsvp-face">
                  <img src={LAKESIDE_BUTTON.src} alt="" draggable="false" style={LAKESIDE_BUTTON_ART} />
                  {!reduce &&
                    lakesideShown &&
                    LAKESIDE_SHINE.map(({ className, mask }) => (
                      <motion.span
                        key={className}
                        className={className}
                        style={{ ...LAKESIDE_BUTTON_ART, ...mask }}
                        initial={VENUE_SHINE_FROM}
                        animate={VENUE_SHINE_TO}
                        transition={LAKESIDE_SHINE_TIMING}
                      />
                    ))}
                </span>
              </motion.a>
            </div>
          </motion.div>
        </Unchanged>
      </section>

      {/* where a swipe comes to rest: the top of each page (the pages themselves are pinned, so
          they cannot mark it) */}
      <Unchanged unless={[]}>
        {PAGE_STOPS.map((i) => (
          <div key={i} className="invite__stop" style={{ top: `${i * 100}cqh` }} aria-hidden="true" />
        ))}
      </Unchanged>
    </div>
  )
}

/** One layer of a page built up from layers, moving at its own speed as page `page` comes and
 *  goes (see POP), and still for reduced motion. `children`, if any, are shown in place of the
 *  layer's picture (the same picture in pieces). */
/**
 * A layer of the first page, gliding into its place as the card arrives (from `pop.from`,
 * after `pop.delay` seconds) and parting again as the page is swiped away (by `pop.away`), like a
 * pop-up book opening and closing. In place, and still, for reduced motion.
 */
function ArrivingLayer({ layer, pop, at, reduce, onArrived }) {
  const { x: ax = 0, y: ay = 0, scale: as = 1 } = reduce ? {} : pop.away
  const part = useSpring(useTransform(at, [0, 1], [0, 1], { clamp: true }), POP_SPRING)
  const x = useTransform(part, (v) => `${v * ax}%`)
  const y = useTransform(part, (v) => `${v * ay}%`)
  const scale = useTransform(part, (v) => 1 + v * (as - 1))
  const origin = pop.origin ?? '50% 50%'
  return (
    <motion.div className="invite__scene-plane" style={{ x, y, scale, transformOrigin: origin }}>
      <motion.div
        className="invite__scene-plane"
        style={{ transformOrigin: origin }}
        initial={reduce ? false : pop.from}
        animate={{ x: '0%', y: '0%', scale: 1 }}
        transition={{ ...ARRIVE, delay: pop.delay }}
        onAnimationComplete={onArrived}
      >
        <img className={`invite__scene-${layer.name}`} src={layer.src} alt="" draggable="false" style={layer.box} />
      </motion.div>
    </motion.div>
  )
}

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
