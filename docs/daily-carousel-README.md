# Daily Data AI News Carousel — How It Works

@dataainews gives daily Data + AI updates (separate from
@dataaimentor, which teaches). The carousel is the save/share format;
the reel is the discovery format.

## Pipeline

1. **Fetch** — primary-source RSS feeds in `config/sources.yaml`
   (OpenAI, DeepMind, Databricks, Snowflake, NVIDIA, GitHub,
   Hugging Face, AWS, Azure, arXiv cs.DB/cs.AI, …). Each feed fails
   gracefully on its own.
2. **Rank** — keyword/topic relevance + recency. Stories older than
   72h (known date) are excluded; links in `state/history.json`
   never repeat.
3. **Select** — max 5 stories. Fewer fresh stories = fewer slides.
   Never pad with stale or fabricated stories; zero stories = no
   package that day, with a loud warning.
4. **Render** — cover + one slide per story
   (WHAT HAPPENED / WHY IT MATTERS / WHAT TO DO, from source
   title+summary only) + "what to watch" + CTA slide.
   1080x1350 JPEG, brand colors from `config/brand.yaml`.
5. **Package** — `published/YYYY-MM-DD/` (IST) with slides,
   `caption.md`, `sources.md` (full URLs + dates), `manifest.json`.
   Validated before commit (dimensions, caption rules, sources).
6. **Commit** — `generate-carousel.yml` runs 06:30 IST daily,
   idempotent (skips if today's package exists), commits package +
   updated `state/history.json`.
7. **Publish (gated)** — `publish.yml` 18:30 IST slot; OFF unless
   `AUTO_PUBLISH=true` (and manual `dry_run=false`). See
   `GITHUB_CAROUSEL_ASSET_PUBLISHING.md`.

## Caption rules

- **First line:** `📘 Comment BRIEF and I'll DM you today's source
  links + 1-line takeaways` — visible without expanding.
- Numbered story list, one binary debate question, save/share ask.
- **Follow @dataainews** — never funnel to @dataaimentor.
- Full source URLs with dates, hashtags last, ≤2200 chars.

## Run locally

```bash
pip install feedparser requests PyYAML Pillow
python scripts/generate_carousel.py            # live RSS, today IST
python scripts/generate_carousel.py --fixture stories.json --date 2026-12-18
python -m unittest discover -s tests -v
```

## Model policy

Carousel generation is deterministic (no LLM). Reel narration/review
uses local Qwen-only models via Ollama — unchanged.
