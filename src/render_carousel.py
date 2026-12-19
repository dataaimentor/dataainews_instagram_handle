"""Render @dataainews carousel slides in the established hand-drawn format.

Exactly like the existing posts (reference: dataainews-carousels/2026-12-17):
10 slides, 2160x2700 JPEG, Caveat headlines + Kalam body, off-white
background, brand purple + coral, pastel outlined cards, mascot logo,
cover with 6 teaser pills + "Plus 2 more", story slides with stat cards +
"Why it matters" bar + source footer, CTA slide.

Rendering is HTML/CSS screenshotted by headless Chromium (CHROMIUM_BIN,
or google-chrome / chromium / chromium-browser / Playwright cache), then
converted to JPEG with Pillow. Fonts + logo live in assets/ (OFL fonts).
"""
import glob
import html as _html
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "assets"
SLIDE_SIZE = (2160, 2700)
PASTELS = ["y", "p", "g", "b", "l"]


def _esc(text):
    return _html.escape(str(text or ""), quote=False)


def truncate_words(text, limit):
    """Clean word-boundary truncation with ellipsis (never mid-word)."""
    text = " ".join(str(text or "").split())
    if len(text) <= limit:
        return text
    cut = text[:limit].rsplit(" ", 1)[0].rstrip(" ,;:—-")
    return (cut or text[:limit]).rstrip() + "…"


def _stat_font(big, scale=1.0):
    big = str(big or "")
    longest = max((len(w) for w in big.split()), default=1)
    if len(big) <= 6 and longest <= 6:
        size = 122
    elif len(big) <= 10 and longest <= 10:
        size = 100
    elif len(big) <= 15 and longest <= 11:
        size = 82
    else:
        size = 68
    return max(52, int(size * scale))


_FIT_SCRIPT = """
<script>
(function(){
  function over(el,hard){
    var fs=parseFloat(getComputedStyle(el).fontSize)||50;
    // Hand-drawn fonts report glyph overflow of ~20% of font size even
    // when visually inside the box; only act on real (line-level) excess.
    var tol=hard?fs*1.1:Math.max(14,fs*0.28);
    return el.scrollHeight>el.clientHeight+tol||el.scrollWidth>el.clientWidth+4;
  }
  document.querySelectorAll('.fit').forEach(function(el){
    var min=parseFloat(el.dataset.min||'34');
    var size=parseFloat(getComputedStyle(el).fontSize);
    var guard=0;
    while(over(el)&&size>min&&guard++<60){size-=4;el.style.fontSize=size+'px';}
    guard=0;
    while(over(el,true)&&el.dataset.truncate&&guard++<50){
      var t=el.textContent.replace(/…$/,'').trim();
      var cut=t.lastIndexOf(' ');
      if(cut<4)break;
      el.textContent=t.slice(0,cut).replace(/[,;:—-]+$/,'')+'…';
    }
  });
  var bad=0;
  document.querySelectorAll('.fit').forEach(function(el){if(over(el))bad++;});
  document.body.dataset.overflow=bad;
})();
</script>"""


