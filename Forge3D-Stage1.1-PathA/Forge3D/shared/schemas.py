"""Pure-Python typed schemas and strict validators (zero bpy imports)."""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
import math
from typing import Any

PRIMITIVE_TYPES = frozenset({"cube", "sphere", "cylinder", "plane", "torus"})
MODIFIER_TYPES = frozenset({"BEVEL", "SUBSURF", "SOLIDIFY", "ARRAY"})
LIGHT_TYPES = frozenset({"POINT", "AREA", "SUN", "SPOT"})
ALLOWED_ACTIONS = frozenset({
    "create_primitive",
    "transform_object",
    "add_modifier",
    "set_basic_material",
    "add_light",
    "delete_object",
})


class ValidationError(ValueError):
    """Raised when a scene payload or action plan fails strict validation."""


def _is_real_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(float(value))


def _check_finite_recursive(value: Any, path: str = "value") -> None:
    if isinstance(value, bool) or value is None or isinstance(value, str):
        return
    if isinstance(value, (int, float)):
        if not math.isfinite(float(value)):
            raise ValidationError(f"{path} must be finite (got {value!r})")
        return
    if isinstance(value, (list, tuple)):
        for i, item in enumerate(value):
            _check_finite_recursive(item, f"{path}[{i}]")
        return
    if isinstance(value, dict):
        for k, v in value.items():
            if not isinstance(k, str):
                raise ValidationError(f"{path} has non-string key {k!r}")
            _check_finite_recursive(v, f"{path}.{k}")
        return
    raise ValidationError(f"{path} contains unsupported type {type(value).__name__}")


def _check_vec(value: Any, length: int, name: str, *, positive: bool = False, unit: bool = False) -> tuple[float, ...]:
    if not isinstance(value, (list, tuple)) or len(value) != length:
        raise ValidationError(f"{name} must be a list of {length} numbers")
    out: list[float] = []
    for i, item in enumerate(value):
        if not _is_real_number(item):
            raise ValidationError(f"{name}[{i}] must be a finite number")
        f = float(item)
        if positive and f <= 0.0:
            raise ValidationError(f"{name}[{i}] must be > 0 (got {f})")
        if unit and not (0.0 <= f <= 1.0):
            raise ValidationError(f"{name}[{i}] must be between 0 and 1 (got {f})")
        out.append(f)
    return tuple(out)


def _require_str(params: dict[str, Any], key: str) -> str:
    val = params.get(key)
    if not isinstance(val, str) or not val.strip():
        raise ValidationError(f"Missing or empty string field '{key}'")
    return val.strip()


@dataclass(frozen=True, slots=True)
class ObjectSummary:
    name: str
    type: str
    location: tuple[float, float, float] = (0.0, 0.0, 0.0)
    rotation: tuple[float, float, float] = (0.0, 0.0, 0.0)
    scale: tuple[float, float, float] = (1.0, 1.0, 1.0)
    dimensions: tuple[float, float, float] = (0.0, 0.0, 0.0)
    modifiers: tuple[str, ...] = ()
    materials: tuple[str, ...] = ()
    selected: bool = False
    active: bool = False

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "ObjectSummary":
        if not isinstance(data, dict):
            raise ValidationError("ObjectSummary must be a dict")
        _check_finite_recursive(data, "object")
        return cls(
            name=_require_str(data, "name"),
            type=str(data.get("type", "UNKNOWN")),
            location=_check_vec(data.get("location", (0, 0, 0)), 3, "location"),  # type: ignore[arg-type]
            rotation=_check_vec(data.get("rotation", (0, 0, 0)), 3, "rotation"),  # type: ignore[arg-type]
            scale=_check_vec(data.get("scale", (1, 1, 1)), 3, "scale"),  # type: ignore[arg-type]
            dimensions=_check_vec(data.get("dimensions", (0, 0, 0)), 3, "dimensions"),  # type: ignore[arg-type]
            modifiers=tuple(str(m) for m in data.get("modifiers", ())),
            materials=tuple(str(m) for m in data.get("materials", ())),
            selected=bool(data.get("selected", False)),
            active=bool(data.get("active", False)),
        )


