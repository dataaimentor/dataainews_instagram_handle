"""Rank RSS stories for Data AI News.

Rules:
* Dedupe by normalized link (query/fragment stripped).
* Freshness: stories with a known publish date older than 72h are
  excluded; unknown dates are kept but deprioritised. Future-dated
  items (feed clock skew) are treated as fresh.
* Exclude links already used (history dedupe) when provided.
* Keyword/topic relevance breaks ties; recency boosts score.
"""
import os
from datetime import datetime, timedelta, timezone

import yaml

from .caption_generator import normalize_link

FRESHNESS_WINDOW = timedelta(hours=72)


def normalize_title(title):
    import re
    return re.sub(r"[^a-z0-9]+", " ", str(title or "").lower()).strip()


def parse_published(value):
    if not value:
        return None
    try:
        dt = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def is_fresh(item, now=None, window=FRESHNESS_WINDOW):
    """True if within window or date unknown; False if known-stale."""
    published = parse_published(item.get("published"))
    if published is None:
        return True
    now = now or datetime.now(timezone.utc)
    return published >= now - window


def _keywords(path="config/topics.yaml"):
    if not os.path.exists(path):
        return []
    cfg = yaml.safe_load(open(path, encoding="utf-8")) or {}
    return [str(k).lower() for k in cfg.get("keywords", [])]


def rank_items(items, limit=5, now=None, exclude_links=None,
               keywords=None, freshness_window=FRESHNESS_WINDOW,
               max_per_source=2, exclude_titles=None):
    now = now or datetime.now(timezone.utc)
    keywords = _keywords() if keywords is None else [k.lower() for k in keywords]
    excluded = {normalize_link(u) for u in (exclude_links or [])}
    excluded_titles = {normalize_title(t) for t in (exclude_titles or [])}
    seen, seen_titles, ranked = set(), set(), []
    for item in items:
        if not item.get("title") or not item.get("link"):
            continue
        key = normalize_link(item["link"])
        title_key = normalize_title(item["title"])
        if key in seen or key in excluded or title_key in seen_titles \
                or title_key in excluded_titles:
            continue
        seen.add(key)
        seen_titles.add(title_key)
        if not is_fresh(item, now=now, window=freshness_window):
            continue
        hay = (item["title"] + " " + item.get("summary", "")).lower()
        score = sum(2 for k in keywords if k in hay) + len(item.get("topics", []))
        if item.get("source", "").lower().startswith("arxiv"):
            score -= 6  # research preprints: useful, but vendor/product
            # news leads a daily brief for engineers
        published = parse_published(item.get("published"))
        if published is None:
            score -= 3  # unknown date: deprioritise, never exclude
        else:
            age_hours = max(0.0, (now - published).total_seconds() / 3600)
            score += max(0.0, 6.0 - age_hours / 12.0)  # fresher = higher
        ranked.append((score, item.get("published", ""), item))
    ranked.sort(key=lambda x: (x[0], x[1]), reverse=True)
    # Source diversity: at most 2 stories per publisher in one brief.
    selected, per_source = [], {}
    for _, _, item in ranked:
        source = item.get("source", "")
        if max_per_source and per_source.get(source, 0) >= max_per_source:
            continue
        per_source[source] = per_source.get(source, 0) + 1
        selected.append(item)
        if len(selected) >= limit:
            break
    return selected
