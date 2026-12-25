"""Media-URL verification retry (25 Dec run #18 failure).

The carousel package commit landed seconds before publish; raw
URLs for 01/07/09 slides were not yet propagated, verification
failed once, and the whole slot died. Verification must retry
still-unverified URLs with backoff before failing closed.
"""
import os
import tempfile
import unittest

from src.instagram_publisher import publish, verify_media_urls

RAW = ("https://raw.githubusercontent.com/dataaimentor/"
       "dataainews_instagram_handle/main/published/2026-12-25")
URLS = [f"{RAW}/01-cover.jpg", f"{RAW}/02-story.jpg",
        f"{RAW}/07-story.jpg"]


class FakePublisher:
    def __init__(self):
        self.carousel_calls = []

    def publish_carousel(self, image_urls, caption):
        self.carousel_calls.append(list(image_urls))
        return "111", "https://www.instagram.com/p/TEST/"

    def list_comments(self, media_id):
        return []

    def post_comment(self, media_id, message):
        return "c1"


class TestVerifyMediaUrlsRetry(unittest.TestCase):
    def test_transient_then_live_rechecks_only_unverified(self):
        seen = []

        def verifier(url, session=None):
            seen.append(url)
            # First pass: cover + 07 not propagated yet.
            if "cb=" not in url and ("01-cover" in url or "07-" in url):
                return False
            return True

        sleeps = []
        unverified = verify_media_urls(
            URLS, verifier=verifier, delays=(5, 10, 20),
            sleep=sleeps.append)
        self.assertEqual(unverified, [])
        self.assertEqual(sleeps, [5])  # one retry was enough
        # Retry re-checked only the 2 failing URLs, cache-busted.
        self.assertEqual(len(seen), 3 + 2)
        self.assertTrue(all("cb=1" in u for u in seen[3:]))

    def test_still_unverified_after_all_retries(self):
        sleeps = []
        unverified = verify_media_urls(
            URLS, verifier=lambda url, session=None: False,
            delays=(5, 10, 20), sleep=sleeps.append)
        self.assertEqual(unverified, URLS)
        self.assertEqual(sleeps, [5, 10, 20])

    def test_non_raw_urls_not_cache_busted(self):
        seen = []

        def verifier(url, session=None):
            seen.append(url)
            return len(seen) > 1

        unverified = verify_media_urls(
            ["https://example.com/a.jpg?sig=abc"], verifier=verifier,
            delays=(1,), sleep=lambda s: None)
        self.assertEqual(unverified, [])
        self.assertEqual(seen, ["https://example.com/a.jpg?sig=abc"] * 2)


class TestPublishRetry(unittest.TestCase):
    def _publish(self, verifier, publisher, sleeps, **kwargs):
        with tempfile.TemporaryDirectory() as tmp:
            return publish(
                "carousel", "2026-12-25", "caption", image_urls=URLS,
                state_path=os.path.join(tmp, "publish_state.json"),
                publisher=publisher, verifier=verifier,
                verify_delays=(5, 10, 20), verify_sleep=sleeps.append,
                **kwargs)

    def test_transient_unverified_then_publishes_original_urls(self):
        calls = {"n": 0}

        def verifier(url, session=None):
            calls["n"] += 1
            return "cb=" in url or "02-story" in url

        publisher = FakePublisher()
        sleeps = []
        result = self._publish(verifier, publisher, sleeps,
                               dry_run=False, auto_publish=True)
        self.assertEqual(result["status"], "published")
        self.assertEqual(sleeps, [5])
        # Meta receives the original URLs, never cache-busted ones.
        self.assertEqual(publisher.carousel_calls, [URLS])

    def test_still_unverified_fails_closed_without_publishing(self):
        publisher = FakePublisher()
        sleeps = []
        result = self._publish(lambda url, session=None: False,
                               publisher, sleeps,
                               dry_run=False, auto_publish=True)
        self.assertEqual(result["status"], "media_url_unverified")
        self.assertEqual(result["unverified"], URLS)
        self.assertEqual(sleeps, [5, 10, 20])
        self.assertEqual(publisher.carousel_calls, [])

    def test_dry_run_does_not_wait_for_retries(self):
        sleeps = []
        result = self._publish(lambda url, session=None: False,
                               FakePublisher(), sleeps,
                               dry_run=True, auto_publish=True)
        self.assertEqual(result["status"], "media_url_unverified")
        self.assertEqual(sleeps, [])


if __name__ == "__main__":
    unittest.main()
