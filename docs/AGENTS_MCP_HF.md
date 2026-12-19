# @dataainews Agent Organisation, MCP Server & Hugging Face

## Departments (each with a manager)
| Department | Manager | Owns |
|---|---|---|
| News Scout | Scout Manager | news_fetch, viral_scout, rank_stories |
| Editorial/QA | Editorial Manager | qa_card, text_polish, caption_check |
| Visual | Visual Manager | render_carousel, render_reel, cover |
| Audio/Voice | Audio Manager | audio_select, voice, mix |
| Publishing | Publishing Manager | publish, publish_state |
| DM/Engagement | Engagement Manager | dm_poll, comment_check |
| Monitoring | Monitoring Manager | health, agents_status, audit |

Config: `config/agents.yaml`. Code: `agents/core.py`.

## Dynamic scaling
Worker replicas scale up with backlog/overhead
(`ceil(backlog / tasks_per_worker)`) and back down to minimum when idle.
**Hard caps** per department (2–4) and a global cap (16) — never infinite.
One worker failure never kills a batch. Every route/scale/task event is
appended to the audit trail `state/agent_audit.jsonl`
(override with `AGENT_AUDIT_PATH`).

Existing pipelines/schedules/publishing are unchanged: departments wrap
the same callables (`src.news_fetcher`, `audio.select_audio`,
`src.story_cards.validate_card`, `src.instagram_publisher`). Carousel
format untouched.

## Python MCP server
Pure-stdlib JSON-RPC 2.0 over stdio (no new dependency):

```bash
python scripts/mcp_server.py
```

Tools for external connectors / AI agents: `news_fetch`, `audio_select`,
`qa_card`, `publish_state`, `agents_status`, `hf_models`, `hf_infer`,
`publish`. **Publish is gated**: `dry_run` defaults true; live attempts
require `AUTO_PUBLISH=true` and pass the duplicate guard, and are routed
through `scripts/publish_instagram.py` for caption/media resolution.

Status check: `python scripts/agents_status.py`

## Hugging Face integration
Registry/router: `agents/hf.py`. Open-source models only, licence-checked
against an allowlist (Apache-2.0/MIT/BSD/CC0/CC-BY); anything else is
rejected. Results cached 24h in `.cache/hf-router`. Any failure — no
token, API down, licence reject — **falls back gracefully** to the
current local/Qwen path; pipelines never fail because HF is unavailable.
The token is read from `HF_TOKEN` env only and is **never logged**.

| Task | Model | Licence | Fallback |
|---|---|---|---|
| text_polish | Qwen/Qwen2.5-7B-Instruct | Apache-2.0 | local-qwen |
| embeddings/ranking | sentence-transformers/all-MiniLM-L6-v2 | Apache-2.0 | keyword-ranking |
| tts | hexgrad/Kokoro-82M | Apache-2.0 | kokoro-onnx-local |
| asr | openai/whisper-large-v3-turbo | MIT | none-optional |
| image | black-forest-labs/FLUX.1-schnell | Apache-2.0 | css-visuals |

### Exact user steps: create HF token + add GitHub secret
1. Go to https://huggingface.co/settings/tokens (sign in / create free account).
2. Click **Create new token** → name it `dataainews` → type **Read** → Create.
3. Copy the token (starts `hf_`). **Never paste it in chat.**
4. Go to https://github.com/dataaimentor/dataainews_instagram_handle/settings/secrets/actions
5. **New repository secret** → Name: `HF_TOKEN` → paste token → **Add secret**.
6. Tell Muse "HF secret added" — workflows then pass it as env
   `HF_TOKEN: ${{ secrets.HF_TOKEN }}` (YAML edit via GitHub web UI).
   Until then everything runs on local/Qwen fallback, nothing breaks.
