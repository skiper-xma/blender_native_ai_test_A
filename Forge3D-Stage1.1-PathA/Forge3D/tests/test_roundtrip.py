import json
import threading
import unittest
import urllib.request

from blender_extension.client import request_plan
from orchestrator.planner import MockProvider
from orchestrator.server import create_server
from shared.schemas import SceneSnapshot


class DaemonRoundTripTests(unittest.TestCase):
    def test_health_and_plan_roundtrip_and_error_handling(self):
        server = create_server("127.0.0.1", 0, provider=MockProvider())
        port = server.server_address[1]
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/health", timeout=5) as resp:
                health = json.loads(resp.read().decode("utf-8"))
            self.assertTrue(health["ok"])
            self.assertEqual(health["provider"], "mock")

            plan = request_plan(
                "Create a matte dark-blue rounded cube with a soft area light above it",
                SceneSnapshot(scene_name="TestScene"),
                host="127.0.0.1",
                port=port,
            )
            self.assertEqual(len(plan.actions), 4)

            with self.assertRaises(RuntimeError) as ctx:
                request_plan("Delete Cube", SceneSnapshot(scene_name="TestScene"), host="127.0.0.1", port=port)
            self.assertIn("422", str(ctx.exception))
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=2)
