"""Top-post Story automation for @dataainews (3 slots/day, max).

Separate from morning/evening carousels and Reels (untouched, Reels off).
Slots IST 12:30 / 17:30 / 20:30 (UTC 07:00 / 12:00 / 15:00), each slot
the next top post from the last 7 days, scored on views/saves/shares/
comments (insights when token scopes allow, else likes/comments).
No repeat same day / within 7 days. At least 1 story/day, max 3:
slot 1 always publishes the best eligible post, widening the window
7d -> 30d -> all and finally allowing the oldest repeat if that is the
only option; slots 2-3 publish only if a distinct eligible post exists,
otherwise the slot is skipped gracefully.

Publishing is a plain Graph API Story (media_type=STORIES, image_url).
Meta's API cannot do a native post reshare or link sticker, so the
rendered 1080x1920 JPEG carries the hook + "Tap profile -> Latest post"
+ follow CTA. Guard: "<date>:story-top:<slot>" in publish_state.json.
Dry-run by default; real publish needs AUTO_PUBLISH=true.
"""
import io
import json
import os
import re
import time
from datetime import datetime, timedelta, timezone

import requests
from PIL import Image, ImageDraw, ImageFont

GRAPH_BASE = "https://graph.facebook.com/v21.0"
STATE_PATH = os.path.join("state", "publish_state.json")
OUT_ROOT = "published-stories"
RAW_BASE = ("https://raw.githubusercontent.com/dataaimentor/"
            "dataainews_instagram_handle/main")
STORY_W, STORY_H = 1080, 1920
# slot id -> (IST label, UTC cron)
SLOTS = {
    "1230": ("12:30 IST", "0 7 * * *"),
    "1730": ("17:30 IST", "0 12 * * *"),
    "2030": ("20:30 IST", "0 15 * * *"),
}
FIRST_SLOT = "1230"
NO_REPEAT_DAYS = 7


def guard_key(date_str, slot):
    if slot not in SLOTS:
        raise ValueError(f"unknown story slot {slot!r}, expected {sorted(SLOTS)}")
    return f"{date_str}:story-top:{slot}"


def load_state(path=STATE_PATH):
    if os.path.exists(path):
        try:
            data = json.load(open(path, encoding="utf-8"))
            if isinstance(data, dict):
                data.setdefault("published", {})
                return data
        except Exception:
            pass
    return {"published": {}}


def save_state(state, path=STATE_PATH):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(state, fh, ensure_ascii=False, indent=2)
        fh.write("\n")
    return path


def _num(value):
    try:
        return float(value or 0)
    except (TypeError, ValueError):
        return 0.0


def score_media(media, insights=None):
    """High-intent weighted score; insights optional (scope fallback)."""
    ins = insights or {}
    views = _num(ins.get("views") or ins.get("reach"))
    saves = _num(ins.get("saved") or ins.get("saves"))
    shares = _num(ins.get("shares"))
    comments = _num(media.get("comments_count"))
    likes = _num(media.get("like_count"))
    if ins:
        return views + 25 * saves + 30 * shares + 15 * comments + 2 * likes
    return 15 * comments + 2 * likes


def parse_ts(value):
    if not value:
        return None
    try:
        return datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return None


def _eligible(media):
    if not media.get("id"):
        return False
    if (media.get("media_product_type") or "").upper() == "STORY":
        return False
    if (media.get("media_type") or "").upper() not in (
            "IMAGE", "VIDEO", "CAROUSEL_ALBUM"):
        return False
    return bool(media.get("thumbnail_url") or media.get("media_url"))


def recent_story_source_ids(state, now, days=NO_REPEAT_DAYS):
    """Source media ids already storied within `days` (incl. today)."""
    used = {}
    for record in (state.get("published") or {}).values():
        if not isinstance(record, dict) or record.get("kind") != "story-top":
            continue
        src = record.get("source_media_id")
        when = parse_ts(record.get("published_at")) or parse_ts(
            (record.get("date") or "") + "T00:00:00+00:00")
        if src and when and now - when < timedelta(days=days):
            used[str(src)] = when
    return used


