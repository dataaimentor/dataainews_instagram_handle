# Data AI News — Agentic Newsroom (@dataainews)

A daily, source-grounded technology-news newsroom that discovers current Data/AI developments, independently reviews evidence, writes a short explainer, produces a branded vertical reel and gates publication on editorial and media QA.

## Multi-agent newsroom

| Agent | Responsibility |
|---|---|
| News Scout | Clusters RSS coverage, finds timely developments and shortlists candidates |
| Source Verifier | Fetches bounded public article excerpts and checks source diversity, evidence quality, recency and uncertainty |
| Fact Checker | Challenges every factual claim against the supplied evidence |
| Editorial Strategist | Selects the angle and audience takeaway for Data/AI builders |
| Hook Specialist | Creates and scores distinct, non-clickbait openings |
| Scriptwriter | Produces a 35–45 second source-grounded narration |
| Storyboard Director | Designs six distinct vertical scene beats |
| Editorial QA | Independently rejects weak, repetitive or unsupported packages |
| Voice & Video Producer | Kokoro narration + existing Pillow/FFmpeg motion-graphic renderer |
| Media QA | Existing deterministic media checks plus optional local vision-model critique |
| Supervisor | Enforces stage order, evidence hand-offs, retries and fail-closed publishing |

The system reuses the existing `src/reel_renderer.py`, `src/voice_generator.py` and `src/review_agent.py`; it adds an explicit newsroom orchestration layer rather than replacing working media production code.

## Open-source model and license policy

All agent inference runs locally through Ollama on the GitHub Actions runner. The selected Qwen3 and Qwen3-VL checkpoints are published under Apache-2.0. No OpenAI, Gemini, Claude, Llama, Gemma, hosted inference or paid model API calls are used.

- Text agent chain: `qwen3:4b` → `qwen3:8b`
- Optional visual critique: `qwen3-vl:2b` → `qwen3-vl:4b`
- Narration: Kokoro TTS locally
- Rendering and deterministic QA: Pillow + FFmpeg

Model license references: [Qwen3-4B (Apache-2.0)](https://huggingface.co/Qwen/Qwen3-4B), [Qwen3-VL-2B-Instruct (Apache-2.0)](https://huggingface.co/Qwen/Qwen3-VL-2B-Instruct), and [Kokoro-82M TTS (Apache-2.0)](https://huggingface.co/hexgrad/Kokoro-82M). GitHub-hosted CPU execution can be slow and has quota/runtime limits.

## Daily operation

`.github/workflows/generate-reels.yml` runs daily at 09:00 India time (03:30 UTC), and can also be started manually.

1. Read configured RSS feeds, normalize publication dates, enforce a seven-day freshness window and rank candidates. Fetch up to six public article excerpts for research; RSS summaries remain the fallback.
2. Run the specialist agents in sequence, retaining structured JSON outputs and model trace.
3. Fail closed if source verification, fact-checking or editorial QA rejects the package.
4. Generate Kokoro narration and render a 9:16 reel using the existing six-scene renderer.
5. Run deterministic and optional vision-based media QA; retry up to three times.
6. Create a public GitHub Release asset for the approved video and upload a full newsroom artifact.
7. Publish to Instagram only when the explicit publishing switch and both Meta credentials are configured.

## Enable Instagram publishing

The workflow supports Instagram Graph API Reels publishing. Configure these repository settings:

- Repository Actions variable `AUTO_PUBLISH=true`
- Repository Actions secret `INSTAGRAM_ACCESS_TOKEN` — a valid long-lived token with the required Instagram publishing permissions
- Repository Actions secret `INSTAGRAM_USER_ID` — the Instagram professional account ID

The account must be eligible for Instagram Graph API publishing and the token must have the required permissions. The workflow creates a public GitHub Release asset so Meta can fetch the video URL. **Until the variable and secrets are configured, the workflow only generates, QA-checks and releases the reel; it does not post.** Confirm the first run manually before relying on scheduled publishing.

## Reliability and editorial safeguards

- A schedule is not a reason to invent a story: no suitable evidence means no reel.
- The source verifier does not claim to have read article bodies; it evaluates the configured RSS evidence and URLs.
- Single-source stories are labeled as such; no fake corroboration.
- Fact-checking and editorial QA must pass before rendering is considered publishable.
- Technical QA and semantic vision review are reported separately; technical checks do not prove factual accuracy.
- Failed model chains, invalid JSON, rejected editorial review, render failures or media QA failures stop publication.
- Release assets are public. Do not include private footage, personal information or credentials in the package.

## Local development

```bash
pip install -r requirements.txt
sudo apt-get install ffmpeg fonts-dejavu-core espeak-ng
ollama serve
ollama pull qwen3:4b
ollama pull qwen3-vl:2b
ollama pull qwen3-vl:4b
python scripts/run_agentic_pipeline.py
```

The existing `scripts/run_pipeline.py` remains available as the legacy single-pass pipeline.
