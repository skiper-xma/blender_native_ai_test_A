"""HTTP client for calling the Forge3D local orchestrator off the UI thread."""
from __future__ import annotations

import json
import urllib.error
import urllib.request

from ._compat import shared_config, shared_schemas

DEFAULT_HOST = shared_config.DEFAULT_HOST
DEFAULT_PORT = shared_config.DEFAULT_PORT
ActionPlan = shared_schemas.ActionPlan
SceneSnapshot = shared_schemas.SceneSnapshot
validate_action_plan = shared_schemas.validate_action_plan


def request_plan(prompt: str, snapshot: SceneSnapshot, *, host: str = DEFAULT_HOST,
                 port: int = DEFAULT_PORT, confirm_destructive: bool = False,
                 timeout: float = 30.0) -> ActionPlan:
    url = f"http://{host}:{port}/plan"
    body = json.dumps({
        "prompt": prompt,
        "scene": snapshot.to_dict(),
        "confirm_destructive": bool(confirm_destructive),
    }).encode("utf-8")
    req = urllib.request.Request(url, data=body, headers={"Content-Type": "application/json"}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", "replace")
        try:
            err = json.loads(detail).get("error", detail)
        except json.JSONDecodeError:
            err = detail
        raise RuntimeError(f"Daemon error ({exc.code}): {err}") from exc
    except (urllib.error.URLError, TimeoutError) as exc:
        raise RuntimeError(f"Cannot reach {shared_config.APP_NAME} daemon at {url}: {exc}") from exc

    if not data.get("ok"):
        raise RuntimeError(str(data.get("error", "Unknown daemon error")))
    return validate_action_plan(data["plan"], allow_destructive=confirm_destructive)
