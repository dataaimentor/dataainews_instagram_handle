"""Daily Data AI News carousel package generation.

Builds published/YYYY-MM-DD/ (IST date) containing:
  slide-01.jpg cover, slide-02.. story slides (max 5 stories),
  "what to watch" slide, CTA slide (all 1080x1350 JPEG),
  caption.md (BRIEF CTA first line), sources.md (full URLs + dates),
  manifest.json.

Story text is derived only from the source title + summary. No numbers
are invented: the "why/do" lines are generic implications, and any
figure shown comes verbatim from the source text.
"""
import json
import os
import re
from datetime import datetime, timedelta, timezone

from .caption_generator import build_carousel_caption, clean_text, normalize_link
from .design_system import load_brand
from .render_carousel import render_carousel

IST = timezone(timedelta(hours=5, minutes=30))
MAX_STORIES = 5
HISTORY_PATH = os.path.join("state", "history.json")


def ist_today(now=None):
    now = now or datetime.now(timezone.utc)
    return now.astimezone(IST).strftime("%Y-%m-%d")


def date_label(date_str):
    try:
        return datetime.strptime(date_str, "%Y-%m-%d").strftime("%d %B %Y")
    except ValueError:
        return date_str


# --- history / dedupe ----------------------------------------------------

def load_history(path=HISTORY_PATH):
    if os.path.exists(path):
        try:
            data = json.load(open(path, encoding="utf-8"))
            if isinstance(data, dict):
                data.setdefault("used_links", [])
                data.setdefault("packages", [])
                return data
        except Exception:
            pass
    return {"used_links": [], "packages": []}


def save_history(history, path=HISTORY_PATH):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(history, fh, ensure_ascii=False, indent=2)
        fh.write("\n")
    return path


def record_used(history, stories, date_str, kind):
    seen = {normalize_link(u) for u in history.get("used_links", [])}
    for story in stories:
        link = normalize_link(story.get("link"))
        if link and link not in seen:
            history["used_links"].append(story["link"])
            seen.add(link)
    history.setdefault("packages", []).append(
        {"date": date_str, "kind": kind,
         "links": [s.get("link", "") for s in stories]})
    return history


def filter_unused(stories, history):
    used = {normalize_link(u) for u in history.get("used_links", [])}
    return [s for s in stories if normalize_link(s.get("link")) not in used]


# --- story sections --------------------------------------------------------

_WHY = ("If you build data or AI systems, this can affect your tools, "
        "costs or architecture choices — worth checking before your next "
        "design or sprint decision.")
_DO = ("Open the source link (comment BRIEF), verify the details for "
       "your stack, and decide: adopt, trial, or watch.")


def story_sections(story):
    """What/why/do from source title+summary only; no invented facts."""
    summary = clean_text(story.get("summary", ""), 340)
    summary = re.sub(r"^arXiv:[\d.]+v\d+ Announce Type: \w+ Abstract:\s*", "", summary)
    summary = summary.rstrip(".… ").strip()
    if summary and not summary.endswith((".", "!", "?")):
        summary += "."
    what = summary or clean_text(story.get("title", ""), 240)
    return {"what": what, "why": _WHY, "do": _DO}


# --- package ----------------------------------------------------------------

def build_sources_md(stories, date_str):
    lines = [f"# Sources — Data AI News, {date_label(date_str)}", ""]
    for i, story in enumerate(stories, 1):
        published = (story.get("published") or "")[:10] or "date not in feed"
        lines.append(f"{i}. **{clean_text(story.get('title', ''), 200)}**")
        lines.append(f"   - Publisher: {story.get('source', 'Source')}")
        lines.append(f"   - Published: {published}")
        lines.append(f"   - URL: {story.get('link', '')}")
    lines.append("")
    lines.append("Stories are selected from primary-source RSS feeds; "
                 "verify details at the source before acting.")
    return "\n".join(lines) + "\n"


def build_manifest(stories, slide_names, date_str):
    return {
        "account": "@dataainews",
        "date_ist": date_str,
        "kind": "carousel",
        "slide_count": len(slide_names),
        "slides": slide_names,
        "caption_file": "caption.md",
        "sources_file": "sources.md",
        "keyword_cta": "BRIEF",
        "stories": [
            {
                "title": clean_text(s.get("title", ""), 300),
                "source": s.get("source", ""),
                "url": s.get("link", ""),
                "published": s.get("published", ""),
            }
            for s in stories
        ],
    }


