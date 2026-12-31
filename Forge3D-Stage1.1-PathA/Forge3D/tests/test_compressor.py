import unittest

from orchestrator.compressor import compress_scene_snapshot, estimate_tokens
from shared.schemas import ObjectSummary, SceneSnapshot


class CompressorTests(unittest.TestCase):
    def test_large_scene_compresses_within_budget_and_keeps_active_selected(self):
        objs = [
            ObjectSummary(
                name=f"Prop_{i:03d}",
                type="MESH",
                location=(float(i), 0.0, 0.0),
                modifiers=("BEVEL",),
                materials=("Mat_Default",),
                selected=(i == 150),
                active=(i == 199),
            )
            for i in range(250)
        ]
        snap = SceneSnapshot(scene_name="BigScene", active_object="Prop_199", objects=tuple(objs), total_objects=250)
        budget = 900
        compressed = compress_scene_snapshot(snap, prompt="adjust Prop_042 bevel", token_budget=budget)
        self.assertTrue(compressed.truncated)
        self.assertLessEqual(estimate_tokens(compressed.to_dict()), budget)
        kept_names = [o.name for o in compressed.objects]
        self.assertIn("Prop_199", kept_names)
        self.assertIn("Prop_150", kept_names)
        self.assertIn("Prop_042", kept_names)
        self.assertEqual(compressed.total_objects, 250)
