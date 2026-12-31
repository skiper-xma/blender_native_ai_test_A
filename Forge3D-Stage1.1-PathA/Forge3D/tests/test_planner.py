import unittest

from orchestrator.planner import ActionPlanner, MockProvider
from shared.schemas import SceneSnapshot, ValidationError


class PlannerTests(unittest.TestCase):
    def test_mock_provider_end_to_end_pipeline(self):
        planner = ActionPlanner(MockProvider())
        snap = SceneSnapshot(scene_name="Demo")
        plan = planner.create_plan("Create a matte dark-blue rounded cube with a soft area light above it", snap)
        tools = [a.tool for a in plan.actions]
        self.assertEqual(tools, ["create_primitive", "add_modifier", "set_basic_material", "add_light"])
        self.assertEqual(plan.actions[1].params["modifier_type"], "BEVEL")
        self.assertEqual(plan.actions[3].params["light_type"], "AREA")
        self.assertFalse(plan.cached)

        cached_plan = planner.create_plan("Create a matte dark-blue rounded cube with a soft area light above it", snap)
        self.assertTrue(cached_plan.cached)

    def test_mock_delete_blocked_without_confirmation(self):
        planner = ActionPlanner(MockProvider())
        with self.assertRaises(ValidationError):
            planner.create_plan("Delete HeroCube", SceneSnapshot(), allow_destructive=False)
        allowed = planner.create_plan("Delete HeroCube", SceneSnapshot(), allow_destructive=True)
        self.assertEqual(allowed.actions[0].tool, "delete_object")
        self.assertTrue(allowed.actions[0].params["confirmed"])
