# Brand animation source (2026-07-21 drop)

- `concord-book-loop.mp4` - the hand-drawn open-book logo loop as received
  (1280x720, 4.01s, H.264 + silent-irrelevant audio track). NOTE: the video
  BAKES a gray "transparency" checkerboard into its pixels (mp4 has no alpha
  channel), so it must never be embedded raw with `<video>`.
- `concord-book-still.jpeg` - the matching still as received (black backdrop;
  three byte-identical copies arrived, one kept).

The SHIPPED asset is `src/assets/concord-book-sprite.webp`: 96 frames at
24fps (session 46; was 48 @ 12fps in s45) keyed to real alpha (checker
removed: neutral-gray pixels in the checker luminance band 185-247 with
channel spread < 16), cropped to the union bounding box, composed 320x189
per frame in a 48-column x 2-ROW grid (96 frames in one row would be 30720px
wide and exceed the 16383px WebP dimension cap). Rendered by
`src/components/BrandMark.tsx` + `brandmark.css` via a COMPOSED steps() pair
(bm-x steps the 48 columns over 2s via `transform: translateX`, looping
twice; bm-y steps the 2 rows over 4s via the independent `translate`
property - they compose, and 4s = 2x the column sweep so the row flips as the
sweep restarts). To regenerate, re-run the capture/key/compose pass in
headless Chrome against this mp4 (playback capture via
requestVideoFrameCallback at 0.5x; frame-accurate SEEKING on this stream
silently re-presents stale frames - do not use it). If the frame grid ever
changes, update 4800%/200% + steps(48)/steps(2) in brandmark.css together.
