"""Token-budgeted scene snapshot compression and bounded LRU query cache."""
from __future__ import annotations

from collections import OrderedDict
import hashlib
import json
from typing import Any

from shared.schemas import ActionPlan, ObjectSummary, SceneSnapshot


def estimate_tokens(payload: dict[str, Any] | str) -> int:
    text = payload if isinstance(payload, str) else json.dumps(payload, separators=(",", ":"), ensure_ascii=False)
    return max(1, (len(text) + 3) // 4)


def _priority(obj: ObjectSummary, prompt_tokens: set[str]) -> tuple[int, int, int, str]:
    name_l = obj.name.lower()
    mentioned = 1 if any(tok in name_l for tok in prompt_tokens if len(tok) >= 3) else 0
    return (1 if obj.active else 0, 1 if obj.selected else 0, mentioned, name_l)


def compress_scene_snapshot(snapshot: SceneSnapshot, *, prompt: str = "", token_budget: int = 1800) -> SceneSnapshot:
    """Keep active, selected, and prompt-referenced objects first within token budget."""
    budget = max(120, int(token_budget))
    prompt_tokens = {tok.strip(".,!?:;()[]{}\"'").lower() for tok in prompt.split()}
    sorted_objs = sorted(snapshot.objects, key=lambda o: _priority(o, prompt_tokens), reverse=True)

    kept: list[ObjectSummary] = []
    base = SceneSnapshot(
        scene_name=snapshot.scene_name,
        render_engine=snapshot.render_engine,
        frame_current=snapshot.frame_current,
        frame_range=snapshot.frame_range,
        active_object=snapshot.active_object,
        objects=(),
        total_objects=max(snapshot.total_objects, len(snapshot.objects)),
        truncated=False,
    )
    used = estimate_tokens(base.to_dict())
    truncated = snapshot.truncated

    for obj in sorted_objs:
        cost = estimate_tokens(obj.to_dict()) + 1
        if used + cost > budget:
            truncated = True
            break
        kept.append(obj)
        used += cost

    return SceneSnapshot(
        scene_name=snapshot.scene_name,
        render_engine=snapshot.render_engine,
        frame_current=snapshot.frame_current,
        frame_range=snapshot.frame_range,
        active_object=snapshot.active_object,
        objects=tuple(kept),
        total_objects=max(snapshot.total_objects, len(snapshot.objects)),
        truncated=truncated,
    )


class PlanCache:
    """Bounded LRU cache for validated read-only / deterministic action plans."""
    def __init__(self, max_items: int = 64):
        self.max_items = max(1, int(max_items))
        self._items: OrderedDict[str, ActionPlan] = OrderedDict()

    @staticmethod
    def make_key(provider: str, prompt: str, snapshot: SceneSnapshot, allow_destructive: bool) -> str:
        raw = json.dumps(
            {
                "provider": provider,
                "prompt": " ".join(prompt.lower().split()),
                "scene": snapshot.to_dict(),
                "allow_destructive": bool(allow_destructive),
            },
            sort_keys=True,
            separators=(",", ":"),
        )
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()

    def get(self, key: str) -> ActionPlan | None:
        item = self._items.get(key)
        if item is not None:
            self._items.move_to_end(key)
        return item

    def put(self, key: str, plan: ActionPlan) -> None:
        self._items[key] = plan
        self._items.move_to_end(key)
        while len(self._items) > self.max_items:
            self._items.popitem(last=False)
