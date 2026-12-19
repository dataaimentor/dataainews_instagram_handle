"""SOURCES comment-to-DM with follow gate for @dataainews Reels.

Flow: comment "SOURCES" -> private reply "Send me the access"
(NO links) -> tap opens DM window -> follow check: not following
loops Visit Profile / I'm following ✅; following gets the 8
original source links. If Meta hides follow status, ask once,
then deliver so nobody is stranded.

State state/sources_dm_state.json dedupes per comment and per
(user, media). Registry: published-reels/<date>/sources.json,
mapped to live media via state/publish_state.json "<date>:reel";
unknown media falls back to newest package.

Token scopes required beyond publishing: instagram_manage_comments
+ instagram_manage_messages. Without them Graph permission errors
are logged and nothing is marked delivered.
"""
import json
import os
import re

from .caption_generator import clean_text
from .instagram_publisher import GRAPH_BASE, GraphAPIError, load_publish_state

KEYWORD = "SOURCES"
STATE_PATH = os.path.join("state", "sources_dm_state.json")
PACKAGES_ROOT = "published-reels"
ACCESS_TEXT = "Send me the access"
FOLLOW_PROMPT = ("Almost there! Follow @dataainews first, then tap "
                 "\"I'm following ✅\" and I'll send the original "
                 "source links.")
ASK_ONCE_TEXT = ("I can't see your follow status from here — if "
                 "you're following @dataainews, tap \"I'm following "
                 "✅\" and I'll send the links.")


def load_dm_state(path=STATE_PATH):
    if os.path.exists(path):
        try:
            data = json.load(open(path, encoding="utf-8"))
            if isinstance(data, dict):
                data.setdefault("entries", {})
                return data
        except Exception:
            pass
    return {"entries": {}}


def save_dm_state(state, path=STATE_PATH):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(state, fh, ensure_ascii=False, indent=2)
        fh.write("\n")
    return path


def is_keyword_comment(text):
    return bool(re.search(rf"\b{KEYWORD}\b", str(text or ""),
                          re.IGNORECASE))


def load_registry(packages_root=PACKAGES_ROOT, publish_state=None):
    registry = {}
    if os.path.isdir(packages_root):
        for date_str in sorted(os.listdir(packages_root)):
            sources_path = os.path.join(packages_root, date_str,
                                        "sources.json")
            if not os.path.exists(sources_path):
                continue
            try:
                sources = json.load(open(sources_path, encoding="utf-8"))
            except Exception:
                continue
            if sources:
                registry[date_str] = {"sources": sources, "media_id": ""}
    # Viral packages: published-viral/<date>-<slot>/sources.json,
    # registry key "<date>-<slot>" so each slot DMs its own link.
    viral_root = "published-viral"
    if os.path.isdir(viral_root):
        for name in sorted(os.listdir(viral_root)):
            sources_path = os.path.join(viral_root, name, "sources.json")
            if not os.path.exists(sources_path):
                continue
            try:
                sources = json.load(open(sources_path, encoding="utf-8"))
            except Exception:
                continue
            if sources:
                registry[name] = {"sources": sources, "media_id": ""}
    state = publish_state if publish_state is not None \
        else load_publish_state()
    for key, record in (state.get("published") or {}).items():
        if key.endswith(":reel"):
            date_str = key[:-len(":reel")]
            if date_str in registry:
                registry[date_str]["media_id"] = record.get("media_id", "")
        elif ":reel:viral-" in key:
            date_str, slot = key.split(":reel:", 1)
            reg_key = f"{date_str}-{slot}"
            if reg_key in registry:
                registry[reg_key]["media_id"] = record.get("media_id", "")
    return registry


def resolve_package(registry, media_id=None, date_str=None):
    if date_str and date_str in registry:
        return date_str, registry[date_str]["sources"]
    if media_id:
        for date, entry in registry.items():
            if entry.get("media_id") and entry["media_id"] == media_id:
                return date, entry["sources"]
    if registry:
        date = max(registry)
        return date, registry[date]["sources"]
    return None, []


