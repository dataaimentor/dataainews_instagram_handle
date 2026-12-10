import os
import unittest
from unittest.mock import patch, Mock

from src.internet_news_agent import discover_public_news
from src.instagram_research_agent import fetch_public_professional_account_signals

class ResearchAgentTests(unittest.TestCase):
    @patch("src.internet_news_agent._gdelt_search", return_value=[])
    @patch("src.internet_news_agent._rss_search", return_value=[
        {"title":"New AI model released","link":"https://example.com/story#top",
         "summary":"A public news lead","published":"2026-12-11T00:00:00Z",
         "source":"Google News","discovery_source":"google_news_rss","topics":["AI"]}
    ])
    def test_public_news_agent_deduplicates_and_normalizes_urls(self, rss, gdelt):
        items = discover_public_news()
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["link"], "https://example.com/story")
        self.assertEqual(rss.call_count, 4)
        self.assertEqual(gdelt.call_count, 4)

    @patch.dict(os.environ, {"INSTAGRAM_ACCESS_TOKEN":"","INSTAGRAM_USER_ID":"","INSTAGRAM_RESEARCH_USERNAMES":""}, clear=False)
    def test_instagram_research_fails_closed_without_credentials(self):
        self.assertEqual(fetch_public_professional_account_signals(), [])

if __name__ == "__main__":
    unittest.main()
