from pathlib import Path
import socket
import tempfile
import unittest

from blender_extension.daemon import DaemonManager, check_daemon_health
from tools.install_template import install_template
from tools.launch_forge3d import find_blender_executable

ROOT = Path(__file__).resolve().parents[1]


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class Stage1PathATests(unittest.TestCase):
    def test_daemon_manager_starts_reuses_and_stops_cleanly(self):
        port = _free_port()
        mgr = DaemonManager(repo_root=ROOT)
        try:
            ok, msg = mgr.ensure_started(host="127.0.0.1", port=port, provider="mock", wait_seconds=5.0)
            self.assertTrue(ok, msg)
            self.assertTrue(mgr.is_running)

            health = check_daemon_health("127.0.0.1", port)
            self.assertIsNotNone(health)
            self.assertEqual(health["provider"], "mock")

            # Second call reuses existing daemon without error.
            ok2, msg2 = mgr.ensure_started(host="127.0.0.1", port=port, provider="mock")
            self.assertTrue(ok2)
            self.assertIn("Connected", msg2)
        finally:
            mgr.stop()

        self.assertFalse(mgr.is_running)
        self.assertIsNone(check_daemon_health("127.0.0.1", port, timeout=0.3))

    def test_find_blender_executable_explicit_override(self):
        self.assertIsNone(find_blender_executable("/nonexistent/blender-binary-xyz"))
        with tempfile.NamedTemporaryFile() as tmp:
            self.assertEqual(find_blender_executable(tmp.name), tmp.name)

    def test_install_template_copies_app_template(self):
        with tempfile.TemporaryDirectory() as tmp:
            dest = install_template("5.2", config_root=Path(tmp))
            self.assertTrue((dest / "__init__.py").is_file())
            self.assertIn("bl_app_templates_user", str(dest))
