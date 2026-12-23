"""Captions for @dataainews.

Carousel caption matches the existing posts exactly (reference
2026-12-17): hook, 8 emoji one-liners, slide-number CTA, save/share,
"Follow @dataaimentor ..." line, Sources list, ~25 hashtags, <=2200 chars.
Reel caption keeps its Comment BRIEF first line.
"""
import html as _html
import re
import textwrap

BRIEF_CTA = "📘 Comment BRIEF and I'll DM you today's source links + 1-line takeaways"
HANDLE = "@dataainews"
MAX_CAPTION = 2200
FOLLOW_LINE = ("Follow @dataaimentor on Instagram for daily Data, AI, "
               "Cloud & Agentic AI updates.")
GUMROAD_URL = "https://dataaimentor.gumroad.com/"
GUMROAD_LINE = ("📚 Check out the latest books and interview guides from "
                f"Data AI Mentor: {GUMROAD_URL}")
BASE_HASHTAGS = ["#DataAINews", "#AgenticAI", "#AIAgents",
                 "#ArtificialIntelligence", "#DataEngineering",
                 "#CloudComputing", "#TechNews", "#MachineLearning", "#LLM"]


def normalize_link(link):
    return re.sub(r"[?#].*$", "", str(link or "")).rstrip("/").lower()


_JUNK_RE = re.compile(
    r"\(?\s*opens?\s+in\s+(?:a\s+)?new\s+(?:window|tab)\s*\)?"
    r"|\b(?:read more|continue reading|subscribe(?: now)?|sign up for[^.]*|"
    r"share this (?:article|story|post)|advertisement|sponsored content|"
    r"related (?:articles?|stories)|cookie (?:policy|settings)|"
    r"skip to (?:main )?content|all rights reserved)\b\.?",
    re.IGNORECASE)


def clean_text(text, limit=None):
    text = _html.unescape(str(text or ""))
    text = re.sub(r"<[^>]+>", " ", text)
    text = _JUNK_RE.sub(" ", text)
    text = re.sub(r"\s+([.,;:!?])", r"\1", text)
    text = re.sub(r"\s+", " ", text).strip().lstrip(". ")
    if limit and len(text) > limit:
        cut = text[:limit].rsplit(" ", 1)[0].rstrip(" ,;:")
        text = cut + "…"
    return text


_HASHTAG_STOP = {
    "the", "set", "from", "with", "your", "how", "why", "what", "when",
    "adding", "understanding", "staying", "measuring", "using", "using",
    "introducing", "announcing", "building", "making", "getting", "new",
    "now", "more", "into", "over", "under", "about", "after", "before",
    "this", "that", "these", "those", "their", "there", "here", "just",
    "best", "first", "next", "open", "free", "live", "daily", "today",
}


def _hashtags(stories, cards):
    tags = list(BASE_HASHTAGS)
    seen = {t.lower() for t in tags}
    for story, card in zip(stories, cards):
        picked = 0
        for word in re.findall(r"[A-Z][a-zA-Z0-9]{3,}", story.get("title", "")):
            if word.lower() in _HASHTAG_STOP or picked >= 2:
                continue
            tag = "#" + word
            if tag.lower() not in seen:
                tags.append(tag)
                seen.add(tag.lower())
                picked += 1
        cat_tag = "#" + card["category"].title().replace(" ", "")
        if cat_tag.lower() not in seen:
            tags.append(cat_tag)
            seen.add(cat_tag.lower())
    return " ".join(tags[:25])


def build_carousel_caption(stories, cards, date_label, hook):
    """Dec-17 structure. date_label like '18 December 2026'."""
    lines = [f"🚀 Data AI News | {date_label}", "", hook, "",
             "8 Data + AI updates from the last 72 hours you can't skip:", ""]
    for story, card in zip(stories, cards):
        stat = card["stats"][0][0] if card["stats"] else ""
        title = clean_text(story.get("title", ""), 118)
        suffix = f" — {stat}" if stat and stat not in title and any(c.isdigit() for c in stat) else ""
        lines.append(f"{card['emoji']} {title}{suffix}")
    lines += ["",
              "Which story changes your STACK? Comment the slide number 👇",
              "",
              "Save this post for your next standup or interview, and share "
              "it with a teammate who missed the news.",
              FOLLOW_LINE,
              GUMROAD_LINE,
              "", "📚 Sources"]
    for story in stories:
        lines.append(f"• {clean_text(story.get('title',''), 64)} — "
                     f"{story.get('source', 'Source')}")
    lines += ["", _hashtags(stories, cards)]
    caption = "\n".join(lines)
    # Fit 2200: trim hashtag block first, then source title length
    while len(caption) > MAX_CAPTION and " #" in lines[-1]:
        lines[-1] = lines[-1].rsplit(" #", 1)[0]
        caption = "\n".join(lines)
    # Still too long: shorten source titles (never the Gumroad line).
    src_start = lines.index("📚 Sources") + 1
    while len(caption) > MAX_CAPTION and any(
            len(lines[i]) > 24 for i in range(src_start, len(lines) - 2)):
        for i in range(src_start, len(lines) - 2):
            if len(lines[i]) > 24:
                lines[i] = lines[i][:-8].rstrip(" ,;:—-") + "…"
        caption = "\n".join(lines)
    if len(caption) > MAX_CAPTION:
        caption = caption[:MAX_CAPTION].rsplit("\n", 1)[0]
    # Guarantee exactly one follow-@dataaimentor line (hook/other text
    # may already contain it): keep first, drop later duplicates.
    seen_follow = False
    deduped = []
    for line in caption.split("\n"):
        if "follow @dataaimentor" in line.lower():
            if seen_follow:
                continue
            seen_follow = True
            # Keep an existing mention as written; canonicalise only
            # a bare follow line so hook text is never lost.
        deduped.append(line)
    if not seen_follow:
        deduped.insert(max(0, len(deduped) - 2), FOLLOW_LINE)
    caption = "\n".join(deduped)
    assert caption.lower().count("follow @dataaimentor") == 1
    assert GUMROAD_LINE in caption and len(caption) <= MAX_CAPTION
    return caption


