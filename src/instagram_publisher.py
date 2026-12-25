"""Meta Graph API publishing for @dataainews — gated OFF by default.

Safety contract:
* Nothing posts unless AUTO_PUBLISH=true AND dry_run is False.
* Secrets come from env IG_USER_ID / IG_ACCESS_TOKEN (names only here).
* Idempotency: state/publish_state.json records "<date>:<kind>" with
  the media id + permalink; a recorded key never posts again.
* Media URLs are verified (HTTP 200 + image/video content) before any
  container is created. On a real publish, still-unverified URLs are
  retried with backoff (~3 min, cache-busted for raw.githubusercontent)
  because the raw CDN can lag the package commit (25 Dec run #18).
* Dry-run builds and returns the exact payloads without network writes
  (URL verification can be injected/mocked in tests).
* Meta can publish and *then* return an error from media_publish
  (observed 2026-12-19: HTTP 403, post live). On a media_publish
  failure we verify recent media by caption before giving up, so a
  live post is recorded in state instead of duplicated by a retry.
"""
import json
import os
import time

import requests

GRAPH_BASE = "https://graph.facebook.com/v21.0"
STATE_PATH = os.path.join("state", "publish_state.json")
RAW_BASE = ("https://raw.githubusercontent.com/dataaimentor/"
            "dataainews_instagram_handle/main")
GUMROAD_URL = "https://dataaimentor.gumroad.com/"
# Posted as a comment on every carousel after publishing. Meta's Graph
# API has NO pin-comment endpoint/field (IG Comment update supports
# only `hide`), so this comment cannot be pinned via API — pinning
# remains a manual in-app action. See docs/GUMROAD_COMMENT.md.
GUMROAD_COMMENT = ("📚 Check out the latest books and interview guides "
                   f"from Data AI Mentor: {GUMROAD_URL}")


def load_publish_state(path=STATE_PATH):
    if os.path.exists(path):
        try:
            data = json.load(open(path, encoding="utf-8"))
            if isinstance(data, dict):
                data.setdefault("published", {})
                return data
        except Exception:
            pass
    return {"published": {}}


def save_publish_state(state, path=STATE_PATH):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(state, fh, ensure_ascii=False, indent=2)
        fh.write("\n")
    return path


def carousel_media_urls(date_str, slide_names, raw_base=RAW_BASE):
    return [f"{raw_base}/published/{date_str}/{name}" for name in slide_names]


def build_carousel_payloads(image_urls, caption):
    """Payload plan for a carousel: child containers, parent, publish."""
    if not (2 <= len(image_urls) <= 10):
        raise ValueError("Carousel needs 2..10 images")
    return {
        "kind": "carousel",
        "children": [
            {"image_url": url, "is_carousel_item": "true"} for url in image_urls
        ],
        "parent": {"media_type": "CAROUSEL", "caption": caption,
                   "children": "<child-container-ids,comma-joined>"},
        "publish": {"creation_id": "<parent-container-id>"},
    }


def build_reel_payload(video_url, caption, cover_url=None):
    payload = {
        "media_type": "REELS",
        "video_url": video_url,
        "caption": caption,
        "share_to_feed": "true",
    }
    if cover_url:
        payload["cover_url"] = cover_url
    return {"kind": "reel", "container": payload,
            "publish": {"creation_id": "<container-id>"}}


def verify_media_url(url, session=None, timeout=20):
    """True only if the URL is publicly fetchable media bytes."""
    session = session or requests
    try:
        response = session.get(url, timeout=timeout, stream=True,
                               headers={"User-Agent": "dataainews-publisher/1.0"})
        if response.status_code != 200:
            return False
        content_type = (response.headers.get("Content-Type") or "").lower()
        return content_type.startswith(("image/", "video/",
                                        "application/octet-stream"))
    except Exception:
        return False


# The carousel package is committed seconds before publish runs, and
# raw.githubusercontent.com can lag behind the commit (25 Dec run #18:
# 01/07/09 slides unverified, publish failed, URLs live minutes later).
# Retry only the still-unverified URLs with backoff for ~3 minutes
# before giving up; a genuinely missing file still fails closed.
VERIFY_RETRY_DELAYS = (5, 10, 20, 30, 45, 60)


