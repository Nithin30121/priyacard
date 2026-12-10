import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import App from './App.jsx'
import './styles.css'

// No pinch zoom on a phone: zoomed in, the browser redraws every layer of the card's pictures (each
// page is several, full-screen, with moving pictures over them) at the larger size, runs out of
// memory and reloads the page. The viewport's own setting stops it on Android; Safari on the
// iPhone ignores that, so its pinch is stopped here: its gesture events, and any move made with
// two fingers (one-finger swipes and taps are left alone)
const noPinch = (event) => event.preventDefault()
for (const type of ['gesturestart', 'gesturechange', 'gestureend']) document.addEventListener(type, noPinch, { passive: false })
document.addEventListener(
  'touchmove',
  (event) => {
    if (event.touches.length > 1) event.preventDefault()
  },
  { passive: false },
)

createRoot(document.getElementById('root')).render(
  <StrictMode>
    <App />
  </StrictMode>,
)