def validate_package(package_dir):
    """Return list of error strings; empty means the package is valid."""
    from PIL import Image

    errors = []
    manifest_path = os.path.join(package_dir, "manifest.json")
    if not os.path.exists(manifest_path):
        return ["manifest.json missing"]
    try:
        manifest = json.load(open(manifest_path, encoding="utf-8"))
    except Exception as exc:
        return [f"manifest.json does not parse: {exc}"]
    slides = manifest.get("slides") or []
    if not (4 <= len(slides) <= MAX_STORIES + 3):
        errors.append(f"slide count {len(slides)} outside 4..{MAX_STORIES + 3}")
    if manifest.get("slide_count") != len(slides):
        errors.append("manifest slide_count does not match slides list")
    for name in slides:
        path = os.path.join(package_dir, name)
        if not os.path.exists(path):
            errors.append(f"{name} missing")
            continue
        if os.path.getsize(path) > 8 * 1024 * 1024:
            errors.append(f"{name} exceeds 8MB")
        try:
            with Image.open(path) as im:
                if im.size != (1080, 1350) or im.format != "JPEG":
                    errors.append(f"{name} must be 1080x1350 JPEG, "
                                  f"got {im.size} {im.format}")
        except Exception as exc:
            errors.append(f"{name} unreadable: {exc}")
    caption_path = os.path.join(package_dir, "caption.md")
    if not os.path.exists(caption_path):
        errors.append("caption.md missing")
    else:
        caption = open(caption_path, encoding="utf-8").read()
        first = caption.splitlines()[0] if caption.splitlines() else ""
        if "Comment BRIEF" not in first:
            errors.append("caption first line is not the Comment BRIEF CTA")
        if "@dataaimentor" in caption:
            errors.append("caption must not funnel to @dataaimentor")
        if "Follow @dataainews" not in caption:
            errors.append("caption missing Follow @dataainews CTA")
        if len(caption) > 2200:
            errors.append(f"caption {len(caption)} chars exceeds 2200")
    sources_path = os.path.join(package_dir, "sources.md")
    if not os.path.exists(sources_path):
        errors.append("sources.md missing")
    else:
        sources = open(sources_path, encoding="utf-8").read()
        for story in manifest.get("stories", []):
            if story.get("url") and story["url"] not in sources:
                errors.append(f"sources.md missing URL {story['url']}")
    if not manifest.get("stories"):
        errors.append("manifest has no stories")
    return errors


def generate_package(stories, out_root="published", date_str=None, brand=None):
    """Render + write one daily package. Returns (package_dir, manifest).

    Raises ValueError when there are no stories — never pad with stale
    or fabricated stories.
    """
    stories = [s for s in stories if s.get("title") and s.get("link")][:MAX_STORIES]
    if not stories:
        raise ValueError("No fresh stories available; refusing to build an "
                         "empty or padded carousel package.")
    date_str = date_str or ist_today()
    package_dir = os.path.join(out_root, date_str)
    os.makedirs(package_dir, exist_ok=True)
    brand = brand or load_brand()
    sections = [story_sections(s) for s in stories]
    slide_names = render_carousel(stories, sections, date_label(date_str),
                                  package_dir, brand=brand)
    with open(os.path.join(package_dir, "caption.md"), "w", encoding="utf-8") as fh:
        fh.write(build_carousel_caption(stories, date_label(date_str)) + "\n")
    with open(os.path.join(package_dir, "sources.md"), "w", encoding="utf-8") as fh:
        fh.write(build_sources_md(stories, date_str))
    manifest = build_manifest(stories, slide_names, date_str)
    with open(os.path.join(package_dir, "manifest.json"), "w", encoding="utf-8") as fh:
        json.dump(manifest, fh, ensure_ascii=False, indent=2)
        fh.write("\n")
    errors = validate_package(package_dir)
    if errors:
        raise RuntimeError("Generated package failed validation: "
                           + "; ".join(errors))
    return package_dir, manifest
