import { useEffect, useState } from 'react'
import CloudSky from './components/CloudSky.jsx'
import Invitation, { invitationAssets, pageArt } from './components/Invitation.jsx'
import sky from './assets/sky.webp'

export default function App() {
  // 'sky' → (tap a cloud, fly through it) → 'arriving' → 'invitation'
  const [scene, setScene] = useState('sky')
  // which invitation page is showing (0 = the invitation, then each page below it)
  const [page, setPage] = useState(0)

  // Have the invitation decoded and ready before the flight ends, so it appears instantly.
  useEffect(() => {
    for (const url of invitationAssets) {
      const img = new Image()
      img.src = url
      img.decode?.().catch(() => {})
    }
  }, [])

  return (
    <main className="stage" data-scene={scene}>
      {/* Desktop only: a blurred copy of the current scene behind the phone. The invitation's
          stays on once we arrive; each later page's fades in over it while that page shows. */}
      <div className="stage__backdrop" style={{ backgroundImage: `url(${sky})` }} aria-hidden="true" />
      {pageArt.map((url, i) => (
        <div
          key={url}
          className={`stage__backdrop stage__backdrop--invite${i > 0 ? ' stage__backdrop--page' : ''}`}
          data-on={scene !== 'sky' && (i === 0 || page === i)}
          style={{ backgroundImage: `url(${url})` }}
          aria-hidden="true"
        />
      ))}
      <div className="phone-shell">
        {/* The scenes are separate. At the peak of the mist the sky hands over to the
            invitation (which starts under the very same mist) and stops rendering. */}
        {scene === 'sky' && <CloudSky onArrive={() => setScene('arriving')} />}
        {scene !== 'sky' && <Invitation onSettled={() => setScene('invitation')} onPage={setPage} />}
      </div>
    </main>
  )
}