def _cache_busted(url, attempt):
    """Bypass a stale raw-CDN 404 on retries. Only raw.githubusercontent
    URLs are rewritten (query strings can break signed URLs elsewhere);
    Meta always receives the original URL, never the busted one."""
    if "raw.githubusercontent.com" not in url:
        return url
    separator = "&" if "?" in url else "?"
    return f"{url}{separator}cb={attempt}"


def verify_media_urls(urls, verifier=verify_media_url, session=None,
                      delays=VERIFY_RETRY_DELAYS, sleep=time.sleep):
    """Return the list of URLs still unverified after retrying.

    First pass checks every URL; each retry re-checks only the ones
    still failing, sleeping delays[i] seconds before retry i+1.
    """
    unverified = [u for u in urls if not verifier(u, session=session)]
    for attempt, delay in enumerate(delays, start=1):
        if not unverified:
            break
        print(f"media URL verification: {len(unverified)} unverified "
              f"{unverified}; retry {attempt}/{len(delays)} "
              f"in {delay}s (raw CDN propagation?)", flush=True)
        sleep(delay)
        unverified = [u for u in unverified
                      if not verifier(_cache_busted(u, attempt),
                                      session=session)]
    return unverified


class GraphAPIError(RuntimeError):
    """Graph API failure carrying Meta's error body (token redacted)."""

    def __init__(self, status_code, body, path=""):
        self.status_code = status_code
        self.body = body
        super().__init__(
            f"Graph API {path} failed HTTP {status_code}: {body}")


class GraphPublisher:
    def __init__(self, ig_user_id, access_token, session=None,
                 base=GRAPH_BASE, sleep=time.sleep):
        self.ig_user_id = ig_user_id
        self.access_token = access_token
        self.session = session or requests
        self.base = base.rstrip("/")
        self.sleep = sleep

    def _check(self, response, path):
        if response.status_code >= 400:
            body = (getattr(response, "text", "") or "")[:2000]
            if self.access_token:
                body = body.replace(self.access_token, "***")
            raise GraphAPIError(response.status_code, body, path)
        return response.json()

    def _post(self, path, payload):
        data = dict(payload)
        data["access_token"] = self.access_token
        response = self.session.post(f"{self.base}/{path}", data=data, timeout=60)
        return self._check(response, path)

    def _get(self, path, params):
        query = dict(params)
        query["access_token"] = self.access_token
        response = self.session.get(f"{self.base}/{path}", params=query, timeout=60)
        return self._check(response, path)

    def create_container(self, payload):
        result = self._post(f"{self.ig_user_id}/media", payload)
        container_id = result.get("id")
        if not container_id:
            raise RuntimeError(f"Container creation returned no id: {result}")
        return container_id

    def wait_until_finished(self, container_id, attempts=30, delay=10):
        for _ in range(attempts):
            status = self._get(container_id, {"fields": "status_code"})
            code = status.get("status_code")
            if code == "FINISHED":
                return True
            if code in ("ERROR", "EXPIRED"):
                raise RuntimeError(
                    f"Container {container_id} status {code}: {status}")
            self.sleep(delay)
        raise RuntimeError(f"Container {container_id} not FINISHED in time")

    def find_recent_media(self, caption, attempts=3, delay=5):
        """Return (media_id, permalink) if a recent post matches caption.

        Used after a media_publish error: Meta sometimes publishes and
        still returns an error, so absence of a success response is not
        proof nothing posted. Matches on the caption head, which is
        unique per day (date + hook).
        """
        needle = " ".join((caption or "").split())[:100]
        if not needle:
            return None
        for attempt in range(attempts):
            try:
                result = self._get(f"{self.ig_user_id}/media", {
                    "fields": "id,permalink,caption,timestamp", "limit": 5})
            except Exception:
                result = {}
            for item in result.get("data", []) or []:
                theirs = " ".join((item.get("caption") or "").split())
                if theirs[:100] == needle or needle in theirs:
                    return item.get("id", ""), item.get("permalink", "")
            if attempt + 1 < attempts:
                self.sleep(delay)
        return None

    def publish_container(self, container_id, caption=None):
        try:
            result = self._post(f"{self.ig_user_id}/media_publish",
                                {"creation_id": container_id})
        except Exception:
            recovered = self.find_recent_media(caption)
            if recovered and recovered[0]:
                print("media_publish errored but post is live; "
                      f"recording {recovered[1] or recovered[0]}")
                return recovered
            raise
        media_id = result.get("id")
        if not media_id:
            recovered = self.find_recent_media(caption)
            if recovered and recovered[0]:
                return recovered
            raise RuntimeError(f"Publish returned no media id: {result}")
        permalink = ""
        try:
            permalink = self._get(media_id, {"fields": "permalink"}).get(
                "permalink", "")
        except Exception:
            pass
        return media_id, permalink

    def list_comments(self, media_id, limit=50):
        result = self._get(f"{media_id}/comments",
                           {"fields": "id,text,username", "limit": limit})
        return result.get("data", []) or []

    def post_comment(self, media_id, message):
        """POST /{ig-media-id}/comments (needs instagram_manage_comments)."""
        result = self._post(f"{media_id}/comments", {"message": message})
        comment_id = result.get("id")
        if not comment_id:
            raise RuntimeError(f"Comment creation returned no id: {result}")
        return comment_id

    def publish_carousel(self, image_urls, caption):
        child_ids = [self.create_container(
            {"image_url": url, "is_carousel_item": "true"}) for url in image_urls]
        for child_id in child_ids:
            self.wait_until_finished(child_id, attempts=12, delay=5)
        parent_id = self.create_container({
            "media_type": "CAROUSEL",
            "caption": caption,
            "children": ",".join(child_ids),
        })
        self.wait_until_finished(parent_id, attempts=24, delay=5)
        return self.publish_container(parent_id, caption=caption)

    def publish_reel(self, video_url, caption, cover_url=None):
        payload = build_reel_payload(video_url, caption, cover_url)["container"]
        container_id = self.create_container(payload)
        self.wait_until_finished(container_id)
        return self.publish_container(container_id, caption=caption)