def links_message(date_str, sources):
    lines = [f"🔗 Original sources — Data AI News {date_str}", ""]
    for source in sources:
        lines.append(f"{source.get('n', '')}. "
                     f"{clean_text(source.get('title', ''), 90)} "
                     f"({source.get('publisher', 'Source')})")
        lines.append(source.get("url", ""))
    lines += ["", "Follow @dataainews — carousel 9 AM, viral 1 PM + "
                  "9 PM, evening reel 6 PM IST."]
    return "\n".join(lines)


class SourcesDMClient:
    def __init__(self, ig_user_id, access_token, session=None,
                 base=GRAPH_BASE):
        import requests
        self.ig_user_id = ig_user_id
        self.access_token = access_token
        self.session = session or requests
        self.base = base.rstrip("/")

    def _check(self, response, path):
        if response.status_code >= 400:
            body = (getattr(response, "text", "") or "")[:2000]
            if self.access_token:
                body = body.replace(self.access_token, "***")
            raise GraphAPIError(response.status_code, body, path)
        return response.json()

    def _get(self, path, params):
        query = dict(params)
        query["access_token"] = self.access_token
        return self._check(self.session.get(
            f"{self.base}/{path}", params=query, timeout=60), path)

    def _post(self, path, payload):
        data = dict(payload)
        data["access_token"] = self.access_token
        return self._check(self.session.post(
            f"{self.base}/{path}", data=data, timeout=60), path)

    def recent_media(self, limit=10):
        return self._get(f"{self.ig_user_id}/media", {
            "fields": "id,caption,media_type,media_product_type,timestamp",
            "limit": limit}).get("data", []) or []

    def media_comments(self, media_id, limit=50):
        return self._get(f"{media_id}/comments", {
            "fields": "id,text,username,timestamp,from",
            "limit": limit}).get("data", []) or []

    def private_reply(self, comment_id, text=ACCESS_TEXT):
        return self._post(f"{self.ig_user_id}/messages", {
            "recipient": json.dumps({"comment_id": comment_id}),
            "message": json.dumps({
                "text": text,
                "quick_replies": [{
                    "content_type": "text", "title": "Send me the access",
                    "payload": "SOURCES_ACCESS"}]})})

    def send_dm(self, user_id, text, quick_replies=None):
        message = {"text": text}
        if quick_replies:
            message["quick_replies"] = quick_replies
        return self._post(f"{self.ig_user_id}/messages", {
            "recipient": json.dumps({"id": user_id}),
            "message": json.dumps(message)})

    def follow_prompt(self, user_id, text=FOLLOW_PROMPT):
        return self.send_dm(user_id, text, quick_replies=[
            {"content_type": "text", "title": "Visit Profile",
             "payload": "SOURCES_VISIT_PROFILE"},
            {"content_type": "text", "title": "I'm following ✅",
             "payload": "SOURCES_FOLLOWING"}])

    def is_following(self, user_id):
        """True/False, or None when Meta hides follow status."""
        try:
            result = self._get(str(user_id), {
                "fields": "is_user_follow_business,is_business_follow_user"})
        except Exception as exc:
            print(f"follow check unavailable ({type(exc).__name__})")
            return None
        value = result.get("is_user_follow_business")
        return value if isinstance(value, bool) else None

    def recent_conversations(self, limit=20):
        return self._get(f"{self.ig_user_id}/conversations", {
            "platform": "instagram", "fields": "id,participants",
            "limit": limit}).get("data", []) or []

    def conversation_messages(self, conversation_id, limit=10):
        return self._get(f"{conversation_id}/messages", {
            "fields": "id,from,message,created_time",
            "limit": limit}).get("data", []) or []


def _entry(state, key):
    return state["entries"].setdefault(key, {"stage": "new"})


