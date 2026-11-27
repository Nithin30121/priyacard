import { motion, useReducedMotion } from 'framer-motion'
import invitationUrl from '../assets/invitation.webp'
// The artwork with gentle depth of field (background and foliage softened; the couple, the
// typography and the golden architecture sharp). Made from invitation.webp by
// scripts/make_textures.py, which never modifies the original.
import depthUrl from '../assets/invitation-depth.webp'
import flowersLeftUrl from '../assets/flowers-left.webp'
import flowersRightUrl from '../assets/flowers-right.webp'

// Arrival (about 1 second, so the card is complete 2 seconds after the tap): the card floats
// gently out of the mist and comes softly to rest.
const SETTLE = { duration: 0.95, ease: [0.25, 0.6, 0.3, 1] }
const SOFT_SETTLE = { duration: 0.8, ease: [0.25, 0.6, 0.3, 1] }

export { invitationUrl }
/** Everything the card shows, so it can be decoded before the flight ends. */
export const invitationAssets = [depthUrl, flowersLeftUrl, flowersRightUrl, invitationUrl]

/**
 * The destination: the wedding invitation artwork, shown whole, with a little more depth —
 * out-of-focus flowers close to us in the bottom corners and faint golden light falling from
 * the upper right. It mounts under the same mist the cloud flight ends in, then the mist clears
 * while the camera decelerates from close in to the full composition.
 */
export default function Invitation({ onSettled }) {
  const reduce = useReducedMotion()

  return (
    <div className="invite" role="img" aria-label="The Wedding of Priyanka and Vamshi Krishna">
      {/* the artwork softly extended to fill any screen shape, so nothing is ever cropped */}
      <div className="invite__fill" style={{ backgroundImage: `url(${invitationUrl})` }} aria-hidden="true" />

      <motion.div
        className="invite__frame"
        initial={{ scale: reduce ? 1.02 : 1.1 }}
        animate={{ scale: 1 }}
        transition={reduce ? SOFT_SETTLE : SETTLE}
        onAnimationComplete={() => onSettled?.()}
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

      {/* the same white, pink and lavender mist the flight ends in, clearing away */}
      <motion.div
        className="portal-mist"
        initial={{ opacity: 1 }}
        animate={{ opacity: 0 }}
        transition={{ duration: reduce ? 0.6 : 0.75, ease: [0.45, 0, 0.35, 1] }}
      />
    </div>
  )
}
