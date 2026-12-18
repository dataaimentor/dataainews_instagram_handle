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
h1{font-family:Caveat;font-weight:700;line-height:.92}
.card{border:5px solid #1B2340;border-radius:56px;box-shadow:8px 10px 0 rgba(27,35,64,.12)}
.y{background:#FFF3B8}.p{background:#FFE3DE}.g{background:#E3F2D8}.b{background:#DEE9FF}.l{background:#EADFFF}
""" % {"f": fonts}


def _page(body):
    return ("<!DOCTYPE html><html><head><meta charset='utf-8'>"
            f"<style>{_css()}</style></head><body>{body}</body></html>")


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


def cover_html(cards, cover_title_html, cover_subtitle, date_label):
    teasers = []
    for i, card in enumerate(cards[:6]):
        stat = card["stats"][0][0] if card["stats"] else ""
        label = " ".join(card.get("title", "").split()[:4])
        if stat and (stat in label or not any(c.isdigit() for c in stat)):
            stat = ""
        teasers.append(
            f"<div class='card {PASTELS[i % 5]}' style='display:flex;"
            f"align-items:center;gap:28px;padding:0 48px;height:158px;"
            f"font-size:53px;overflow:hidden'><span style='font-size:64px'>"
            f"{card['emoji']}</span><span>{_esc(label)} "
            f"<span class='coral'>{_esc(stat)}</span></span></div>")
    return _page(f"""{_header("TODAY", date_label)}
<div style="position:absolute;top:300px;left:110px;width:980px;height:980px;border:10px solid #1B2340;border-radius:50%;overflow:hidden;box-shadow:14px 18px 0 rgba(27,35,64,.12)">
<img src="{_logo_uri()}" style="width:100%;height:100%;object-fit:cover"></div>
<div style="position:absolute;top:330px;left:1180px;width:860px">
<h1 style="font-size:{_cover_font(cover_title_html)}px;color:#6C3FD4">{cover_title_html}</h1>
<div style="font-size:60px;line-height:1.35;margin-top:56px">{_esc(cover_subtitle)}</div></div>
<div style="position:absolute;top:1520px;left:110px;right:110px;display:grid;grid-template-columns:1fr 1fr;gap:38px">{''.join(teasers)}</div>
<div style="position:absolute;top:2140px;left:0;right:0;text-align:center;font-family:Caveat;font-weight:700;font-size:96px;color:#6C3FD4">
Plus <span class="coral">2 more</span> you can't skip →</div>
<footer><div class="swipe" style="font-size:60px;padding:34px 76px">Swipe for the 8 stories &nbsp;→</div>
<div class="pageno">1/10</div></footer>""")


def story_html(card, page_no, date_label):
    stats = "".join(
        f"<div class='card {PASTELS[i % 5]}' style='height:300px;display:flex;"
        f"flex-direction:column;align-items:center;justify-content:center;gap:10px'>"
        f"<div style='font-family:Caveat;font-weight:700;font-size:118px;"
        f"color:#D84A35;line-height:1'>{_esc(big)}</div>"
        f"<div style='font-size:48px;text-align:center;padding:0 30px;"
        f"line-height:1.25'>{_esc(label)}</div></div>"
        for i, (big, label) in enumerate(card["stats"]))
    chips = "".join(
        f"<div style='border:5px solid #1B2340;border-radius:999px;"
        f"padding:20px 40px;font-size:48px;white-space:nowrap;"
        f"background:#FAF7F0'>{_esc(chip)}</div>" for chip in card["chips"])
    details = "".join(
        f"<div class='card {PASTELS[i % 5]}' style='height:440px;padding:40px 44px;overflow:hidden'>"
        f"<div style='font-family:Caveat;font-weight:700;font-size:84px;"
        f"color:#6C3FD4;line-height:1'>{emoji} {_esc(title)}</div>"
        f"<div style='font-size:50px;line-height:1.3;margin-top:20px'>"
        f"{_esc(text)}</div></div>"
        for i, (emoji, title, text) in enumerate(card["details"]))
    return _page(f"""{_header(card['category'], date_label)}
<div style="position:absolute;top:280px;left:110px;right:110px">
<h1 style="font-size:{252 if len(card['headline']) < 70 else 205}px;color:#6C3FD4">{card['headline']}</h1>
<div style="font-size:62px;line-height:1.35;margin-top:44px">{_esc(card['subtitle'])}</div>
<div style="display:grid;grid-template-columns:1fr 1fr 1fr;gap:36px;margin-top:64px">{stats}</div>
<div style="display:flex;gap:32px;justify-content:center;margin-top:52px">{chips}</div>
<div style="display:grid;grid-template-columns:1fr 1fr 1fr;gap:36px;margin-top:52px">{details}</div></div>
<div class="card l" style="position:absolute;left:110px;right:110px;bottom:230px;padding:44px 56px;display:flex;gap:36px;align-items:flex-start">
<div style="font-size:84px">💡</div><div>
<div style="font-family:Caveat;font-weight:700;font-size:80px;color:#6C3FD4;line-height:1">Why it matters:</div>
<div style="font-size:56px;line-height:1.32;margin-top:14px">{card['why']}</div></div></div>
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
             "--hide-scrollbars", "--force-device-scale-factor=1",
             f"--window-size={SLIDE_SIZE[0]},{SLIDE_SIZE[1]}",
             f"--screenshot={shot}", page.as_uri()],
            check=True, capture_output=True, timeout=180)
        with Image.open(shot) as im:
            if im.size != SLIDE_SIZE:
                raise RuntimeError(f"screenshot {im.size} != {SLIDE_SIZE}")
            os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
            im.convert("RGB").save(out_path, "JPEG", quality=92)
    return out_path


def render_carousel(cards, cover_title_html, cover_subtitle, date_label, out_dir):
    """Render cover + 8 stories + CTA. Returns ordered filenames."""
    if len(cards) != 8:
        raise ValueError(f"existing format needs exactly 8 stories, got {len(cards)}")
    os.makedirs(out_dir, exist_ok=True)
    chromium = find_chromium()
    slides = [("01-cover.jpg",
               cover_html(cards, cover_title_html, cover_subtitle, date_label))]
    for i, card in enumerate(cards):
        slides.append((f"{i + 2:02d}-{card['slug']}.jpg",
                       story_html(card, i + 2, date_label)))
    slides.append(("10-cta.jpg", cta_html(date_label)))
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