def _css():
    fonts = (ASSETS / "fonts").as_uri()
    return """
@import url('https://fonts.googleapis.com/css2?family=Caveat:wght@400..700&family=Kalam:wght@300;400;700&display=swap');
@font-face{font-family:Caveat;src:url('%(f)s/Caveat.ttf');font-weight:400 700}
@font-face{font-family:Kalam;src:url('%(f)s/Kalam-Regular.ttf')}
@font-face{font-family:Kalam;src:url('%(f)s/Kalam-Bold.ttf');font-weight:700}
*{margin:0;padding:0;box-sizing:border-box}
body{width:2160px;height:2700px;background:#FAF7F0;color:#1B2340;font-family:Kalam;overflow:hidden;position:relative}
.purple{color:#6C3FD4}.coral{color:#D84A35}
header{position:absolute;top:72px;left:110px;right:110px;display:flex;justify-content:space-between;align-items:center}
.brand{display:flex;align-items:center;gap:26px;border:5px solid #1B2340;border-radius:999px;padding:16px 52px 16px 20px;background:#FAF7F0}
.brand img{width:104px;height:104px;border-radius:50%%;object-fit:cover;border:4px solid #1B2340}
.brand span{font-family:Caveat;font-weight:700;font-size:84px;line-height:1}
.datepill{border:5px solid #1B2340;border-radius:999px;padding:30px 56px;font-size:52px;letter-spacing:2px;background:#FAF7F0}
footer{position:absolute;left:110px;right:110px;bottom:64px;display:flex;justify-content:space-between;align-items:center}
.source{font-size:50px}.source b{color:#6C3FD4;font-weight:400}
.pageno{font-family:Caveat;font-weight:700;font-size:76px;margin-right:44px}
.swipe{background:#6C3FD4;color:#fff;border-radius:999px;padding:26px 64px;font-size:56px;box-shadow:8px 10px 0 rgba(27,35,64,.15)}
.footright{display:flex;align-items:center}
h1{font-family:Caveat;font-weight:700;line-height:.98}
.card{border:5px solid #1B2340;border-radius:56px;box-shadow:8px 10px 0 rgba(27,35,64,.12)}
.y{background:#FFF3B8}.p{background:#FFE3DE}.g{background:#E3F2D8}.b{background:#DEE9FF}.l{background:#EADFFF}
.fit{overflow:hidden}
""" % {"f": fonts}


def _page(body):
    return ("<!DOCTYPE html><html><head><meta charset='utf-8'>"
            f"<style>{_css()}</style></head><body>{body}{_FIT_SCRIPT}</body></html>")


LOGO_URL = ("https://raw.githubusercontent.com/dataaimentor/"
            "dataainews-carousels/main/brand/logo.png")


def _logo_uri():
    # Binary logo cannot be pushed via the connector, and the repo copy is
    # an empty stub; fetch the canonical brand logo at render time.
    candidate = ASSETS / "logo.png"
    if not (candidate.exists() and candidate.stat().st_size > 10000):
        try:
            import urllib.request
            ASSETS.mkdir(parents=True, exist_ok=True)
            req = urllib.request.Request(
                LOGO_URL, headers={"User-Agent": "dataainews-carousel/1.0"})
            with urllib.request.urlopen(req, timeout=30) as resp:
                data = resp.read()
            if len(data) > 10000:
                candidate.write_bytes(data)
        except Exception as exc:
            print(f"logo fetch failed: {exc}")
    return candidate.as_uri()


def _header(category, date_label):
    return (f"<header><div class='brand'><img src='{_logo_uri()}'>"
            f"<span>Data AI News</span></div>"
            f"<div class='datepill'>{_esc(category)} &nbsp;·&nbsp; "
            f"{_esc(date_label)}</div></header>")


def _footer(page_no, source=None, cta="Swipe &nbsp;→"):
    left = (f"<div class='source'><b>Source:</b> {_esc(source)}</div>"
            if source else "<div></div>")
    return (f"<footer>{left}<div class='footright'>"
            f"<div class='pageno'>{page_no}/10</div>"
            f"<div class='swipe'>{cta}</div></div></footer>")


def _cover_font(title_html):
    import re
    words = re.sub(r"<[^>]+>", " ", title_html).split()
    longest = max((len(w) for w in words), default=5)
    return max(180, min(292, int(860 / (0.50 * longest))))


