import re, textwrap

def make_ass(script, duration, output_path):
    """Create readable phrase-level animated subtitle events, spread over narration duration."""
    phrases=[x.strip() for x in re.split(r'(?<=[.!?])\s+',script) if x.strip()]
    if not phrases: phrases=[script.strip()]
    weights=[max(1,len(p.split())) for p in phrases]
    total=sum(weights) or 1
    def stamp(t):
        cs=int(round(t*100)); h=cs//360000; m=(cs%360000)//6000; s=(cs%6000)//100
        return f'{h}:{m:02d}:{s:02d}.{cs%100:02d}'
    header='''[Script Info]\nScriptType: v4.00+\nPlayResX: 1080\nPlayResY: 1920\nScaledBorderAndShadow: yes\n\n[V4+ Styles]\nFormat: Name,Fontname,Fontsize,PrimaryColour,SecondaryColour,OutlineColour,BackColour,Bold,Italic,Underline,StrikeOut,ScaleX,ScaleY,Spacing,Angle,BorderStyle,Outline,Shadow,Alignment,MarginL,MarginR,MarginV,Encoding\nStyle: Default,DejaVu Sans,58,&H00FFFFFF,&H0000FFFF,&H00102030,&H99071426,1,0,0,0,100,100,0,0,1,3,1,2,90,90,300,1\n\n[Events]\nFormat: Layer,Start,End,Style,Name,MarginL,MarginR,MarginV,Effect,Text\n'''
    cursor=0.0; events=[]
    for phrase,w in zip(phrases,weights):
        span=duration*w/total
        safe='\\N'.join(textwrap.wrap(phrase, width=28, break_long_words=False, break_on_hyphens=False)[:2])
        safe=safe.replace('{','(').replace('}',')')
        events.append(f'Dialogue: 0,{stamp(cursor)},{stamp(min(duration,cursor+span))},Default,,0,0,0,,{safe}')
        cursor+=span
    open(output_path,'w',encoding='utf-8').write(header+'\n'.join(events)+'\n')


# --- Instagram captions -------------------------------------------------
# Rules (see docs/daily-carousel-README.md):
# * FIRST line is always the Comment BRIEF keyword CTA (visible unexpanded).
# * Follow CTA is @dataainews itself, never @dataaimentor.
# * Full source URLs, never bare domains. Caption <= 2200 chars.

import html as _html

def normalize_link(link):
    return re.sub(r"[?#].*$", "", str(link or "")).rstrip("/").lower()


BRIEF_CTA = "📘 Comment BRIEF and I'll DM you today's source links + 1-line takeaways"
HANDLE = "@dataainews"
HASHTAGS = ("#DataAINews #DataEngineering #ArtificialIntelligence #AgenticAI "
            "#MachineLearning #LLM #CloudComputing #TechNews")
MAX_CAPTION = 2200


def clean_text(text, limit=None):
    """Strip HTML/entities/whitespace from RSS text; never invent content."""
    text = _html.unescape(str(text or ""))
    text = re.sub(r"<[^>]+>", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    if limit and len(text) > limit:
        cut = text[:limit].rsplit(" ", 1)[0].rstrip(" ,;:")
        text = cut + "…"
    return text


def _fit(lines, limit=MAX_CAPTION):
    caption = "\n".join(lines).strip()
    if len(caption) <= limit:
        return caption
    # Drop hashtag/optional tail lines first, then hard-trim body lines
    # (never the BRIEF first line).
    while len(caption) > limit and len(lines) > 3:
        lines = lines[:-1]
        caption = "\n".join(lines).strip()
    if len(caption) > limit:
        head, rest = lines[0], "\n".join(lines[1:])
        rest = rest[: max(0, limit - len(head) - 2)].rsplit("\n", 1)[0]
        caption = (head + "\n" + rest).strip()
    return caption[:limit]


def build_carousel_caption(stories, date_label):
    lines = [BRIEF_CTA, "",
             f"🚀 Data AI News | {date_label}",
             f"{len(stories)} Data + AI update{'s' if len(stories) != 1 else ''} "
             "that change your stack:", ""]
    for i, story in enumerate(stories, 1):
        lines.append(f"{i}. {clean_text(story.get('title', ''), 160)} "
                     f"({story.get('source', 'source')})")
    lines += ["",
              "Which one changes YOUR stack — yes or no in the comments? 👇",
              "Save this for your next standup or interview, and share it with "
              "a teammate who missed the news.",
              f"Follow {HANDLE} for daily Data + AI updates, every morning IST.",
              "", "📚 Sources"]
    for story in stories:
        published = (story.get("published") or "")[:10]
        suffix = f" ({published})" if published else ""
        lines.append(f"• {story.get('source', 'Source')}{suffix}: {story.get('link', '')}")
    lines += ["", HASHTAGS]
    return _fit(lines)


def build_reel_caption(story, date_label):
    title = clean_text(story.get("title", ""), 200)
    summary = clean_text(story.get("summary", ""), 420)
    published = (story.get("published") or "")[:10]
    lines = [BRIEF_CTA, "",
             f"🚀 {title}",
             f"Data AI News | {date_label}"]
    if summary:
        lines += ["", summary]
    lines += ["",
              "Will this change your stack — yes or no? 👇",
              "Save this and share it with a teammate who missed the news.",
              f"Follow {HANDLE} for daily Data + AI updates, every morning IST.",
              "",
              f"📚 Source: {story.get('source', 'Source')}"
              + (f" ({published})" if published else "")
              + f": {story.get('link', '')}",
              "", HASHTAGS]
    return _fit(lines)