@dataclass(frozen=True, slots=True)
class SceneSnapshot:
    scene_name: str = "Scene"
    render_engine: str = "BLENDER_EEVEE_NEXT"
    frame_current: int = 1
    frame_range: tuple[int, int] = (1, 250)
    active_object: str | None = None
    objects: tuple[ObjectSummary, ...] = ()
    total_objects: int = 0
    truncated: bool = False

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "SceneSnapshot":
        if not isinstance(data, dict):
            raise ValidationError("SceneSnapshot must be a dict")
        raw_objs = data.get("objects", ())
        if not isinstance(raw_objs, (list, tuple)):
            raise ValidationError("SceneSnapshot.objects must be a list")
        objs = tuple(ObjectSummary.from_dict(item) for item in raw_objs)
        fr = data.get("frame_range", (1, 250))
        if not isinstance(fr, (list, tuple)) or len(fr) != 2 or not all(isinstance(v, int) and not isinstance(v, bool) for v in fr):
            raise ValidationError("frame_range must be a pair of integers")
        fc = data.get("frame_current", 1)
        if not isinstance(fc, int) or isinstance(fc, bool):
            raise ValidationError("frame_current must be an integer")
        total = data.get("total_objects", len(objs))
        if not isinstance(total, int) or isinstance(total, bool) or total < len(objs):
            total = len(objs)
        active = data.get("active_object")
        if active is not None and not isinstance(active, str):
            raise ValidationError("active_object must be a string or null")
        return cls(
            scene_name=str(data.get("scene_name", "Scene")),
            render_engine=str(data.get("render_engine", "BLENDER_EEVEE_NEXT")),
            frame_current=fc,
            frame_range=(fr[0], fr[1]),
            active_object=active,
            objects=objs,
            total_objects=total,
            truncated=bool(data.get("truncated", False)),
        )


@dataclass(frozen=True, slots=True)
class ActionCall:
    tool: str
    params: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {"tool": self.tool, "params": dict(self.params)}


@dataclass(frozen=True, slots=True)
class ActionPlan:
    summary: str
    actions: tuple[ActionCall, ...]
    provider: str = "mock"
    cached: bool = False
    warnings: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        return {
            "summary": self.summary,
            "actions": [a.to_dict() for a in self.actions],
            "provider": self.provider,
            "cached": self.cached,
            "warnings": list(self.warnings),
        }


@dataclass(frozen=True, slots=True)
class ActionResult:
    ok: bool
    summary: str
    executed: int = 0
    errors: tuple[str, ...] = ()
    created_objects: tuple[str, ...] = ()
    undo_label: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True, slots=True)
class ProviderConfig:
    provider: str = "mock"
    model: str = "mock-deterministic"
    base_url: str = ""
    api_key: str = ""
    timeout_seconds: float = 30.0
    token_budget: int = 1800


