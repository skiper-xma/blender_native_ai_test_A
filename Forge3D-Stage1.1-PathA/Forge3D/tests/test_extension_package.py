import importlib.util
from pathlib import Path
import sys
import tempfile
import tomllib
import unittest
import zipfile

from shared.config import APP_VERSION
from tools.build_extension import build_extension_zip

ROOT = Path(__file__).resolve().parents[1]


class ExtensionPackageTests(unittest.TestCase):
    def test_manifest_is_valid_and_matches_app_version(self):
        manifest_path = ROOT / "blender_extension" / "blender_manifest.toml"
        data = tomllib.loads(manifest_path.read_text(encoding="utf-8"))
        self.assertEqual(data["id"], "forge3d")
        self.assertEqual(data["version"], APP_VERSION)
        self.assertEqual(data["blender_version_min"], "4.2.0")
        self.assertEqual(data["type"], "add-on")
        self.assertIn("network", data["permissions"])
        self.assertIn("SPDX:GPL-2.0-or-later", data["license"])

    def test_bl_info_version_matches_shared_config(self):
        from blender_extension import bl_info
        expected = tuple(int(part) for part in APP_VERSION.split(".")[:3])
        self.assertEqual(bl_info["version"], expected)

    def test_standalone_extension_zip_is_self_contained_and_importable(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "forge3d_extension.zip"
            build_extension_zip(out)
            with zipfile.ZipFile(out) as zf:
                names = zf.namelist()
                self.assertIn("forge3d/blender_manifest.toml", names)
                self.assertIn("forge3d/__init__.py", names)
                self.assertIn("forge3d/shared/schemas.py", names)
                self.assertFalse(any("orchestrator" in n for n in names))
                self.assertFalse(any("__pycache__" in n or n.endswith(".pyc") for n in names))
                zf.extractall(tmp)

            # Verify standalone relative imports work without the repo root on sys.path.
            ext_parent = str(Path(tmp))
            sys.path.insert(0, ext_parent)
            try:
                spec = importlib.util.spec_from_file_location(
                    "forge3d_isolated_test", Path(tmp) / "forge3d" / "__init__.py",
                    submodule_search_locations=[str(Path(tmp) / "forge3d")],
                )
                assert spec and spec.loader
                mod = importlib.util.module_from_spec(spec)
                sys.modules[spec.name] = mod
                spec.loader.exec_module(mod)
                self.assertEqual(mod.bl_info["version"], tuple(int(p) for p in APP_VERSION.split(".")[:3]))
            finally:
                sys.modules.pop("forge3d_isolated_test", None)
                sys.path.remove(ext_parent)
