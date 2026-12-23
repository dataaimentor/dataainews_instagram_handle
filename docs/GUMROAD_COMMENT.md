# Gumroad link in carousel caption + comment

Every future carousel caption includes:
"📚 Check out the latest books and interview guides from Data AI Mentor: https://dataaimentor.gumroad.com/"
(caption stays <=2200 chars; slides/format unchanged).

After a carousel publishes, the publisher posts the same link as a
comment via Meta Graph API `POST /{ig-media-id}/comments`
(requires `instagram_manage_comments` on the token). Dedupe: the
comment id is recorded in `state/publish_state.json`
(`gumroad_comment_id`); an existing comment already containing the
Gumroad URL is adopted instead of duplicated; a failed comment is
retried on the next publish call without republishing the post.

## Pin limitation (honest)

Meta's Graph API has NO pin-comment endpoint or field — the IG
Comment reference allows updating only `hide`. So the comment
cannot be pinned automatically. Pinning remains manual in the
Instagram app (long-press / swipe the comment -> Pin), up to 3
pinned comments per post.
