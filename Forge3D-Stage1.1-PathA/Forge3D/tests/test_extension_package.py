import importlib.util
from pathlib import Path
import subprocess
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

    def test_standalone_extension_zip_contains_complete_runtime(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "forge3d_extension.zip"
            build_extension_zip(out)
            install_dir = Path(tmp) / "forge3d"
            install_dir.mkdir()
            with zipfile.ZipFile(out) as zf:
                names = set(zf.namelist())
                self.assertIn("blender_manifest.toml", names)
                self.assertIn("__init__.py", names)
                self.assertIn("shared/schemas.py", names)
                self.assertIn("orchestrator/__main__.py", names)
                self.assertIn("orchestrator/planner.py", names)
                self.assertIn("orchestrator/server.py", names)
                self.assertFalse(any("__pycache__" in n or n.endswith(".pyc") for n in names))
                zf.extractall(install_dir)

            # Simulate Blender's installed extension package directory.
            spec = importlib.util.spec_from_file_location(
                "forge3d_isolated_test",
                install_dir / "__init__.py",
                submodule_search_locations=[str(install_dir)],
            )
            assert spec and spec.loader
            mod = importlib.util.module_from_spec(spec)
            sys.modules[spec.name] = mod
            try:
                spec.loader.exec_module(mod)
                self.assertEqual(mod.bl_info["version"], tuple(int(p) for p in APP_VERSION.split(".")))
            finally:
                sys.modules.pop(spec.name, None)

            # The bundled daemon must be launchable from the installed extension root.
            result = subprocess.run(
                [sys.executable, "-m", "orchestrator", "--help"],
                cwd=install_dir,
                capture_output=True,
                text=True,
                timeout=10,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("--provider", result.stdout)