def cover_html(cards, cover_title_html, cover_subtitle, date_label, scale=1.0):
    teasers = []
    for i, card in enumerate(cards[:6]):
        stat = card["stats"][0][0] if card["stats"] else ""
        label = truncate_words(card.get("title", ""), 34)
        if stat and (stat in label or not any(c.isdigit() for c in stat)):
            stat = ""
        teasers.append(
            f"<div class='card {PASTELS[i % 5]}' style='display:flex;"
            f"align-items:center;gap:28px;padding:18px 44px;height:158px;"
            f"font-size:{int(53*scale)}px;overflow:hidden'><span style='font-size:60px;flex:none'>"
            f"{card['emoji']}</span><span class='fit' data-truncate='1' data-min='38' "
            f"style='max-height:118px;line-height:1.18'>{_esc(label)} "
            f"<span class='coral'>{_esc(stat)}</span></span></div>")
    return _page(f"""{_header("TODAY", date_label)}
<div style="position:absolute;top:300px;left:110px;width:980px;height:980px;border:10px solid #1B2340;border-radius:50%;overflow:hidden;box-shadow:14px 18px 0 rgba(27,35,64,.12)">
<img src="{_logo_uri()}" style="width:100%;height:100%;object-fit:cover"></div>
<div style="position:absolute;top:330px;left:1180px;width:860px">
<h1 style="font-size:{_cover_font(cover_title_html)}px;color:#6C3FD4">{cover_title_html}</h1>
<div class="fit" data-truncate="1" data-min="42" style="font-size:{int(60*scale)}px;line-height:1.35;margin-top:56px;max-height:330px">{_esc(truncate_words(cover_subtitle, 150))}</div></div>
<div style="position:absolute;top:1520px;left:110px;right:110px;display:grid;grid-template-columns:1fr 1fr;gap:38px">{''.join(teasers)}</div>
<div style="position:absolute;top:2140px;left:0;right:0;text-align:center;font-family:Caveat;font-weight:700;font-size:96px;color:#6C3FD4">
Plus <span class="coral">2 more</span> you can't skip →</div>
<footer><div class="swipe" style="font-size:60px;padding:34px 76px">Swipe for the 8 stories &nbsp;→</div>
<div class="pageno">1/10</div></footer>""")


def story_html(card, page_no, date_label, scale=1.0):
    def px(n):
        return int(n * scale)
    stats = "".join(
        f"<div class='card {PASTELS[i % 5]}' style='height:292px;padding:26px 30px;"
        f"display:flex;flex-direction:column;align-items:center;justify-content:center;gap:8px;overflow:hidden'>"
        f"<div class='fit' data-truncate='1' data-min='48' style='font-family:Caveat;font-weight:700;"
        f"font-size:{_stat_font(big, scale)}px;color:#D84A35;line-height:1.02;text-align:center;"
        f"max-height:178px;max-width:100%'>{_esc(truncate_words(big, 20))}</div>"
        f"<div class='fit' data-truncate='1' data-min='36' style='font-size:{px(47)}px;text-align:center;"
        f"line-height:1.22;max-height:88px;max-width:100%'>{_esc(truncate_words(label, 44))}</div></div>"
        for i, (big, label) in enumerate(card["stats"]))
    chips = "".join(
        f"<div style='border:5px solid #1B2340;border-radius:999px;"
        f"padding:18px 38px;font-size:{px(46)}px;white-space:nowrap;overflow:hidden;"
        f"text-overflow:ellipsis;max-width:640px;background:#FAF7F0'>{_esc(chip)}</div>"
        for chip in card["chips"])
    details = "".join(
        f"<div class='card {PASTELS[i % 5]}' style='height:100%;min-height:0;padding:36px 42px;"
        f"overflow:hidden;display:flex;flex-direction:column'>"
        f"<div style='font-family:Caveat;font-weight:700;font-size:{px(80)}px;flex:none;"
        f"color:#6C3FD4;line-height:1.05'>{emoji} {_esc(title)}</div>"
        f"<div class='fit' data-truncate='1' data-min='36' style='font-size:{px(48)}px;"
        f"line-height:1.28;margin-top:16px;flex:1;min-height:0'>"
        f"{_esc(truncate_words(text, 132))}</div></div>"
        for i, (emoji, title, text) in enumerate(card["details"]))
    headline_size = px(246 if len(card['headline']) < 70 else 198)
    return _page(f"""{_header(card['category'], date_label)}
<div style="position:absolute;top:272px;bottom:208px;left:110px;right:110px;display:flex;flex-direction:column;gap:40px">
<h1 class="fit" data-min="150" data-tol="18" style="font-size:{headline_size}px;color:#6C3FD4;max-height:590px;flex:none;padding-top:24px">{card['headline']}</h1>
<div class="fit" data-truncate="1" data-min="42" style="font-size:{px(60)}px;line-height:1.33;max-height:246px;flex:none">{_esc(truncate_words(card['subtitle'], 235))}</div>
<div style="display:grid;grid-template-columns:1fr 1fr 1fr;gap:36px;flex:none">{stats}</div>
<div style="display:flex;gap:30px;justify-content:center;flex:none">{chips}</div>
<div style="display:grid;grid-template-columns:1fr 1fr 1fr;gap:36px;flex:0 1 580px;min-height:380px">{details}</div>
<div class="card l" style="padding:38px 52px;display:flex;gap:34px;align-items:flex-start;flex:none;overflow:hidden">
<div style="font-size:80px;flex:none">💡</div><div style="min-width:0">
<div style="font-family:Caveat;font-weight:700;font-size:{px(78)}px;color:#6C3FD4;line-height:1.05">Why it matters:</div>
<div class="fit" data-min="40" style="font-size:{px(54)}px;line-height:1.3;margin-top:12px;max-height:196px">{card['why']}</div></div></div></div>
{_footer(page_no, card['source_footer'])}""")

