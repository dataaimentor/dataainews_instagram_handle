import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from src.crosspost import ensure_crossposts, facebook_crosspost, threads_text

URLS = [f"https://raw.example/{i:02d}.jpg" for i in range(1, 11)]
ENV = {"CROSSPOST_ENABLED": "true", "FB_PAGE_ID": "111",
       "FB_PAGE_ACCESS_TOKEN": "fb-token", "THREADS_USER_ID": "222",
       "THREADS_ACCESS_TOKEN": "th-token"}


class Resp:
    status_code = 200
    text = "{}"

    def __init__(self, payload):
        self._payload = payload

    def json(self):
        return self._payload


class FakeSession:
    def __init__(self, fail_fb=False, derive="page-token"):
        self.calls = []
        self.get_calls = []
        self.fail_fb = fail_fb
        self.derive = derive
        self.n = 0

    def post(self, url, data=None, timeout=None):
        self.calls.append((url, data))
        self.n += 1
        if self.fail_fb and "graph.facebook.com" in url:
            r = Resp({})
            r.status_code = 403
            r.text = "no permission fb-token"
            return r
        return Resp({"id": f"id{self.n}"})

    def get(self, url, params=None, timeout=None):
        self.get_calls.append((url, params))
        if params and params.get("fields") == "access_token":
            if self.derive == "error":
                r = Resp({})
                r.status_code = 403
                r.text = "cannot derive fb-token"
                return r
            return Resp({"access_token": self.derive} if self.derive else {})
        if params and params.get("fields") == "status":
            return Resp({"status": "FINISHED"})
        return Resp({"permalink_url": "https://facebook.com/post/1",
                     "permalink": "https://threads.com/@dataainews/post/1"})


def run(env=ENV, record=None, session=None):
    state = {"published": {"2026-12-25:carousel": record or {}}}
    rec = state["published"]["2026-12-25:carousel"]
    rec.setdefault("permalink", "https://www.instagram.com/p/DhYADeFoaxg/")
    saved = []
    result = ensure_crossposts(
        state, "2026-12-25:carousel", rec, URLS, "Hook\n\nBody",
        save_state=lambda st: saved.append(st), env=env,
        session=session or FakeSession(), sleep=lambda s: None)
    return result, rec, saved


class CrosspostTests(unittest.TestCase):
    def test_disabled_by_default(self):
        result, rec, _ = run(env={})
        self.assertEqual(result["crosspost_status"], "disabled")
        self.assertNotIn("crosspost_facebook", rec)

    def test_missing_secrets_skipped_not_failed(self):
        result, rec, _ = run(env={"CROSSPOST_ENABLED": "true"})
        self.assertEqual(rec["crosspost_facebook"]["status"],
                         "skipped_missing_secrets")
        self.assertEqual(rec["crosspost_threads"]["missing"],
                         ["THREADS_USER_ID", "THREADS_ACCESS_TOKEN"])

    def test_both_platforms_post_and_dedupe(self):
        session = FakeSession()
        result, rec, saved = run(session=session)
        self.assertEqual(rec["crosspost_facebook"]["status"], "posted")
        self.assertEqual(rec["crosspost_threads"]["status"], "posted")
        self.assertEqual(
            rec["crosspost_facebook"]["gumroad_comment_status"], "posted")
        self.assertTrue(saved)
        calls = len(session.calls)
        result2, _, _ = run(record=rec, session=session)
        self.assertEqual(result2["crosspost_facebook"]["status"],
                         "already_posted")
        self.assertEqual(len(session.calls), calls)  # no repost

    def test_facebook_failure_never_raises_threads_still_posts(self):
        result, rec, _ = run(session=FakeSession(fail_fb=True))
        self.assertEqual(rec["crosspost_facebook"]["status"], "failed")
        self.assertNotIn("fb-token", rec["crosspost_facebook"]["error"])
        self.assertEqual(rec["crosspost_threads"]["status"], "posted")

    def test_facebook_derives_page_token_and_uses_it_everywhere(self):
        session = FakeSession(derive="derived-page-token")
        outcome = facebook_crosspost("111", "fb-token", URLS[:2],
                                     "Hook", session=session)
        self.assertEqual(outcome["page_token_source"], "derived")
        self.assertNotIn("page_token_derivation_error", outcome)
        # derivation used provided token, all writes used derived token
        self.assertEqual(session.get_calls[0][1]["access_token"], "fb-token")
        self.assertTrue(session.calls)
        for url, data in session.calls:
            self.assertEqual(data["access_token"], "derived-page-token")
        self.assertNotIn("derived-page-token", str(outcome))

    def test_facebook_derivation_failure_falls_back_and_records(self):
        session = FakeSession(derive="error")
        outcome = facebook_crosspost("111", "fb-token", URLS[:1],
                                     "Hook", session=session)
        self.assertEqual(outcome["status"], "posted")
        self.assertEqual(outcome["page_token_source"], "provided")
        self.assertIn("page_token_derivation_error", outcome)
        self.assertNotIn("fb-token",
                         outcome["page_token_derivation_error"])
        for url, data in session.calls:
            self.assertEqual(data["access_token"], "fb-token")

    def test_facebook_derivation_empty_falls_back_and_records(self):
        session = FakeSession(derive="")
        outcome = facebook_crosspost("111", "fb-token", URLS[:1],
                                     "Hook", session=session)
        self.assertEqual(outcome["page_token_source"], "provided")
        self.assertIn("no access_token",
                      outcome["page_token_derivation_error"])

    def test_threads_text_within_500(self):
        text = threads_text("🚀 Data AI News | 25 December 2026\n\n"
                            + "word " * 400,
                            "https://www.instagram.com/p/DhYADeFoaxg/")
        self.assertLessEqual(len(text), 500)
        self.assertIn("dataaimentor.gumroad.com", text)
        self.assertIn("DhYADeFoaxg", text)


if __name__ == "__main__":
    unittest.main()