def ensure_gumroad_comment(state, key, record, publisher, state_path):
    """Post the Gumroad link comment once per carousel; never duplicate.

    Dedupe layers: (1) comment id recorded in publish_state, (2) an
    existing comment on the media already containing the Gumroad URL
    is adopted instead of posting again (covers a crash between the
    API post and the state save). Failure is recorded, not raised:
    the carousel is already live and must not be republished for a
    comment. A later publish() call retries via already_published.
    Pinning is not possible via Graph API (no pin field/endpoint).
    """
    if record.get("gumroad_comment_id"):
        return {"gumroad_comment_status": "already_commented",
                "gumroad_comment_id": record["gumroad_comment_id"],
                "gumroad_pinned": False}
    media_id = record.get("media_id")
    if not media_id:
        return {"gumroad_comment_status": "skipped_no_media_id",
                "gumroad_pinned": False}
    try:
        for comment in publisher.list_comments(media_id):
            if GUMROAD_URL in (comment.get("text") or ""):
                record["gumroad_comment_id"] = comment.get("id", "")
                record["gumroad_comment_status"] = "adopted_existing"
                state["published"][key] = record
                save_publish_state(state, state_path)
                return {"gumroad_comment_status": "adopted_existing",
                        "gumroad_comment_id": record["gumroad_comment_id"],
                        "gumroad_pinned": False}
        comment_id = publisher.post_comment(media_id, GUMROAD_COMMENT)
    except Exception as exc:  # live post must not fail/republish
        record["gumroad_comment_status"] = "failed"
        record["gumroad_comment_error"] = str(exc)[:500]
        state["published"][key] = record
        save_publish_state(state, state_path)
        return {"gumroad_comment_status": "failed",
                "gumroad_comment_error": record["gumroad_comment_error"],
                "gumroad_pinned": False}
    record["gumroad_comment_id"] = comment_id
    record["gumroad_comment_status"] = "posted"
    record.pop("gumroad_comment_error", None)
    state["published"][key] = record
    save_publish_state(state, state_path)
    return {"gumroad_comment_status": "posted",
            "gumroad_comment_id": comment_id, "gumroad_pinned": False}