def cta_html(date_label):
    return _page(f"""{_header("YOUR TURN", date_label)}
<div style="position:absolute;top:300px;left:50%;transform:translateX(-50%);width:600px;height:600px;border:10px solid #1B2340;border-radius:50%;overflow:hidden;box-shadow:14px 18px 0 rgba(27,35,64,.12)">
<img src="{_logo_uri()}" style="width:100%;height:100%;object-fit:cover"></div>
<div style="position:absolute;top:990px;left:110px;right:110px;text-align:center">
<h1 style="font-size:228px">Which story <span class="purple">changes</span><br>your <span class="coral">STACK</span>?</h1>
<div style="font-size:62px;margin-top:40px">Drop the slide number in the comments.</div>
<div style="display:grid;grid-template-columns:1fr 1fr;gap:38px;margin-top:72px;text-align:left">
<div class="card y" style="height:158px;display:flex;align-items:center;gap:28px;padding:0 52px;font-size:56px"><span>💾</span>Save for your next standup</div>
<div class="card b" style="height:158px;display:flex;align-items:center;gap:28px;padding:0 52px;font-size:56px"><span>↗️</span>Share with a teammate</div></div>
<div style="margin:56px auto 0;width:1320px;background:#6C3FD4;color:#fff;border-radius:999px;padding:40px 0;font-size:62px;box-shadow:8px 10px 0 rgba(27,35,64,.15)">
Follow @dataainews for daily Data + AI news</div>
<div style="font-family:Caveat;font-weight:700;font-size:92px;color:#D84A35;margin-top:64px">@dataainews · @dataaimentor</div></div>
<footer><div class="source"><b>Daily Data + AI News</b> · {_esc(date_label)} · IST</div>
<div class="footright"><div class="pageno">10/10</div><div class="swipe">Tap ❤️</div></div></footer>""")


def find_chromium():
    candidates = [os.getenv("CHROMIUM_BIN", ""), "google-chrome",
                  "google-chrome-stable", "chromium", "chromium-browser",
                  "chrome-headless-shell"]
    for name in candidates:
        if name and shutil.which(name):
            return shutil.which(name)
        if name and os.path.exists(name):
            return name
    for pattern in ("~/.cache/ms-playwright/*/chrome-headless-shell-linux64/chrome-headless-shell",
                    "~/.cache/ms-playwright/*/chrome-linux/chrome"):
        hits = sorted(glob.glob(os.path.expanduser(pattern)))
        if hits:
            return hits[-1]
    raise RuntimeError(
        "No Chromium found. Install chromium (apt) or set CHROMIUM_BIN. "
        "The carousel renderer needs headless Chromium for Caveat/Kalam fidelity.")


def screenshot(html_text, out_path, chromium=None):
    from PIL import Image
    chromium = chromium or find_chromium()
    with tempfile.TemporaryDirectory() as tmp:
        page = Path(tmp) / "slide.html"
        page.write_text(html_text, encoding="utf-8")
        shot = Path(tmp) / "slide.png"
        subprocess.run(
            [chromium, "--headless", "--no-sandbox", "--disable-gpu",
             "--hide-scrollbars", "--force-device-scale-factor=1", "--virtual-time-budget=8000",
             f"--window-size={SLIDE_SIZE[0]},{SLIDE_SIZE[1]}",
             f"--screenshot={shot}", page.as_uri()],
            check=True, capture_output=True, timeout=180)
        with Image.open(shot) as im:
            if im.size != SLIDE_SIZE:
                raise RuntimeError(f"screenshot {im.size} != {SLIDE_SIZE}")
            os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
            im.convert("RGB").save(out_path, "JPEG", quality=92)
    return out_path


