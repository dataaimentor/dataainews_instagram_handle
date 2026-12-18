"""Render Data AI News carousel slides + reel cover with Pillow.

Layout: cover + up to 5 story slides + "what to watch" + CTA.
One focal element per slide, big type, brand colors, safe margins.
Story slide structure: WHAT HAPPENED / WHY IT MATTERS / WHAT TO DO,
derived only from the source title + summary (see carousel_pipeline).
"""
import os

from .design_system import (CAROUSEL_SIZE, MARGIN, MUTED, REEL_COVER_SIZE,
                            base_canvas, chip, draw_text_block, font, load_brand,
                            progress)

CONTENT_W = CAROUSEL_SIZE[0] - 2 * MARGIN


def _save(im, path):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    im.convert("RGB").save(path, "JPEG", quality=90)
    return path


def render_cover(stories, date_label, path, brand=None, total=None):
    brand = brand or load_brand()
    colors = brand["colors"]
    im, d = base_canvas(CAROUSEL_SIZE, brand, f"Daily brief · {date_label}")
    y = 252
    y = draw_text_block(d, f"{len(stories)} Data + AI updates",
                        (MARGIN, y), font(76, True), colors["white"], CONTENT_W,
                        line_gap=12)
    y = draw_text_block(d, "that change your stack",
                        (MARGIN, y + 4), font(76, True), colors["cyan"], CONTENT_W,
                        line_gap=12)
    y += 40
    for i, story in enumerate(stories, 1):
        if y > CAROUSEL_SIZE[1] - 380:
            break
        title = story.get("title", "").strip()
        if len(title) > 58:
            title = title[:57].rsplit(" ", 1)[0] + "…"
        y = draw_text_block(d, f"{i}. {title}", (MARGIN, y), font(33),
                            colors["white"], CONTENT_W, line_gap=7, max_lines=2)
        y += 14
    chip(d, (MARGIN, CAROUSEL_SIZE[1] - 268), "SWIPE →", brand)
    if total:
        progress(d, CAROUSEL_SIZE, 0, total, brand)
    return _save(im, path)


def render_story_slide(story, sections, index, total, path, brand=None):
    brand = brand or load_brand()
    colors = brand["colors"]
    source = story.get("source", "Source")
    im, d = base_canvas(CAROUSEL_SIZE, brand, f"Story {index} · {source}")
    y = 238
    y = draw_text_block(d, story.get("title", "").strip(), (MARGIN, y),
                        font(54, True), colors["white"], CONTENT_W,
                        line_gap=12, max_lines=4)
    y += 30
    for label, key, accent in (
        ("WHAT HAPPENED", "what", colors["cyan"]),
        ("WHY IT MATTERS", "why", colors["purple"]),
        ("WHAT TO DO", "do", colors["cyan"]),
    ):
        text = (sections or {}).get(key, "").strip()
        if not text:
            continue
        d.text((MARGIN, y), label, font=font(26, True), fill=accent)
        y += 44
        y = draw_text_block(d, text, (MARGIN, y), font(36), colors["white"],
                            CONTENT_W, line_gap=9, max_lines=4)
        y += 30
        if y > CAROUSEL_SIZE[1] - 300:
            break
    progress(d, CAROUSEL_SIZE, index, total, brand)
    return _save(im, path)


def render_watch_slide(stories, index, total, path, brand=None):
    brand = brand or load_brand()
    colors = brand["colors"]
    im, d = base_canvas(CAROUSEL_SIZE, brand, "What to watch tomorrow")
    y = 300
    y = draw_text_block(d, "Keep an eye on:", (MARGIN, y), font(64, True),
                        colors["white"], CONTENT_W, line_gap=12)
    y += 40
    for story in stories:
        y = draw_text_block(d, f"• {story.get('source', 'Source')}: "
                               f"{story.get('title', '').strip()}",
                            (MARGIN, y), font(36), colors["white"], CONTENT_W,
                            line_gap=9, max_lines=3)
        y += 24
        if y > CAROUSEL_SIZE[1] - 320:
            break
    y = draw_text_block(d, "Full source links: comment BRIEF and we will DM them.",
                        (MARGIN, CAROUSEL_SIZE[1] - 300), font(34, True),
                        colors["cyan"], CONTENT_W, line_gap=9, max_lines=2)
    progress(d, CAROUSEL_SIZE, index, total, brand)
    return _save(im, path)


def render_cta_slide(index, total, path, brand=None):
    brand = brand or load_brand()
    colors = brand["colors"]
    im, d = base_canvas(CAROUSEL_SIZE, brand, "Your daily brief")
    y = 340
    y = draw_text_block(d, "Comment BRIEF", (MARGIN, y), font(88, True),
                        colors["cyan"], CONTENT_W, line_gap=14)
    y = draw_text_block(d, "and we will DM you today's source links + takeaways.",
                        (MARGIN, y + 16), font(42), colors["white"], CONTENT_W,
                        line_gap=11, max_lines=3)
    y += 70
    y = draw_text_block(d, f"Follow {brand['handle']} for daily Data + AI updates "
                           "that change your stack — every morning IST.",
                        (MARGIN, y), font(40, True), colors["white"], CONTENT_W,
                        line_gap=11, max_lines=4)
    y += 50
    draw_text_block(d, "Save this for your next standup. Share it with a teammate "
                       "who missed the news.",
                    (MARGIN, y), font(34), MUTED, CONTENT_W, line_gap=9, max_lines=3)
    progress(d, CAROUSEL_SIZE, index, total, brand)
    return _save(im, path)


def render_carousel(stories, sections_list, date_label, out_dir, brand=None):
    """Render the full slide set; returns ordered slide filenames."""
    brand = brand or load_brand()
    os.makedirs(out_dir, exist_ok=True)
    total = len(stories) + 3  # cover + stories + watch + CTA
    names = []
    names.append("slide-01.jpg")
    render_cover(stories, date_label, os.path.join(out_dir, names[-1]),
                 brand=brand, total=total)
    for i, (story, sections) in enumerate(zip(stories, sections_list), start=1):
        name = f"slide-{i + 1:02d}.jpg"
        render_story_slide(story, sections, i, total,
                           os.path.join(out_dir, name), brand=brand)
        names.append(name)
    watch_name = f"slide-{len(stories) + 2:02d}.jpg"
    render_watch_slide(stories, len(stories) + 1, total,
                       os.path.join(out_dir, watch_name), brand=brand)
    names.append(watch_name)
    cta_name = f"slide-{len(stories) + 3:02d}.jpg"
    render_cta_slide(len(stories) + 2, total, os.path.join(out_dir, cta_name),
                     brand=brand)
    names.append(cta_name)
    return names


def render_reel_cover(story, path, brand=None):
    """1080x1920 cover for the daily news reel (safe zones respected)."""
    brand = brand or load_brand()
    colors = brand["colors"]
    im, d = base_canvas(REEL_COVER_SIZE, brand, "Daily Data + AI update")
    width = REEL_COVER_SIZE[0] - 2 * MARGIN
    y = 520
    y = draw_text_block(d, story.get("title", "").strip(), (MARGIN, y),
                        font(76, True), colors["white"], width, line_gap=14,
                        max_lines=6)
    y += 48
    source = story.get("source", "")
    if source:
        chip(d, (MARGIN, y), source.upper()[:34], brand)
        y += 110
    draw_text_block(d, "Comment BRIEF for the source link.",
                    (MARGIN, y), font(40, True), colors["cyan"], width,
                    line_gap=11, max_lines=2)
    return _save(im, path)
