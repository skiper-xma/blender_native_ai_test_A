"""Provider-agnostic AI planner with strict schema validation (zero bpy imports)."""
from __future__ import annotations

import json
import os
import re
from typing import Any, Protocol
import urllib.error
import urllib.request

from shared.schemas import (
    ALLOWED_ACTIONS,
    ActionPlan,
    ProviderConfig,
    SceneSnapshot,
    ValidationError,
    validate_action_plan,
)
from .compressor import PlanCache, compress_scene_snapshot

SYSTEM_PROMPT = (
    "You are Forge3D, a 3D scene planning assistant for Blender. "
    "Return ONLY valid JSON with keys 'summary' (string) and 'actions' (list). "
    "Each action has 'tool' and 'params'. Allowed tools: "
    + ", ".join(sorted(ALLOWED_ACTIONS))
    + ". Never emit arbitrary Python code."
)


class ModelProvider(Protocol):
    name: str
    def plan(self, prompt: str, snapshot: SceneSnapshot) -> dict[str, Any]: ...


class MockProvider:
    """Deterministic offline provider for tests and local smoke demos."""
    name = "mock"

    def plan(self, prompt: str, snapshot: SceneSnapshot) -> dict[str, Any]:
        text = prompt.lower()
        actions: list[dict[str, Any]] = []

        if "delete" in text or "remove" in text:
            target = snapshot.active_object or (snapshot.objects[0].name if snapshot.objects else "Cube")
            match = re.search(r"(?:delete|remove)\s+(?:the\s+)?(?:object\s+)?([a-zA-Z0-9_.-]+)", prompt, re.IGNORECASE)
            if match and match.group(1).lower() not in {"it", "this", "selected", "active"}:
                target = match.group(1)
            actions.append({"tool": "delete_object", "params": {"object_name": target, "confirmed": False}})
            return {"summary": f"Delete object '{target}'", "actions": actions, "provider": self.name}

        # Primitive selection
        prim = None
        for candidate in ("sphere", "cylinder", "torus", "plane", "cube"):
            if candidate in text:
                prim = candidate
                break
        target_name = snapshot.active_object or "AI_Cube"
        if prim:
            target_name = f"AI_{prim.title()}"
            actions.append({
                "tool": "create_primitive",
                "params": {"primitive": prim, "name": target_name, "location": [0, 0, 1], "scale": [1, 1, 1]},
            })

        # Modifiers
        if any(w in text for w in ("rounded", "bevel", "chamfer")):
            actions.append({
                "tool": "add_modifier",
                "params": {"object_name": target_name, "modifier_type": "BEVEL", "settings": {"width": 0.12, "segments": 4}},
            })
        elif any(w in text for w in ("smooth", "subsurf", "subdivide")):
            actions.append({
                "tool": "add_modifier",
                "params": {"object_name": target_name, "modifier_type": "SUBSURF", "settings": {"levels": 2, "render_levels": 2}},
            })

        # Material
        color_map = {
            "dark-blue": [0.06, 0.12, 0.35, 1.0],
            "dark blue": [0.06, 0.12, 0.35, 1.0],
            "blue": [0.10, 0.30, 0.85, 1.0],
            "red": [0.82, 0.12, 0.12, 1.0],
            "green": [0.12, 0.68, 0.25, 1.0],
            "white": [0.92, 0.92, 0.92, 1.0],
            "black": [0.05, 0.05, 0.05, 1.0],
            "gold": [0.90, 0.68, 0.18, 1.0],
        }
        chosen_color = next((rgba for key, rgba in color_map.items() if key in text), None)
        if chosen_color or any(w in text for w in ("matte", "glossy", "metal", "metallic", "material")):
            roughness = 0.85 if "matte" in text else (0.15 if "glossy" in text else 0.45)
            metallic = 0.95 if ("metal" in text or "metallic" in text or "gold" in text) else 0.0
            actions.append({
                "tool": "set_basic_material",
                "params": {
                    "object_name": target_name,
                    "material_name": f"{target_name}_Mat",
                    "base_color": chosen_color or [0.7, 0.72, 0.78, 1.0],
                    "metallic": metallic,
                    "roughness": roughness,
                },
            })

        # Lighting
        if "light" in text or "lamp" in text:
            ltype = "AREA" if "area" in text else ("SUN" if "sun" in text else ("SPOT" if "spot" in text else "POINT"))
            params: dict[str, Any] = {
                "light_type": ltype,
                "name": f"AI_{ltype.title()}_Light",
                "location": [0, -1.5, 4.5] if ltype != "SUN" else [0, 0, 8.0],
                "energy": 250.0 if ltype == "AREA" else (3.0 if ltype == "SUN" else 150.0),
                "color": [1.0, 0.98, 0.95],
            }
            if ltype == "AREA":
                params["size"] = 3.5 if "soft" in text else 1.5
            actions.append({"tool": "add_light", "params": params})

        if not actions:
            actions.append({
                "tool": "transform_object",
                "params": {"object_name": target_name, "mode": "delta", "location": [0, 0, 0.5]},
            })

        return {"summary": prompt.strip()[:80] or "Scene update", "actions": actions, "provider": self.name}


