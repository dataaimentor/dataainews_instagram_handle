"""Meta Graph API publishing for @dataainews — gated OFF by default.

Safety contract:
* Nothing posts unless AUTO_PUBLISH=true AND dry_run is False.
* Secrets come from env IG_USER_ID / IG_ACCESS_TOKEN (names only here).
* Idempotency: state/publish_state.json records "<date>:<kind>" with
  the media id + permalink; a recorded key never posts again.
* Media URLs are verified (HTTP 200 + image/video content) before any
  container is created.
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


def publish(kind, date_str, caption, image_urls=None, video_url=None,
            cover_url=None, dry_run=True, auto_publish=None,
            state_path=STATE_PATH, publisher=None, verifier=verify_media_url,
            session=None, slot=None):
    """Publish one carousel/reel, or explain exactly why not.

    Returns a result dict; never raises for gate/idempotency/verify
    stops so workflows can report them cleanly.
    """
    if auto_publish is None:
        auto_publish = os.getenv("AUTO_PUBLISH", "false").lower() == "true"
    key = f"{date_str}:{kind}:{slot}" if slot else f"{date_str}:{kind}"
    state = load_publish_state(state_path)
    if key in state["published"]:
        return {"status": "already_published", "key": key,
                **state["published"][key]}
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
    unverified = [u for u in urls if not verifier(u, session=session)]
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
    return {"status": "published", "key": key, **record}
