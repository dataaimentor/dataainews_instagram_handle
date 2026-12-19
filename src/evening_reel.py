"""Evening Brief Reel for @dataainews (18:00 IST slot).

Template = Dec-9 live Reel ("DAILY BRIEF, 8 stories, 60 seconds":
cover, 8 story scenes category-date/headline/huge verified stat/
source/why-it-matters/n-of-8/footer, one voice sentence per story,
"THAT'S A WRAP" CTA) + Dec-1 hook ("EVENING BRIEF 6PM / 8 DATA +
AI STORIES"). 1080x1920 dark, burned captions, synthetic voice.

Fresh every trigger via carousel_pipeline.select_fresh_stories
(dedupe history + carousel/reel packages incl. same-day, widen
72h->96h->5d->7d before reuse, feed retries in news_fetcher).
Text measured into boxes (wrap->shrink->ellipsis), QA loop
re-renders smaller on overflow instead of failing the slot.
"""
import json
import os
import re
import subprocess

from PIL import Image, ImageDraw, ImageFont

from .caption_generator import build_evening_reel_caption, clean_text
from .carousel_pipeline import (date_label, ist_today, short_date_label)
from .story_cards import story_card

W, H = 1080, 1920
BG, PANEL = "#071426", "#10243B"
CYAN, PURPLE, CORAL = "#39D5FF", "#9274FF", "#FF6B5E"
WHITE, MUTED = "#F7FAFF", "#AFC2D8"
MARGIN = 90
STORIES = 8
KEYWORD = "SOURCES"


def _font(size, bold=False):
    paths = ["/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
             if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
             "/usr/share/fonts/truetype/liberation2/LiberationSans-Bold.ttf"
             if bold else
             "/usr/share/fonts/truetype/liberation2/LiberationSans-Regular.ttf"]
    for path in paths:
        if os.path.exists(path):
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()


def _wrap(draw, text, fnt, max_width):
    lines, current = [], ""
    for word in str(text).split():
        candidate = (current + " " + word).strip()
        if draw.textbbox((0, 0), candidate, font=fnt)[2] <= max_width:
            current = candidate
        else:
            if current:
                lines.append(current)
            while word and draw.textbbox((0, 0), word, font=fnt)[2] > max_width:
                word = word[:-1]
            current = word
    if current:
        lines.append(current)
    return lines or [""]


