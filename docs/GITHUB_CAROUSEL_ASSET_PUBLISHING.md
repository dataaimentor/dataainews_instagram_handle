# Data AI News — Carousel Publishing Assets

This public repository is the canonical asset store for the daily Data AI News Instagram carousel.

## Publishing target
- Instagram account: **@dataainews**
- Connected Instagram account ID: `17841425177826289`
- Never publish this feed to `@dataaimentor`.
- Schedule: daily at 10:00 Asia/Kolkata.

## Daily package layout

Commit each day's completed package under:

```text
published/YYYY-MM-DD/
  slide-01.jpg
  slide-02.jpg
  ...
  slide-10.jpg
  caption.md
  sources.md
  manifest.json
```

Slides must be 1080x1350 (4:5), JPEG, each under 8 MB. Keep the established Data AI News visual identity and use the approved brand logo/mascot assets; do not redraw or replace them.

## Public media URLs

After committing slides to the public `main` branch, construct raw URLs in slide order:

```text
https://raw.githubusercontent.com/dataaimentor/dataainews_instagram_handle/main/published/YYYY-MM-DD/slide-01.jpg
```

Repeat for all ten slides. Before publishing, verify each URL returns the actual JPEG bytes and is publicly fetchable without authentication. If GitHub raw URLs are blocked or unsuitable for Instagram's media fetcher, stop and report the blocker; do not claim the post was published.

## Publishing sequence

1. Research current, source-grounded AI, data engineering, and cloud developments.
2. Generate and QA all ten slides, caption, and source list.
3. Commit the complete daily package to this repository.
4. Verify all ten public raw URLs, image dimensions, JPEG format, and file sizes.
5. Publish one Instagram carousel using the connected `@dataainews` account ID above.
6. Verify the publish response and capture the resulting Instagram permalink.
7. Report the commit URL, post URL, and any failures.

Do not publish incomplete, stale, duplicate, or unverified content. If generation, GitHub upload, URL validation, or Instagram publishing fails, leave the post unpublished and report the exact failed step.

## Important
A GitHub commit alone is not an Instagram post. Publishing is complete only after Instagram confirms carousel creation and a post permalink is available.
