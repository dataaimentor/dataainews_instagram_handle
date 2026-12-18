# Data AI News — automated reel production

This repository produces source-grounded Data/AI/Cloud news content for
@dataainews (daily updates; separate from @dataaimentor, which teaches):
a daily carousel package (max 5 stories, Comment BRIEF caption) and
news reels with caption + cover. Instagram publishing is implemented
via Meta Graph API but gated OFF by default (`AUTO_PUBLISH` variable +
manual dry-run switch; see docs/GITHUB_CAROUSEL_ASSET_PUBLISHING.md).

## Daily carousel
- `generate-carousel.yml` (06:30 IST): RSS -> rank (72h freshness,
  history dedupe) -> render cover + story slides + watch + CTA ->
  commit `published/YYYY-MM-DD/` (idempotent).
- Docs: `docs/daily-carousel-README.md`. Tests: `python -m unittest discover -s tests`.

## Daily pipeline

1. Fetch and rank recent RSS stories.
2. Generate a short explainer script using an ordered Ollama model fallback chain: Qwen2.5-VL 3B, then Qwen2.5 3B.
3. Generate narration locally with Kokoro TTS.
4. Render six distinct 9:16 motion-graphic scenes with kinetic captions and branded diagrams.
5. Run deterministic FFmpeg/Pillow media QA independently, then try an ordered optional vision-review chain: Qwen2.5-VL 3B, then Qwen3-VL 2B.
6. Retry failed renders up to three times. If all attempts fail, stop and do not mark the reel approved.
7. Upload the approved reel package as a GitHub Actions artifact.
8. Create a GitHub issue notification on critical workflow failure.

## Model and cost design

- Script generation primary: `qwen2.5vl:3b`; fallback: `qwen2.5:3b`.
- Visual review chain: `qwen2.5vl:3b`, `qwen3-vl:2b`, `gemma3:4b`, `minicpm-v`, then `moondream:1.8b`.
- Models are open-weight and run locally through Ollama on the GitHub-hosted CPU runner; no external inference API is called.
- Script generation tries its configured text models in order. Vision review tries its configured models in order. If all vision models fail, deterministic media QA still runs and can approve technical integrity; the report explicitly marks `reference_style_approved=false`. A technical pass is not proof of reference-level editorial quality.
- Backup downloads are best-effort; a backup registry/model download outage does not prevent the primary model from running. If a backup is not present locally, it cannot serve as a fallback.
- Rendering: FFmpeg + Pillow. Narration: Kokoro TTS. Deterministic media QA remains active regardless of VLM availability.
- Model files are cached between workflow runs where GitHub Actions cache permits.

No OpenAI, Gemini, Kaggle, Colab, or paid inference key is required. The GitHub-hosted runner and cache are subject to GitHub's current quotas, policies and availability. Public repository runner usage is currently free under GitHub's published policy, but this is not a guarantee of three years of unchanged terms.

## AI presenter roadmap

The selected open-source lip-sync candidate is MuseTalk 1.5, subject to a policy-compliant GPU runtime. See [Presenter lip-sync integration plan](docs/PRESENTER_LIPSYNC.md). Google Colab managed runtimes are intentionally not used for unattended lip-sync generation because their published policy prohibits creating deepfakes. The original presenter video must remain private and must not be committed to this public repository. Until a permitted GPU worker is configured and tested, the existing graphics-only renderer remains the active path.

## Reference creative direction

The supplied reference is a 37.4-second presenter-led vertical explainer. Its visual grammar includes a fast hook, direct-to-camera presenter segments, technical illustrations, interface demonstrations, timed keyword captions, a practical takeaway and a CTA.

The current renderer implements the multi-scene motion-graphic structure, technical diagrams and captions. It does **not** fabricate presenter footage. To reproduce the reference's real-presenter sections, add an authorized reusable presenter clip/footage asset later.

## Quality gate

The local reviewer checks:
- 9:16 vertical aspect ratio
- 30–45 second duration
- audio presence
- at least six sampled frames across the entire reel
- meaningful visual changes throughout the reel
- all six scene image assets
- subtitle asset presence
- VLM critique of hook, scene variety, pacing, readability, narrative, factual grounding and CTA

The reviewer tries only the configured Qwen vision models in order. Model-family allowlists reject non-Qwen model tags. If all fail, deterministic media checks still decide technical integrity, and the report clearly records that semantic vision review was unavailable. Technical approval must not be confused with matching the presenter-led reference.

## Reliability policy

- One reel per daily run at 09:00 India Standard Time.
- Up to three render/review attempts; if still rejected, the run fails and no reel is approved.
- Critical workflow failures create a GitHub issue notification.
- Publishing is gated off by default; when enabled it uses IG_USER_ID/IG_ACCESS_TOKEN secrets (see publish.yml).
- Approved packages are stored as GitHub Actions artifacts for 30 days; failure diagnostics are retained for 14 days. Artifacts are not permanent archival storage.
- Model download, CPU inference, dependency installation and rendering must complete within the 90-minute job timeout.
- Free hosted compute, cache availability, upstream RSS feeds, Meta policies (when publishing is later enabled), and dependency/model changes remain external risks. No free-hosted system can guarantee three years of uninterrupted operation without any maintenance.

## Configuration

No API secrets are required for local model inference. The workflow downloads the primary and backup Ollama models (backup downloads are best-effort) and caches them.

## Local development

Install requirements, FFmpeg and DejaVu fonts, install Ollama, pull `qwen2.5vl:3b`, start `ollama serve`, then run:

```bash
ollama pull qwen2.5vl:3b
ollama pull moondream:1.8b
ollama pull qwen2.5:3b
python scripts/run_pipeline.py
```