def fit_text(draw, text, box, size, bold=False, min_size=24,
             align="left", color=WHITE):
    """Draw inside box; shrink then ellipsis-truncate. Returns overflow."""
    x0, y0, x1, y1 = box
    width, height = x1 - x0, y1 - y0
    text = clean_text(text)
    chosen = None
    for cand in range(size, min_size - 1, -4):
        fnt = _font(cand, bold)
        lines = _wrap(draw, text, fnt, width)
        line_h = int(cand * 1.18)
        if len(lines) * line_h <= height:
            chosen = (lines, cand, fnt, line_h)
            break
    if chosen is None:
        fnt, line_h = _font(min_size, bold), int(min_size * 1.18)
        max_lines = max(1, height // line_h)
        words = text.split()
        lines = [""]
        while words:
            lines = _wrap(draw, " ".join(words) + "…", fnt, width)
            if len(lines) <= max_lines:
                break
            words.pop()
        chosen = (lines[:max_lines], min_size, fnt, line_h)
    lines, _size, fnt, line_h = chosen
    y = y0
    for line in lines:
        line_w = draw.textbbox((0, 0), line, font=fnt)[2]
        x = x0 + (width - line_w) // 2 if align == "center" else x0
        draw.text((x, y), line, font=fnt, fill=color)
        y += line_h
    return y > y1 + 2


def _draw(d, text, box, size, color=WHITE, bold=False, align="left",
          registry=None):
    overflow = fit_text(d, text, box, size, bold=bold, align=align,
                        color=color)
    if registry is not None:
        registry.append({"text": clean_text(text)[:80], "box": box,
                         "overflow": overflow})
    return overflow


def _base(label, progress=None):
    im = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(im)
    d.ellipse((720, -240, 1320, 360), fill="#142B4B")
    d.ellipse((-360, 1500, 320, 2180), fill="#142B4B")
    d.rounded_rectangle((54, 70, 1026, 1848), radius=48, fill=PANEL,
                        outline="#234866", width=3)
    _draw(d, "DATA AI NEWS", (MARGIN, 118, W - MARGIN, 175), 36,
          color=CYAN, bold=True)
    _draw(d, label.upper(), (MARGIN, 182, W - MARGIN, 232), 27,
          color=PURPLE, bold=True)
    if progress is not None:
        d.rounded_rectangle((MARGIN, 1690, W - MARGIN, 1702), radius=6,
                            fill="#29445E")
        d.rounded_rectangle((MARGIN, 1690,
                             MARGIN + int((W - 2 * MARGIN) * progress),
                             1702), radius=6, fill=CYAN)
    _draw(d, "Data · AI · Cloud · Industry · @dataainews",
          (MARGIN, 1740, W - MARGIN, 1795), 27, color=MUTED, bold=True)
    return im, d


def render_scenes(stories, cards, date_str, outdir, scale=1.0):
    os.makedirs(outdir, exist_ok=True)
    registry, paths = [], []
    short = short_date_label(date_str).upper()

    def S(size):
        return max(24, int(size * scale))

    im, d = _base(f"Evening Brief · {short}")
    d.rounded_rectangle((MARGIN, 300, MARGIN + 470, 364), radius=20,
                        fill=CYAN)
    _draw(d, "EVENING BRIEF • 6 PM", (MARGIN + 26, 314, MARGIN + 450, 356),
          27, color=BG, bold=True)
    _draw(d, "8 DATA + AI", (MARGIN, 424, W - MARGIN, 574), S(118),
          bold=True, registry=registry)
    _draw(d, "STORIES", (MARGIN, 579, W - MARGIN, 729), S(118),
          color=CYAN, bold=True, registry=registry)
    _draw(d, f"{date_label(date_str)} · 60 seconds",
          (MARGIN, 774, W - MARGIN, 849), S(44), color=MUTED,
          registry=registry)
    _draw(d, "— PRESS PLAY —", (MARGIN, 904, W - MARGIN, 989), S(48),
          color=PURPLE, bold=True, registry=registry)
    _draw(d, "Comment SOURCES for the original links",
          (MARGIN, 1420, W - MARGIN, 1540), S(42), color=CORAL, bold=True,
          registry=registry)
    cover = os.path.join(outdir, "scene_01_cover.png")
    im.save(cover, optimize=True)
    paths.append(cover)

    for i, (story, card) in enumerate(zip(stories, cards)):
        im, d = _base(f"{card['category']} · {short}",
                      progress=(i + 1) / STORIES)
        headline = re.sub(r"<[^>]+>", " ", card["headline"])
        _draw(d, headline, (MARGIN, 290, W - MARGIN, 560), S(72),
              bold=True, registry=registry)
        stat, stat_label = (card["stats"][0] if card["stats"]
                            else (card["category"], "in focus"))
        d.rounded_rectangle((MARGIN, 600, W - MARGIN, 900), radius=36,
                            fill="#173C5B", outline=CYAN, width=4)
        _draw(d, str(stat), (MARGIN + 40, 635, W - MARGIN - 40, 800),
              S(110), color=CYAN, bold=True, align="center",
              registry=registry)
        _draw(d, str(stat_label),
              (MARGIN + 40, 805, W - MARGIN - 40, 880), S(34),
              color=MUTED, align="center", registry=registry)
        _draw(d, card["subtitle"], (MARGIN, 950, W - MARGIN, 1180),
              S(40), registry=registry)
        why = re.sub(r"<[^>]+>", " ", card["why"])
        d.rounded_rectangle((MARGIN, 1210, W - MARGIN, 1460), radius=30,
                            fill="#1B2A4A", outline=PURPLE, width=3)
        _draw(d, "WHY IT MATTERS",
              (MARGIN + 36, 1240, W - MARGIN - 36, 1295), S(30),
              color=PURPLE, bold=True, registry=registry)
        _draw(d, why, (MARGIN + 36, 1305, W - MARGIN - 36, 1440),
              S(36), registry=registry)
        _draw(d, f"source · {story.get('source', 'Source')}",
              (MARGIN, 1500, W - MARGIN, 1560), S(32), color=MUTED,
              registry=registry)
        _draw(d, f"{i + 1}/{STORIES}", (MARGIN, 1580, W - MARGIN, 1650),
              S(38), color=CYAN, bold=True, registry=registry)
        path = os.path.join(outdir, f"scene_{i + 2:02d}_story.png")
        im.save(path, optimize=True)
        paths.append(path)

    im, d = _base(f"Your Turn · {short}", progress=1.0)
    _draw(d, "THAT'S A WRAP", (MARGIN, 380, W - MARGIN, 540), S(96),
          bold=True, registry=registry)
    _draw(d, "Comment SOURCES and I'll DM you the original source links",
          (MARGIN, 590, W - MARGIN, 820), S(52), color=CORAL, bold=True,
          registry=registry)
    _draw(d, "Follow @dataainews for the daily Data, AI & Cloud brief",
          (MARGIN, 880, W - MARGIN, 1080), S(48), color=CYAN, bold=True,
          registry=registry)
    _draw(d, "Save this · Share it with a teammate",
          (MARGIN, 1140, W - MARGIN, 1250), S(40), color=MUTED,
          registry=registry)
    path = os.path.join(outdir, "scene_10_cta.png")
    im.save(path, optimize=True)
    paths.append(path)
    return paths, registry


def render_scenes_qa(stories, cards, date_str, outdir):
    """Fix-loop: shrink and re-render until no box overflows."""
    scale = 1.0
    for attempt in range(4):
        paths, registry = render_scenes(stories, cards, date_str,
                                        outdir, scale=scale)
        overflow = [r for r in registry if r["overflow"]]
        if not overflow:
            return paths, {"attempts": attempt + 1, "scale": scale,
                           "overflow_fixed": attempt > 0}
        print(f"reel QA: {len(overflow)} overflowing boxes at scale "
              f"{scale:.2f}; re-rendering smaller (fix, not fail)")
        scale *= 0.88
    return paths, {"attempts": 4, "scale": scale, "overflow_fixed": False}


def build_script(stories, cards, date_str):
    lines = [f"Evening brief for {date_label(date_str)}. "
             "Eight data and AI stories in sixty seconds."]
    for story, card in zip(stories, cards):
        subtitle = clean_text(card["subtitle"], 115)
        subtitle = re.split(r"(?<=[.!?])\s+", subtitle)[0]
        sentence = subtitle if subtitle.endswith((".", "!", "?")) \
            else subtitle + "."
        lines.append(f"{story.get('source', 'Source')}: {sentence}")
    lines.append("That's a wrap. Comment SOURCES and I'll DM you the "
                 "original source links. Follow Data AI News for the "
                 "daily data, AI and cloud brief.")
    return " ".join(lines)


def _probe_duration(path):
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "default=noprint_wrappers=1:nokey=1", path],
        capture_output=True, text=True, check=True)
    return float(out.stdout.strip())


