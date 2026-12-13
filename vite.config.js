import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

export default defineConfig({
  plugins: [react()],
  server: { host: true },
  build: {
    // Every picture its own file, never written into the code as text: there it is a third larger,
    // holds up the first screen (all the code arrives before the clouds show), and a picture used
    // in two places can be written in twice.
    assetsInlineLimit: 0,
    rolldownOptions: {
      output: {
        // React and the animation library in a file of their own, apart from the card's code, so
        // neither file outgrows the 500 kB guideline and the libraries stay cached when the card
        // changes.
        codeSplitting: {
          groups: [{ name: 'libraries', test: /node_modules/ }],
        },
      },
    },
  },
})
