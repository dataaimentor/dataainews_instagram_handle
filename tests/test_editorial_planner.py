import unittest
from src.editorial_planner import validate_plan, SCENE_ROLES

def valid_plan():
    return {
        "editorial_angle": "A specific engineering implication.",
        "hook_options": ["Hook one", "Hook two", "Hook three"],
        "selected_hook": "The selected hook",
        "narration": " ".join(["A clear source-grounded narration sentence."] * 16),
        "scenes": [
            {
                "role": role,
                "headline": "Scene headline",
                "visual_type": "technical_diagram",
                "visual_description": "A relevant technical visual.",
                "video_prompt": "Vertical 9:16 technical animation with clear camera movement.",
                "overlay_text": ["Short label"],
                "evidence_needed": False
            }
            for role in SCENE_ROLES
        ],
        "cta": "Follow Data AI News",
        "caption": "Source-linked news explanation",
        "hashtags": ["#DataAI"]
    }

class EditorialPlannerTests(unittest.TestCase):
    def test_accepts_complete_six_scene_plan(self):
        plan = validate_plan(valid_plan())
        self.assertEqual(len(plan["scenes"]), 6)

    def test_rejects_missing_scene(self):
        plan = valid_plan()
        plan["scenes"].pop()
        with self.assertRaises(ValueError):
            validate_plan(plan)

    def test_rejects_missing_video_prompt(self):
        plan = valid_plan()
        plan["scenes"][2]["video_prompt"] = ""
        with self.assertRaises(ValueError):
            validate_plan(plan)

    def test_rejects_short_narration(self):
        plan = valid_plan()
        plan["narration"] = "Too short."
        with self.assertRaises(ValueError):
            validate_plan(plan)

if __name__ == "__main__":
    unittest.main()
