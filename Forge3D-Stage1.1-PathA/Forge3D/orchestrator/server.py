"""Localhost HTTP JSON daemon for Forge3D (stdlib ThreadingHTTPServer)."""
from __future__ import annotations

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from typing import Any

from shared.config import APP_NAME, APP_VERSION, DEFAULT_HOST, DEFAULT_PORT, DEFAULT_TOKEN_BUDGET
from shared.schemas import SceneSnapshot, ValidationError
from .planner import ActionPlanner, ModelProvider, build_provider


def create_server(host: str = DEFAULT_HOST, port: int = DEFAULT_PORT,
                  provider: ModelProvider | None = None, token_budget: int = DEFAULT_TOKEN_BUDGET) -> ThreadingHTTPServer:
    planner = ActionPlanner(provider or build_provider("mock"), token_budget=token_budget)

    class Handler(BaseHTTPRequestHandler):
        def _send_json(self, code: int, payload: dict[str, Any]) -> None:
            data = json.dumps(payload).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
            return

        def do_GET(self) -> None:  # noqa: N802
            if self.path == "/health":
                self._send_json(200, {
                    "ok": True,
                    "app": APP_NAME,
                    "version": APP_VERSION,
                    "provider": planner.provider.name,
                })
                return
            self._send_json(404, {"ok": False, "error": f"Unknown endpoint: {self.path}"})

        def do_POST(self) -> None:  # noqa: N802
            if self.path != "/plan":
                self._send_json(404, {"ok": False, "error": f"Unknown endpoint: {self.path}"})
                return
            try:
                length = int(self.headers.get("Content-Length", "0"))
            except ValueError:
                self._send_json(400, {"ok": False, "error": "Invalid Content-Length"})
                return
            if length <= 0 or length > 2 * 1024 * 1024:
                self._send_json(400, {"ok": False, "error": "Request body must be between 1 byte and 2 MiB"})
                return
            try:
                body = json.loads(self.rfile.read(length).decode("utf-8"))
                if not isinstance(body, dict):
                    raise ValidationError("Request body must be a JSON object")
                prompt = str(body.get("prompt", ""))
                snapshot = SceneSnapshot.from_dict(body.get("scene", {}))
                allow_destructive = bool(body.get("confirm_destructive", False))
                budget = body.get("token_budget")
                plan = planner.create_plan(
                    prompt,
                    snapshot,
                    allow_destructive=allow_destructive,
                    token_budget=int(budget) if budget is not None else None,
                    use_cache=bool(body.get("use_cache", True)),
                )
                self._send_json(200, {"ok": True, "plan": plan.to_dict()})
            except ValidationError as exc:
                self._send_json(422, {"ok": False, "error": str(exc)})
            except json.JSONDecodeError as exc:
                self._send_json(400, {"ok": False, "error": f"Invalid JSON: {exc}"})
            except Exception as exc:
                self._send_json(500, {"ok": False, "error": str(exc)})

    server = ThreadingHTTPServer((host, port), Handler)
    server.daemon_threads = True
    return server
