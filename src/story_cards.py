"""Extract slide content for one story from its source title + summary.

No invented facts: every number shown on a slide is copied verbatim from
the source text (regex extraction), detail cards quote/paraphrase source
sentences, and "why it matters" is a generic category implication, not a
factual claim. If a local Qwen model is configured (LLM_BASE_URL, as in
the reel workflow), it may polish headline/why text; its output is only
accepted if every number in it already exists in the source text,
otherwise the deterministic extraction is used.
"""
import json
import os
import re
import urllib.request

from .caption_generator import clean_text

CATEGORIES = [
    ("POLICY", "⚖️", ["court", "sue", "lawsuit", "regulat", "ftc", "eu ", "ban",
                      "policy", "settlement", "privacy", "coppa", "antitrust"]),
    ("SECURITY", "🔐", ["security", "zero-day", "vulnerab", "cyber", "breach",
                         "exploit", "malware", "phishing"]),
    ("SCIENCE", "🧬", ["biology", "drug", "protein", "genome", "clinical",
                       "medical", "researchers", "scientists", "physics"]),
    ("DATA", "🧱", ["databricks", "snowflake", "lakehouse", "warehouse",
                     "pipeline", "etl", "spark", "kafka", "database",
                     "postgres", "data platform", "analytics"]),
    ("OPEN MODEL", "🤖", ["open-weight", "open weight", "open-source model",
                           "weights", "hugging face", "mit license"]),
    ("AGENT", "🕹️", ["agent", "copilot", "coding assistant", "autonomous",
                      "tool use", "computer use"]),
    ("CLOUD", "☁️", ["aws", "azure", "google cloud", "gpu cluster",
                      "data center", "datacenter", "cloud"]),
    ("MODEL", "🧠", ["model", "llm", "gemini", "claude", "gpt", "llama",
                      "mistral", "embedding", "multimodal", "voice"]),
]
DEFAULT_CATEGORY = ("AI NEWS", "🚀")

_WHY = {
    "POLICY": "Regulation is becoming a <span class='coral'>product constraint</span> — what ships, where, and for whom can change by court order.",
    "SECURITY": "Attack and defence are both <span class='coral'>automating</span> — your threat model needs updating either way.",
    "SCIENCE": "Hypotheses are getting <span class='coral'>cheap and plentiful</span> — the bottleneck moves to proving them.",
    "DATA": "The data platform war is now a <span class='coral'>context war</span> — whoever owns your definitions owns your agents.",
    "OPEN MODEL": "Open weights keep getting <span class='coral'>frontier-sized and cheap</span> — self-hosting belongs back on the architecture table.",
    "AGENT": "The harness is the product now — <span class='coral'>workflow design</span> beats raw model choice.",
    "CLOUD": "Compute placement is a <span class='coral'>cost and latency</span> decision your architecture feels every day.",
    "MODEL": "Model choice is now a <span class='coral'>line item</span> — price, context and licence matter as much as benchmarks.",
    "AI NEWS": "Small shifts compound — this is one to <span class='coral'>check against your stack</span> before your next design decision.",
}

_NUM_RE = re.compile(
    r"(\$\s?[\d][\d,]*(?:\.\d+)?\s?(?:billion|million|trillion|B|M|K)?"
    r"|[\d][\d,]*(?:\.\d+)?\s?%"
    r"|[\d][\d,]*(?:\.\d+)?\s?(?:billion|million)\s+(?:parameters|tokens|users)?"
    r"|[\d][\d,]*(?:\.\d+)?[BM]\b"
    r"|\b\d{1,3}(?:,\d{3})+\b"
    r"|\b\d[\d,]*(?:\.\d+)?\+"
    r"|\b\d+(?:\.\d+)?\s?(?:hours?|hrs?|minutes?|seconds?|ms|GB|TB|tokens?|parameters?|GPUs?|nodes?|benchmarks?|languages?|countries|users?|developers?|models?|agents?|factories|databases|clusters|servers|customers|companies|teams|engineers|requests|queries|rows|tables|files|images|videos|papers|datasets)\b"
    r"|\b(?:thousands|millions|billions|hundreds)\b"
    r"|\b\d+(?:\.\d+)?x\b)",
    re.IGNORECASE)


