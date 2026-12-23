"""Daily @dataainews carousel package — existing-post format.

Builds published/YYYY-MM-DD/ (IST) with 01-cover.jpg, 02-<slug>.jpg ..
09-<slug>.jpg, 10-cta.jpg (2160x2700 JPEG), caption.txt and
metadata.json, exactly like the established posts (2026-12-17 reference).

Automation contract: fetch/rank 8 stories from the last 72h, dedupe vs
state/history.json, extract slide content from source title+summary
(Qwen polish if configured, deterministic fallback, no invented stats),
render, validate, write caption/metadata. Fewer than 8 fresh stories ->
refuse (never pad with stale/fabricated stories).
"""
import json
import os
import re
from collections import Counter
from datetime import datetime, timedelta, timezone

from .caption_generator import (GUMROAD_LINE,
                                build_carousel_caption,
                                clean_text, normalize_link)
from .render_carousel import render_carousel
from .story_cards import build_card_with_qa, story_card

IST = timezone(timedelta(hours=5, minutes=30))
STORIES_PER_POST = 8
MAX_STORIES = STORIES_PER_POST  # compat name used by scripts/tests
HISTORY_PATH = os.path.join("state", "history.json")

_COVER_WORDS = {
    "POLICY": "suits", "SECURITY": "gates", "SCIENCE": "labs",
    "DATA": "billions", "OPEN MODEL": "weights", "AGENT": "agents",
    "CLOUD": "clouds", "MODEL": "models", "AI NEWS": "signals",
}


def ist_today(now=None):
    now = now or datetime.now(timezone.utc)
    return now.astimezone(IST).strftime("%Y-%m-%d")


def date_label(date_str):
    return datetime.strptime(date_str, "%Y-%m-%d").strftime("%d %B %Y")


def short_date_label(date_str):
    return datetime.strptime(date_str, "%Y-%m-%d").strftime("%d %b %Y")


# --- history / dedupe -------------------------------------------------------

def load_history(path=HISTORY_PATH):
    if os.path.exists(path):
        try:
            data = json.load(open(path, encoding="utf-8"))
            if isinstance(data, dict):
                data.setdefault("used_links", [])
                data.setdefault("used_titles", [])
                data.setdefault("packages", [])
                return data
        except Exception:
            pass
    return {"used_links": [], "used_titles": [], "packages": []}


def save_history(history, path=HISTORY_PATH):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(history, fh, ensure_ascii=False, indent=2)
        fh.write("\n")
    return path


def record_used(history, stories, date_str, kind):
    seen = {normalize_link(u) for u in history.get("used_links", [])}
    seen_titles = {normalize_title(t) for t in history.get("used_titles", [])}
    history.setdefault("used_titles", [])
    for story in stories:
        link = normalize_link(story.get("link"))
        if link and link not in seen:
            history["used_links"].append(story["link"])
            seen.add(link)
        title = normalize_title(story.get("title"))
        if title and title not in seen_titles:
            history["used_titles"].append(story.get("title", ""))
            seen_titles.add(title)
    history.setdefault("packages", []).append(
        {"date": date_str, "kind": kind,
         "links": [s.get("link", "") for s in stories]})
    return history


def normalize_title(title):
    return re.sub(r"[^a-z0-9]+", " ", str(title or "").lower()).strip()


def filter_unused(stories, history, extra_links=(), extra_titles=()):
    used = {normalize_link(u) for u in history.get("used_links", [])}
    used |= {normalize_link(u) for u in extra_links}
    used_titles = {normalize_title(t) for t in history.get("used_titles", [])}
    used_titles |= {normalize_title(t) for t in extra_titles}
    out, seen_titles = [], set()
    for story in stories:
        title = normalize_title(story.get("title"))
        if normalize_link(story.get("link")) in used:
            continue
        if title and (title in used_titles or title in seen_titles):
            continue
        seen_titles.add(title)
        out.append(story)
    return out


def package_story_links(out_root="published"):
    """Source links/titles from every existing package (incl. earlier
    same-day runs), so a re-trigger never repeats a story even if the
    history commit was lost."""
    links, titles = [], []
    if os.path.isdir(out_root):
        for name in sorted(os.listdir(out_root)):
            meta_path = os.path.join(out_root, name, "metadata.json")
            try:
                meta = json.load(open(meta_path, encoding="utf-8"))
            except Exception:
                continue
            for story in meta.get("stories", []):
                links.extend(story.get("sources") or [])
                subject = str(story.get("subject", ""))
                titles.append(subject.split(" — ")[0])
    return links, titles


