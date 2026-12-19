import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import App from './App.jsx'
import './styles.css'

// No pinch zoom on a phone: zoomed in, the browser redraws every layer of the card's pictures (each
// page is several, full-screen, with moving pictures over them) at the larger size, runs out of
// memory and reloads the page. The viewport's own setting stops it on Android (with the pages'
// touch-action, in styles.css); Safari on the iPhone ignores both, so its pinch is stopped here:
// its gesture events, and any move made with two fingers (one-finger swipes and taps are left
// alone). Only in Safari: anywhere else, listening to every move like this would have the browser
// wait on the page before each swipe could begin (to learn whether it is to be stopped), and
// swipes would start late whenever the card is busy.
if ('GestureEvent' in window) {
  const noPinch = (event) => event.preventDefault()
  for (const type of ['gesturestart', 'gesturechange', 'gestureend']) document.addEventListener(type, noPinch, { passive: false })
  document.addEventListener(
    'touchmove',
    (event) => {
      if (event.touches.length > 1) event.preventDefault()
    },
    { passive: false },
  )
}

createRoot(document.getElementById('root')).render(
  <StrictMode>
    <App />
  </StrictMode>,
)
