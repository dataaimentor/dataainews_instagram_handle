from datetime import date

# Fixed Data AI News visual identity, based on the supplied carousel references.
BRAND_PALETTE = {
    "name": "data-ai-news-reference",
    "navy": "#11142F",
    "purple": "#5B16C9",
    "accent": "#F6E58D",
    "pinks": "#F8DCEB",
    "blue": "#DCE9FF",
    "yellow": "#FFF0B8",
    "panel": "#EEE8FF",
    "white": "#FFFFFF",
}
PALETTES = [BRAND_PALETTE]
LAYOUTS = ["diagram", "cards", "timeline", "dashboard", "editorial", "stacked", "split", "quote"]

def design_for_date(date_str):
    # Keep the same recognizable brand palette every day; rotate only the content layout.
    day = date.fromisoformat(date_str).toordinal()
    return {
        "palette": BRAND_PALETTE,
        "layout_cycle": LAYOUTS[day % len(LAYOUTS):] + LAYOUTS[:day % len(LAYOUTS)],
    }
