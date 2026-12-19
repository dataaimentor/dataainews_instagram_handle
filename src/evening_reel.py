"""Evening Brief Reel for @dataainews (18:00 IST slot).

Template = Dec-9 live Reel ONLY (DgvMnICN6Bc), matched frame by
frame: off-white #FAF7F0, Caveat headlines (purple/coral), Kalam
body, mascot logo, pastel outlined stat card, lavender why card,
header brand + category-date pill, footer + n/8, cover logo circle
+ "Today's AI Brief" + "8 stories - 60 seconds" + PRESS PLAY,
THAT'S A WRAP CTA. No burned captions (Dec-9 has none). Only
changes: latest news, date, EVENING BRIEF wording, SOURCES CTA.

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
from .story_cards import build_card_with_qa, story_card

W, H = 1080, 1920
BG, PANEL = "#FAF7F0", "#E9E7F5"
CYAN, PURPLE, CORAL = "#6C3FD4", "#6C3FD4", "#D84A35"
WHITE, MUTED = "#1B2340", "#6B7280"
PASTELS = ["#FFF3B8", "#DEE9FF", "#FFE3DE", "#EADFFF",
           "#E3F2D8", "#FFF3B8", "#FFF3B8", "#DEE9FF"]
MARGIN = 90
# Instagram Reels safe zones (1080x1920): IG UI covers top ~12%
# (status/Reels header), bottom ~25% (caption/profile/CTA) and the
# right action rail (~140px). Nothing important may enter them.
SAFE_TOP, SAFE_BOTTOM, SAFE_RIGHT = 240, 1440, 940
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



def _esc(t):
    import html as _h
    return _h.escape(str(t or ""), quote=False)


def _font_face():
    """Caveat/Kalam TTFs fetched at render (binaries can't ride the
    connector), cached in assets/fonts like the logo."""
    import urllib.request
    from pathlib import Path
    root = Path(__file__).resolve().parents[1] / "assets" / "fonts"
    files = {
        "Caveat.ttf": "https://github.com/google/fonts/raw/main/ofl/"
                      "caveat/Caveat%5Bwght%5D.ttf",
        "Kalam-Regular.ttf": "https://github.com/google/fonts/raw/"
                             "main/ofl/kalam/Kalam-Regular.ttf",
        "Kalam-Bold.ttf": "https://github.com/google/fonts/raw/main/"
                          "ofl/kalam/Kalam-Bold.ttf",
    }
    root.mkdir(parents=True, exist_ok=True)
    for name, url in files.items():
        dest = root / name
        if not (dest.exists() and dest.stat().st_size > 10000):
            try:
                req = urllib.request.Request(
                    url, headers={"User-Agent": "dataainews-reel/1.0"})
                with urllib.request.urlopen(req, timeout=30) as resp:
                    dest.write_bytes(resp.read())
            except Exception as exc:
                print(f"font fetch failed {name}: {exc}")
    uri = root.as_uri()
    return (f"@font-face{{font-family:Caveat;src:url('{uri}/Caveat.ttf');"
            "font-weight:400 700}"
            f"@font-face{{font-family:Kalam;src:url('{uri}/Kalam-Regular.ttf')}}"
            f"@font-face{{font-family:Kalam;src:url('{uri}/Kalam-Bold.ttf');"
            "font-weight:700}")


def _css(scale):
    def px(n):
        return int(n * scale)
    return f"""
{_font_face()}
*{{margin:0;padding:0;box-sizing:border-box}}
body{{width:1080px;height:1920px;background:#FAF7F0;color:#1B2340;
font-family:Kalam;overflow:hidden;position:relative}}
.purple{{color:#6C3FD4}}.coral{{color:#D84A35}}
header{{position:absolute;top:252px;left:54px;right:150px;display:flex;
justify-content:space-between;align-items:flex-start}}
.brand{{display:flex;align-items:center;gap:16px}}
.brand img{{width:72px;height:72px;border-radius:50%;object-fit:cover;
border:3px solid #1B2340}}
.brand .name{{font-weight:700;font-size:{px(44)}px;line-height:1.05}}
.pill{{border:3px solid #1B2340;border-radius:999px;padding:10px 28px;
font-size:{px(28)}px;letter-spacing:1px;background:#FAF7F0;white-space:nowrap}}
footer{{position:absolute;left:54px;right:150px;bottom:500px;
border-top:2px solid #C9C4B8;padding-top:22px;display:flex;
justify-content:space-between;font-size:{px(25)}px;color:#4B5563}}
.fit{{overflow:hidden;padding-bottom:.22em}}
h1{{font-family:Caveat;font-weight:700;line-height:1.3;text-align:center;padding:.06em 0 .22em}}
.card{{border:4px solid #1B2340;border-radius:36px;
box-shadow:6px 8px 0 rgba(27,35,64,.10)}}
"""



_FIT_SCRIPT_REEL = """
<script>
(function(){
  function over(el,hard){
    var fs=parseFloat(getComputedStyle(el).fontSize)||50;
    var tol=hard?fs*1.1:Math.max(14,fs*0.28);
    return el.scrollHeight>el.clientHeight+tol||el.scrollWidth>el.clientWidth+4;
  }
  function truncate(el){
    // Drop last word from last text node (preserves span colours).
    var walker=document.createTreeWalker(el,NodeFilter.SHOW_TEXT);
    var nodes=[]; while(walker.nextNode())nodes.push(walker.currentNode);
    for(var i=nodes.length-1;i>=0;i--){
      var t=nodes[i].textContent.replace(/…$/,'').trimEnd();
      var cut=t.lastIndexOf(' ');
      if(cut>=2){nodes[i].textContent=t.slice(0,cut).replace(/[,;:—-]+$/,'')+'…';return true;}
      if(t.length>4){nodes[i].textContent=t.slice(0,Math.max(2,t.length-4))+'…';return true;}
    }
    return false;
  }
  document.querySelectorAll('.fit').forEach(function(el){
    var min=parseFloat(el.dataset.min||'34');
    var size=parseFloat(getComputedStyle(el).fontSize);
    var guard=0;
    // Clamp AT the floor: stepping past data-min created min-font
    // violations at every scale (run 50470222791 deadlock).
    while(over(el)&&size>min&&guard++<80){
      size=Math.max(min,size-4);el.style.fontSize=size+'px';}
    guard=0;
    while(over(el,true)&&el.dataset.truncate&&guard++<60){
      if(!truncate(el))break;
    }
    // One more shrink pass after truncation if room above floor.
    guard=0;
    while(over(el)&&size>min&&guard++<80){
      size=Math.max(min,size-4);el.style.fontSize=size+'px';}
  });
  var bad=0;
  document.querySelectorAll('.fit').forEach(function(el){if(over(el))bad++;});
  document.body.dataset.overflow=bad;
})();
</script>"""

_SAFE_SCRIPT = """
<script>
(function(){
  var bad=0,kinds=[];
  function flag(k){bad++;if(kinds.indexOf(k)<0)kinds.push(k);}
  document.querySelectorAll('header,footer,h1,.card,.pill,.safe')
  .forEach(function(el){
    var r=el.getBoundingClientRect();
    if(r.top<240||r.bottom>1440||r.right>940||r.left<24)flag('bounds');
  });
  // Inner-content fill: fixed-height containers lie; measure the
  // deepest visible child (incl. viral .caption), not the box.
  var fill=0, top=9999;
  document.querySelectorAll('.safe > *, .hero, .caption').forEach(function(el){
    var r=el.getBoundingClientRect();
    if(r.height>0){fill=Math.max(fill,r.bottom);top=Math.min(top,r.top);}});
  document.body.dataset.fillBottom=Math.round(fill);
  if(!fill||fill<1240)flag('compaction');
  if(top>560)flag('topgap');
  // Min font floors: shrinking below data-min is failure, not fix.
  document.querySelectorAll('[data-min]').forEach(function(el){
    var fs=parseFloat(getComputedStyle(el).fontSize);
    if(fs<parseFloat(el.dataset.min))flag('minfont');});
  // Header/footer must sit in their bands; descenders need leading.
  var hd=document.querySelector('header'), ft=document.querySelector('footer');
  if(hd){var hr=hd.getBoundingClientRect();
    if(hr.top<240||hr.top>290)flag('header');}
  if(ft){var fr=ft.getBoundingClientRect();
    if(fr.bottom<1360||fr.bottom>1440)flag('footer');}
  document.querySelectorAll('h1').forEach(function(el){
    var cs=getComputedStyle(el);
    if(parseFloat(cs.lineHeight)/parseFloat(cs.fontSize)<1.25)flag('leading');});
  document.body.dataset.safeViolations=bad;
  document.body.dataset.violationKinds=kinds.join(',');
})();
</script>"""


def _page(body, scale=1.0):
    return ("<!DOCTYPE html><html><head><meta charset='utf-8'><style>"
            + _css(scale) + "</style></head><body>" + body
            + _FIT_SCRIPT_REEL + _SAFE_SCRIPT + "</body></html>")


def _header(label):
    from .render_carousel import _logo_uri
    return (f"<header><div class='brand'><img src='{_logo_uri()}'>"
            f"<div class='name'>Data AI<br><span class='purple'>News</span>"
            f"</div></div><div class='pill'>{_esc(label)}</div></header>")


def _footer(progress=None):
    right = f"<div>{progress}</div>" if progress else "<div></div>"
    return ("<footer><div>Data · AI · Cloud · Industry · @dataainews</div>"
            + right + "</footer>")


def _short_headline(title):
    """Reference headlines are short complete clauses (<=8 words),
    e.g. 'Mecka raises $126M for robot training data'."""
    t = clean_text(title).rstrip(".")
    t = re.split(r"\s+[—–-]\s+|:\s+", t)[0]
    t = re.sub(r"^(How|Why)\s+", "", t)
    words = t.split()
    if len(words) > 8:
        words = words[:8]
        while words and words[-1].lower().strip(",") in {
                "a", "an", "the", "to", "for", "with", "of", "in",
                "on", "and", "or", "its", "their"}:
            words.pop()
    return " ".join(words)


def _short_source(source):
    s = clean_text(source)
    for suf in (" Blog", " AI", " News"):
        if s.endswith(suf) and len(s) > len(suf) + 3:
            s = s[: -len(suf)]
    return s


def _headline(title, scale, max_words=8):
    words = _short_headline(title).split()[:max_words]
    mid = max(1, (len(words) + 1) // 2)
    return (f"<span class='purple'>{_esc(' '.join(words[:mid]))}</span><br>"
            f"<span class='coral'>{_esc(' '.join(words[mid:]))}</span>")


def _stat_for(story, card):
    """Reference stat is a real number/short token ($126M, 41, 45s,
    1st, Beta) + context label. Never filler like 'in focus'."""
    filler = {"in focus", "the story", "story category"}
    for big, label in card.get("stats", []):
        big = clean_text(big)
        if big and len(big) <= 14 and any(c.isdigit() for c in big):
            label = clean_text(label, 60)
            if label.lower() in filler or not label:
                label = card.get("category", "AI NEWS").lower()
            return big, label
    for big, label in card.get("stats", []):
        big = clean_text(big)
        if big and len(big) <= 12 and label.lower() not in filler:
            return big, clean_text(label, 60)
    words = [w.strip(",:") for w in _short_headline(
        story.get("title", "")).split() if w[:1].isupper()]
    return (words[0] if words else card["category"].title(),
            card["category"].lower())


def _scene_htmls(stories, cards, date_str, scale=1.0, density=0):
    # density: per-element content truncation variant (why chars /
    # headline words) for overflow, without shrinking whole frame.
    why_chars = (170, 140, 110)[min(density, 2)]
    head_words = (8, 7, 6)[min(density, 2)]
    from .render_carousel import _logo_uri, truncate_words
    def px(n):
        return int(n * scale)
    short = short_date_label(date_str).upper()  # e.g. 19 DEC
    full = date_label(date_str).upper()
    scenes = []
    cover = _page(
        _header(f"EVENING BRIEF - {short} {date_str[:4]}")
        + f"""<div class="hero" style="position:absolute;top:352px;left:44%;
transform:translateX(-50%);width:440px;height:440px;border:6px solid
#1B2340;border-radius:50%;overflow:hidden"><img src="{_logo_uri()}"
style="width:100%;height:100%;object-fit:cover"></div>
<div class="safe" style="position:absolute;top:812px;left:54px;right:150px;
text-align:center">
<h1 class="fit" data-min="60" style="font-size:{px(144)}px;max-height:430px">
<span class="purple">Today's</span><br><span class="coral">AI Brief</span></h1>
<div style="display:inline-block;border:3px solid #1B2340;
border-radius:999px;padding:10px 34px;font-size:{px(32)}px;margin-top:18px">
8 stories · 60 seconds</div>
<div style="font-size:{px(30)}px;letter-spacing:3px;margin-top:34px">
— PRESS PLAY —</div></div>""" + _footer(), scale)
    scenes.append(("scene_01_cover.png", cover))
    for i, (story, card) in enumerate(zip(stories, cards)):
        stat, stat_label = _stat_for(story, card)
        why = truncate_words(re.sub(r"<[^>]+>", " ", card["why"]), why_chars)
        body = _header(f"{card['category']} - {short}") + f"""
<div class="safe" style="position:absolute;top:344px;left:54px;right:150px;height:1026px;display:flex;flex-direction:column;justify-content:space-between">
<h1 class="fit" data-truncate="1" data-min="52"
style="font-size:{px(116)}px;max-height:330px">{_headline(story.get('title',''), scale, head_words)}</h1>
<div class="card" style="background:{PASTELS[i % len(PASTELS)]};
padding:32px 36px 28px;text-align:center">
<div class="fit" data-truncate="1" data-min="54"
style="font-family:Caveat;font-weight:700;font-size:{px(176)}px;
line-height:1.3;color:#44403C;max-height:238px">{_esc(stat)}</div>
<div class="fit" data-truncate="1" data-min="22"
style="font-size:{px(34)}px;max-height:76px">{_esc(stat_label)}</div></div>
<div style="text-align:center;font-size:{px(31)}px;color:#6B7280">source - {_esc(_short_source(story.get('source','Source')))}</div>
<div class="card" style="background:#E9E7F5;padding:26px 36px">
<div style="font-weight:700;font-size:{px(31)}px;letter-spacing:1px">
WHY IT MATTERS</div>
<div class="fit" data-truncate="1" data-min="24"
style="font-size:{px(36)}px;line-height:1.4;margin-top:12px;
max-height:186px">{_esc(why)}</div></div></div>""" + _footer(f"{i+1}/8")
        scenes.append((f"scene_{i+2:02d}_story.png", _page(body, scale)))
    cta = _page(
        _header("THAT'S A WRAP")
        + f"""<div class="hero" style="position:absolute;top:356px;left:44%;
transform:translateX(-50%);width:360px;height:360px;border:6px solid
#1B2340;border-radius:50%;overflow:hidden"><img src="{_logo_uri()}"
style="width:100%;height:100%;object-fit:cover"></div>
<div class="safe" style="position:absolute;top:736px;left:54px;right:150px;
text-align:center">
<h1 class="fit" data-min="60" style="font-size:{px(140)}px;max-height:420px">
<span class="purple">Follow for</span><br>
<span class="coral">daily drops</span></h1>
<div style="display:inline-block;background:#6C3FD4;color:#fff;
border-radius:999px;padding:18px 54px;font-size:{px(40)}px;margin-top:24px">
@dataainews</div>
<div class="fit" data-truncate="1" data-min="24"
style="font-size:{px(34)}px;margin-top:28px;max-height:100px">
Comment SOURCES for the original links</div>
<div style="font-size:{px(30)}px;color:#4B5563;margin-top:16px">
Your daily Data, AI &amp; Cloud brief</div></div>""" + _footer(), scale)
    scenes.append(("scene_10_cta.png", cta))
    return scenes


def _shot(html_text, out_path, chromium):
    import tempfile
    from pathlib import Path
    with tempfile.TemporaryDirectory() as tmp:
        page = Path(tmp) / "scene.html"
        page.write_text(html_text, encoding="utf-8")
        subprocess.run(
            [chromium, "--headless", "--no-sandbox", "--disable-gpu",
             "--hide-scrollbars", "--force-device-scale-factor=1",
             "--virtual-time-budget=8000", "--window-size=1080,1920",
             f"--screenshot={out_path}", page.as_uri()],
            check=True, capture_output=True, timeout=180)


def _overflow_detail(html_text, chromium):
    """{overflow:int, kinds:[...]} or None if QA unavailable.
    Kinds drive the loop: compaction->grow, overflow/bounds->
    shrink+truncate, mixed->truncate per element first."""
    import tempfile
    from pathlib import Path
    try:
        with tempfile.TemporaryDirectory() as tmp:
            page = Path(tmp) / "scene.html"
            page.write_text(html_text, encoding="utf-8")
            out = subprocess.run(
                [chromium, "--headless", "--no-sandbox", "--disable-gpu",
                 "--hide-scrollbars", "--virtual-time-budget=8000",
                 "--window-size=1080,1920", "--dump-dom", page.as_uri()],
                check=True, capture_output=True, text=True, timeout=90)
        m = re.search(r'data-overflow="(\d+)"', out.stdout)
        v = re.search(r'data-safe-violations="(\d+)"', out.stdout)
        if m is None and v is None:
            return None
        kinds = []
        k = re.search(r'data-violation-kinds="([^"]*)"', out.stdout)
        if k and k.group(1):
            kinds = [x for x in k.group(1).split(",") if x]
        overflow = int(m.group(1)) if m else 0
        if overflow:
            kinds.append("overflow")
        total = overflow + (int(v.group(1)) if v else 0)
        return {"overflow": total, "kinds": kinds}
    except Exception as exc:
        print(f"reel overflow check skipped ({exc})")
        return None


def _overflow_count(html_text, chromium):
    d = _overflow_detail(html_text, chromium)
    return None if d is None else d["overflow"]


def _next_variant(scale, density, kinds, visited):
    """Pick next (scale,density) by violation kind; never repeat.
    Compaction-only grows; overflow shrinks+truncates; mixed
    truncates per element at same scale before shrinking (shrinking
    a compacted frame only compacts it further)."""
    kinds = set(kinds)
    grow = [1.08, 1.15, 1.22]
    shrink = [0.93, 0.86, 0.79, 0.72]
    cands = []
    if kinds and kinds <= {"compaction", "topgap"}:
        cands = [(g, density) for g in grow if g > scale]
        cands += [(scale, min(density + 1, 2))]
    elif "compaction" in kinds or "topgap" in kinds:
        cands = [(scale, min(density + 1, 2)),
                 (1.08, min(density + 1, 2)),
                 (0.93, min(density + 1, 2)),
                 (0.86, 2), (1.15, 2)]
    else:  # overflow/bounds/minfont/header/footer/leading
        cands = [(x, min(density + 1, 2)) for x in shrink if x < scale]
        cands += [(scale, min(density + 1, 2)), (0.72, 2)]
    for c in cands:
        if c not in visited and c != (scale, density):
            return c
    return None


def render_scenes(stories, cards, date_str, outdir, scale=1.0):
    from .render_carousel import find_chromium
    os.makedirs(outdir, exist_ok=True)
    chromium = find_chromium()
    paths = []
    for name, html_text in _scene_htmls(stories, cards, date_str, scale):
        path = os.path.join(outdir, name)
        _shot(html_text, path, chromium)
        paths.append(path)
    return paths, []


def render_scenes_qa(stories, cards, date_str, outdir):
    """Strict loop-back QA: DOM overflow/fill/fonts + screenshot
    pixel fill (src.visual_qa). Violation kinds drive variants:
    compaction scales UP, overflow shrinks + truncates per element,
    mixed truncates first. QA unknown or variants exhausted ->
    raise. A bad-looking Reel is NEVER published."""
    from .render_carousel import find_chromium
    from .visual_qa import analyze_frames
    os.makedirs(outdir, exist_ok=True)
    chromium = find_chromium()
    scale, density, attempt, last_bad = 1.0, 0, 0, "none"
    visited = set()
    while attempt < 10:
        attempt += 1
        visited.add((scale, density))
        scenes = _scene_htmls(stories, cards, date_str, scale, density)
        details = [_overflow_detail(h, chromium) for _, h in scenes]
        if any(d is None for d in details):
            raise RuntimeError("strict QA unavailable (DOM check "
                               "failed); refusing to publish unchecked")
        total = sum(d["overflow"] for d in details)
        kinds = sorted({k for d in details for k in d["kinds"]})
        print(f"reel QA attempt {attempt} scale={scale} "
              f"density={density}: overflow={total} kinds={kinds} "
              f"checked={len(details)}/10")
        if total:
            last_bad = (f"dom violations={total} kinds={kinds} "
                        f"scale={scale} density={density}")
            nxt = _next_variant(scale, density, kinds, visited)
            if nxt is None:
                break
            scale, density = nxt
            continue
        paths = []
        for name, html_text in scenes:
            path = os.path.join(outdir, name)
            _shot(html_text, path, chromium)
            paths.append(path)
        bad = analyze_frames(paths)
        if not bad:
            return paths, {"attempts": attempt, "scale": scale,
                           "density": density, "overflow": 0,
                           "overflow_fixed": True,
                           "visual_qa": "strict-pass"}
        last_bad = f"pixel QA {bad}"
        print(f"reel pixel QA failed scale={scale}: {bad}")
        flat = " ".join(v for vs in bad.values() for v in vs)
        kinds = (["compaction"] if ("compacted" in flat or
                 "fill ratio" in flat or "dead top" in flat)
                 else ["bounds"])
        nxt = _next_variant(scale, density, kinds, visited)
        if nxt is None:
            break
        scale, density = nxt
    raise RuntimeError(f"strict visual QA exhausted variants; "
                       f"not publishing. Last: {last_bad}")


def build_script(stories, cards, date_str):
    """Reference narration: opening line, ONE complete sentence per
    story (subject + fact + stat), no publisher prefix, no truncated
    fragments, closing follow CTA + SOURCES."""
    from datetime import date as _date
    y, m, d = (int(x) for x in date_str.split("-"))
    when = _date(y, m, d).strftime("%A, %B %-d")
    lines = [f"Here's your evening data and AI news for today, {when}."]
    for story, card in zip(stories, cards):
        head = _short_headline(story.get("title", ""))
        stat, label = _stat_for(story, card)
        sentence = head
        if stat.lower() not in head.lower() and any(
                c.isdigit() for c in stat):
            sentence += f", {stat} {label}" if label else f", {stat}"
        lines.append(sentence.rstrip(".") + ".")
    lines.append("That's your brief. Comment SOURCES and I'll DM you "
                 "the original source links. Follow Data AI News for "
                 "the daily data, AI and cloud drop.")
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
    duration = _probe_duration(voice_path) + 2.0
    # Dec-9 reel has no burned captions; keep ass_path for compat only.
    with open(ass_path, "w", encoding="utf-8") as fh:
        fh.write("")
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
    filters.append(
        "".join(labels) + f"concat=n={len(scene_paths)}:v=1:a=0,"
        "format=yuv420p[vout]")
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
    cards = [build_card_with_qa(s) for s in stories]
    script = build_script(stories, cards, date_str)
    scenes_dir = os.path.join(package_dir, "scenes")
    scene_paths, qa = render_scenes_qa(stories, cards, date_str, scenes_dir)
    cover_path = os.path.join(package_dir, "cover.jpg")
    with Image.open(scene_paths[0]) as cover:
        cover.convert("RGB").save(cover_path, "JPEG", quality=88)
    if voice_path is None:
        from .voice_generator import generate_voice
        voice_path = generate_voice(script, package_dir)
    # Soft ducked music bed + scene SFX (all reels), optional/never fatal.
    audio_info = {}
    try:
        from .reel_audio import dress_reel_audio
        scene_texts = [script] + [f"{c['headline']} {c['why']}" for c in cards]
        voice_path, audio_info = dress_reel_audio(
            voice_path, package_dir, scene_texts, seed=len(date_str))
    except Exception as exc:
        print("reel audio dressing skipped:", repr(exc))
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
        "selection": selection_info or {}, "qa": qa, "audio": audio_info,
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
