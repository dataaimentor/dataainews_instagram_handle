# Publishing @dataainews — Graph API (preferred) and Zapier (fallback)

## Preferred: built-in gated Graph API publisher

No Zapier needed. `publish.yml` + `scripts/publish_instagram.py`
publish the daily carousel (and reels from a public MP4 URL) via the
Meta Graph API. It is **off by default**:

1. Add repository secrets `IG_USER_ID` (the @dataainews Instagram
   user id) and `IG_ACCESS_TOKEN` (long-lived token with
   `instagram_content_publish` permission). Names only in code —
   never commit values.
2. Test with Actions → "Publish Data AI News to Instagram (gated)"
   → dry_run=true (default). Check the printed payloads and that all
   raw media URLs verify.
3. Do one manual real publish: set repository variable
   `AUTO_PUBLISH=true`, dispatch with dry_run=false, confirm the
   permalink recorded in `state/publish_state.json`.
4. Leave `AUTO_PUBLISH=true` for the daily 18:30 IST scheduled
   carousel slot, or set it back to `false` to pause publishing
   (generation keeps running either way).

Idempotency: a `<date>:<kind>` already in `state/publish_state.json`
never posts again, so re-running the workflow is safe.

## Fallback: Zapier

Only if Graph API access is unavailable:

1. Trigger: GitHub → New Commit (or RSS on the repo's commits feed)
   filtered to `published/` changes in this repo.
2. Action: Instagram for Business → Publish Photo(s), account
   **@dataainews** (never @dataaimentor).
3. Media: the raw slide URLs from that day's `manifest.json`
   (`https://raw.githubusercontent.com/dataaimentor/dataainews_instagram_handle/main/published/YYYY-MM-DD/slide-XX.jpg`,
   variable count 4–8 — map from the manifest, do not hardcode 10).
4. Caption: contents of that day's `caption.md` (BRIEF CTA is
   already the first line).
5. Guard against duplicates: Zapier has no idempotency state, so
   check `state/publish_state.json` / the live grid before enabling,
   and never run Zapier and the Graph API publisher at the same time
   for the same slot.

## Reel note

Generated reels land as Actions artifacts (`reel.mp4`, `caption.txt`,
`cover.jpg`, `script.txt`, `sources.json`). To publish via Graph API,
host the MP4 at a public HTTPS URL first, then dispatch publish with
kind=reel, video_url, cover_url and the caption file. Captions are
never empty: `caption.txt` starts with the Comment BRIEF CTA.