def render_video(scene_paths, script, voice_path, out_path, ass_path):
    if not voice_path or not os.path.exists(voice_path):
        raise RuntimeError("Narration is required; refusing a silent reel")
    duration = max(45.0, min(75.0, _probe_duration(voice_path) + 2.0))
    from .caption_generator import make_ass
    make_ass(script, duration, ass_path)
    per_scene = duration / len(scene_paths)
    cmd = ["ffmpeg", "-y", "-v", "error"]
    for path in scene_paths:
        cmd += ["-loop", "1", "-t", f"{per_scene:.3f}", "-i", path]
    cmd += ["-i", voice_path]
    filters, labels = [], []
    for i in range(len(scene_paths)):
        # Static Dec-9 slides, exact per-scene timing (zoompan with a
        # looped input multiplies frames and stalls on the cover).
        filters.append(
            f"[{i}:v]scale=1080:1920,fps=30,trim=duration={per_scene:.3f},"
            f"setsar=1,setpts=PTS-STARTPTS[v{i}]")
        labels.append(f"[v{i}]")
    ass = ass_path.replace(":", "\\:")
    filters.append(
        "".join(labels) + f"concat=n={len(scene_paths)}:v=1:a=0,"
        f"subtitles={ass}:force_style='FontName=DejaVu Sans,FontSize=30,"
        "Outline=2,Shadow=1',format=yuv420p[vout]")
    cmd += ["-filter_complex", ";".join(filters), "-map", "[vout]",
            "-map", f"{len(scene_paths)}:a:0", "-t", f"{duration:.3f}",
            "-r", "30", "-c:v", "libx264", "-preset", "veryfast",
            "-crf", "22", "-c:a", "aac", "-b:a", "128k",
            "-movflags", "+faststart", "-shortest", out_path]
    subprocess.run(cmd, check=True)
    return duration