def validate_action_call(raw: Any, *, allow_destructive: bool = False) -> ActionCall:
    if isinstance(raw, ActionCall):
        tool, params = raw.tool, dict(raw.params)
    elif isinstance(raw, dict):
        tool = raw.get("tool")
        params = raw.get("params")
    else:
        raise ValidationError("ActionCall must be a dict or ActionCall")
    if not isinstance(tool, str) or tool not in ALLOWED_ACTIONS:
        raise ValidationError(f"Unknown or disallowed tool: {tool!r}")
    if not isinstance(params, dict):
        raise ValidationError(f"Action '{tool}' params must be a dict")
    _check_finite_recursive(params, f"{tool}.params")

    norm: dict[str, Any] = {}
    if tool == "create_primitive":
        prim = str(params.get("primitive", "")).lower()
        if prim not in PRIMITIVE_TYPES:
            raise ValidationError(f"create_primitive.primitive must be one of {sorted(PRIMITIVE_TYPES)}")
        norm["primitive"] = prim
        norm["name"] = _require_str(params, "name") if "name" in params else f"AI_{prim.title()}"
        norm["location"] = list(_check_vec(params.get("location", [0, 0, 0]), 3, "location"))
        norm["rotation"] = list(_check_vec(params.get("rotation", [0, 0, 0]), 3, "rotation"))
        norm["scale"] = list(_check_vec(params.get("scale", [1, 1, 1]), 3, "scale", positive=True))

    elif tool == "transform_object":
        norm["object_name"] = _require_str(params, "object_name")
        mode = str(params.get("mode", "absolute")).lower()
        if mode not in {"absolute", "delta"}:
            raise ValidationError("transform_object.mode must be 'absolute' or 'delta'")
        norm["mode"] = mode
        for key in ("location", "rotation", "scale"):
            if key in params and params[key] is not None:
                norm[key] = list(_check_vec(params[key], 3, key, positive=(key == "scale" and mode == "absolute")))
        if not any(k in norm for k in ("location", "rotation", "scale")):
            raise ValidationError("transform_object requires at least one of location, rotation, or scale")

    elif tool == "add_modifier":
        norm["object_name"] = _require_str(params, "object_name")
        mtype = str(params.get("modifier_type", "")).upper()
        if mtype not in MODIFIER_TYPES:
            raise ValidationError(f"add_modifier.modifier_type must be one of {sorted(MODIFIER_TYPES)}")
        norm["modifier_type"] = mtype
        if "name" in params:
            norm["name"] = _require_str(params, "name")
        mparams = params.get("settings", {})
        if not isinstance(mparams, dict):
            raise ValidationError("add_modifier.settings must be a dict")
        clean_settings: dict[str, Any] = {}
        if mtype == "BEVEL":
            if "width" in mparams:
                w = mparams["width"]
                if not _is_real_number(w) or float(w) < 0:
                    raise ValidationError("BEVEL.width must be a finite number >= 0")
                clean_settings["width"] = float(w)
            if "segments" in mparams:
                s = mparams["segments"]
                if not isinstance(s, int) or isinstance(s, bool) or not (1 <= s <= 32):
                    raise ValidationError("BEVEL.segments must be an int between 1 and 32")
                clean_settings["segments"] = s
        elif mtype == "SUBSURF":
            if "levels" in mparams:
                lv = mparams["levels"]
                if not isinstance(lv, int) or isinstance(lv, bool) or not (0 <= lv <= 4):
                    raise ValidationError("SUBSURF.levels must be an int between 0 and 4")
                clean_settings["levels"] = lv
            if "render_levels" in mparams:
                rl = mparams["render_levels"]
                if not isinstance(rl, int) or isinstance(rl, bool) or not (0 <= rl <= 4):
                    raise ValidationError("SUBSURF.render_levels must be an int between 0 and 4")
                clean_settings["render_levels"] = rl
        elif mtype == "SOLIDIFY":
            if "thickness" in mparams:
                t = mparams["thickness"]
                if not _is_real_number(t):
                    raise ValidationError("SOLIDIFY.thickness must be finite")
                clean_settings["thickness"] = float(t)
        elif mtype == "ARRAY":
            if "count" in mparams:
                cnt = mparams["count"]
                if not isinstance(cnt, int) or isinstance(cnt, bool) or not (1 <= cnt <= 100):
                    raise ValidationError("ARRAY.count must be an int between 1 and 100")
                clean_settings["count"] = cnt
            if "offset" in mparams:
                clean_settings["offset"] = list(_check_vec(mparams["offset"], 3, "ARRAY.offset"))
        norm["settings"] = clean_settings

    elif tool == "set_basic_material":
        norm["object_name"] = _require_str(params, "object_name")
        norm["material_name"] = _require_str(params, "material_name") if "material_name" in params else "AI_Material"
        norm["base_color"] = list(_check_vec(params.get("base_color", [0.8, 0.8, 0.8, 1.0]), 4, "base_color", unit=True))
        metallic = params.get("metallic", 0.0)
        roughness = params.get("roughness", 0.5)
        if not _is_real_number(metallic) or not (0.0 <= float(metallic) <= 1.0):
            raise ValidationError("metallic must be between 0 and 1")
        if not _is_real_number(roughness) or not (0.0 <= float(roughness) <= 1.0):
            raise ValidationError("roughness must be between 0 and 1")
        norm["metallic"] = float(metallic)
        norm["roughness"] = float(roughness)

    elif tool == "add_light":
        ltype = str(params.get("light_type", "")).upper()
        if ltype not in LIGHT_TYPES:
            raise ValidationError(f"add_light.light_type must be one of {sorted(LIGHT_TYPES)}")
        norm["light_type"] = ltype
        norm["name"] = _require_str(params, "name") if "name" in params else f"AI_{ltype.title()}_Light"
        norm["location"] = list(_check_vec(params.get("location", [0, 0, 4]), 3, "location"))
        energy = params.get("energy", 100.0)
        if not _is_real_number(energy) or float(energy) < 0.0:
            raise ValidationError("add_light.energy must be a finite number >= 0")
        norm["energy"] = float(energy)
        norm["color"] = list(_check_vec(params.get("color", [1.0, 1.0, 1.0]), 3, "color", unit=True))
        if ltype == "AREA" and "size" in params:
            sz = params["size"]
            if not _is_real_number(sz) or float(sz) <= 0:
                raise ValidationError("add_light.size must be > 0")
            norm["size"] = float(sz)

    elif tool == "delete_object":
        norm["object_name"] = _require_str(params, "object_name")
        confirmed = params.get("confirmed", False)
        if confirmed is not True and not allow_destructive:
            raise ValidationError("delete_object requires confirmed=True or explicit confirmation")
        norm["confirmed"] = True

    return ActionCall(tool=tool, params=norm)


def validate_action_plan(raw: Any, *, allow_destructive: bool = False) -> ActionPlan:
    if isinstance(raw, ActionPlan):
        summary = raw.summary
        actions_raw = list(raw.actions)
        provider = raw.provider
        cached = raw.cached
        warnings = raw.warnings
    elif isinstance(raw, dict):
        summary = str(raw.get("summary", "AI action plan")).strip() or "AI action plan"
        actions_raw = raw.get("actions")
        if not isinstance(actions_raw, list):
            raise ValidationError("ActionPlan.actions must be a list")
        provider = str(raw.get("provider", "mock"))
        cached = bool(raw.get("cached", False))
        warnings = tuple(str(w) for w in raw.get("warnings", ()))
    else:
        raise ValidationError("ActionPlan must be a dict or ActionPlan")
    if len(actions_raw) > 50:
        raise ValidationError("ActionPlan exceeds maximum of 50 actions per turn")
    actions = tuple(validate_action_call(a, allow_destructive=allow_destructive) for a in actions_raw)
    return ActionPlan(summary=summary, actions=actions, provider=provider, cached=cached, warnings=warnings)
