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

## Independent reel quality gate

Every rendered MP4 is checked by `src/review_agent.py` before it is treated as approved. The gate checks vertical dimensions, 25–50 second duration, audio presence, scene diversity and subtitle asset presence. Failed reels are moved to `archive/rejected/` with a `review.json` report rather than being treated as publish-ready.

For an additional multimodal AI critique of sampled frames, configure these GitHub Actions values:
- Repository secret `REVIEW_BASE_URL`: OpenAI-compatible chat-completions base URL
- Repository secret `REVIEW_API_KEY`: API key for that endpoint
- Repository variable `REVIEW_MODEL`: a vision-capable model identifier

The AI reviewer evaluates the hook, presenter/context, visual variety, pacing, readability, factual grounding, takeaway and CTA. The reviewer is independent from the script generator. Without the three review settings, only deterministic media checks run; the report says so.

**Current known quality gap:** the existing renderer still creates one poster-style scene with a zoom effect. The new reviewer should reject this rather than silently pass it. A multi-scene, presenter-led renderer is the next required production upgrade.