def handle_keyword_comment(client, state, registry, media_id, comment):
    comment_id = comment.get("id", "")
    username = comment.get("username") or \
        (comment.get("from") or {}).get("username", "")
    user_id = (comment.get("from") or {}).get("id", "")
    entry = _entry(state, f"comment:{comment_id}")
    if entry.get("stage") != "new":
        return "already_handled"
    date_str, sources = resolve_package(registry, media_id=media_id)
    if not sources:
        return "no_package"
    client.private_reply(comment_id)
    entry.update({"stage": "access_sent", "media_id": media_id,
                  "date": date_str, "username": username,
                  "user_id": user_id})
    if user_id:
        _entry(state, f"user:{user_id}:{media_id}").update(
            {"stage": "access_sent", "media_id": media_id,
             "date": date_str, "username": username, "user_id": user_id})
    return "access_sent"


def handle_access_tap(client, state, registry, user_id, media_id=None,
                      date_str=None):
    key = f"user:{user_id}:{media_id}" if media_id else f"user:{user_id}"
    entry = _entry(state, key)
    if entry.get("stage") == "delivered":
        return "already_delivered"
    date_str = date_str or entry.get("date")
    media_id = media_id or entry.get("media_id")
    date_str, sources = resolve_package(registry, media_id=media_id,
                                        date_str=date_str)
    if not sources:
        return "no_package"
    following = client.is_following(user_id)
    if following is True or (following is None
                             and entry.get("stage") == "asked_once"):
        client.send_dm(user_id, links_message(date_str, sources))
        entry.update({"stage": "delivered", "date": date_str,
                      "media_id": media_id, "user_id": user_id,
                      "delivered_after_ask_once": following is None})
        return "delivered"
    if following is False:
        client.follow_prompt(user_id)
        entry.update({"stage": "awaiting_follow", "date": date_str,
                      "media_id": media_id, "user_id": user_id})
        return "awaiting_follow"
    client.follow_prompt(user_id, text=ASK_ONCE_TEXT)
    entry.update({"stage": "asked_once", "date": date_str,
                  "media_id": media_id, "user_id": user_id})
    return "asked_once"


def poll_once(client, state, registry, media_limit=10):
    summary = {"comments": 0, "access_sent": 0, "delivered": 0,
               "awaiting_follow": 0, "asked_once": 0, "errors": 0}
    for media in client.recent_media(limit=media_limit):
        caption = media.get("caption") or ""
        if KEYWORD not in caption and media.get(
                "media_product_type") != "REELS":
            continue
        for comment in client.media_comments(media["id"]):
            if not is_keyword_comment(comment.get("text")):
                continue
            summary["comments"] += 1
            try:
                if handle_keyword_comment(client, state, registry,
                                          media["id"],
                                          comment) == "access_sent":
                    summary["access_sent"] += 1
            except Exception as exc:
                summary["errors"] += 1
                print(f"comment handling failed: {exc}")
    try:
        conversations = client.recent_conversations()
    except Exception as exc:
        print(f"conversation poll unavailable: {exc}")
        conversations = []
    for conversation in conversations:
        try:
            messages = client.conversation_messages(conversation["id"])
        except Exception:
            continue
        for message in messages:
            sender = (message.get("from") or {}).get("id", "")
            text = (message.get("message") or "").strip().lower()
            if not sender or sender == str(client.ig_user_id):
                continue
            if text not in ("send me the access", "i'm following ✅",
                            "i'm following", "sources_access",
                            "sources_following"):
                continue
            entry = next((v for v in state["entries"].values()
                          if v.get("user_id") == sender
                          and v.get("stage") != "delivered"), {})
            try:
                result = handle_access_tap(
                    client, state, registry, sender,
                    media_id=entry.get("media_id"),
                    date_str=entry.get("date"))
                if result in summary:
                    summary[result] += 1
            except Exception as exc:
                summary["errors"] += 1
                print(f"DM tap handling failed: {exc}")
    return summary
