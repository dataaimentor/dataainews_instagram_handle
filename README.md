# Data AI News — automated reel production

This repository produces one source-grounded Data/AI/Cloud news reel per day. Instagram publishing is intentionally not connected yet.

## Daily pipeline

1. Fetch and rank recent RSS stories.
2. Generate a short explainer script using the local Qwen2.5-VL 3B model served by Ollama.
3. Generate narration locally with Kokoro TTS.
4. Render six distinct 9:16 motion-graphic scenes with kinetic captions and branded diagrams.
5. Run a second, independent Qwen2.5-VL visual review plus local FFmpeg/Pillow media checks.
6. Retry failed renders up to three times. If all attempts fail, stop and do not mark the reel approved.
7. Upload the approved reel package as a GitHub Actions artifact.
8. Create a GitHub issue notification on critical workflow failure.

## Model and cost design

- Model: `qwen2.5vl:3b` through Ollama.
- Model license: Apache 2.0 as listed by Ollama's model library.
- Inference: local CPU on the GitHub-hosted runner; no external inference API.
- Rendering: FFmpeg + Pillow.
- Narration: Kokoro TTS.
- Reviewer: same open-weight VLM, independently invoked after rendering, plus deterministic media QA.
- Model files are cached between workflow runs where GitHub Actions cache permits.

No OpenAI, Gemini, Kaggle, Colab, or paid inference key is required. The GitHub-hosted runner and cache are subject to GitHub's current quotas, policies and availability. Public repository runner usage is currently free under GitHub's published policy, but this is not a guarantee of three years of unchanged terms.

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

The reviewer fails closed if the model cannot be reached or returns an invalid review. No reel is treated as approved on a reviewer outage.

## Reliability policy

- One reel per daily run at 09:00 India Standard Time.
- Up to three render/review attempts; if still rejected, the run fails and no reel is approved.
- Critical workflow failures create a GitHub issue notification.
- No Instagram publishing or Meta credentials are used.
- Approved packages are stored as GitHub Actions artifacts for 30 days; failure diagnostics are retained for 14 days. Artifacts are not permanent archival storage.
- Model download, CPU inference, dependency installation and rendering must complete within the 90-minute job timeout.
- Free hosted compute, cache availability, upstream RSS feeds, Meta policies (when publishing is later enabled), and dependency/model changes remain external risks. No free-hosted system can guarantee three years of uninterrupted operation without any maintenance.

## Configuration

No API secrets are required for local model inference. The workflow downloads the public Ollama model and caches it.

## Local development

Install requirements, FFmpeg and DejaVu fonts, install Ollama, pull `qwen2.5vl:3b`, start `ollama serve`, then run:

```bash
ollama pull qwen2.5vl:3b
python scripts/run_pipeline.py
```
