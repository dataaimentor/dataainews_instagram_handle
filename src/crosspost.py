"""Cross-post the daily @dataainews carousel to Facebook + Threads.

Runs only after the Instagram carousel is live (published or already
published). Contract:
* Gated OFF unless CROSSPOST_ENABLED=true; each platform also needs its
  own secrets (FB_PAGE_ID/FB_PAGE_ACCESS_TOKEN,
  THREADS_USER_ID/THREADS_ACCESS_TOKEN). Missing secrets = skipped,
  recorded, never an error.
* Dedupe per date/platform inside the carousel publish_state record
  (crosspost_facebook / crosspost_threads); a recorded post id never
  posts again. A failed attempt is recorded and retried on the next
  publish call without touching Instagram.
* A cross-post failure NEVER fails or republishes the IG post.
* Gumroad link comment/reply where the API allows; no API can pin a
  comment (Facebook/Threads/Instagram), pinning stays manual.
"""
import json
import os
import time

import requests

FB_GRAPH = "https://graph.facebook.com/v21.0"
THREADS_GRAPH = "https://graph.threads.net/v1.0"
GUMROAD_COMMENT = ("📚 Check out the latest books and interview guides "
                   "from Data AI Mentor: https://dataaimentor.gumroad.com/")
THREADS_TEXT_LIMIT = 500


def threads_text(caption, ig_permalink=""):
    """Threads caps text at 500 chars; keep hook + Gumroad + IG link."""
    lines = [ln.strip() for ln in (caption or "").splitlines() if ln.strip()]
    head = "\n".join(lines[:3])
    tail = GUMROAD_COMMENT
    if ig_permalink:
        tail += f"\nFull carousel: {ig_permalink}"
    text = f"{head}\n\n{tail}" if head else tail
    if len(text) <= THREADS_TEXT_LIMIT:
        return text
    keep = THREADS_TEXT_LIMIT - len(tail) - 4
    return head[:max(keep, 0)].rstrip() + "…\n\n" + tail


class _Client:
    def __init__(self, base, token, session=None, sleep=time.sleep,
                 extra_secrets=()):
        self.base = base.rstrip("/")
        self.token = token
        self.session = session or requests
        self.sleep = sleep
        self._secrets = [t for t in (token, *extra_secrets) if t]

    def redact(self, text):
        for secret in self._secrets:
            text = text.replace(secret, "***")
        return text

    def _check(self, response, path):
        if response.status_code >= 400:
            body = self.redact((getattr(response, "text", "") or "")[:2000])
            raise RuntimeError(f"{path} HTTP {response.status_code}: {body}")
        return response.json()

    def post(self, path, payload):
        data = dict(payload)
        data["access_token"] = self.token
        return self._check(self.session.post(
            f"{self.base}/{path}", data=data, timeout=60), path)

    def get(self, path, params):
        query = dict(params)
        query["access_token"] = self.token
        return self._check(self.session.get(
            f"{self.base}/{path}", params=query, timeout=60), path)


def _derive_page_token(page_id, token, session=None):
    """Exchange system-user/user token for Page access token.

    Unpublished photo uploads must act as the Page itself (#200 otherwise).
    Returns (page_token, error); page_token is "" on failure. Never logs
    either token.
    """
    probe = _Client(FB_GRAPH, token, session=session)
    try:
        result = probe.get(page_id, {"fields": "access_token"})
    except Exception as exc:
        return "", probe.redact(str(exc))[:500]
    page_token = (result or {}).get("access_token") or ""
    if not page_token:
        return "", "page access_token derivation returned no access_token"
    return page_token, ""


def facebook_crosspost(page_id, token, image_urls, caption, session=None):
    """Multi-photo Page post: unpublished photos + one feed post."""
    page_token, derivation_error = _derive_page_token(
        page_id, token, session=session)
    # Fall back to provided token if derivation fails (it may already be a
    # Page token); derivation error is recorded in outcome / raised error.
    client = _Client(FB_GRAPH, page_token or token, session=session,
                     extra_secrets=(token, page_token))
    media_ids = []
    for url in image_urls:
        try:
            result = client.post(f"{page_id}/photos",
                                 {"url": url, "published": "false"})
        except Exception as exc:
            if derivation_error:
                raise RuntimeError(
                    f"{client.redact(str(exc))[:400]} "
                    f"[page token derivation failed, fell back to provided "
                    f"token: {derivation_error}]") from None
            raise
        if not result.get("id"):
            raise RuntimeError(f"FB photo upload returned no id: {result}")
        media_ids.append(result["id"])
    result = client.post(f"{page_id}/feed", {
        "message": caption,
        "attached_media": json.dumps(
            [{"media_fbid": mid} for mid in media_ids]),
    })
    post_id = result.get("id")
    if not post_id:
        raise RuntimeError(f"FB feed post returned no id: {result}")
    permalink = ""
    try:
        permalink = client.get(post_id, {"fields": "permalink_url"}).get(
            "permalink_url", "")
    except Exception:
        pass
    comment_id, comment_status = "", "failed"
    try:
        comment_id = client.post(f"{post_id}/comments",
                                 {"message": GUMROAD_COMMENT}).get("id", "")
        comment_status = "posted" if comment_id else "failed"
    except Exception:
        pass
    outcome = {"status": "posted", "post_id": post_id,
               "permalink": permalink,
               "gumroad_comment_id": comment_id,
               "gumroad_comment_status": comment_status, "pinned": False,
               "page_token_source": "derived" if page_token else "provided"}
    if derivation_error:
        outcome["page_token_derivation_error"] = derivation_error
    return outcome