def generate_evening_package(stories, out_root="published-reels",
                             date_str=None, voice_path=None,
                             selection_info=None, keep_scenes=False):
    stories = [s for s in stories if s.get("title") and s.get("link")]
    if len(stories) < STORIES:
        raise ValueError(f"evening reel needs {STORIES} stories, "
                         f"got {len(stories)}")
    stories = stories[:STORIES]
    date_str = date_str or ist_today()
    package_dir = os.path.join(out_root, date_str)
    os.makedirs(package_dir, exist_ok=True)
    cards = [story_card(s) for s in stories]
    script = build_script(stories, cards, date_str)
    scenes_dir = os.path.join(package_dir, "scenes")
    scene_paths, qa = render_scenes_qa(stories, cards, date_str, scenes_dir)
    cover_path = os.path.join(package_dir, "cover.jpg")
    with Image.open(scene_paths[0]) as cover:
        cover.convert("RGB").save(cover_path, "JPEG", quality=88)
    if voice_path is None:
        from .voice_generator import generate_voice
        voice_path = generate_voice(script, package_dir)
    mp4_path = os.path.join(package_dir, "reel.mp4")
    duration = render_video(scene_paths, script, voice_path, mp4_path,
                            os.path.join(package_dir, "captions.ass"))
    caption = build_evening_reel_caption(stories, cards,
                                         date_label(date_str))
    for name, text in (("caption.txt", caption), ("script.txt", script)):
        with open(os.path.join(package_dir, name), "w",
                  encoding="utf-8") as fh:
            fh.write(text + "\n")
    sources = [{"n": i + 1, "title": clean_text(s.get("title", "")),
                "publisher": s.get("source", "Source"),
                "url": s.get("link", ""),
                "published": (s.get("published") or "")[:10]}
               for i, s in enumerate(stories)]
    with open(os.path.join(package_dir, "sources.json"), "w",
              encoding="utf-8") as fh:
        json.dump(sources, fh, ensure_ascii=False, indent=2)
        fh.write("\n")
    metadata = {
        "date_ist": date_str, "slot": "evening-18:00-IST",
        "format": "Evening Brief: cover + 8 stories + CTA, 1080x1920",
        "keyword": KEYWORD, "duration_seconds": round(duration, 1),
        "selection": selection_info or {}, "qa": qa,
        "stories": [
            {"n": i + 1, "category": card["category"],
             "subject": clean_text(story.get("title", ""), 300),
             "publisher": story.get("source", "Source"),
             "publication_date": (story.get("published") or "")[:10],
             "sources": [story.get("link", "")]}
            for i, (story, card) in enumerate(zip(stories, cards))],
    }
    with open(os.path.join(package_dir, "metadata.json"), "w",
              encoding="utf-8") as fh:
        json.dump(metadata, fh, ensure_ascii=False, indent=2)
        fh.write("\n")
    if not keep_scenes:
        for path in scene_paths:
            os.remove(path)
        try:
            os.rmdir(scenes_dir)
        except OSError:
            pass
    manifest = {"date_ist": date_str, "package_dir": package_dir,
                "duration_seconds": round(duration, 1),
                "stories": metadata["stories"], "qa": qa}
    return package_dir, manifest


def reel_media_urls(date_str, raw_base=None):
    from .instagram_publisher import RAW_BASE
    base = raw_base or RAW_BASE
    return (f"{base}/published-reels/{date_str}/reel.mp4",
            f"{base}/published-reels/{date_str}/cover.jpg")
