# Data AI News daily carousel + roundup video

This feature branch adds a daily editorial format alongside the existing one-story reel workflow.

- Carousel: 10 JPEG slides, 1080x1350, rendered by Playwright.
- Video companion: vertical 1080x1920 H.264 MP4, assembled from story cards with FFmpeg.
- Caption: edition date, exactly four numbered headline-only lines, and exactly five technology hashtags.
- Source rule: select exactly 8 distinct RSS stories published within the preceding 48 hours; require source excerpts for summaries, bullets and any stated statistic; fail closed if fewer than 8 qualify.
- Daily schedule: 09:00 Asia/Kolkata (30 3 * * *).
- Release gate: scheduled runs publish only when repository variable AUTO_PUBLISH=true; workflow_dispatch has publish=false by default.
- Release: draft release, upload slide-01 through slide-10 in order, upload data-ai-news.mp4, use caption.txt as notes, then publish. Skip if the date tag already exists.

## Local open-model inference

The carousel editor now uses Ollama on the GitHub Actions runner; no Gemini or hosted inference key is needed. The balanced profile routes through Qwen3 4B, IBM Granite 3.3 2B and Phi-4-mini 3.8B. Manual dispatch can select expanded (Qwen3 8B, DeepSeek-R1 7B, Mistral-Nemo 12B) or research (SmolLM2 1.7B, OLMo 2 7B, Qwen2.5 7B, Mistral 7B) profiles. These checkpoints are published under Apache-2.0 or MIT terms; confirm each upstream model card and derivative base-model terms before redistributing weights. All model inference remains local.

Set repository variable AUTO_PUBLISH to false initially. Never commit API keys.

## Local setup
Install Python 3.12, FFmpeg, requirements and Playwright Chromium:

```bash
pip install -r requirements.txt
python -m playwright install --with-deps chromium
pytest -q
python src/pipeline.py
```

## Instagram integration
This workflow only creates a GitHub Release. Zapier/Meta publishing remains a separate integration and needs a test of asset URL accessibility and supported carousel/Reels actions before AUTO_PUBLISH is enabled.

## Current status
Generated and validated locally. The new workflow has not yet been executed in GitHub Actions.