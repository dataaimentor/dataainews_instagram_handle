"""Python MCP server (stdio, JSON-RPC 2.0) for @dataainews.

Exposes department/agent tools to external connectors and AI agents:
news_fetch, audio_select, qa_card, publish_state, agents_status,
hf_models, hf_infer, and publish (gated: AUTO_PUBLISH + duplicate guard).
Pure stdlib — no new dependency. Run: python scripts/mcp_server.py
"""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from agents.core import AgentOrg
from agents.hf import hf_infer, registry as hf_registry

ORG = AgentOrg()
TOOLS = [
    {"name": "news_fetch", "description": "Fetch fresh Data+AI news items (News Scout dept)",
     "inputSchema": {"type": "object", "properties": {"limit": {"type": "integer"}}}},
    {"name": "audio_select", "description": "Select licensed SFX per scene (Audio/Voice dept)",
     "inputSchema": {"type": "object", "properties": {"scenes": {"type": "array"}},
                     "required": ["scenes"]}},
    {"name": "qa_card", "description": "QA a story card: junk + number provenance (Editorial/QA dept)",
     "inputSchema": {"type": "object", "properties": {
         "story": {"type": "object"}, "card": {"type": "object"}},
         "required": ["story", "card"]}},
    {"name": "publish_state", "description": "Read duplicate-guard publish state (Publishing dept)",
     "inputSchema": {"type": "object", "properties": {}}},
    {"name": "agents_status", "description": "Departments, managers, replicas, caps (Monitoring dept)",
     "inputSchema": {"type": "object", "properties": {}}},
    {"name": "hf_models", "description": "Hugging Face open-source model registry + licence status",
     "inputSchema": {"type": "object", "properties": {}}},
    {"name": "hf_infer", "description": "Route task to HF model with local fallback",
     "inputSchema": {"type": "object", "properties": {
         "task": {"type": "string"}, "inputs": {}}, "required": ["task", "inputs"]}},
    {"name": "publish", "description": "Publish via Meta API. GATED: requires AUTO_PUBLISH=true and passes duplicate guard; dry_run default true",
     "inputSchema": {"type": "object", "properties": {
         "kind": {"type": "string"}, "date": {"type": "string"},
         "dry_run": {"type": "boolean"}}, "required": ["kind", "date"]}},
]

def call_tool(name, args=None):
    args = args or {}
    if name == "agents_status":
        return ORG.status()
    if name == "hf_models":
        return hf_registry()
    if name == "hf_infer":
        return hf_infer(args["task"], args["inputs"])
    if name == "publish_state":
        from src.instagram_publisher import load_publish_state
        return load_publish_state()
    if name == "news_fetch":
        from src.news_fetcher import fetch_items
        items = fetch_items(limit=int(args.get("limit", 30)))
        return {"count": len(items), "items": items[:50]}
    if name == "audio_select":
        from audio.select_audio import select_sfx
        return {"plan": select_sfx(args["scenes"])}
    if name == "qa_card":
        from src.story_cards import validate_card
        errors = validate_card(args["story"], args["card"])
        return {"ok": not errors, "errors": errors}
    if name == "publish":
        if args.get("dry_run", True):
            return {"status": "dry_run", "kind": args["kind"], "date": args["date"],
                    "note": "nothing published; pass dry_run=false to attempt"}
        if os.getenv("AUTO_PUBLISH", "").lower() != "true":
            return {"status": "blocked", "error": "AUTO_PUBLISH is not true"}
        from src.instagram_publisher import load_publish_state
        key = f"{args['date']}:{args['kind']}"
        state = load_publish_state().get("published", {})
        if key in state:
            return {"status": "already_published", "key": key,
                    "permalink": state[key].get("permalink")}
        return {"status": "blocked",
                "error": "use scripts/publish_instagram.py for live publish "
                         "(caption/media resolution + guard recording)"}
    raise ValueError(f"unknown tool {name}")

def handle(req):
    method, rid = req.get("method"), req.get("id")
    if method == "initialize":
        result = {"protocolVersion": "2024-11-05",
                  "capabilities": {"tools": {}},
                  "serverInfo": {"name": "dataainews-agents", "version": "1.0.0"}}
    elif method == "tools/list":
        result = {"tools": TOOLS}
    elif method == "tools/call":
        p = req.get("params", {})
        try:
            out = call_tool(p["name"], p.get("arguments"))
            result = {"content": [{"type": "text",
                                   "text": json.dumps(out, default=str)}]}
        except Exception as e:
            result = {"content": [{"type": "text", "text": str(e)[:300]}],
                      "isError": True}
    elif method == "ping":
        result = {}
    else:
        return {"jsonrpc": "2.0", "id": rid,
                "error": {"code": -32601, "message": f"unknown method {method}"}}
    return {"jsonrpc": "2.0", "id": rid, "result": result}

def main():
    for line in sys.stdin:
        line = line.strip()
        if not line: continue
        try:
            resp = handle(json.loads(line))
        except ValueError:
            continue
        sys.stdout.write(json.dumps(resp) + "\n"); sys.stdout.flush()

if __name__ == "__main__":
    main()