def publish(kind, date_str, caption, image_urls=None, video_url=None,
            cover_url=None, dry_run=True, auto_publish=None,
            state_path=STATE_PATH, publisher=None, verifier=verify_media_url,
            session=None, slot=None, verify_delays=VERIFY_RETRY_DELAYS,
            verify_sleep=time.sleep):
    """Publish one carousel/reel, or explain exactly why not.

    Returns a result dict; never raises for gate/idempotency/verify
    stops so workflows can report them cleanly.
    """
    if auto_publish is None:
        auto_publish = os.getenv("AUTO_PUBLISH", "false").lower() == "true"
    key = f"{date_str}:{kind}:{slot}" if slot else f"{date_str}:{kind}"
    state = load_publish_state(state_path)
    if key in state["published"]:
        record = state["published"][key]
        result = {"status": "already_published", "key": key, **record}
        # Carousel already live but Gumroad comment missing/failed:
        # retry ONLY the comment, never republish the post.
        if (kind == "carousel" and not dry_run and auto_publish
                and not record.get("gumroad_comment_id")):
            pub = publisher
            if pub is None:
                ig_user_id = os.getenv("IG_USER_ID", "")
                access_token = os.getenv("IG_ACCESS_TOKEN", "")
                if ig_user_id and access_token:
                    pub = GraphPublisher(ig_user_id, access_token,
                                         session=session)
            if pub is not None:
                result.update(ensure_gumroad_comment(
                    state, key, record, pub, state_path))
        # IG already live: cross-post FB/Threads if not done yet
        # (first enablement backfills today; dedupe per platform).
        if kind == "carousel" and not dry_run and auto_publish and image_urls:
            from src.crosspost import ensure_crossposts
            result.update(ensure_crossposts(
                state, key, record, image_urls, caption,
                save_state=lambda st: save_publish_state(st, state_path),
                session=session))
        return result
    if kind == "carousel":
        plan = build_carousel_payloads(image_urls or [], caption)
        urls = list(image_urls or [])
    elif kind == "reel":
        if not video_url:
            raise ValueError("reel publishing needs a public video_url")
        plan = build_reel_payload(video_url, caption, cover_url)
        urls = [u for u in (video_url, cover_url) if u]
    else:
        raise ValueError(f"Unknown publish kind: {kind}")
    # Retry-with-backoff only on a real publish attempt; a dry run
    # reports unverified URLs immediately instead of waiting ~3 min.
    delays = verify_delays if (not dry_run and auto_publish) else ()
    unverified = verify_media_urls(urls, verifier=verifier,
                                   session=session, delays=delays,
                                   sleep=verify_sleep)
    if unverified:
        return {"status": "media_url_unverified", "key": key,
                "unverified": unverified, "plan": plan}
    if dry_run or not auto_publish:
        return {"status": "dry_run", "key": key, "plan": plan,
                "auto_publish": bool(auto_publish), "dry_run": bool(dry_run),
                "note": "Nothing posted. Set AUTO_PUBLISH=true and "
                        "dry_run=false to publish for real."}
    if publisher is None:
        ig_user_id = os.getenv("IG_USER_ID", "")
        access_token = os.getenv("IG_ACCESS_TOKEN", "")
        if not ig_user_id or not access_token:
            return {"status": "missing_secrets", "key": key,
                    "note": "Set IG_USER_ID and IG_ACCESS_TOKEN secrets."}
        publisher = GraphPublisher(ig_user_id, access_token, session=session)
    if kind == "carousel":
        media_id, permalink = publisher.publish_carousel(urls, caption)
    else:
        media_id, permalink = publisher.publish_reel(video_url, caption, cover_url)
    record = {"media_id": media_id, "permalink": permalink, "kind": kind,
              "date": date_str}
    if slot:
        record["slot"] = slot
    state["published"][key] = record
    save_publish_state(state, state_path)
    result = {"status": "published", "key": key, **record}
    if kind == "carousel":
        result.update(ensure_gumroad_comment(
            state, key, record, publisher, state_path))
        result.update({k: record[k] for k in
                       ("gumroad_comment_id", "gumroad_comment_status")
                       if k in record})
        from src.crosspost import ensure_crossposts
        result.update(ensure_crossposts(
            state, key, record, urls, caption,
            save_state=lambda st: save_publish_state(st, state_path),
            session=session))
    return result