def classify(title, summary=""):
    text = f"{title} {summary}".lower()
    for name, emoji, keys in CATEGORIES:
        if any(k in text for k in keys):
            return name, emoji
    return DEFAULT_CATEGORY


def extract_stats(title, summary, limit=3):
    """(big, label) cards; numbers verbatim from source, label = nearby words."""
    text = clean_text(f"{title}. {summary}")
    cards, seen = [], set()
    for match in _NUM_RE.finditer(text):
        big = re.sub(r"\s+", "", match.group(0)).replace("billion", "B").replace("million", "M")
        if big.lower() in seen or len(big) > 14:
            continue
        seen.add(big.lower())
        tail = text[match.end():match.end() + 90]
        label = re.split(r"[.,;:—\-–()]", tail)[0].strip()
        label = " ".join(label.split()[:6])[:44].rsplit(" ", 1)[0] if len(" ".join(label.split()[:6])) > 44 else " ".join(label.split()[:6])
        if len(label) < 4:
            head = text[max(0, match.start() - 60):match.start()]
            label = " ".join(re.split(r"[.,;:]", head)[-1].split()[-5:])
        cards.append((big, label or "as reported"))
        if len(cards) >= limit:
            break
    return cards


def _sentences(text):
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+", clean_text(text))
            if len(s.strip()) > 25]


