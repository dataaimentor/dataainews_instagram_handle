# Data AI News — Instagram Reel Automation

An automated, source-grounded pipeline for one Data, AI and Cloud news reel per day.

## Locked operating policy

- One reel per day, scheduled for 09:00 India Standard Time.
- Zero paid model/API budget is the target; no paid provider is assumed.
- Quality failures trigger up to three generation/review attempts with feedback. If still rejected, the workflow fails closed and does not publish.
- Critical failures are visible in the GitHub Actions run and step summary.
- Instagram publishing is disabled until the Meta integration is separately configured and tested.

## Current pipeline

1. Fetch and rank configured RSS sources.
2. Select exactly one top-ranked story.
3. Generate a source-grounded script (configured endpoint when available; deterministic fallback otherwise).
4. Generate narration with Kokoro TTS.
5. Render a 1080×1920 MP4 with captions using FFmpeg.
6. Run media checks and optional multimodal review.
7. On rejection, regenerate with review feedback up to three attempts.
8. Archive approved output or final rejection report.

## Reliability and limitations

- GitHub Actions is the scheduler and CPU execution environment; it does not provide guaranteed GPU inference.
- Free hosted notebook runtimes such as Colab are not used as unattended production workers.
- Free tiers, public runner policies, RSS feeds, model endpoints, Meta APIs, and account tokens can change. A three-year maintenance-free guarantee is not technically possible.
- The current renderer is still a single poster-style scene with a zoom effect. It is not yet equivalent to the supplied presenter-led, multi-scene reference video and must be upgraded before Instagram auto-publishing.
- Deterministic media checks are not an AI creative review. Each report identifies whether a vision model actually ran.
- Generated videos should move to object storage before long-term archives cause repository growth.

## Secrets and variables

Optional script model endpoint:
- Secret LLM_BASE_URL
- Secret LLM_API_KEY
- Variable LLM_MODEL

Optional vision reviewer endpoint:
- Secrets REVIEW_BASE_URL and REVIEW_API_KEY
- Variable REVIEW_MODEL

Never commit credentials. Instagram/Meta credentials are not read by this workflow.

## Publishing status

**Disabled.** No Meta API credentials are referenced, and no reel is posted automatically.
