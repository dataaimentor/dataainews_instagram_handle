import json, os, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["AGENT_AUDIT_PATH"] = "/tmp/agent_audit_test.jsonl"
from agents.core import AgentOrg, AuditTrail, Department, Task, DEPARTMENTS
from agents import hf
from mcp_server.server import handle, call_tool, TOOLS

class TestDepartments(unittest.TestCase):
    def test_seven_departments_with_managers(self):
        self.assertEqual(len(DEPARTMENTS), 7)
        for v in DEPARTMENTS.values(): self.assertIn("Manager", v["manager"])
    def test_scaling_capped_never_infinite(self):
        d = Department("news_scout", AuditTrail("/tmp/a.jsonl"), max_workers=4)
        self.assertEqual(d.desired_replicas(0), 1)
        self.assertEqual(d.desired_replicas(8), 2)
        self.assertEqual(d.desired_replicas(100000), 4)  # hard cap
    def test_routing_and_audit(self):
        org = AgentOrg(audit=AuditTrail("/tmp/a2.jsonl"))
        out = org.route([{"kind": "news_fetch"}, {"kind": "qa_card"},
                         {"kind": "audio_select"}],
                        {"news_scout": lambda t: "news",
                         "editorial_qa": lambda t: "qa",
                         "audio_voice": lambda t: "sfx"})
        self.assertTrue(all(r["ok"] for r in out))
        self.assertGreater(len(org.audit.events), 5)
    def test_worker_failure_isolated(self):
        org = AgentOrg(audit=AuditTrail("/tmp/a3.jsonl"))
        out = org.route([{"kind": "health"}, {"kind": "health"}],
                        {"monitoring": lambda t: (_ for _ in ()).throw(RuntimeError("x"))})
        self.assertTrue(all(not r["ok"] for r in out))

class TestHF(unittest.TestCase):
    def test_registry_licences_allowlisted(self):
        for entry in hf.registry().values():
            self.assertTrue(entry["licence_ok"], entry)
    def test_no_token_falls_back(self):
        os.environ.pop("HF_TOKEN", None)
        r = hf.hf_infer("text_polish", "hello")
        self.assertFalse(r["ok"]); self.assertEqual(r["source"], "fallback")
        self.assertEqual(r["fallback"], "local-qwen")
    def test_free_only_never_calls_inference_api(self):
        # Even with a token present, no network inference may happen.
        os.environ["HF_TOKEN"] = "secret-token-value"
        calls = []
        def opener(url, **kw): calls.append(url); raise AssertionError("paid inference call")
        try:
            for task in hf.REGISTRY:
                r = hf.hf_infer(task, "hi", opener=opener)
                self.assertEqual(r["source"], "fallback", task)
                self.assertNotIn("secret-token-value", str(r))
            self.assertEqual(calls, [])
            for entry in hf.registry().values():
                self.assertEqual(entry["inference_api"], "disabled-free-only")
                self.assertFalse(entry["token_required"])
        finally:
            os.environ.pop("HF_TOKEN", None)
    def test_bad_licence_rejected(self):
        hf.REGISTRY["bad"] = {"model": "x/y", "licence": "cc-by-nc-4.0",
                              "fallback": "local-qwen"}
        try:
            r = hf.hf_infer("bad", "hi")
            self.assertFalse(r["ok"])
        finally:
            del hf.REGISTRY["bad"]

class TestMCP(unittest.TestCase):
    def test_initialize_and_tools_list(self):
        r = handle({"jsonrpc": "2.0", "id": 1, "method": "initialize"})
        self.assertEqual(r["result"]["serverInfo"]["name"], "dataainews-agents")
        r = handle({"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
        names = {t["name"] for t in r["result"]["tools"]}
        self.assertTrue({"news_fetch", "audio_select", "qa_card",
                         "publish_state", "publish"} <= names)
    def test_publish_gated_dry_run_default(self):
        r = call_tool("publish", {"kind": "reel", "date": "2026-12-19"})
        self.assertEqual(r["status"], "dry_run")
    def test_publish_blocked_without_auto_publish(self):
        os.environ.pop("AUTO_PUBLISH", None)
        r = call_tool("publish", {"kind": "reel", "date": "2026-12-19",
                                  "dry_run": False})
        self.assertEqual(r["status"], "blocked")
    def test_agents_status_tool(self):
        r = call_tool("agents_status")
        self.assertEqual(len(r["departments"]), 7)

if __name__ == "__main__":
    unittest.main()
