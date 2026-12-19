// The card draws its own moving parts (the sky, the moving pictures, the petals and the sparkles)
// at most about 60 times a second, as Safari does on an iPhone. Chrome on Android draws as often
// as the screen refreshes, and many Android phones' screens refresh 90 or 120 times a second: each
// part would be drawn up to twice as often, for nothing but a hotter phone and missed frames.
// A frame that comes sooner than this after the last one drawn (in milliseconds) is let go by.
export const FRAME_GAP = 12
