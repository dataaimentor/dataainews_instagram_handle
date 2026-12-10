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

## Open-model ecosystem and routing

The newsroom supports a local-only, configurable model pool through Ollama. Agent-specific routing lets source verification and fact-checking prefer reasoning models, while hooks and scripts use compact instruction models. Each agent falls back only to models loaded in the selected profile. The registry is config/model_catalog.yaml.

| Family | Model | Upstream license | Intended role |
|---|---|---|---|
| Qwen3 | 4B / 8B | Apache-2.0 | General editorial work, multilingual content and fallback |
| IBM Granite 3.3 | 2B Instruct | Apache-2.0 | Structured outputs and storyboard |
| Microsoft Phi-4-mini | 3.8B Instruct | MIT | Hooks, concise writing and compact reasoning |
| DeepSeek-R1 distilled | 7B | MIT release; verify base-model terms for derivative use | Adversarial reasoning and fact-check critique |
| Qwen3-VL | 2B / 4B | Apache-2.0 | Optional visual critique of rendered frames |
| Moondream 2 | 1.8B | Apache-2.0 | Lightweight independent visual review fallback |
| Kokoro | 82M TTS | Apache-2.0 | Local narration |

Model-card references: [Qwen3](https://github.com/QwenLM/Qwen3), [Granite 3.3 2B](https://huggingface.co/ibm-granite/granite-3.3-2b-instruct), [Phi-4-mini](https://huggingface.co/microsoft/Phi-4-mini-instruct), [DeepSeek-R1](https://github.com/deepseek-ai/DeepSeek-R1), [Qwen3-VL](https://huggingface.co/Qwen/Qwen3-VL-2B-Instruct), and [Kokoro](https://huggingface.co/hexgrad/Kokoro-82M).

- Balanced (daily default): Qwen3 4B + Granite 2B + Phi-4-mini 3.8B; optional Qwen3-VL 2B review.
- Expanded (manual dispatch): adds Qwen3 8B, DeepSeek-R1 7B and Qwen3-VL 4B.
- Research (manual dispatch): switches to independent Apache-2.0/MIT families — SmolLM2 1.7B, OLMo 2 7B, Qwen2.5 7B and Mistral 7B.
- Add new models only after confirming exact checkpoint, runtime tag, upstream license, hardware fit and task quality. Open weights are not automatically OSI open source; license metadata is recorded per checkpoint.
- No OpenAI, Gemini, Claude, hosted inference or paid model APIs are used. Kokoro TTS and media rendering remain local.

GitHub-hosted CPU runners may be slow and can hit time limits when loading the expanded pool. Expanded is opt-in, not downloaded on every daily run.

## Creative briefs and official brand assets

- `config/carousel_creative_brief.md` is loaded into the carousel editor prompt. It enforces 10 slides, source-grounded stories, varied editorial compositions, daily cover rotation, mobile legibility, exact output files and fail-closed rules.
- `config/reel_creative_brief.md` is loaded into the Storyboard Director prompt. It asks for varied six-scene reel concepts, authentic evidence assets, no fabricated UI/logos and recent-package repetition checks.
- The official logo lives at `assets/data-ai-news-logo.jpeg`. Both renderers use this asset; rendering stops if it is missing or invalid.
- The carousel writes a dated package under `published/YYYY-MM-DD/` with ten JPEGs, `caption.md`, `sources.md` and `manifest.json`.

## Daily carousel + roundup video

The same repository also contains a complementary eight-story edition pipeline:
- 10-slide carousel at 1080×1350 (cover + eight story slides + CTA), with varied visual treatments rather than a single repeated story layout
- Companion vertical MP4 roundup assembled from the same validated stories
- 48-hour publication window, duplicate-source history, exact quote/evidence checks and fail-closed minimum of eight stories
- Local Ollama editorial selection; no Gemini SDK, API key or hosted inference
- Balanced, expanded and research model profiles, selected on manual dispatch
- Separate GitHub Release gate; keep AUTO_PUBLISH disabled until a human reviews the first complete edition

Run locally after installing Playwright Chromium:
```bash
python -m playwright install chromium
python src/pipeline.py
```

The carousel workflow is independent from the single-story daily reel workflow. Both use the same local-only model policy but produce distinct formats and release assets.

## Daily operation

`.github/workflows/generate-reels.yml` runs daily at 09:00 India time (03:30 UTC). `.github/workflows/daily-carousel.yml` runs independently at 18:00 India time (12:30 UTC). Both can also be started manually. The reel writes `history/reel_sources.json`; the evening carousel excludes those URLs and records its own sources in `history/carousel_sources.json`, so the formats have separate discovery cycles and avoid same-day repeats.

1. Read configured RSS feeds, normalize publication dates, enforce a seven-day freshness window and rank candidates. Fetch up to six public article excerpts for research; RSS summaries remain the fallback.
2. Run the specialist agents in sequence, retaining structured JSON outputs and model trace.
3. Fail closed if source verification, fact-checking or editorial QA rejects the package.
4. Generate Kokoro narration and render a 9:16 reel using the existing six-scene renderer.
5. Run deterministic and optional vision-based media QA; retry up to three times.
6. Create a public GitHub Release asset for the approved video and upload a full newsroom artifact.
7. Publish to Instagram only when the explicit publishing switch and both Meta credentials are configured.

## Internet and Instagram research agents

- `src/internet_news_agent.py` searches Google News RSS and GDELT for current AI, data, cloud, model and infrastructure stories. These are discovery leads, not trusted facts; source verification must fetch the original publisher and ground every claim before production.
- `src/instagram_research_agent.py` optionally uses Meta's Instagram Graph API Business Discovery endpoint to inspect recent public media metadata from public professional accounts. It does not scrape Instagram pages, bypass login, access private accounts, download other creators' videos or reuse their content.
- Configure the repository Actions variable `INSTAGRAM_RESEARCH_USERNAMES` as comma-separated public professional-account usernames (without @). It requires `INSTAGRAM_ACCESS_TOKEN` and `INSTAGRAM_USER_ID` for your own eligible Instagram professional account, with the required Meta permissions and Business Discovery access. If these are absent, Instagram research safely skips.
- Instagram captions and engagement are used only as trend signals; the newsroom must independently locate and verify original news sources. Do not copy another creator's script, edit, footage or carousel.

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
