# Data AI News — automated reel production

This repository produces one source-grounded Data/AI/Cloud news reel per day. Instagram publishing is intentionally not connected yet.

## Daily pipeline

1. Fetch and rank recent RSS stories.
2. Generate a 75–95-word explainer script using the configured text-model endpoint.
3. Generate narration locally with Kokoro TTS.
4. Render six distinct 9:16 motion-graphic scenes with kinetic captions and a branded visual system.
5. Run independent local media QA over the complete video.
6. Retry rendering up to three times if quality checks fail. If all attempts fail, stop and do not mark the reel approved.
7. Upload the approved reel package as a GitHub Actions artifact.

## Reference creative direction

The supplied reference is a 37.4-second presenter-led vertical explainer. Its visual grammar includes a fast hook, direct-to-camera presenter segments, technical illustrations, interface demonstrations, timed keyword captions, a practical takeaway and a CTA.

The current renderer implements the multi-scene motion-graphic structure, technical diagrams and captions. It does **not** fabricate presenter footage. To reproduce the reference's real-presenter sections, add an authorized reusable presenter clip/footage asset later.

## Zero-paid-API default

- FFmpeg + Pillow for rendering.
- Kokoro TTS for local narration.
- Local deterministic media QA; no reviewer API key required.
- GitHub Actions on a public repository for scheduled orchestration.

Text script generation still uses `LLM_BASE_URL`, `LLM_API_KEY` and `LLM_MODEL` when configured. If no text-model endpoint is configured, the script generator uses its safe fallback. The quality gate does not treat that fallback as evidence of editorial quality.

## Quality gate

The local reviewer checks:
- 9:16 vertical aspect ratio
- 30–45 second duration
- audio presence
- at least six sampled frames
- meaningful visual changes throughout the full reel
- all six scene image assets
- subtitle asset presence

This is computer-vision/media QA, not a semantic vision-language-model review. An optional OpenAI-compatible multimodal endpoint can add semantic critique, but it is disabled by default to preserve the zero-paid-API policy.

## Reliability and limits

- One story/reel per scheduled run.
- Up to three render/review attempts; if still rejected, the run fails closed and no reel is marked approved.
- No Instagram publishing or Meta credentials are used.
- GitHub Actions artifacts currently retain approved reel packages for 30 days. They are not permanent archival storage.
- Free GitHub-hosted runner availability, quotas, dependency changes, upstream RSS feeds and model endpoint availability are outside this repository's control. No free-hosted system can guarantee three years of uninterrupted operation without any maintenance.

## Configuration

Optional GitHub Actions secrets:
- `LLM_BASE_URL`
- `LLM_API_KEY`

Optional repository variable:
- `LLM_MODEL`

The scheduled workflow runs daily at 09:00 India Standard Time.

## Local development

Install requirements, FFmpeg and the DejaVu fonts, then run:

```bash
python scripts/run_pipeline.py
```