def build_reel_caption(story, date_label):
    title = clean_text(story.get("title", ""), 200)
    summary = clean_text(story.get("summary", ""), 420)
    published = (story.get("published") or "")[:10]
    lines = [BRIEF_CTA, "", f"🚀 {title}", f"Data AI News | {date_label}"]
    if summary:
        lines += ["", summary]
    lines += ["", "Will this change your stack — yes or no? 👇",
              "Save this and share it with a teammate who missed the news.",
              f"Follow {HANDLE} for daily Data + AI updates, every morning IST.",
              "",
              f"📚 Source: {story.get('source', 'Source')}"
              + (f" ({published})" if published else "")
              + f": {story.get('link', '')}",
              "", " ".join(BASE_HASHTAGS)]
    return "\n".join(lines)[:MAX_CAPTION]


def make_ass(script, duration, output_path):
    """Phrase-level animated subtitles (reel pipeline compat)."""
    phrases = [x.strip() for x in re.split(r"(?<=[.!?])\s+", script) if x.strip()]
    if not phrases:
        phrases = [script.strip()]
    weights = [max(1, len(p.split())) for p in phrases]
    total = sum(weights) or 1

    def stamp(t):
        cs = int(round(t * 100))
        h, cs = divmod(cs, 360000)
        m, cs = divmod(cs, 6000)
        s, cs = divmod(cs, 100)
        return f"{h}:{m:02d}:{s:02d}.{cs:02d}"

    header = ("[Script Info]\nScriptType: v4.00+\nPlayResX: 1080\n"
              "PlayResY: 1920\nScaledBorderAndShadow: yes\n\n[V4+ Styles]\n"
              "Format: Name,Fontname,Fontsize,PrimaryColour,SecondaryColour,"
              "OutlineColour,BackColour,Bold,Italic,Underline,StrikeOut,"
              "ScaleX,ScaleY,Spacing,Angle,BorderStyle,Outline,Shadow,"
              "Alignment,MarginL,MarginR,MarginV,Encoding\n"
              "Style: Default,DejaVu Sans,58,&H00FFFFFF,&H0000FFFF,"
              "&H00102030,&H99071426,1,0,0,0,100,100,0,0,1,3,1,2,90,90,300,1\n"
              "\n[Events]\nFormat: Layer,Start,End,Style,Name,MarginL,"
              "MarginR,MarginV,Effect,Text\n")
    cursor, events = 0.0, []
    for phrase, w in zip(phrases, weights):
        span = duration * w / total
        safe = "\\N".join(textwrap.wrap(phrase, width=28,
                                         break_long_words=False,
                                         break_on_hyphens=False)[:2])
        safe = safe.replace("{", "(").replace("}", ")")
        events.append(f"Dialogue: 0,{stamp(cursor)},{stamp(min(duration, cursor + span))},"
                      f"Default,,0,0,0,,{safe}")
        cursor += span
    open(output_path, "w", encoding="utf-8").write(header + "\n".join(events) + "\n")


SOURCES_CTA = "🔗 Comment SOURCES and I'll DM you the original source links"


def build_evening_reel_caption(stories, cards, date_label):
    """Evening Reel caption: SOURCES first line, NO source list/URLs.

    Original links are delivered only by follow-gated DM
    (src/sources_dm.py); the description must never carry them.
    """
    lines = [SOURCES_CTA, "",
             f"🌆 Evening Brief | {date_label}",
             "8 Data + AI stories in 60 seconds:", ""]
    for story, card in zip(stories, cards):
        stat = card["stats"][0][0] if card["stats"] else ""
        title = clean_text(story.get("title", ""), 112)
        suffix = (f" — {stat}" if stat and stat not in title
                  and any(c.isdigit() for c in stat) else "")
        lines.append(f"{card['emoji']} {title}{suffix}")
    lines += ["",
              "Which story changes your STACK? Comment the number 👇",
              "Save this and share it with a teammate who missed the news.",
              f"Follow {HANDLE} for the daily Data, AI & Cloud brief — "
              "carousel 9 AM, evening reel 6 PM IST.",
              "", " ".join(BASE_HASHTAGS + ["#EveningBrief"])]
    caption = "\n".join(lines)
    while len(caption) > MAX_CAPTION and " #" in lines[-1]:
        lines[-1] = lines[-1].rsplit(" #", 1)[0]
        caption = "\n".join(lines)
    if len(caption) > MAX_CAPTION:
        caption = caption[:MAX_CAPTION].rsplit("\n", 1)[0]
    return caption
