"""SOURCES follow gate: no links before follow, no duplicates."""
import unittest
from src.sources_dm import (handle_access_tap, handle_keyword_comment,
                            is_keyword_comment, links_message,
                            resolve_package)

REGISTRY = {"2026-12-19": {"media_id": "media1", "sources": [
    {"n": i+1, "title": f"Story {i}", "publisher": "Pub",
     "url": f"https://example.com/{i}"} for i in range(8)]}}
COMMENT = {"id": "c1", "text": "SOURCES please", "username": "fan",
           "from": {"id": "u1", "username": "fan"}}

class FakeClient:
    ig_user_id = "ig1"
    def __init__(self, following):
        self.following = following
        self.private_replies, self.dms, self.prompts = [], [], []
    def private_reply(self, comment_id, text="Send me the access"):
        self.private_replies.append((comment_id, text)); return {"id": "m1"}
    def send_dm(self, user_id, text, quick_replies=None):
        self.dms.append((user_id, text)); return {"id": "m2"}
    def follow_prompt(self, user_id, text=""):
        self.prompts.append((user_id, text)); return {"id": "m3"}
    def is_following(self, user_id):
        return self.following

class TestGate(unittest.TestCase):
    def test_keyword(self):
        self.assertTrue(is_keyword_comment("sources"))
        self.assertFalse(is_keyword_comment("great reel"))

    def test_comment_access_no_links_idempotent(self):
        client, state = FakeClient(False), {"entries": {}}
        self.assertEqual(handle_keyword_comment(
            client, state, REGISTRY, "media1", COMMENT), "access_sent")
        self.assertNotIn("http", client.private_replies[0][1])
        self.assertEqual(handle_keyword_comment(
            client, state, REGISTRY, "media1", COMMENT), "already_handled")
        self.assertEqual(len(client.private_replies), 1)

    def test_not_following_loops_no_links(self):
        client, state = FakeClient(False), {"entries": {}}
        handle_keyword_comment(client, state, REGISTRY, "media1", COMMENT)
        self.assertEqual(handle_access_tap(
            client, state, REGISTRY, "u1", media_id="media1"),
            "awaiting_follow")
        self.assertEqual(client.dms, [])
        self.assertEqual(len(client.prompts), 1)

    def test_following_delivers_once(self):
        client, state = FakeClient(True), {"entries": {}}
        handle_keyword_comment(client, state, REGISTRY, "media1", COMMENT)
        self.assertEqual(handle_access_tap(
            client, state, REGISTRY, "u1", media_id="media1"), "delivered")
        self.assertIn("https://example.com/0", client.dms[0][1])
        self.assertEqual(handle_access_tap(
            client, state, REGISTRY, "u1", media_id="media1"),
            "already_delivered")
        self.assertEqual(len(client.dms), 1)

    def test_hidden_status_ask_once_then_deliver(self):
        client, state = FakeClient(None), {"entries": {}}
        handle_keyword_comment(client, state, REGISTRY, "media1", COMMENT)
        self.assertEqual(handle_access_tap(
            client, state, REGISTRY, "u1", media_id="media1"), "asked_once")
        self.assertEqual(client.dms, [])
        self.assertEqual(handle_access_tap(
            client, state, REGISTRY, "u1", media_id="media1"), "delivered")
        self.assertIn("https://example.com/7", client.dms[0][1])

    def test_registry_and_message(self):
        date, sources = resolve_package(REGISTRY, media_id="media1")
        self.assertEqual((date, len(sources)), ("2026-12-19", 8))
        self.assertIn("Original sources", links_message(date, sources))

if __name__ == "__main__":
    unittest.main()
