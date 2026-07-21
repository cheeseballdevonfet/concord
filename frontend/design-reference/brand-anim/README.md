# Brand animation source (2026-07-21 drop)

- `concord-book-loop.mp4` - the hand-drawn open-book logo loop as received
  (1280x720, 4.01s, H.264 + silent-irrelevant audio track). NOTE: the video
  BAKES a gray "transparency" checkerboard into its pixels (mp4 has no alpha
  channel), so it must never be embedded raw with `<video>`.
- `concord-book-still.jpeg` - the matching still as received (black backdrop;
  three byte-identical copies arrived, one kept).

The SHIPPED asset is `src/assets/concord-book-sprite.webp`: 48 frames at
12fps keyed to real alpha (checker removed: neutral-gray pixels in the
checker luminance band 185-247 with channel spread < 16), cropped to the
union bounding box, composed as a single 320x189-per-frame row. Rendered by
`src/components/BrandMark.tsx` via a CSS steps(48) loop. To regenerate,
re-run the capture/key/compose pass in headless Chrome against this mp4
(playback capture via requestVideoFrameCallback at 0.25x; frame-accurate
SEEKING on this stream silently re-presents stale frames - do not use it).
