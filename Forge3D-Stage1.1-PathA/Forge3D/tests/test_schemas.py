import math
import unittest

from shared.schemas import SceneSnapshot, ValidationError, validate_action_call, validate_action_plan


class SchemaValidationTests(unittest.TestCase):
    def test_accepts_valid_create_and_material(self):
        plan = validate_action_plan({
            "summary": "Blue cube",
            "actions": [
                {"tool": "create_primitive", "params": {"primitive": "cube", "name": "Hero", "location": [0, 0, 1], "scale": [1, 1, 1]}},
                {"tool": "set_basic_material", "params": {"object_name": "Hero", "base_color": [0.1, 0.2, 0.6, 1.0], "metallic": 0.0, "roughness": 0.85}},
            ],
        })
        self.assertEqual(len(plan.actions), 2)
        self.assertEqual(plan.actions[0].params["name"], "Hero")

    def test_rejects_unknown_tool(self):
        with self.assertRaises(ValidationError):
            validate_action_call({"tool": "exec_python", "params": {"code": "import os"}})

    def test_rejects_nan_and_inf(self):
        with self.assertRaises(ValidationError):
            validate_action_call({"tool": "create_primitive", "params": {"primitive": "cube", "location": [math.nan, 0, 0]}})
        with self.assertRaises(ValidationError):
            validate_action_call({"tool": "add_light", "params": {"light_type": "AREA", "energy": math.inf}})

    def test_rejects_invalid_types(self):
        with self.assertRaises(ValidationError):
            validate_action_call({"tool": "add_modifier", "params": {"object_name": "Cube", "modifier_type": "BEVEL", "settings": {"segments": True}}})
        with self.assertRaises(ValidationError):
            validate_action_call({"tool": "set_basic_material", "params": {"object_name": "Cube", "roughness": 1.5}})

    def test_blocks_unconfirmed_delete(self):
        with self.assertRaises(ValidationError):
            validate_action_call({"tool": "delete_object", "params": {"object_name": "Cube"}})
        ok = validate_action_call({"tool": "delete_object", "params": {"object_name": "Cube", "confirmed": True}})
        self.assertTrue(ok.params["confirmed"])

    def test_scene_snapshot_rejects_nonfinite(self):
        with self.assertRaises(ValidationError):
            SceneSnapshot.from_dict({"objects": [{"name": "A", "location": [0, float("inf"), 0]}]})
