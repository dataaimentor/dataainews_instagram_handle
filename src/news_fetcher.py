"""RSS fetching for Data AI News.

Each feed fails gracefully on its own: a dead/slow/malformed feed is
logged and skipped, never taking down the whole run.
"""
import calendar
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime

import feedparser
import requests
import yaml

from .caption_generator import clean_text

USER_AGENT = "dataainews-rss/1.0 (+https://www.instagram.com/dataainews)"


def _published_iso(entry):
    raw = entry.get("published") or entry.get("updated") or ""
    if raw:
        try:
            return parsedate_to_datetime(raw).astimezone(timezone.utc).isoformat()
        except Exception:
            pass
        try:
            return datetime.fromisoformat(
                raw.replace("Z", "+00:00")).astimezone(timezone.utc).isoformat()
        except Exception:
            pass
    struct = entry.get("published_parsed") or entry.get("updated_parsed")
    if struct:
        try:
            return datetime.fromtimestamp(
                calendar.timegm(struct), tz=timezone.utc).isoformat()
        except Exception:
            pass
    return ""


def fetch_feed(source, limit=30, session=None, timeout=20, attempts=3):
    """Fetch one feed with retries; [] only after all attempts fail.

    Transient TLS/403/429 failures (e.g. Snowflake, arXiv) must not
    shrink the fresh pool into an empty slot.
    """
    session = session or requests
    feed = None
    for attempt in range(1, attempts + 1):
        try:
            response = session.get(source["url"], timeout=timeout,
                                   headers={"User-Agent": USER_AGENT})
            response.raise_for_status()
            feed = feedparser.parse(response.content)
            if feed.entries:
                break
            raise ValueError("feed parsed with no entries")
        except Exception as exc:
            print(f"Feed attempt {attempt}/{attempts} failed "
                  f"({source.get('name', source.get('url'))}): "
                  f"{type(exc).__name__}: {exc}")
            feed = None
    if feed is None:
        print(f"Feed skipped after {attempts} attempts: "
              f"{source.get('name', source.get('url'))}")
        return []
    items = []
    for entry in feed.entries[:limit]:
        link = entry.get("link", "")
        title = clean_text(entry.get("title", ""))
        if not link or not title:
            continue
        items.append({
            "title": title,
            "link": link,
            "summary": clean_text(entry.get("summary", ""), 1200),
            "published": _published_iso(entry),
            "source": source["name"],
            "topics": source.get("topics", []),
        })
    return items


def fetch_items(config_path="config/sources.yaml", limit=30, session=None):
    cfg = yaml.safe_load(open(config_path, encoding="utf-8")) or {}
    found = []
    for source in cfg.get("sources", []):
        found.extend(fetch_feed(source, limit=limit, session=session))
    return found
