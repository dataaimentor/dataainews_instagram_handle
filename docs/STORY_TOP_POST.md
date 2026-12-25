# Top-post Stories — @dataainews

3 stories/day max, at least 1/day. Separate workflow
`.github/workflows/story-top-post.yml`; morning 09:00 carousel, evening
16:00 music carousel and Reels (stopped) are untouched.

| Slot (IST) | UTC cron | Guard key |
|---|---|---|
| 12:30 | `0 7 * * *` | `<date>:story-top:1230` |
| 17:30 | `0 12 * * *` | `<date>:story-top:1730` |
| 20:30 | `0 15 * * *` | `<date>:story-top:2030` |

## How a slot works

1. Fetch own recent media (`/{IG_USER_ID}/media`, 50/page, up to 3 pages).
2. Best-effort per-post insights (`views,reach,saved,shares`). If the token
   lacks `instagram_manage_insights`, scoring falls back to
   likes/comments — the slot never fails for missing scope.
3. Score: `views + 25*saves + 30*shares + 15*comments + 2*likes`
   (fallback: `15*comments + 2*likes`).
4. Pick the top post from the last 7 days that has not been storied in
   the last 7 days (same-day slots therefore always differ).
   - Slot 1 (12:30) must publish: window widens 7d -> 30d -> all, and if
     the only candidate is a repeat, the least-recently storied post is
     reused. At least 1 story/day.
   - Slots 2-3 publish only if a distinct eligible post exists;
     otherwise the slot skips gracefully (no failure, no duplicate).
5. Render `published-stories/<date>/story-<slot>.jpg` (1080x1920 JPEG)
   from the post thumbnail/cover + hook (first caption line) +
   "Tap profile -> Latest post" + follow CTA, plus `story-<slot>.json`
   metadata (source id/permalink/score/window).
6. Workflow commits `published-stories/` first so the raw GitHub
   `image_url` exists, then publishes via Graph API
   `media_type=STORIES` (container -> poll FINISHED -> media_publish),
   then commits `state/publish_state.json` (guard + source record).

## Limits (Meta API)

- No native post reshare and no link/poll/location stickers via API;
  the story drives viewers to the profile/latest post instead. Do not
  claim a tappable reshare.
- Real publish needs `AUTO_PUBLISH=true` plus `IG_USER_ID` /
  `IG_ACCESS_TOKEN` secrets (already used by the carousel pipeline).
- Manual dispatch: `publish` boolean (default false = generate only)
  and `slot` choice (default `1230`).