def select_fresh_stories(items, history, extra_links=(), extra_titles=(),
                         limit=STORIES_PER_POST, now=None, keywords=None):
    """Pick `limit` stories never used before, for every trigger.

    Same-day re-triggers get fresh news: dedupe vs history + existing
    packages. If the 72h pool is short after dedupe, expand the window
    (5d, then 7d) and relax the per-source cap instead of repeating.
    Only as a last resort reuse the oldest previously-used stories,
    logged loudly. Returns (stories, info dict).
    """
    from .news_ranker import rank_items
    exclude_links = list(history.get("used_links", [])) + list(extra_links)
    exclude_titles = list(history.get("used_titles", [])) + list(extra_titles)
    # Widening loop: never an empty slot. 72h -> 96h -> 5d -> 7d,
    # relaxing the per-source cap as the window grows.
    attempts = [(timedelta(hours=72), 2), (timedelta(hours=96), 3),
                (timedelta(days=5), 3), (timedelta(days=7), 0)]
    stories, used_window = [], attempts[0][0]
    for window, cap in attempts:
        ranked = rank_items(items, limit=limit * 8, now=now,
                            exclude_links=exclude_links,
                            exclude_titles=exclude_titles,
                            keywords=keywords, freshness_window=window,
                            max_per_source=cap)
        stories = filter_unused(ranked, history, extra_links,
                                extra_titles)[:limit]
        used_window = window
        if len(stories) >= limit:
            break
        print(f"fresh pool {len(stories)}/{limit} in "
              f"{window.total_seconds() / 3600:.0f}h window "
              f"(cap/source={cap or 'none'}); widening")
    reused = []
    if len(stories) < limit:
        # Last resort only: oldest used stories first, clearly logged.
        oldest_links = []
        for package in history.get("packages", []):
            oldest_links.extend(package.get("links", []))
        by_link = {normalize_link(i.get("link")): i for i in items}
        chosen = {normalize_link(s.get("link")) for s in stories}
        for link in oldest_links:
            item = by_link.get(normalize_link(link))
            if item and normalize_link(link) not in chosen:
                reused.append(item)
                chosen.add(normalize_link(link))
            if len(stories) + len(reused) >= limit:
                break
        if reused:
            print("WARNING last-resort reuse of oldest stories: "
                  + "; ".join(s.get("title", "") for s in reused))
        stories = stories + reused
    print(f"selected {len(stories)}/{limit} stories, "
          f"window {used_window.total_seconds() / 3600:.0f}h, "
          f"reused {len(reused)}")
    info = {"window_hours": used_window.total_seconds() / 3600,
            "reused": [s.get("title", "") for s in reused],
            "fresh": len(stories) - len(reused)}
    return stories[:limit], info


def story_sections(story):
    """Compat shim: what/why from source only."""
    card = story_card(story)
    return {"what": card["subtitle"],
            "why": re.sub(r"<[^>]+>", "", card["why"]), "do": ""}


# --- cover / caption / metadata ----------------------------------------------

def cover_title(cards):
    """Three-word cover title from the day's dominant categories."""
    top = [name for name, _ in Counter(c["category"] for c in cards).most_common(3)]
    words = []
    for name in top:
        word = _COVER_WORDS.get(name, "signals")
        if word not in words:
            words.append(word)
    for fallback in ("models", "agents", "money"):
        if len(words) >= 3:
            break
        if fallback not in words:
            words.append(fallback)
    plain = f"{words[0].capitalize()}, {words[1]}, {words[2].upper()}."
    html = (f"{words[0].capitalize()},<br>{words[1]},<br>"
            f"<span class='coral'>{words[2].upper()}.</span>")
    return plain, html


def build_metadata(stories, cards, date_str, title_plain, subtitle):
    day = datetime.strptime(date_str, "%Y-%m-%d")
    start = (day - timedelta(days=2)).strftime("%Y-%m-%d")
    return {
        "date_ist": date_str,
        "weekday": day.strftime("%A"),
        "cover_layout": "Hand-drawn Caveat + Kalam (default)",
        "visual_style": "Hand-drawn (default)",
        "palette": "Brand purple + coral on off-white, pastel outlined cards",
        "window_ist": f"{start} to {date_str} (inclusive)",
        "cta_line": "Which story changes your STACK?",
        "cover_title": title_plain,
        "cover_subtitle": subtitle,
        "stories": [
            {
                "slide": i + 2,
                "category": card["category"],
                "subject": clean_text(
                    f"{story.get('title','')} — {card['subtitle']}", 400),
                "publisher": story.get("source", "Source"),
                "publication_date": (story.get("published") or "")[:10],
                "sources": [story.get("link", "")],
            }
            for i, (story, card) in enumerate(zip(stories, cards))
        ],
    }


