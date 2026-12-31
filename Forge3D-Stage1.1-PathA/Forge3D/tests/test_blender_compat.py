from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]


class BlenderCompatTests(unittest.TestCase):
    def test_executor_uses_locale_safe_bsdf_lookup(self):
        text = (ROOT / "blender_extension" / "executor.py").read_text(encoding="utf-8")
        self.assertIn('n.type == "BSDF_PRINCIPLED"', text)

    def test_ui_uses_only_universal_blender_icons(self):
        text = (ROOT / "blender_extension" / "ui.py").read_text(encoding="utf-8")
        for bad_icon in ('icon="NETWORK_DRIVE"', 'icon="AUTO"'):
            self.assertNotIn(bad_icon, text)

    def test_property_group_never_assigns_readonly_name(self):
        text = (ROOT / "blender_extension" / "ui.py").read_text(encoding="utf-8")
        self.assertNotIn("props.name =", text)
        self.assertNotIn("self.name =", text)

    def test_compressor_handles_unicode_object_names_cleanly(self):
        from orchestrator.compressor import compress_scene_snapshot, estimate_tokens
        from shared.schemas import ObjectSummary, SceneSnapshot
        objs = tuple(
            ObjectSummary(name=f"मॉडल_{i}", type="MESH", active=(i == 0))
            for i in range(50)
        )
        snap = SceneSnapshot(scene_name="UnicodeScene", active_object="मॉडल_0", objects=objs, total_objects=50)
        out = compress_scene_snapshot(snap, prompt="adjust मॉडल_12", token_budget=600)
        self.assertLessEqual(estimate_tokens(out.to_dict()), 600)
        names = [o.name for o in out.objects]
        self.assertIn("मॉडल_0", names)
        self.assertIn("मॉडल_12", names)