def headline_html(title):
    """Short two-line Caveat headline; last strong word coral CAPS."""
    full = clean_text(title).rstrip(".")
    clause = re.split(r"\s+[-\u2014]\s+|:\s+|,\s+", full)[0]
    if 3 <= len(clause.split()) <= 8:
        words = clause.split()
        tail = re.search(r"\b(to\s+\w+)\s*$", full)
        if (tail and clause != full and words[-1][:1].isupper()):
            words = words + tail.group(1).split()
    elif len(full.split()) <= 9:
        words = full.split()
    else:
        words = full.split()[:7]
    while len(words) > 3 and words[-1].lower().strip('.,:') in {
            'on','with','to','for','of','in','at','by','and','the','a',
            'an','from','is','are','was','were','be','as','into','over',
            'after','before','how','why'}:
        words.pop()
    if not words:
        return "Today in <span class='coral'>AI</span>."
    # coral word: first number/keyword, else last word
    idx = next((i for i, w in enumerate(words)
                if any(c.isdigit() for c in w) or w.isupper() and len(w) > 2),
               len(words) - 1)
    words[idx] = f"<span class='coral'>{words[idx].upper()}</span>"
    mid = max(1, len(words) // 2)
    return " ".join(words[:mid]) + "<br>" + " ".join(words[mid:]) + "."


def _numbers_in(text):
    return {re.sub(r"[\s,]", "", m.group(0)).lower()
            for m in _NUM_RE.finditer(text or "")}


def _qwen_polish(story, card):
    """Optional local-Qwen polish; rejected unless numbers are source-only."""
    base = os.getenv("LLM_BASE_URL", "").rstrip("/")
    if not base:
        return card
    prompt = (
        "Rewrite for an Instagram news slide. Reply ONLY JSON with keys "
        "headline (max 7 words), subtitle (max 28 words), why (max 22 words, "
        "implication for data/AI engineers). Use ONLY facts and numbers from "
        "this source. The ONLY organisation you may name as actor/publisher "
        f"is {story.get('source','the source')}; never name any other company.\n"
        f"Publisher: {story.get('source','')}\nTitle: {story.get('title','')}\n"
        f"Summary: {clean_text(story.get('summary',''), 800)}")
    try:
        req = urllib.request.Request(
            base + "/chat/completions",
            data=json.dumps({
                "model": os.getenv("LLM_MODEL", "qwen2.5:3b"),
                "messages": [{"role": "user", "content": prompt}],
                "temperature": 0.2}).encode(),
            headers={"Content-Type": "application/json",
                     "Authorization": "Bearer " + os.getenv("LLM_API_KEY", "ollama-local")})
        with urllib.request.urlopen(req, timeout=90) as resp:
            content = json.load(resp)["choices"][0]["message"]["content"]
        data = json.loads(re.search(r"\{.*\}", content, re.S).group(0))
    except Exception as exc:  # model optional; deterministic fallback
        print(f"Qwen polish skipped ({type(exc).__name__}: {exc})")
        return card
    source_numbers = _numbers_in(f"{story.get('title','')} {story.get('summary','')}")
    polished = " ".join(str(data.get(k, "")) for k in ("headline", "subtitle", "why"))
    if not _numbers_in(polished) <= source_numbers:
        print("Qwen polish rejected: introduced numbers not in source")
        return card
    # Entity guard: every proper noun in polish must exist verbatim in
    # title+summary+publisher (blocks e.g. "Alibaba launches Gemini").
    source_text = f"{story.get('title','')} {story.get('summary','')} {story.get('source','')}".lower()
    _generic = {"the","a","an","ai","data","new","today","this","it","for","with","from","your","how","why","what"}
    proper = {w.strip(".,:;()'") for w in re.findall(r"\b[A-Z][A-Za-z0-9]+\b", polished)}
    invented = [w for w in proper if w.lower() not in _generic and w.lower() not in source_text]
    if invented:
        print(f"Qwen polish rejected: entities not in source {invented}")
        return card
    if data.get("headline"):
        card["headline"] = headline_html(str(data["headline"]))
    if data.get("subtitle"):
        card["subtitle"] = clean_text(str(data["subtitle"]), 220)
    if data.get("why"):
        card["why"] = clean_text(str(data["why"]), 200)
    card["polished_by"] = os.getenv("LLM_MODEL", "qwen2.5:3b")
    return card


def _enrich(story, summary):
    """Fetch article text when RSS summary is too thin for stat cards."""
    if len(summary) >= 500 or not story.get("link"):
        return summary
    try:
        req = urllib.request.Request(
            story["link"], headers={"User-Agent": "Mozilla/5.0 dataainews"})
        with urllib.request.urlopen(req, timeout=20) as resp:
            raw = resp.read(600000).decode("utf-8", "ignore")
        raw = re.sub(r"(?is)<(script|style|nav|footer|header).*?</\1>", " ", raw)
        paras = re.findall(r"(?is)<p[^>]*>(.*?)</p>", raw)
        text = clean_text(" ".join(
            re.sub(r"<[^>]+>", " ", p) for p in paras), 4000)
        # ONLY sentences clearly about THIS story (>=2 title keywords or
        # one proper-noun keyword); article sidebars carry other
        # stories' stats and must never contaminate the slide.
        stop = {"about","after","before","their","there","these","those",
                "which","while","would","could","should","launches",
                "launch","introducing","announces"}
        keys = {w.lower() for w in re.findall(r"[A-Za-z]{4,}", story.get("title", ""))
                if w.lower() not in stop}
        proper = {w.lower() for w in re.findall(
            r"\b(?:[A-Z]{2,}|[A-Z][a-z]+[A-Z][A-Za-z]*)\b", story.get("title", ""))}
        sents = []
        for s in _sentences(text):
            if len(s) >= 320:
                continue
            hits = {k for k in keys if k in s.lower()}
            if len(hits) >= 2 or hits & proper:
                sents.append(s)
        sents.sort(key=lambda s: -sum(k in s.lower() for k in keys))
        extra = " ".join(sents[:8])
        return (summary + " " + extra).strip() if extra else summary
    except Exception as exc:
        print(f"enrich skipped ({type(exc).__name__})")
        return summary


def _short(text, limit):
    """Word-boundary shorten without a dangling ellipsis in stat cards."""
    words = " ".join(str(text or "").split()).split()
    while words and len(" ".join(words)) > limit:
        words.pop()
    return " ".join(words)


def _title_cards(title, category, summary=""):
    """Meaningful non-numeric cards from title: product/feature/category."""
    cards = []
    # Capitalised product phrases (e.g. Gemini Live, Paddock PRO, AWS Quick)
    for phrase in re.findall(r"\b(?:[A-Z][A-Za-z0-9]+|[A-Z]{2,})(?:\s+(?:[A-Z][A-Za-z0-9]+|[A-Z]{2,}|\d[\w.]*)){0,2}", title + ". " + summary):
        phrase = phrase.strip()
        if len(phrase) > 3 and phrase.lower() not in {"how","the","from","with","your"} and not (title.startswith(phrase) and " " not in phrase):
            cards.append((_short(phrase, 18), "in focus"))
    # Title segments around colon/dash as feature cards
    for seg in re.split(r"[:\u2014-]", title):
        words = [w for w in seg.split() if w.lower() not in
                 {"how","the","a","an","to","for","of","with","your","on","in","and"}]
        if len(words) >= 2:
            cards.append((_short(" ".join(words[:3]), 18), "the story"))
    cards.append((category.title(), "story category"))
    seen, out = set(), []
    for big, label in cards:
        if big.lower() not in seen:
            seen.add(big.lower()); out.append((big, label))
    return out

def _why_for(title, category):
    """Story-specific why: name this story's subject, safe implication."""
    base = _WHY.get(category, _WHY["AI NEWS"])
    m = re.search(r"\b(?:[A-Z]{2,}|[A-Z][A-Za-z0-9]+(?:\s+[A-Z][A-Za-z0-9]+){0,2})\b", title)
    subject = m.group(0) if m and m.group(0).lower() not in {"how","why","the"} else ""
    if subject and subject.lower() not in base.lower():
        return f"For anyone tracking {subject}: " + base[0].lower() + base[1:]
    return base


def story_card(story, enrich=True):
    """Full slide content dict for one story (see render_carousel)."""
    title = clean_text(story.get("title", ""))
    own_summary = clean_text(story.get("summary", ""), 900)
    own_summary = re.sub(r"^arXiv:[\d.]+v\d+ Announce Type: \w+ Abstract:\s*", "", own_summary)
    summary = _enrich(story, own_summary) if enrich else own_summary
    summary = re.sub(r"^arXiv:[\d.]+v\d+ Announce Type: \w+ Abstract:\s*", "", summary)
    category, emoji = classify(title, summary)
    sentences = _sentences(summary)
    subtitle = sentences[0] if sentences else ""
    if len(subtitle) < 90 and len(sentences) > 1:
        subtitle = subtitle + " " + sentences[1]
    if len(subtitle) > 260:
        subtitle = subtitle[:260].rsplit(" ", 1)[0].rstrip(",;:") + "…"
    if not subtitle.strip(". "):
        subtitle = title + "."
    # Stats ONLY from this story's own title+summary, never enriched text.
    stats = extract_stats(title, own_summary)
    # Fill remaining stat slots with non-numeric facts (never invented numbers)
    fillers = _title_cards(title, category, own_summary)
    for filler in fillers:
        if len(stats) >= 3:
            break
        existing = [s[0].lower().rstrip("…") for s in stats]
        cand = filler[0].lower().rstrip("…")
        if filler[0] and not any(cand in e or e in cand for e in existing):
            stats.append(filler)
    detail_titles = ["The story", "The detail", "The context"]
    pool = [s for s in sentences if s not in subtitle] or sentences
    details = []
    for i in range(3):
        if i < len(pool):
            text = pool[i]
        elif i == 0:
            text = subtitle
        else:
            text = f"{title} — via {story.get('source','the source')}."
        details.append((emoji, detail_titles[i],
                        re.sub(r"\s+\$?[\d][\d,.]*\s*\u2026?$", "",
                               clean_text(text, 132))))
    chips = [f"{emoji} {category.title()}",
             f"📰 {_short(story.get('source', 'Source'), 22)}",
             f"📅 {(story.get('published') or '')[:10] or 'Last 72 hrs'}"]
    domain = re.sub(r"^https?://(www\.)?", "", story.get("link", "")).split("/")[0]
    card = {
        "category": category, "emoji": emoji,
        "headline": headline_html(title),
        "subtitle": subtitle,
        "stats": stats[:3], "chips": chips, "details": details,
        "why": _why_for(title, category),
        "source_footer": f"{domain} · {story.get('source', 'Source')}",
        "title": title,
        "slug": re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")[:42] or "story",
    }
    return _qwen_polish(story, card)


_JUNK_MARKERS = re.compile(
    r"opens?\s+in\s+(?:a\s+)?new\s+(?:window|tab)|read more|subscribe now|"
    r"share this|advertisement|sponsored content|related articles|"
    r"cookie (?:policy|settings)|skip to (?:main )?content", re.I)


def _norm_numbers(text):
    return {n.replace("billion", "b").replace("million", "m")
            .replace("trillion", "t").rstrip("+")
            for n in _numbers_in(text)}


def validate_card(story, card):
    """QA: no scrape junk; every number must come from THIS story's
    own title+summary (no cross-story contamination)."""
    errors = []
    texts = [card.get("headline", ""), card.get("subtitle", ""),
             card.get("why", "")]
    texts += [f"{b} {l}" for b, l in card.get("stats", [])]
    texts += [d[2] for d in card.get("details", [])]
    for t in texts:
        if _JUNK_MARKERS.search(re.sub(r"<[^>]+>", " ", str(t))):
            errors.append(f"scrape junk in card text: {str(t)[:60]}")
    own = _norm_numbers(f"{story.get('title','')} {story.get('summary','')}")
    shown = _norm_numbers(" ".join(re.sub(r"<[^>]+>", "", str(t)) for t in texts))
    foreign = {n for n in shown - own
               if any(c.isdigit() for c in n)
               and not re.fullmatch(r"20\d\d", n)}
    if foreign:
        errors.append(f"numbers not in own story: {sorted(foreign)}")
    return errors


def build_card_with_qa(story):
    """Loop-back fix: build -> validate -> rebuild without enrichment
    -> sanitize -> re-validate. Never return a bad card silently."""
    card = story_card(story)
    errors = validate_card(story, card)
    if not errors:
        return card
    print(f"card QA failed for {story.get('title','')[:50]}: {errors}; "
          "looping back without enrichment")
    card = story_card(story, enrich=False)
    errors = validate_card(story, card)
    if errors:
        own = _norm_numbers(f"{story.get('title','')} {story.get('summary','')}")
        card["stats"] = [(b, l) for b, l in card["stats"]
                         if not (_norm_numbers(b) - own)]
        card["subtitle"] = clean_text(story.get("title", ""), 260) + "."
        card["details"] = [(card["emoji"], t,
                            clean_text(story.get("title", ""), 132))
                           for _, t, _ in card["details"]]
        card["why"] = _why_for(clean_text(story.get("title", "")),
                               card["category"])
        errors = validate_card(story, card)
    if errors:
        # Cosmetic QA must never fail the slot (evening run 51826555781):
        # aggressively shorten/sanitize cover + story text and return the
        # best safe card instead of raising. Foreign numbers and scrape
        # junk are stripped; remaining text is title-derived only.
        print(f"card QA sanitizing after loop-back: {errors}")
        title = _short(clean_text(story.get("title", ""), 120), 64)
        card["title"] = title
        card["headline"] = headline_html(title)
        card["subtitle"] = _short(title, 120) + "."
        card["stats"] = [(_short(b, 18), _short(l, 36))
                         for b, l in card["stats"]
                         if not (_norm_numbers(b) - own)
                         and not _JUNK_MARKERS.search(f"{b} {l}")][:3]
        if not card["stats"]:
            card["stats"] = [(card["category"].title(), "story category")]
        card["details"] = [(card["emoji"], t, _short(title, 110))
                           for _, t, _ in card["details"]]
        card["why"] = _why_for(title, card["category"])
        errors = validate_card(story, card)
        if errors:  # last resort: generic safe card, still publishable
            card["stats"] = [(card["category"].title(), "story category")]
            card["subtitle"] = "Latest Data + AI update."
            card["details"] = [(card["emoji"], t,
                                "Latest Data + AI update.")
                               for _, t, _ in card["details"]]
            print(f"card QA generic fallback: {errors}")
    return card
