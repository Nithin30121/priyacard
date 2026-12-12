import { useEffect, useState } from 'react'
import CloudSky from './components/CloudSky.jsx'
import Invitation, { invitationAssets } from './components/Invitation.jsx'

export default function App() {
  // 'sky' → (tap a cloud, fly through it) → 'arriving' → 'invitation'
  const [scene, setScene] = useState('sky')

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
      {/* the card, the whole screen on phones and computers alike */}
      <div className="card">
        {/* The scenes are separate. At the peak of the mist the sky hands over to the
            invitation (which starts under the very same mist) and stops rendering. */}
        {scene === 'sky' && <CloudSky onArrive={() => setScene('arriving')} />}
        {scene !== 'sky' && <Invitation onSettled={() => setScene('invitation')} />}
      </div>
    </main>
  )
}
