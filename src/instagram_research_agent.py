"""Optional Instagram public-account trend signals via Meta Graph API.

Uses Business Discovery for public professional accounts only. No scraping,
login automation, private-account access, media downloading or reposting.
"""
from __future__ import annotations
import os
import requests

def fetch_public_professional_account_signals():
    token = os.getenv("INSTAGRAM_ACCESS_TOKEN", "")
    own_id = os.getenv("INSTAGRAM_USER_ID", "")
    usernames = [x.strip().lstrip("@") for x in os.getenv("INSTAGRAM_RESEARCH_USERNAMES", "").split(",") if x.strip()]
    if not (token and own_id and usernames):
        print("[INSTAGRAM RESEARCH] skipped: configure token, own professional IG user ID and target usernames")
        return []
    version = os.getenv("META_GRAPH_VERSION", "v23.0")
    results = []
    for username in usernames[:10]:
        fields = f"business_discovery.username({username}){{username,followers_count,media.limit(12){{caption,permalink,timestamp,media_type,like_count,comments_count}}}}"
        try:
            response = requests.get(
                f"https://graph.facebook.com/{version}/{own_id}",
                params={"fields": fields, "access_token": token},
                timeout=20,
            )
            response.raise_for_status()
            profile = response.json().get("business_discovery", {})
            for media in profile.get("media", {}).get("data", []):
                results.append({
                    "source": "Instagram public professional account",
                    "username": profile.get("username", username),
                    "caption": (media.get("caption") or "")[:1800],
                    "permalink": media.get("permalink", ""),
                    "timestamp": media.get("timestamp", ""),
                    "media_type": media.get("media_type", ""),
                    "like_count": media.get("like_count"),
                    "comments_count": media.get("comments_count"),
                    "signal_only": True,
                })
        except Exception as exc:
            print(f"[INSTAGRAM RESEARCH] @{username} unavailable: {type(exc).__name__}: {exc}")
    return results
