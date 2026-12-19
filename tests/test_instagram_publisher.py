"""Publisher hardening: error bodies, container polling, and
publish-then-error recovery (Meta 403 but post live, 2026-12-19)."""
import unittest

from src.instagram_publisher import GraphAPIError, GraphPublisher


class FakeResponse:
    def __init__(self, status_code=200, payload=None, text=""):
        self.status_code = status_code
        self._payload = payload or {}
        self.text = text

    def json(self):
        return self._payload


class FakeSession:
    """Routes by URL suffix; records calls in order."""

    def __init__(self, post_routes, get_routes):
        self.post_routes = post_routes
        self.get_routes = get_routes
        self.calls = []

    def post(self, url, data=None, timeout=None):
        self.calls.append(("POST", url, data))
        for suffix, response in self.post_routes:
            if url.endswith(suffix):
                return response() if callable(response) else response
        raise AssertionError(f"unexpected POST {url}")

    def get(self, url, params=None, timeout=None):
        self.calls.append(("GET", url, params))
        for suffix, response in self.get_routes:
            if url.endswith(suffix):
                return response() if callable(response) else response
        raise AssertionError(f"unexpected GET {url}")


def publisher(session):
    return GraphPublisher("123", "SECRETTOKEN", session=session,
                          sleep=lambda s: None)


CAPTION = "Data AI News | 19 Dec 2026\nAgents, billions, SIGNALS."


class TestGraphPublisher(unittest.TestCase):
    def test_error_body_logged_and_token_redacted(self):
        session = FakeSession(
            [("/media_publish", FakeResponse(
                403, text='{"error":{"message":"bad SECRETTOKEN"}}'))],
            [("/123/media", FakeResponse(200, {"data": []}))])
        with self.assertRaises(GraphAPIError) as ctx:
            publisher(session).publish_container("c1", caption=CAPTION)
        self.assertEqual(ctx.exception.status_code, 403)
        self.assertIn("bad ***", str(ctx.exception))
        self.assertNotIn("SECRETTOKEN", str(ctx.exception))

    def test_publish_then_error_recovers_live_post(self):
        session = FakeSession(
            [("/media_publish", FakeResponse(403, text="forbidden"))],
            [("/123/media", FakeResponse(200, {"data": [
                {"id": "999", "caption": CAPTION + "\nmore",
                 "permalink": "https://www.instagram.com/p/X/"}]}))])
        media_id, permalink = publisher(session).publish_container(
            "c1", caption=CAPTION)
        self.assertEqual(media_id, "999")
        self.assertEqual(permalink, "https://www.instagram.com/p/X/")

    def test_no_matching_recent_media_reraises(self):
        session = FakeSession(
            [("/media_publish", FakeResponse(403, text="forbidden"))],
            [("/123/media", FakeResponse(200, {"data": [
                {"id": "1", "caption": "yesterday's post",
                 "permalink": "https://www.instagram.com/p/Y/"}]}))])
        with self.assertRaises(GraphAPIError):
            publisher(session).publish_container("c1", caption=CAPTION)

    def test_carousel_polls_children_before_parent(self):
        ids = iter(["child1", "child2", "parent1"])
        session = FakeSession(
            [("/media_publish", FakeResponse(200, {"id": "m1"})),
             ("/123/media", lambda: FakeResponse(200, {"id": next(ids)}))],
            [("/m1", FakeResponse(200, {"permalink": "https://x/p/"})),
             ("child1", FakeResponse(200, {"status_code": "FINISHED"})),
             ("child2", FakeResponse(200, {"status_code": "FINISHED"})),
             ("parent1", FakeResponse(200, {"status_code": "FINISHED"}))])
        media_id, _ = publisher(session).publish_carousel(
            ["https://x/1.jpg", "https://x/2.jpg"], CAPTION)
        self.assertEqual(media_id, "m1")
        kinds = [(m, u.rsplit("/", 1)[-1]) for m, u, _ in session.calls]
        # both children created+polled before parent creation (3rd POST /media)
        media_posts = [i for i, (m, u, d) in enumerate(session.calls)
                       if m == "POST" and u.endswith("/123/media")]
        child_polls = [i for i, (m, u, d) in enumerate(session.calls)
                       if m == "GET" and u.endswith(("child1", "child2"))]
        self.assertEqual(len(child_polls), 2)
        self.assertLess(max(child_polls), media_posts[2])

    def test_container_error_status_raises_with_detail(self):
        session = FakeSession([], [("c1", FakeResponse(
            200, {"status_code": "ERROR", "status": "bad media"}))])
        with self.assertRaises(RuntimeError) as ctx:
            publisher(session).wait_until_finished("c1", attempts=2, delay=0)
        self.assertIn("ERROR", str(ctx.exception))


if __name__ == "__main__":
    unittest.main()
