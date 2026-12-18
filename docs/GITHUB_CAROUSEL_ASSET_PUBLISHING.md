# Data AI News — Carousel Publishing Assets

This public repository is the production + asset store for the daily
Data AI News Instagram carousel and reel. @dataainews is a separate
brand from @dataaimentor (which teaches); this account gives daily
Data + AI updates.

## Publishing target
- Instagram account: **@dataainews**
- Never publish this feed to `@dataaimentor`, and never put a
  "Follow @dataaimentor" CTA in @dataainews captions.
- Carousel generation: daily 06:30 Asia/Kolkata (`generate-carousel.yml`)
- Carousel publish slot: daily 18:30 Asia/Kolkata (`publish.yml`, gated)
- Reel generation: 09:00 + 21:00 Asia/Kolkata (`generate-reels.yml`)

## Daily package layout (variable slide count)

Generated automatically from ranked primary-source RSS stories
(max 5 stories; fewer fresh stories = fewer slides, never padded):

```text
published/YYYY-MM-DD/          # IST date
  slide-01.jpg                 # cover
  slide-02.jpg .. slide-06.jpg # one slide per story (max 5)
  slide-07.jpg                 # "what to watch tomorrow"
  slide-08.jpg                 # CTA (Comment BRIEF / Follow @dataainews)
  caption.md                   # FIRST line: Comment BRIEF CTA
  sources.md                   # full source URLs + publish dates
  manifest.json                # slide list + story metadata
```

With N stories there are N+3 slides (4–8 total). Slides are
1080x1350 (4:5) JPEG, each under 8 MB, brand colors from
`config/brand.yaml`. Story slides follow
WHAT HAPPENED / WHY IT MATTERS / WHAT TO DO, derived only from the
source title + summary — no invented numbers.

Manual ZIP ingest (`daily-carousel.yml`, workflow_dispatch) still
works for externally prepared packages with 4–8 sequential slides.

## Dedupe + freshness
- `state/history.json` records every story link used (carousel +
  reel); a link never repeats.
- Stories with a known publish date older than 72h are excluded;
  unknown dates are deprioritised.
- Generation is idempotent: if today's package exists, it is skipped.

## Public media URLs

After the package is committed to `main`, raw URLs in slide order:

```text
https://raw.githubusercontent.com/dataaimentor/dataainews_instagram_handle/main/published/YYYY-MM-DD/slide-01.jpg
```

The publisher verifies every URL returns public image bytes before
creating any Instagram container. If verification fails, nothing posts.

## Publishing gate (OFF by default)

`publish.yml` + `scripts/publish_instagram.py` implement Meta Graph
API carousel/reel publishing, but a real post requires BOTH:

1. Repository variable `AUTO_PUBLISH=true`, AND
2. Manual dispatch with `dry_run=false`
   (the 18:30 scheduled run publishes only when `AUTO_PUBLISH=true`)

plus repository secrets `IG_USER_ID` and `IG_ACCESS_TOKEN`
(referenced by name only; never commit values).

Idempotency: `state/publish_state.json` records `<date>:<kind>` with
media id + permalink after a successful post; that date/kind never
posts twice. Dry-run (the default) builds and prints the exact
payloads and posts nothing.

Reels additionally need a public HTTPS MP4 URL (the generated reel is
an Actions artifact with `caption.txt` + `cover.jpg`; host the MP4
publicly, then dispatch publish with kind=reel and the URLs).

## Important
A GitHub commit alone is not an Instagram post. Publishing is complete
only after Instagram confirms creation and a permalink is recorded in
`state/publish_state.json`. Do not publish incomplete, stale,
duplicate, or unverified content.
