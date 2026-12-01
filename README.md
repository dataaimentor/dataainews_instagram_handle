# Data AI News — automated reel production

This repository produces one source-grounded Data/AI/Cloud news reel per day. Instagram publishing is intentionally not connected yet.

## Daily pipeline

1. Fetch and rank recent RSS stories.
2. Generate a structured editorial plan with an ordered local Ollama model fallback chain. The plan contains three hook options, a selected hook, source-grounded narration, six ordered scenes, concise overlays, and a detailed AI video-generation prompt for every scene.
3. Validate the editorial JSON and reject incomplete scene plans or narration outside the configured word-count range.
4. Generate narration locally with Kokoro TTS.
5. Render six distinct 9:16 motion-graphic scenes using the selected hook and storyboard headlines/overlays.
6. Run deterministic FFmpeg/Pillow media QA independently, including a storyboard-prompt completeness check, then try an ordered optional vision-review chain.
7. Retry failed renders up to three times. If all attempts fail, stop and do not mark the reel approved.
8. Upload the approved reel, script, source record, captions, review and editorial plan (including scene-level video prompts) as a GitHub Actions artifact.
9. Create a GitHub issue notification on critical workflow failure.

## Editorial plan and AI video prompts

Each run writes `editorial_plan.json` alongside the reel. It includes the editorial angle, three hook options, selected hook, narration, six ordered scene briefs, per-scene visual descriptions, overlay text, evidence requirements, and standalone 9:16 video-generation prompts. These prompts are production assets for a compatible video model; this workflow does not currently call a third-party video-generation service. The current renderer remains graphics-based and uses the storyboard's hook/headlines/overlays. Real product interfaces must be supplied as verified source assets, never fabricated by a video model.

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

The reviewer tries the configured vision models in order. If all fail, deterministic media checks still decide technical integrity, and the report clearly records that semantic vision review was unavailable. Technical approval must not be confused with matching the presenter-led reference.

## Reliability policy

- One reel per daily run at 09:00 India Standard Time.
- Up to three render/review attempts; if still rejected, the run fails and no reel is approved.
- Critical workflow failures create a GitHub issue notification.
- No Instagram publishing or Meta credentials are used.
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
