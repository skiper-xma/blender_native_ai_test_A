"""Compact scene context serializer for Blender 4.2–5.3+."""
from __future__ import annotations

from typing import Any

from ._compat import shared_schemas

ObjectSummary = shared_schemas.ObjectSummary
SceneSnapshot = shared_schemas.SceneSnapshot


def serialize_scene(context: Any, *, max_objects: int = 80) -> SceneSnapshot:
    """Extract a compact, token-efficient snapshot without raw mesh/node dumps."""
    scene = context.scene
    selected_names = {obj.name for obj in getattr(context, "selected_objects", ())}
    active_obj = getattr(context, "active_object", None)
    active_name = active_obj.name if active_obj is not None else None

    all_objs = list(scene.objects)
    all_objs.sort(key=lambda o: (o.name == active_name, o.name in selected_names, o.name), reverse=True)
    truncated = len(all_objs) > max_objects
    summaries = []
    for obj in all_objs[:max_objects]:
        mats = tuple(slot.material.name for slot in getattr(obj, "material_slots", ()) if slot.material)
        mods = tuple(mod.type for mod in getattr(obj, "modifiers", ()))
        summaries.append(ObjectSummary(
            name=obj.name,
            type=obj.type,
            location=tuple(round(float(v), 4) for v in obj.location),
            rotation=tuple(round(float(v), 4) for v in obj.rotation_euler),
            scale=tuple(round(float(v), 4) for v in obj.scale),
            dimensions=tuple(round(float(v), 4) for v in obj.dimensions),
            modifiers=mods,
            materials=mats,
            selected=obj.name in selected_names,
            active=obj.name == active_name,
        ))
    return SceneSnapshot(
        scene_name=scene.name,
        render_engine=str(getattr(scene.render, "engine", "BLENDER_EEVEE_NEXT")),
        frame_current=int(scene.frame_current),
        frame_range=(int(scene.frame_start), int(scene.frame_end)),
        active_object=active_name,
        objects=tuple(summaries),
        total_objects=len(all_objs),
        truncated=truncated,
    )
