# Data AI News — Instagram Reel Automation

An automated, source-grounded pipeline that turns Data, AI and Cloud news into vertical Instagram reels and stores each finished package in `archive/`.

## Pipeline

1. Fetch stories from configured RSS feeds.
2. Normalize, deduplicate and rank stories by topic and recency.
3. Generate a short explainer script with a configured open-weight LLM endpoint.
4. Generate narration with Kokoro TTS.
5. Render a 1080×1920 MP4 with captions and branded motion graphics using FFmpeg.
6. Archive the MP4, script, narration, captions, thumbnail and source metadata.

## Important execution note

GitHub-hosted Actions runners do not provide a guaranteed GPU. This project is designed to run its CPU-capable stages in Actions and can call an externally hosted, OpenAI-compatible LLM endpoint. For local model inference or heavier rendering, use a self-hosted runner. Never put API keys in source files; use GitHub Actions secrets.

## Editorial safeguards

- Preserve source URLs and publication dates.
- Do not invent quotes, statistics or product capabilities.
- Require source evidence for factual claims.
- Keep Instagram publishing disabled; review archived reels before posting.

## Repository layout

- `config/` — RSS sources, topics and brand settings
- `src/` — ingestion, ranking, script, TTS and rendering pipeline
- `templates/` — branded visual scenes
- `scripts/` — pipeline entry point
- `archive/` — generated reel packages, grouped by date
- `.github/workflows/` — scheduled workflow

## Status

Initial repository setup. See `.env.example` for configuration and `scripts/run_pipeline.py` for the pipeline entry point.