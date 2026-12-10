"""Bounded public-web discovery for the Data AI News newsroom.

RSS/GDELT results are leads, not verified facts. Downstream source verification
must fetch primary sources and independently corroborate claims.
"""
from __future__ import annotations
import os
from datetime import datetime, timezone
from urllib.parse import quote_plus
import feedparser
import requests

TIMEOUT = int(os.getenv("NEWS_DISCOVERY_TIMEOUT", "15"))
UA = "DataAINewsResearchBot/1.0 (+https://github.com/dataaimentor/dataainews_instagram_handle)"

def _entry_date(entry):
    for key in ("published_parsed", "updated_parsed"):
        value = entry.get(key)
        if value:
            try:
                return datetime(*value[:6], tzinfo=timezone.utc).isoformat()
            except Exception:
                pass
    return entry.get("published", entry.get("updated", ""))

def _rss_search(query: str, source: str, limit: int = 15):
    url = "https://news.google.com/rss/search?q=" + quote_plus(query) + "&hl=en-US&gl=US&ceid=US:en"
    feed = feedparser.parse(url)
    results = []
    for entry in feed.entries[:limit]:
        link = entry.get("link", "")
        if not link:
            continue
        results.append({
            "title": entry.get("title", "")[:240],
            "link": link,
            "summary": entry.get("summary", "")[:1400],
            "published": _entry_date(entry),
            "source": source,
            "discovery_source": "google_news_rss",
            "topics": ["AI", "data", "technology"],
        })
    return results

def _gdelt_search(query: str, limit: int = 15):
    endpoint = "https://api.gdeltproject.org/api/v2/doc/doc"
    params = {"query": query, "mode": "ArtList", "format": "json",
              "maxrecords": min(limit, 50), "sort": "DateDesc"}
    response = requests.get(endpoint, params=params, headers={"User-Agent": UA}, timeout=TIMEOUT)
    response.raise_for_status()
    data = response.json()
    results = []
    for article in data.get("articles", []):
        url = article.get("url", "")
        if not url.startswith("https://"):
            continue
        results.append({
            "title": article.get("title", "")[:240],
            "link": url,
            "summary": article.get("seendate", ""),
            "published": article.get("seendate", ""),
            "source": article.get("domain", "GDELT"),
            "discovery_source": "gdelt",
            "topics": ["AI", "data", "technology"],
        })
    return results

def discover_public_news(extra_queries=None):
    """Search public news indexes for fresh leads; never treats search snippets as proof."""
    queries = [
        "artificial intelligence OR generative AI OR AI agents",
        "data engineering OR lakehouse OR analytics OR databases",
        "open source AI models OR LLM releases OR machine learning",
        "cloud computing OR GPU OR semiconductor technology",
    ]
    for term in (extra_queries or [])[:3]:
        clean = " ".join(str(term).split())[:90]
        if clean:
            queries.append(clean + " AI data technology")
    found = []
    for query in queries:
        try:
            found.extend(_rss_search(query, "Google News", 12))
        except Exception as exc:
            print(f"[WEB DISCOVERY] Google News query failed: {type(exc).__name__}: {exc}")
        try:
            found.extend(_gdelt_search(query, 12))
        except Exception as exc:
            print(f"[WEB DISCOVERY] GDELT query failed: {type(exc).__name__}: {exc}")
    unique, seen = [], set()
    for item in found:
        key = item["link"].split("#")[0].rstrip("/")
        if key and key not in seen:
            seen.add(key)
            item["link"] = key
            unique.append(item)
    print(f"[WEB DISCOVERY] collected {len(unique)} unique public-news leads")
    return unique
