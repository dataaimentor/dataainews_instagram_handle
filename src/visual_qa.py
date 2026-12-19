"""Strict deterministic visual QA for @dataainews Reels.

Why this exists: the compacted-reel incident passed QA because QA
only checked DOM overflow/safe bounds. A fixed-height container
reported a healthy bottom edge while the visible content inside it
ended ~300px early, leaving a huge empty band in the feed window.
Overflow-clean is NOT publishable. Every frame must also prove, from
its actual screenshot pixels, that content fills the safe area.

Gate rules (1080x1920, safe area y 240..1440, x <= 940):
- exact frame size
- no ink in top IG-UI zone (y < 240) or right action rail (x > 940)
- first content ink starts by y=460 (no dead top gap)
- last content ink reaches y>=1240: empty bottom gap <= 200px
- fill ratio: content span / safe height >= 0.72
- ink coverage >= 1.5% of safe area (not a near-empty frame)
Any violation = loop back (scale/layout variant + re-render).
Exhausted variants = raise; a bad-looking Reel is NEVER published.
"""
from PIL import Image

W, H = 1080, 1920
SAFE_TOP, SAFE_BOTTOM, SAFE_RIGHT = 240, 1440, 940
MIN_CONTENT_BOTTOM = 1240          # empty bottom gap <= 200px
MAX_CONTENT_TOP = 460
MIN_FILL_RATIO = 0.72
MIN_INK_COVERAGE = 0.015
# footer strip excluded from content-fill measurement
CONTENT_BOTTOM_LIMIT = 1360


def analyze_frame(path):
    """Return list of violation strings ([] = publishable frame)."""
    try:
        img = Image.open(path).convert("RGB")
    except Exception as exc:
        return [f"unreadable frame: {exc}"]
    if img.size != (W, H):
        return [f"frame size {img.size} != {(W, H)}"]
    bg = img.getpixel((8, 8))
    px = img.load()
    def ink(x, y):
        r, g, b = px[x, y]
        return abs(r - bg[0]) + abs(g - bg[1]) + abs(b - bg[2]) > 60
    violations = []
    top_ink = sum(1 for y in range(0, SAFE_TOP, 4)
                  for x in range(0, W, 4) if ink(x, y))
    if top_ink > 20:
        violations.append(f"ink in top IG-UI zone ({top_ink} samples)")
    rail_ink = sum(1 for y in range(SAFE_TOP, SAFE_BOTTOM, 4)
                   for x in range(SAFE_RIGHT + 8, W, 4) if ink(x, y))
    if rail_ink > 20:
        violations.append(f"ink in right action rail ({rail_ink} samples)")
    rows = []
    ink_total = 0
    for y in range(SAFE_TOP, CONTENT_BOTTOM_LIMIT, 2):
        n = sum(1 for x in range(24, SAFE_RIGHT, 2) if ink(x, y))
        ink_total += n
        if n >= 8:  # >=~1.7% of row width: real content, not noise
            rows.append(y)
    if not rows:
        return violations + ["no content ink in safe area"]
    first, last = rows[0], rows[-1]
    if first > MAX_CONTENT_TOP:
        violations.append(f"dead top gap: content starts y={first}")
    if last < MIN_CONTENT_BOTTOM:
        violations.append(
            f"compacted layout: content ends y={last}, empty bottom "
            f"gap {SAFE_BOTTOM - last}px > {SAFE_BOTTOM - MIN_CONTENT_BOTTOM}px")
    fill = (last - first) / (SAFE_BOTTOM - SAFE_TOP)
    if fill < MIN_FILL_RATIO:
        violations.append(f"fill ratio {fill:.2f} < {MIN_FILL_RATIO}")
    coverage = ink_total / (((CONTENT_BOTTOM_LIMIT - SAFE_TOP) // 2)
                            * ((SAFE_RIGHT - 24) // 2))
    if coverage < MIN_INK_COVERAGE:
        violations.append(f"ink coverage {coverage:.3f} < {MIN_INK_COVERAGE}")
    return violations


def analyze_frames(paths):
    """{path: violations} for frames that fail; {} = all clean."""
    return {p: v for p in paths if (v := analyze_frame(p))}
