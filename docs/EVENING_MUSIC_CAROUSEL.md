# Evening music carousel (16:00 IST)

Second daily @dataainews carousel, separate from morning ~09:00 IST
photo carousel (untouched).

- Workflow `.github/workflows/evening-music-carousel.yml`, schedule
  `30 10 * * *` UTC = 16:00 IST; manual `publish` default false.
- Fresh evening news, deduped vs history + morning `published/` +
  evening `published-music/` packages. Same locked 10-slide design.
- Package `published-music/<date>/`: JPGs, caption, metadata, 10 MP4
  static video slides 1080x1350 ~5s, no zoom.
- Music: original synth bed in `src/carousel_music.py`, CC0 by
  construction, variation rotates by date, sequential segments of one
  track. Audio restarts per slide; autoplay muted until tap. API
  cannot attach licensed/trending music to carousels.
- Instagram only, VIDEO children, URL retry, guard
  `<date>:carousel-music`; morning guard never touched.

- Selection is exactly 8 fresh stories (12 candidates fetched; card-QA/cover-overflow loop-back shortens text and rotates candidates, never fails the slot for cosmetic overflow). No single-story fallback.
- Music is the original synth bed above (date-rotated variation), not licensed/trending audio.