def pick_top(media_list, insights_map, state, slot, now=None):
    """Return (media, score, window_days) or (None, 0, None) to skip slot.

    Slot 1: widen 7d -> 30d -> all, then allow oldest repeat.
    Slots 2-3: distinct eligible within 7d only, else skip.
    """
    now = now or datetime.now(timezone.utc)
    insights_map = insights_map or {}
    pool = [m for m in media_list if _eligible(m)]
    scored = sorted(
        ((score_media(m, insights_map.get(str(m["id"]))), m) for m in pool),
        key=lambda pair: pair[0], reverse=True)
    used = recent_story_source_ids(state, now)

    def fresh(window_days):
        cutoff = now - timedelta(days=window_days) if window_days else None
        for score, media in scored:
            ts = parse_ts(media.get("timestamp"))
            if cutoff and (ts is None or ts < cutoff):
                continue
            if str(media["id"]) in used:
                continue
            return media, score, window_days
        return None

    if slot != FIRST_SLOT:
        return fresh(NO_REPEAT_DAYS) or (None, 0, None)
    for window in (7, 30, None):
        picked = fresh(window)
        if picked:
            return picked
    if not scored:
        return None, 0, None
    # Only option left: repeat, preferring the least-recently storied.
    repeatable = sorted(
        scored, key=lambda pair: used.get(str(pair[1]["id"]),
                                           datetime.min.replace(
                                               tzinfo=timezone.utc)))
    score, media = repeatable[0]
    return media, score, "repeat-oldest"


def hook_from_caption(caption, limit=110):
    for line in (caption or "").splitlines():
        text = re.sub(r"#\S+", "", line).strip(" \t-–—|•·")
        text = re.sub(r"[^\w\s.,:;!?()'\"&%$₹/-]", "", text).strip()
        if len(text) >= 8:
            if len(text) > limit:
                text = text[:limit].rsplit(" ", 1)[0] + "…"
            return text
    return "Today's top Data + AI post"


def _font(size, bold=False):
    candidates = [
        "assets/fonts/Kalam-Bold.ttf" if bold else "assets/fonts/Kalam-Regular.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold
        else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    ]
    for path in candidates:
        if os.path.exists(path):
            try:
                return ImageFont.truetype(path, size)
            except Exception:
                pass
    return ImageFont.load_default()


def _wrap(draw, text, font, max_width, max_lines=3):
    words, lines, current = text.split(), [], ""
    for word in words:
        trial = f"{current} {word}".strip()
        if draw.textlength(trial, font=font) <= max_width or not current:
            current = trial
        else:
            lines.append(current)
            current = word
        if len(lines) == max_lines:
            break
    if current and len(lines) < max_lines:
        lines.append(current)
    return lines


