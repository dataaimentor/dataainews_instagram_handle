"""VIRAL BREAKING slot for @dataainews (13:00 + 21:00 IST).

One funny/creepy/curious tech story, indiainlast24hr-style framing
(huge BREAKING/TRENDING, red highlight phrase) but rebuilt with
100% original visuals: CSS shapes/animation only. We never download
or repost another account's video/image. The story is verified from
the publisher's own article (RSS), credited on screen + caption, and
unverified AI interpretation (lip-reading, animal translation, ...)
is labelled interpretation, never fact. Attractive, non-negative
wording; grim stories are penalised out of selection.

Scout: existing primary RSS + viral-leaning tech feeds
(config/viral_sources.yaml, all verified live 2026-12-19). Score =
curiosity + funny/creepy + shareability + recency, tech-gated,
deduped vs history/packages, widen 48h->72h->5d->7d before reuse.
Format: 1080x1920 safe zones, 4 scenes, 20-35s, burned captions,
SOURCES comment-to-DM, follow CTA. Audio alternates: funny/creepy
visual story -> original synth music bed (drums/funny/tense, no
copyrighted trending audio) + big captions; complex story ->
voiceover with the bed ducked underneath (see viral_audio.py).
"""
import json
import os
import re
from datetime import datetime, timedelta, timezone

from PIL import Image

from .caption_generator import clean_text, normalize_link
from .carousel_pipeline import date_label, ist_today, normalize_title

SLOTS = ("viral-13", "viral-21")
KEYWORD = "SOURCES"
SAFE_TOP, SAFE_BOTTOM, SAFE_RIGHT = 240, 1440, 940

_TECH = ("ai", "chatgpt", "openai", "google", "gemini", "robot",
         "iphone", "android", "app", "model", "tech", "computer",
         "internet", "software", "chip", "nasa", "space", "scientist",
         "researchers", "tesla", "meta", "microsoft", "apple",
         "amazon", "drone", "quantum", "neural", "algorithm",
         "smartphone", "gadget", "vr", "ar ", "self-driving")
_CURIOSITY = ("first", "never", "secret", "hidden", "mystery",
              "discovered", "breakthrough", "impossible", "wild",
              "strange", "weird", "bizarre", "unexpected", "surprise",
              "actually", "turns out", "scientists found", "new study")
_FUNNY_CREEPY = ("cat", "dog", "animal", "pet", "funny", "hilarious",
                 "creepy", "haunted", "ghost", "dream", "brain",
                 "mind", "humanoid", "talking", "voice", "face",
                 "lip", "translate", "language", "clone", "alive",
                 "conscious", "feelings", "emotion", "mirror")
_SHARE = ("viral", "everyone", "millions", "record", "biggest",
          "fastest", "free", "you can", "try it", "watch", "video",
          "demo", "live", "launches", "released", "announces")
_GRIM = ("killed", "dies", "death", "war", "attack", "crash",
         "lawsuit", "sues", "arrested", "crime", "victim", "abuse",
         "suicide", "bomb", "shooting", "fraud", "scam", "breach",
         "hackers steal", "layoffs", "fired", "far worse", "worse than",
         "harm", "addicted", "addiction", "decline", "crisis",
         "warning", "dangerous", "threat", "ban ", "banned")
_JARGON = ("mitigating", "spurious", "readouts", "benchmark",
           "ablation", "throughput", "latency", "fine-tuning",
           "guardrails", "policy authoring", "sdk", "api ",
           "enterprise", "quarterly", "webinar", "whitepaper")
_INTERPRETATION = ("lip-read", "lip read", "lipreading", "translate",
                   "translation", "cat's language", "dog's language",
                   "animal language", "what they said", "may have said",
                   "reconstruct", "interpret", "decoded the",
                   "mind-read", "thoughts")


def _hits(text, words):
    return sum(1 for w in words if w in text)


def is_interpretation(story):
    text = (story.get("title", "") + " " + story.get("summary", "")).lower()
    return _hits(text, _INTERPRETATION) > 0