def validate_package(package_dir):
    from PIL import Image
    errors = []
    meta_path = os.path.join(package_dir, "metadata.json")
    if not os.path.exists(meta_path):
        return ["metadata.json missing"]
    try:
        meta = json.load(open(meta_path, encoding="utf-8"))
    except Exception as exc:
        return [f"metadata.json does not parse: {exc}"]
    if len(meta.get("stories", [])) != STORIES_PER_POST:
        errors.append(f"metadata stories != {STORIES_PER_POST}")
    jpgs = sorted(f for f in os.listdir(package_dir) if f.endswith(".jpg"))
    if len(jpgs) != 10:
        errors.append(f"expected 10 slides, found {len(jpgs)}: {jpgs}")
    for name in jpgs:
        path = os.path.join(package_dir, name)
        if os.path.getsize(path) > 8 * 1024 * 1024:
            errors.append(f"{name} exceeds 8MB")
        try:
            with Image.open(path) as im:
                if im.size != (2160, 2700) or im.format != "JPEG":
                    errors.append(f"{name} must be 2160x2700 JPEG, got {im.size} {im.format}")
        except Exception as exc:
            errors.append(f"{name} unreadable: {exc}")
    caption_path = os.path.join(package_dir, "caption.txt")
    if not os.path.exists(caption_path):
        errors.append("caption.txt missing")
    else:
        caption = open(caption_path, encoding="utf-8").read()
        if len(caption) > 2200:
            errors.append(f"caption {len(caption)} chars exceeds 2200")
        if caption.lower().count("follow @dataaimentor") != 1:
            errors.append("caption must mention follow @dataaimentor exactly once")
        for required in ("Which story changes your STACK? Comment the slide number",
                         GUMROAD_LINE,
                         "8 Data + AI updates from the last 72 hours"):
            if required not in caption:
                errors.append(f"caption missing: {required}")
    for story in meta.get("stories", []):
        if not story.get("sources") or not story["sources"][0].startswith("http"):
            errors.append(f"slide {story.get('slide')} missing source URL")
    return errors


def generate_package(stories, out_root="published", date_str=None, brand=None):
    stories = [s for s in stories if s.get("title") and s.get("link")]
    if len(stories) < STORIES_PER_POST:
        raise ValueError(
            f"existing format needs {STORIES_PER_POST} fresh stories, got "
            f"{len(stories)}; refusing to pad with stale/fabricated stories")
    stories = stories[:STORIES_PER_POST]
    date_str = date_str or ist_today()
    package_dir = os.path.join(out_root, date_str)
    os.makedirs(package_dir, exist_ok=True)
    # Force-regeneration: remove stale slides from a previous package for
    # this date, otherwise differently-slugged old JPGs remain and
    # validation sees >10 slides.
    for stale in os.listdir(package_dir):
        if stale.endswith(".jpg"):
            os.remove(os.path.join(package_dir, stale))
    cards = [build_card_with_qa(s) for s in stories]
    title_plain, title_html = cover_title(cards)
    subtitle = ("8 Data + AI moves from the last 72 hrs — "
                + ", ".join(" ".join(clean_text(s["title"]).split()[:4])
                            for s in stories[:2]) + " & more.")
    slide_names = render_carousel(cards, title_html, subtitle,
                                  short_date_label(date_str), package_dir)
    hook = (f"{title_plain} 8 Data + AI updates from the last 72 hrs — "
            + "; ".join(clean_text(s["title"], 70) for s in stories[:3]) + ".")
    caption = build_carousel_caption(stories, cards, date_label(date_str), hook)
    with open(os.path.join(package_dir, "caption.txt"), "w", encoding="utf-8") as fh:
        fh.write(caption + "\n")
    metadata = build_metadata(stories, cards, date_str, title_plain, subtitle)
    with open(os.path.join(package_dir, "metadata.json"), "w", encoding="utf-8") as fh:
        json.dump(metadata, fh, ensure_ascii=False, indent=2)
        fh.write("\n")
    errors = validate_package(package_dir)
    if errors:
        raise RuntimeError("Generated package failed validation: " + "; ".join(errors))
    manifest = {"date_ist": date_str, "slide_count": len(slide_names),
                "slides": slide_names, "stories": metadata["stories"],
                "cover_title": title_plain}
    return package_dir, manifest
