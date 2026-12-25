# @dataainews carousel cross-post: Facebook Page + Threads

After the Instagram carousel publishes (or is already published),
`src/crosspost.py` cross-posts the same 10 slides + caption to:

- **Facebook Page "Data AI News"** — multi-photo feed post (unpublished
  photos + `attached_media`), full caption, Gumroad comment.
- **Threads @dataainews** — carousel container; text is trimmed to
  Threads' 500-char limit (hook + Gumroad link + Instagram permalink),
  Gumroad reply posted after.

Dedupe: `crosspost_facebook` / `crosspost_threads` inside the day's
`state/publish_state.json` carousel record. A recorded post id never
reposts; a failed attempt retries on the next publish call. Cross-post
failure never fails/republishes Instagram. No Meta API can pin a
comment — pinning stays manual in each app.

## Enable (one-time)

Repo secrets (Settings → Secrets and variables → Actions → Secrets):
`FB_PAGE_ID`, `FB_PAGE_ACCESS_TOKEN`, `THREADS_USER_ID`,
`THREADS_ACCESS_TOKEN`. Repo variable: `CROSSPOST_ENABLED=true`.
Until then cross-post is disabled/skipped and recorded, IG unaffected.

The publish step env in `.github/workflows/generate-carousel.yml`
(and `publish.yml`) must pass them through:

```yaml
        env:
          IG_USER_ID: ${{ secrets.IG_USER_ID }}
          IG_ACCESS_TOKEN: ${{ secrets.IG_ACCESS_TOKEN }}
          AUTO_PUBLISH: ${{ vars.AUTO_PUBLISH }}
          CROSSPOST_ENABLED: ${{ vars.CROSSPOST_ENABLED }}
          FB_PAGE_ID: ${{ secrets.FB_PAGE_ID }}
          FB_PAGE_ACCESS_TOKEN: ${{ secrets.FB_PAGE_ACCESS_TOKEN }}
          THREADS_USER_ID: ${{ secrets.THREADS_USER_ID }}
          THREADS_ACCESS_TOKEN: ${{ secrets.THREADS_ACCESS_TOKEN }}
```

Token scopes: Facebook Page token needs `pages_manage_posts`,
`pages_read_engagement`, `pages_manage_engagement` (comment).
Threads token needs `threads_basic`, `threads_content_publish`
(+ `threads_manage_replies` for the Gumroad reply).