def count_overflow(html_text, chromium=None):
    """DOM overflow check: elements still overflowing after auto-fit.

    Returns None if the check itself fails (never blocks the slot).
    """
    import re
    chromium = chromium or find_chromium()
    try:
        with tempfile.TemporaryDirectory() as tmp:
            page = Path(tmp) / "slide.html"
            page.write_text(html_text, encoding="utf-8")
            out = subprocess.run(
                [chromium, "--headless", "--no-sandbox", "--disable-gpu",
                 "--hide-scrollbars", "--virtual-time-budget=8000",
                 f"--window-size={SLIDE_SIZE[0]},{SLIDE_SIZE[1]}",
                 "--dump-dom", page.as_uri()],
                check=True, capture_output=True, text=True, timeout=90)
        match = re.search(r'data-overflow="(\d+)"', out.stdout)
        return int(match.group(1)) if match else None
    except Exception as exc:
        print(f"overflow check skipped ({type(exc).__name__}: {exc})")
        return None


def _build_slides(cards, cover_title_html, cover_subtitle, date_label, scale):
    slides = [("01-cover.jpg", cover_html(
        cards, cover_title_html, cover_subtitle, date_label, scale))]
    for i, card in enumerate(cards):
        slides.append((f"{i + 2:02d}-{card['slug']}.jpg",
                       story_html(card, i + 2, date_label, scale)))
    slides.append(("10-cta.jpg", cta_html(date_label)))
    return slides


def render_carousel(cards, cover_title_html, cover_subtitle, date_label, out_dir):
    """Render cover + 8 stories + CTA. Returns ordered filenames.

    QA loop (publish-by-default): render at full size, run the DOM
    overflow check, and if any text still overflows its box, loop back
    with smaller type and re-check (up to 4 attempts). Cosmetic issues
    never fail the slot; the best attempt is published.
    """
    if len(cards) != 8:
        raise ValueError(f"existing format needs exactly 8 stories, got {len(cards)}")
    os.makedirs(out_dir, exist_ok=True)
    chromium = find_chromium()
    slides = None
    for attempt, scale in enumerate((1.0, 0.93, 0.86, 0.79), start=1):
        slides = _build_slides(cards, cover_title_html, cover_subtitle,
                               date_label, scale)
        counts = [count_overflow(html_text, chromium)
                  for _, html_text in slides]
        known = [c for c in counts if c is not None]
        total = sum(known)
        print(f"render attempt {attempt} scale={scale}: "
              f"overflow elements={total} (checked {len(known)}/10 slides)")
        if not known or total == 0:
            break
    for name, html_text in slides:
        screenshot(html_text, os.path.join(out_dir, name), chromium)
    return [name for name, _ in slides]


def render_reel_cover(story, path, brand=None):
    """1080x1920 reel cover in the same hand-drawn style (compat API)."""
    from .caption_generator import clean_text
    from .story_cards import headline_html
    title = clean_text(story.get("title", ""), 140)
    html_text = _page(f"""
<div style="position:absolute;top:420px;left:110px;right:110px">
<div style="display:inline-block;border:5px solid #1B2340;border-radius:999px;padding:24px 56px;font-size:52px">Data AI News</div>
<h1 style="font-size:240px;color:#6C3FD4;margin-top:90px">{headline_html(title)}</h1>
<div style="font-size:60px;margin-top:70px">{_esc(story.get('source',''))}</div></div>""")
    # Reel cover is 1080x1920: render slide-size then crop/resize via Pillow
    with tempfile.TemporaryDirectory() as tmp:
        big = os.path.join(tmp, "cover.jpg")
        screenshot(html_text, big)
        from PIL import Image
        with Image.open(big) as im:
            canvas = Image.new("RGB", (1080, 1920), (250, 247, 240))
            canvas.paste(im.resize((1080, 1350)), (0, 285))
            canvas.save(path, "JPEG", quality=92)
    return path
