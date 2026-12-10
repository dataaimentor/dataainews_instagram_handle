import os
import yaml
import unittest
from unittest.mock import patch
from src.agentic_newsroom import DataAINewsroom, Ollama, cluster_sources, _compact, validate_storyboard

class AgenticNewsroomTests(unittest.TestCase):
    def test_model_catalog_profiles_and_routes_are_valid(self):
        with open("config/model_catalog.yaml",encoding="utf-8") as handle:
            catalog=yaml.safe_load(handle)
        self.assertIn("balanced",catalog["profiles"])
        self.assertIn("expanded",catalog["profiles"])
        available={m["id"] for m in catalog["models"]}
        for profile in catalog["profiles"].values():
            self.assertTrue(set(profile["text_models"]).issubset(available))
        for route in catalog["agent_routes"].values():
            self.assertTrue(set(route).issubset(available))

    def test_agent_model_routing_uses_only_loaded_models(self):
        with patch.dict(os.environ,{"MODEL_PROFILE":"balanced","NEWSROOM_MODELS":"qwen3:4b,granite3.3:2b,phi4-mini:3.8b"}):
            llm=Ollama()
            self.assertEqual(llm.model_chain("news_scout"),["qwen3:4b","granite3.3:2b","phi4-mini:3.8b"])
            self.assertEqual(llm.model_chain("fact_checker"),["qwen3:4b"])

    def test_storyboard_requires_six_scene_prompts(self):
        plan={"scenes":[{"video_prompt":"Vertical 9:16 technical animation"} for _ in range(6)]}
        self.assertIs(validate_storyboard(plan),plan)
        plan["scenes"][2]["video_prompt"]=""
        with self.assertRaisesRegex(RuntimeError,"scene 3"):
            validate_storyboard(plan)
        with self.assertRaisesRegex(RuntimeError,"exactly six"):
            validate_storyboard({"scenes":[]})

    def test_clusters_duplicate_coverage(self):
        items=[
          {"title":"New open AI model released today","source":"Publisher A","link":"https://a.example/1"},
          {"title":"New open AI model released today","source":"Publisher B","link":"https://b.example/2"},
          {"title":"Cloud data warehouse pricing update","source":"Publisher C","link":"https://c.example/3"},
        ]
        groups=cluster_sources(items)
        self.assertEqual(len(groups),2)
        self.assertEqual(len(groups[0]),2)

    def test_compact_bounds_small_model_input(self):
        item={"title":"T"*1000,"summary":"S"*5000,"link":"L"*1000,"published":"P"*100,"source":"X"*500}
        result=_compact(item)
        self.assertEqual(len(result["title"]),220)
        self.assertEqual(len(result["summary"]),700)
        self.assertEqual(len(result["link"]),220)

    def test_stale_or_undated_news_fails_closed_before_agents(self):
        newsroom=DataAINewsroom()
        old=[{"title":"Old story","summary":"Old","link":"https://example.com","published":"2020-01-01T00:00:00+00:00"}]
        with patch.dict(os.environ,{"NEWS_MAX_AGE_DAYS":"7"}):
            with patch.object(newsroom,"stage",side_effect=AssertionError("LLM must not run")):
                with self.assertRaisesRegex(RuntimeError,"freshness window"):
                    newsroom.produce(old)

if __name__=="__main__":
    unittest.main()