class OpenAICompatibleProvider:
    """Supports OpenRouter and local Ollama OpenAI-compatible chat endpoints."""

    def __init__(self, config: ProviderConfig):
        self.config = config
        self.name = config.provider
        if not config.base_url:
            raise ValidationError(f"Provider '{config.provider}' requires a base_url")

    def plan(self, prompt: str, snapshot: SceneSnapshot) -> dict[str, Any]:
        url = self.config.base_url.rstrip("/") + "/chat/completions"
        headers = {"Content-Type": "application/json"}
        if self.config.api_key:
            headers["Authorization"] = f"Bearer {self.config.api_key}"
        payload = {
            "model": self.config.model,
            "temperature": 0.1,
            "response_format": {"type": "json_object"},
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": json.dumps({"prompt": prompt, "scene": snapshot.to_dict()})},
            ],
        }
        req = urllib.request.Request(url, data=json.dumps(payload).encode("utf-8"), headers=headers, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=self.config.timeout_seconds) as resp:
                body = json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", "replace")[:400]
            raise RuntimeError(f"{self.name} HTTP {exc.code}: {detail}") from exc
        except (urllib.error.URLError, TimeoutError) as exc:
            raise RuntimeError(f"Could not reach {self.name} at {url}: {exc}") from exc

        try:
            content = body["choices"][0]["message"]["content"]
            parsed = json.loads(content)
        except (KeyError, IndexError, TypeError, json.JSONDecodeError) as exc:
            raise RuntimeError(f"Invalid JSON action plan returned by {self.name}: {exc}") from exc
        if not isinstance(parsed, dict):
            raise RuntimeError(f"{self.name} returned non-object JSON plan")
        parsed.setdefault("provider", self.name)
        return parsed


def build_provider(provider_name: str | None = None) -> ModelProvider:
    name = (provider_name or os.getenv("FORGE3D_PROVIDER", "mock")).strip().lower()
    if name == "mock":
        return MockProvider()
    if name == "openrouter":
        api_key = os.getenv("OPENROUTER_API_KEY", "").strip()
        if not api_key:
            raise ValidationError("OPENROUTER_API_KEY is required when provider='openrouter'")
        return OpenAICompatibleProvider(ProviderConfig(
            provider="openrouter",
            model=os.getenv("OPENROUTER_MODEL", "openai/gpt-4o-mini"),
            base_url="https://openrouter.ai/api/v1",
            api_key=api_key,
        ))
    if name == "ollama":
        return OpenAICompatibleProvider(ProviderConfig(
            provider="ollama",
            model=os.getenv("OLLAMA_MODEL", "llama3.1:8b"),
            base_url=os.getenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434/v1"),
            api_key="",
        ))
    raise ValidationError(f"Unknown provider: {name!r} (expected mock, ollama, or openrouter)")


class ActionPlanner:
    """Coordinates snapshot compression, caching, provider calls, and validation."""

    def __init__(self, provider: ModelProvider | None = None, *, token_budget: int = 1800, cache_size: int = 64):
        self.provider = provider or MockProvider()
        self.token_budget = max(120, int(token_budget))
        self.cache = PlanCache(max_items=cache_size)

    def create_plan(self, prompt: str, snapshot: SceneSnapshot, *, allow_destructive: bool = False,
                    token_budget: int | None = None, use_cache: bool = True) -> ActionPlan:
        cleaned = str(prompt).strip()
        if not cleaned:
            raise ValidationError("Prompt cannot be empty")
        compressed = compress_scene_snapshot(snapshot, prompt=cleaned, token_budget=token_budget or self.token_budget)
        key = self.cache.make_key(self.provider.name, cleaned, compressed, allow_destructive)
        if use_cache:
            hit = self.cache.get(key)
            if hit is not None:
                return ActionPlan(
                    summary=hit.summary,
                    actions=hit.actions,
                    provider=hit.provider,
                    cached=True,
                    warnings=hit.warnings,
                )
        raw_plan = self.provider.plan(cleaned, compressed)
        validated = validate_action_plan(raw_plan, allow_destructive=allow_destructive)
        if use_cache:
            self.cache.put(key, validated)
        return validated