def _threads_wait(client, container_id, attempts=20, delay=5):
    for _ in range(attempts):
        status = client.get(container_id, {"fields": "status"}).get("status")
        if status == "FINISHED":
            return True
        if status in ("ERROR", "EXPIRED"):
            raise RuntimeError(f"Threads container {container_id} {status}")
        client.sleep(delay)
    raise RuntimeError(f"Threads container {container_id} not FINISHED")


def threads_crosspost(user_id, token, image_urls, caption, ig_permalink="",
                      session=None, sleep=time.sleep):
    """Threads carousel container (children + CAROUSEL parent)."""
    client = _Client(THREADS_GRAPH, token, session=session, sleep=sleep)
    child_ids = []
    for url in image_urls:
        result = client.post(f"{user_id}/threads", {
            "media_type": "IMAGE", "image_url": url,
            "is_carousel_item": "true"})
        if not result.get("id"):
            raise RuntimeError(f"Threads child returned no id: {result}")
        child_ids.append(result["id"])
    for child_id in child_ids:
        _threads_wait(client, child_id)
    parent = client.post(f"{user_id}/threads", {
        "media_type": "CAROUSEL",
        "children": ",".join(child_ids),
        "text": threads_text(caption, ig_permalink),
    })
    if not parent.get("id"):
        raise RuntimeError(f"Threads parent returned no id: {parent}")
    _threads_wait(client, parent["id"])
    published = client.post(f"{user_id}/threads_publish",
                            {"creation_id": parent["id"]})
    post_id = published.get("id")
    if not post_id:
        raise RuntimeError(f"Threads publish returned no id: {published}")
    permalink = ""
    try:
        permalink = client.get(post_id, {"fields": "permalink"}).get(
            "permalink", "")
    except Exception:
        pass
    comment_id, comment_status = "", "failed"
    try:
        reply = client.post(f"{user_id}/threads", {
            "media_type": "TEXT", "text": GUMROAD_COMMENT,
            "reply_to_id": post_id})
        _threads_wait(client, reply["id"])
        comment_id = client.post(f"{user_id}/threads_publish",
                                 {"creation_id": reply["id"]}).get("id", "")
        comment_status = "posted" if comment_id else "failed"
    except Exception:
        pass
    return {"status": "posted", "post_id": post_id, "permalink": permalink,
            "gumroad_comment_id": comment_id,
            "gumroad_comment_status": comment_status, "pinned": False}


_PLATFORMS = (
    ("facebook", "FB_PAGE_ID", "FB_PAGE_ACCESS_TOKEN"),
    ("threads", "THREADS_USER_ID", "THREADS_ACCESS_TOKEN"),
)


def ensure_crossposts(state, key, record, image_urls, caption,
                      save_state, env=None, session=None, sleep=time.sleep):
    """Cross-post once per platform; record outcome; never raise."""
    env = os.environ if env is None else env
    result = {}
    if (env.get("CROSSPOST_ENABLED", "false").lower() != "true"):
        return {"crosspost_status": "disabled"}
    for platform, id_name, token_name in _PLATFORMS:
        field = f"crosspost_{platform}"
        existing = record.get(field) or {}
        if existing.get("post_id"):
            result[field] = {**existing, "status": "already_posted"}
            continue
        account_id, token = env.get(id_name, ""), env.get(token_name, "")
        if not account_id or not token:
            record[field] = {"status": "skipped_missing_secrets",
                             "missing": [n for n, v in
                                         ((id_name, account_id),
                                          (token_name, token)) if not v]}
            result[field] = record[field]
            continue
        try:
            if platform == "facebook":
                outcome = facebook_crosspost(
                    account_id, token, image_urls, caption, session=session)
            else:
                outcome = threads_crosspost(
                    account_id, token, image_urls, caption,
                    ig_permalink=record.get("permalink", ""),
                    session=session, sleep=sleep)
        except Exception as exc:  # never fail the IG publish
            outcome = {"status": "failed", "error": str(exc)[:500]}
        record[field] = outcome
        result[field] = outcome
    save_state(state)
    return result