def score_viral(story, now=None):
    """Curiosity/funny-creepy/shareability score; -inf if not tech."""
    now = now or datetime.now(timezone.utc)
    text = (story.get("title", "") + " " + story.get("summary", "")).lower()
    if _hits(text, _TECH) == 0:
        return float("-inf")
    if _hits(text, _CURIOSITY) + _hits(text, _FUNNY_CREEPY) == 0:
        return float("-inf")  # viral slot needs a curiosity hook
    title = story.get("title", "").lower()
    score = (3.0 * _hits(text, _CURIOSITY)
             + 3.5 * _hits(text, _FUNNY_CREEPY)
             + 2.0 * _hits(text, _SHARE)
             + 1.0 * _hits(text, _TECH)
             + 2.5 * _hits(title, _CURIOSITY + _FUNNY_CREEPY + _SHARE)
             - 6.0 * _hits(text, _GRIM)
             - 4.0 * _hits(title, _JARGON))
    if "?" in story.get("title", ""):
        score += 2.0
    if re.search(r"\d", story.get("title", "")):
        score += 1.5
    age_h = _age_hours(story, now)
    if age_h is not None:
        score += max(0.0, 6.0 - age_h / 12.0)  # freshest wins ties
    return score


def _age_hours(story, now):
    raw = story.get("published") or ""
    try:
        dt = datetime.fromisoformat(raw.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return max(0.0, (now - dt).total_seconds() / 3600)
    except Exception:
        return None


def select_viral_story(items, history, extra_links=(), extra_titles=(),
                       now=None):
    """Top-scored fresh tech story; widen before any reuse."""
    now = now or datetime.now(timezone.utc)
    used_links = {normalize_link(u) for u in
                  list(history.get("used_links", [])) + list(extra_links)}
    used_titles = {normalize_title(t) for t in
                   list(history.get("used_titles", [])) + list(extra_titles)}
    pool = [i for i in items if i.get("title") and i.get("link")]
    for hours in (48, 72, 120, 168):
        fresh = [i for i in pool
                 if normalize_link(i["link"]) not in used_links
                 and normalize_title(i["title"]) not in used_titles
                 and (_age_hours(i, now) is None
                      or _age_hours(i, now) <= hours)]
        ranked = sorted(fresh, key=lambda i: score_viral(i, now),
                        reverse=True)
        ranked = [i for i in ranked if score_viral(i, now) > 0]
        print(f"viral pool {len(ranked)} scored in {hours}h window")
        if ranked:
            return ranked[0], {"window_hours": hours, "reused": False,
                               "score": round(score_viral(ranked[0], now), 1)}
    # Last resort: best scored overall, loudly logged, never empty.
    ranked = sorted(pool, key=lambda i: score_viral(i, now), reverse=True)
    ranked = [i for i in ranked if score_viral(i, now) > float("-inf")]
    if not ranked:
        return None, {"window_hours": 0, "reused": True, "score": 0}
    print(f"WARNING viral last-resort reuse: {ranked[0]['title']}")
    return ranked[0], {"window_hours": 168, "reused": True,
                       "score": round(score_viral(ranked[0], now), 1)}


def label_for(story, now=None):
    now = now or datetime.now(timezone.utc)
    age = _age_hours(story, now)
    return "BREAKING" if age is not None and age <= 24 else "TRENDING"


def highlight_phrase(title):
    """Phrase to paint red: quoted text, else number phrase, else
    the longest proper-noun run, else middle words."""
    title = clean_text(title)
    m = re.search(r"[\"'“]([^\"'”]{3,40})[\"'”]", title)
    if m:
        return m.group(1)
    m = re.search(r"(\$?\d[\d,.]*\s?(?:%|million|billion|trillion|"
                  r"years?|x|hours?|minutes?|seconds?)?)", title, re.I)
    if m and len(m.group(1).strip()) >= 2:
        return m.group(1).strip()
    runs = re.findall(r"(?:[A-Z][\w'’-]+(?:\s+[A-Z][\w'’-]+)+)", title)
    if runs:
        return max(runs, key=len)
    words = title.split()
    return " ".join(words[len(words) // 3: len(words) // 3 + 3])


def headline_html(title):
    from .evening_reel import _esc
    title = clean_text(title).rstrip(".")
    phrase = highlight_phrase(title)
    idx = title.lower().find(phrase.lower())
    if idx < 0:
        return _esc(title.upper())
    before, hit, after = (title[:idx], title[idx:idx + len(phrase)],
                          title[idx + len(phrase):])
    return (f"{_esc(before.upper())}<span class='hl'>"
            f"{_esc(hit.upper())}</span>{_esc(after.upper())}")


def build_script(story):
    """20-35s voiceover (~55-85 words), source-credited, safe claims."""
    title = clean_text(story.get("title", ""), 140).rstrip(".")
    summary = clean_text(story.get("summary", ""), 320)
    summary = re.sub(r"The post .*? appeared first on [^.]+\.", "",
                     summary).strip()
    sentences = [x for x in re.split(r"(?<=[.!?])\s+", summary)
                 if len(x) > 30 and "appeared first" not in x]
    first = sentences[0] if sentences else ""
    lines = [f"Wait, this is wild. {title}."]
    if first and normalize_title(first) not in normalize_title(title):
        lines.append(first if first.endswith((".", "!", "?"))
                     else first + ".")
    if is_interpretation(story):
        lines.append("Remember, this is an AI interpretation, "
                     "not a verified fact.")
    lines.append(f"Reported by {story.get('source', 'the source')}. "
                 "Comment SOURCES and I'll DM you the original link. "
                 "Follow Data AI News for daily tech that makes "
                 "you go, wait, what?")
    script = " ".join(lines)
    words = script.split()
    if len(words) > 90:  # keep under ~35s
        script = " ".join(words[:90]).rstrip(",;:") + "."
    return script


def build_caption(story, date_str, label, audio=None):
    lines = ["🔗 Comment SOURCES and I'll DM you the original source link",
             "",
             f"🚨 {label} | Data AI News | {date_label(date_str)}",
             "",
             clean_text(story.get("title", ""), 220),
             ""]
    summary = clean_text(story.get("summary", ""), 300)
    if summary:
        lines += [summary, ""]
    if is_interpretation(story):
        lines += ["⚠️ AI interpretation, not a verified transcript/fact.",
                  ""]
    lines += [f"Credit: {story.get('source', 'Source')} "
              "(original link via SOURCES DM)",
              "🎵 Original synth audio — no copyrighted/trending audio",
              "Follow @dataainews — carousel 9 AM, viral 1 PM + 9 PM, "
              "evening reel 6 PM IST.",
              "",
              "#DataAINews #BreakingNews #TechNews #AI #ArtificialIntelligence "
              "#Technology #ViralTech #FutureTech #Innovation #Science "
              "#MachineLearning #ChatGPT #Robots #TrendingNow"]
    caption = "\n".join(lines)
    return caption[:2200]


def _css(scale):
    def px(n):
        return int(n * scale)
    return f"""
*{{margin:0;padding:0;box-sizing:border-box}}
body{{width:1080px;height:1920px;background:#FFFDF7;color:#111;
font-family:Arial,Helvetica,sans-serif;overflow:hidden;position:relative}}
header{{position:absolute;top:252px;left:54px;right:150px;display:flex;
justify-content:space-between;align-items:center}}
.brand{{font-weight:900;font-size:{px(34)}px;letter-spacing:1px}}
.brand span{{color:#D84A35}}
.pill{{background:#111;color:#fff;border-radius:999px;padding:10px 28px;
font-size:{px(27)}px;font-weight:700;white-space:nowrap}}
footer{{position:absolute;left:54px;right:150px;bottom:500px;
border-top:3px solid #111;padding-top:20px;display:flex;
justify-content:space-between;font-size:{px(26)}px;font-weight:700}}
.big{{font-weight:900;letter-spacing:-2px;line-height:.95;text-align:center}}
.hl{{background:#E11D2E;color:#fff;padding:2px 14px;
box-decoration-break:clone;-webkit-box-decoration-break:clone}}
.headline{{font-weight:900;text-align:center;line-height:1.18;
text-transform:uppercase}}
.fit{{overflow:hidden;padding-bottom:.18em}}
.caption{{position:absolute;left:70px;right:170px;top:1210px;
text-align:center}}
.caption div{{display:inline;background:rgba(17,17,17,.88);color:#fff;
font-size:{px(40)}px;font-weight:800;line-height:1.45;
padding:6px 16px;box-decoration-break:clone;
-webkit-box-decoration-break:clone}}
.bars{{display:flex;gap:14px;align-items:flex-end;justify-content:center;
height:300px}}
.bars i{{display:block;width:44px;background:#111;border-radius:10px}}
.bars i:nth-child(odd){{background:#E11D2E}}
@keyframes pulse{{0%,100%{{transform:scaleY(.55)}}50%{{transform:scaleY(1)}}}}
.bars i{{transform-origin:bottom;animation:pulse 1.1s ease-in-out infinite}}
"""


def _page(body, scale=1.0):
    from .evening_reel import _FIT_SCRIPT_REEL, _SAFE_SCRIPT
    return ("<!DOCTYPE html><html><head><meta charset='utf-8'><style>"
            + _css(scale) + "</style></head><body>" + body
            + _FIT_SCRIPT_REEL + _SAFE_SCRIPT + "</body></html>")


def _header(label, date_str):
    from .evening_reel import _esc
    return (f"<header><div class='brand'>DATA AI <span>NEWS</span></div>"
            f"<div class='pill'>{_esc(label)} · "
            f"{_esc(date_label(date_str).upper())}</div></header>")


def _footer(story, progress):
    from .evening_reel import _esc
    return (f"<footer><div>Credit: {_esc(story.get('source', 'Source'))}"
            f"</div><div>@dataainews · {progress}</div></footer>")


def _caption(text, big=False):
    from .evening_reel import _esc
    style = " style='font-size:56px'" if big else ""
    return f"<div class='caption'><div{style}>{_esc(text)}</div></div>"


def _scene_htmls(story, date_str, label, scale=1.0, big_captions=False):
    from .evening_reel import _esc
    def px(n):
        return int(n * scale)
    title = clean_text(story.get("title", ""), 180)
    summary = clean_text(story.get("summary", ""), 340) or title
    interp = ("AI interpretation — not a verified fact"
              if is_interpretation(story) else
              f"Reported by {story.get('source', 'Source')}")
    bars = "".join(
        f"<i style='height:{h}px;animation-delay:{i * 0.09:.2f}s'></i>"
        for i, h in enumerate((120, 230, 170, 290, 200, 260, 140, 240)))
    scenes = []
    scenes.append(("scene_01_hook.png", _page(
        _header(label, date_str) + f"""
<div class="safe" style="position:absolute;top:380px;left:54px;right:150px">
<div class="big fit" data-min="90" style="font-size:{px(215)}px;
max-height:250px">{label}</div>
<div class="headline fit" data-truncate="1" data-min="44"
style="font-size:{px(76)}px;max-height:470px;margin-top:36px">
{headline_html(title)}</div>
<div style="text-align:center;font-size:{px(32)}px;font-weight:700;
margin-top:30px">{_esc(interp)}</div></div>"""
        + _caption("Wait… this is wild 👀", big_captions) + _footer(story, "1/4"), scale)))
    scenes.append(("scene_02_visual.png", _page(
        _header(label, date_str) + f"""
<div class="safe" style="position:absolute;top:420px;left:54px;right:150px;
text-align:center">
<div class="bars">{bars}</div>
<div class="headline fit" data-truncate="1" data-min="44"
style="font-size:{px(72)}px;max-height:360px;margin-top:60px">
{headline_html(title)}</div></div>"""
        + _caption(clean_text(title, 90), big_captions) + _footer(story, "2/4"), scale)))
    scenes.append(("scene_03_story.png", _page(
        _header("WHAT HAPPENED", date_str) + f"""
<div class="safe" style="position:absolute;top:400px;left:64px;right:160px">
<div class="big fit" data-min="70" style="font-size:{px(150)}px;
max-height:190px">WAIT, <span class="hl">WHAT?</span></div>
<div class="fit" data-truncate="1" data-min="34"
style="font-size:{px(52)}px;font-weight:700;line-height:1.35;
max-height:520px;margin-top:50px;text-align:center">{_esc(summary)}</div>
<div style="text-align:center;font-size:{px(30)}px;font-weight:700;
margin-top:36px">{_esc(interp)}</div></div>"""
        + _caption("Full story in the source link", big_captions) + _footer(story, "3/4"),
        scale)))
    scenes.append(("scene_04_cta.png", _page(
        _header(label, date_str) + f"""
<div class="safe" style="position:absolute;top:420px;left:54px;right:150px;
text-align:center">
<div class="big fit" data-min="80" style="font-size:{px(185)}px;
max-height:430px">FOLLOW<br><span class="hl">FOR MORE</span></div>
<div style="display:inline-block;background:#111;color:#fff;
border-radius:999px;padding:20px 58px;font-size:{px(44)}px;
font-weight:900;margin-top:50px">@dataainews</div>
<div class="fit" data-truncate="1" data-min="30"
style="font-size:{px(42)}px;font-weight:800;margin-top:44px;
max-height:150px">Comment SOURCES for the original link</div>
<div style="font-size:{px(30)}px;margin-top:24px">
Viral tech daily · 1 PM + 9 PM IST</div></div>"""
        + _caption("Comment SOURCES 🔗", big_captions) + _footer(story, "4/4"), scale)))
    return scenes


def render_scenes_qa(story, date_str, label, outdir, big_captions=False):
    """Strict loop-back QA (same gate as evening): DOM + pixel
    fill; overflow shrinks, compaction scales up, unknown or
    exhausted raises. Never publish a bad-looking Reel."""
    from .evening_reel import _next_variant, _overflow_detail, _shot
    from .render_carousel import find_chromium
    from .visual_qa import analyze_frames
    os.makedirs(outdir, exist_ok=True)
    chromium = find_chromium()
    scale, attempt, last_bad = 1.0, 0, "none"
    visited = set()
    while attempt < 10:
        visited.add((scale, 0))
        attempt += 1
        scenes = _scene_htmls(story, date_str, label, scale, big_captions)
        details = [_overflow_detail(h, chromium) for _, h in scenes]
        if any(d is None for d in details):
            raise RuntimeError("strict QA unavailable (DOM check "
                               "failed); refusing to publish unchecked")
        total = sum(d["overflow"] for d in details)
        kinds = sorted({k for d in details for k in d["kinds"]})
        print(f"viral QA attempt {attempt} scale={scale}: "
              f"overflow={total} kinds={kinds} checked={len(details)}/4")
        if total:
            last_bad = f"dom violations={total} kinds={kinds} scale={scale}"
            nxt = _next_variant(scale, 0, kinds, visited)
            if nxt is None:
                break
            scale = nxt[0]
            continue
        paths = []
        for name, html_text in scenes:
            path = os.path.join(outdir, name)
            _shot(html_text, path, chromium)
            paths.append(path)
        bad = analyze_frames(paths)
        if not bad:
            return paths, {"attempts": attempt, "scale": scale,
                           "overflow": 0, "overflow_fixed": True,
                           "visual_qa": "strict-pass"}
        last_bad = f"pixel QA {bad}"
        print(f"viral pixel QA failed scale={scale}: {bad}")
        flat = " ".join(v for vs in bad.values() for v in vs)
        kinds = (["compaction"] if ("compacted" in flat or
                 "fill ratio" in flat or "dead top" in flat)
                 else ["bounds"])
        nxt = _next_variant(scale, 0, kinds, visited)
        if nxt is None:
            break
        scale = nxt[0]
    raise RuntimeError(f"strict visual QA exhausted variants; "
                       f"not publishing. Last: {last_bad}")


def generate_viral_package(story, slot, out_root="published-viral",
                           date_str=None, voice_path=None,
                           selection_info=None, keep_scenes=False,
                           now=None):
    if slot not in SLOTS:
        raise ValueError(f"slot must be one of {SLOTS}, got {slot}")
    if not story.get("title") or not story.get("link"):
        raise ValueError("viral story needs title + source link")
    date_str = date_str or ist_today()
    label = label_for(story, now)
    package_dir = os.path.join(out_root, f"{date_str}-{slot}")
    os.makedirs(package_dir, exist_ok=True)
    script = build_script(story)
    from .viral_audio import choose_audio_mode, make_bed, mix_under_voice
    audio = choose_audio_mode(story, slot, date_str)
    print(f"viral audio: {audio['mode']} bed={audio['bed']} "
          f"({audio['reason']})")
    scenes_dir = os.path.join(package_dir, "scenes")
    scene_paths, qa = render_scenes_qa(
        story, date_str, label, scenes_dir,
        big_captions=audio["mode"] == "music")
    cover_path = os.path.join(package_dir, "cover.jpg")
    with Image.open(scene_paths[0]) as cover:
        cover.convert("RGB").save(cover_path, "JPEG", quality=88)
    bed_path = make_bed(story, audio["bed"], package_dir)
    if audio["mode"] == "music":
        voice_path = bed_path  # music-only, captions carry the story
    else:
        if voice_path is None:
            from .voice_generator import generate_voice
            voice_path = generate_voice(script, package_dir)
        if voice_path and os.path.exists(voice_path):
            mixed = os.path.join(package_dir, "voiceover-bed.wav")
            try:
                voice_path = mix_under_voice(voice_path, bed_path, mixed)
            except Exception as exc:  # bed is garnish, never fatal
                print("bed mix failed, voice only:", repr(exc))
    # Viral Audio Intelligence: scene SFX, optional, never fatal.
    sfx_plan = []
    try:
        from audio.select_audio import (attributions, mix_sfx,
                                        select_sfx)
        hist_path = os.path.join("state", "audio_history.json")
        history = []
        if os.path.exists(hist_path):
            history = json.load(open(hist_path)).get("recent", [])
        scenes_text = [story.get("title", ""), story.get("summary", ""),
                       script, "Follow Data AI News"]
        sfx_plan = select_sfx(scenes_text, history=history)
        if sfx_plan and voice_path and os.path.exists(voice_path):
            mixed_sfx = os.path.join(package_dir, "voice-sfx.wav")
            new_voice = mix_sfx(voice_path, sfx_plan, mixed_sfx)
            if new_voice != voice_path:
                voice_path = new_voice
            os.makedirs("state", exist_ok=True)
            recent = (history + [p["asset_id"] for p in sfx_plan])[-40:]
            json.dump({"recent": recent}, open(hist_path, "w"))
        audio["sfx"] = sfx_plan
        audio["sfx_attributions"] = attributions(sfx_plan)
        print(f"viral sfx: {[p['asset_id'] for p in sfx_plan]}")
    except Exception as exc:  # optional audio must never fail the reel
        print("sfx skipped:", repr(exc))
        audio["sfx"] = []
    from .evening_reel import render_video
    mp4_path = os.path.join(package_dir, "reel.mp4")
    duration = render_video(scene_paths, script, voice_path, mp4_path,
                            os.path.join(package_dir, "captions.ass"))
    caption = build_caption(story, date_str, label, audio)
    for name, text in (("caption.txt", caption), ("script.txt", script)):
        with open(os.path.join(package_dir, name), "w",
                  encoding="utf-8") as fh:
            fh.write(text + "\n")
    sources = [{"n": 1, "title": clean_text(story.get("title", "")),
                "publisher": story.get("source", "Source"),
                "url": story.get("link", ""),
                "published": (story.get("published") or "")[:10]}]
    with open(os.path.join(package_dir, "sources.json"), "w",
              encoding="utf-8") as fh:
        json.dump(sources, fh, ensure_ascii=False, indent=2)
        fh.write("\n")
    metadata = {
        "date_ist": date_str, "slot": slot, "label": label,
        "format": "Viral Breaking: 1 story, 4 scenes, 1080x1920, "
                  "original CSS visuals, captions, " + audio["mode"] +
                  " audio (" + audio["bed"] + " synth bed)",
        "keyword": KEYWORD, "duration_seconds": round(duration, 1),
        "selection": selection_info or {}, "qa": qa,
        "interpretation": is_interpretation(story), "audio": audio,
        "stories": [{"n": 1, "category": label,
                     "subject": clean_text(story.get("title", ""), 300),
                     "publisher": story.get("source", "Source"),
                     "publication_date": (story.get("published") or "")[:10],
                     "sources": [story.get("link", "")]}],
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
    manifest = {"date_ist": date_str, "slot": slot, "label": label,
                "package_dir": package_dir,
                "duration_seconds": round(duration, 1), "qa": qa,
                "audio": audio,
                "story": metadata["stories"][0]}
    return package_dir, manifest


def viral_media_urls(date_str, slot, raw_base=None):
    from .instagram_publisher import RAW_BASE
    base = raw_base or RAW_BASE
    return (f"{base}/published-viral/{date_str}-{slot}/reel.mp4",
            f"{base}/published-viral/{date_str}-{slot}/cover.jpg")