def render_story(source_image, hook, out_path):
    """1080x1920 JPEG: brand bg, post card, hook, profile CTA, follow."""
    canvas = Image.new("RGB", (STORY_W, STORY_H), (250, 247, 240))
    draw = ImageDraw.Draw(canvas)
    draw.rectangle([0, 0, STORY_W, 300], fill=(88, 44, 160))
    draw.text((70, 70), "Data AI News", font=_font(72, bold=True),
              fill=(255, 255, 255))
    draw.rounded_rectangle([70, 175, 430, 255], radius=40,
                           fill=(255, 107, 107))
    draw.text((105, 190), "TOP POST", font=_font(48, bold=True),
              fill=(255, 255, 255))

    card = source_image.convert("RGB")
    card.thumbnail((920, 920))
    x = (STORY_W - card.width) // 2
    y = 350
    draw.rounded_rectangle([x - 18, y - 18, x + card.width + 18,
                            y + card.height + 18], radius=36,
                           fill=(255, 255, 255), outline=(88, 44, 160),
                           width=6)
    canvas.paste(card, (x, y))

    text_y = y + card.height + 70
    for line in _wrap(draw, hook, _font(58, bold=True), 920):
        width = draw.textlength(line, font=_font(58, bold=True))
        draw.text(((STORY_W - width) // 2, text_y), line,
                  font=_font(58, bold=True), fill=(30, 27, 75))
        text_y += 76

    cta_y = max(text_y + 40, 1580)
    draw.rounded_rectangle([140, cta_y, STORY_W - 140, cta_y + 120],
                           radius=60, fill=(88, 44, 160))
    cta = "Tap profile -> Latest post"
    width = draw.textlength(cta, font=_font(50, bold=True))
    draw.text(((STORY_W - width) // 2, cta_y + 30), cta,
              font=_font(50, bold=True), fill=(255, 255, 255))
    follow = "Follow @dataainews for daily Data + AI news"
    width = draw.textlength(follow, font=_font(42))
    draw.text(((STORY_W - width) // 2, cta_y + 165), follow,
              font=_font(42), fill=(255, 107, 107))

    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    canvas.save(out_path, "JPEG", quality=90)
    return out_path


class GraphError(RuntimeError):
    pass


def _redact(text, token):
    return str(text).replace(token, "***") if token else str(text)


def _get(path, token, params=None, session=None):
    session = session or requests
    query = dict(params or {})
    query["access_token"] = token
    resp = session.get(f"{GRAPH_BASE}/{path}", params=query, timeout=60)
    if resp.status_code >= 400:
        raise GraphError(_redact(
            f"GET {path} HTTP {resp.status_code}: {(resp.text or '')[:1000]}",
            token))
    return resp.json()


def _post(path, token, payload, session=None):
    session = session or requests
    data = dict(payload)
    data["access_token"] = token
    resp = session.post(f"{GRAPH_BASE}/{path}", data=data, timeout=60)
    if resp.status_code >= 400:
        raise GraphError(_redact(
            f"POST {path} HTTP {resp.status_code}: {(resp.text or '')[:1000]}",
            token))
    return resp.json()


def fetch_recent_media(ig_user_id, token, session=None, limit=50, pages=3):
    fields = ("id,caption,media_type,media_product_type,media_url,"
              "thumbnail_url,permalink,timestamp,like_count,comments_count")
    media, after = [], None
    for _ in range(pages):
        params = {"fields": fields, "limit": limit}
        if after:
            params["after"] = after
        result = _get(f"{ig_user_id}/media", token, params, session)
        media.extend(result.get("data") or [])
        after = ((result.get("paging") or {}).get("cursors") or {}).get("after")
        if not after:
            break
    return media


def fetch_insights(media_id, token, session=None):
    """Best-effort; missing instagram_manage_insights scope -> {} fallback."""
    try:
        result = _get(f"{media_id}/insights", token,
                      {"metric": "views,reach,saved,shares"}, session)
    except Exception:
        return {}
    insights = {}
    for item in result.get("data") or []:
        values = item.get("values") or []
        if item.get("name") and values:
            insights[item["name"]] = values[0].get("value", 0)
    return insights


def build_story_payload(image_url):
    return {"media_type": "STORIES", "image_url": image_url}


def publish_story(ig_user_id, token, image_url, session=None,
                  sleep=time.sleep, poll_attempts=24):
    container = _post(f"{ig_user_id}/media", token,
                      build_story_payload(image_url), session)
    container_id = container.get("id")
    if not container_id:
        raise GraphError(f"story container returned no id: {container}")
    for _ in range(poll_attempts):
        status = _get(container_id, token, {"fields": "status_code"}, session)
        code = (status or {}).get("status_code")
        if code == "FINISHED":
            break
        if code in ("ERROR", "EXPIRED"):
            raise GraphError(f"story container {code}: {status}")
        sleep(5)
    published = _post(f"{ig_user_id}/media_publish", token,
                      {"creation_id": container_id}, session)
    media_id = published.get("id")
    if not media_id:
        raise GraphError(f"story media_publish returned no id: {published}")
    return media_id


def verify_image_url(url, session=None, attempts=12, sleep=time.sleep):
    """Raw GitHub CDN can lag the commit; retry before publishing."""
    session = session or requests
    for attempt in range(attempts):
        try:
            resp = session.get(url, timeout=30)
            if resp.status_code == 200 and resp.content[:2] == b"\xff\xd8":
                return True
        except Exception:
            pass
        if attempt < attempts - 1:
            sleep(min(5 * (attempt + 1), 30))
    return False


def story_paths(date_str, slot, out_root=OUT_ROOT):
    folder = os.path.join(out_root, date_str)
    return (os.path.join(folder, f"story-{slot}.jpg"),
            os.path.join(folder, f"story-{slot}.json"))


def generate(date_str, slot, ig_user_id, token, session=None,
             state_path=STATE_PATH, out_root=OUT_ROOT, now=None):
    """Fetch, pick, render, write metadata. Returns result dict."""
    state = load_state(state_path)
    key = guard_key(date_str, slot)
    if key in state["published"]:
        return {"status": "already_published", "key": key,
                "record": state["published"][key]}
    media_list = fetch_recent_media(ig_user_id, token, session)
    insights = {str(m["id"]): fetch_insights(m["id"], token, session)
                for m in media_list if _eligible(m)}
    media, score, window = pick_top(media_list, insights, state, slot, now)
    if media is None:
        return {"status": "skipped_no_distinct_eligible", "key": key,
                "slot": slot}
    image_url = media.get("thumbnail_url") or media.get("media_url")
    resp = (session or requests).get(image_url, timeout=60)
    if resp.status_code >= 400:
        raise GraphError(f"source image HTTP {resp.status_code}")
    hook = hook_from_caption(media.get("caption"))
    image_path, meta_path = story_paths(date_str, slot, out_root)
    render_story(Image.open(io.BytesIO(resp.content)), hook, image_path)
    metadata = {
        "date": date_str, "slot": slot, "slot_ist": SLOTS[slot][0],
        "key": key, "source_media_id": str(media["id"]),
        "source_permalink": media.get("permalink", ""),
        "source_timestamp": media.get("timestamp", ""),
        "media_type": media.get("media_type", ""),
        "hook": hook, "score": score, "window_days": window,
        "insights_used": bool(insights.get(str(media["id"]))),
        "image": image_path.replace(os.sep, "/"),
    }
    with open(meta_path, "w", encoding="utf-8") as fh:
        json.dump(metadata, fh, ensure_ascii=False, indent=2)
        fh.write("\n")
    return {"status": "generated", **metadata}


def publish_generated(date_str, slot, ig_user_id, token, session=None,
                      state_path=STATE_PATH, out_root=OUT_ROOT,
                      raw_base=None, sleep=time.sleep):
    """Publish the committed story JPEG; guard + state record."""
    state = load_state(state_path)
    key = guard_key(date_str, slot)
    if key in state["published"]:
        return {"status": "already_published", "key": key,
                "record": state["published"][key]}
    if os.environ.get("AUTO_PUBLISH", "").lower() != "true":
        return {"status": "dry_run_auto_publish_off", "key": key}
    image_path, meta_path = story_paths(date_str, slot, out_root)
    if not os.path.exists(meta_path):
        return {"status": "skipped_no_package", "key": key, "slot": slot}
    metadata = json.load(open(meta_path, encoding="utf-8"))
    raw_base = (raw_base or os.environ.get("RAW_BASE_URL")
                or RAW_BASE).rstrip("/")
    image_url = f"{raw_base}/{image_path.replace(os.sep, '/')}"
    if not verify_image_url(image_url, session, sleep=sleep):
        raise GraphError(f"story image_url_unverified: {image_url}")
    media_id = publish_story(ig_user_id, token, image_url, session,
                             sleep=sleep)
    record = {
        "media_id": media_id, "kind": "story-top", "date": date_str,
        "slot": slot, "source_media_id": metadata.get("source_media_id", ""),
        "source_permalink": metadata.get("source_permalink", ""),
        "score": metadata.get("score"), "hook": metadata.get("hook", ""),
        "published_at": datetime.now(timezone.utc).isoformat(),
    }
    state["published"][key] = record
    save_state(state, state_path)
    return {"status": "published", "key": key, **record}
