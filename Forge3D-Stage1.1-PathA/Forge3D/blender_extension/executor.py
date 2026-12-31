"""Main-thread typed action executor with undo checkpoints (no blind exec())."""
from __future__ import annotations

from ._compat import shared_config, shared_schemas

APP_NAME = shared_config.APP_NAME
ActionCall = shared_schemas.ActionCall
ActionPlan = shared_schemas.ActionPlan
ActionResult = shared_schemas.ActionResult
validate_action_plan = shared_schemas.validate_action_plan


def _find_object(bpy, name: str):
    obj = bpy.data.objects.get(name)
    if obj is None:
        raise LookupError(f"Object not found in scene: {name!r}")
    return obj


def _execute_one(bpy, action: ActionCall) -> str | None:
    tool, p = action.tool, action.params

    if tool == "create_primitive":
        loc, rot, scale = p["location"], p["rotation"], p["scale"]
        prim = p["primitive"]
        ops = {
            "cube": bpy.ops.mesh.primitive_cube_add,
            "sphere": bpy.ops.mesh.primitive_uv_sphere_add,
            "cylinder": bpy.ops.mesh.primitive_cylinder_add,
            "plane": bpy.ops.mesh.primitive_plane_add,
            "torus": bpy.ops.mesh.primitive_torus_add,
        }
        ops[prim](location=loc, rotation=rot)
        obj = bpy.context.active_object
        obj.name = p["name"]
        obj.scale = scale
        return obj.name

    if tool == "transform_object":
        obj = _find_object(bpy, p["object_name"])
        delta = p["mode"] == "delta"
        if "location" in p:
            obj.location = tuple(obj.location[i] + p["location"][i] for i in range(3)) if delta else tuple(p["location"])
        if "rotation" in p:
            obj.rotation_euler = tuple(obj.rotation_euler[i] + p["rotation"][i] for i in range(3)) if delta else tuple(p["rotation"])
        if "scale" in p:
            obj.scale = tuple(obj.scale[i] * p["scale"][i] for i in range(3)) if delta else tuple(p["scale"])
        return None

    if tool == "add_modifier":
        obj = _find_object(bpy, p["object_name"])
        mtype = p["modifier_type"]
        mod = obj.modifiers.new(name=p.get("name", f"AI_{mtype}"), type=mtype)
        s = p.get("settings", {})
        if mtype == "BEVEL":
            if "width" in s: mod.width = s["width"]
            if "segments" in s: mod.segments = s["segments"]
        elif mtype == "SUBSURF":
            if "levels" in s: mod.levels = s["levels"]
            if "render_levels" in s: mod.render_levels = s["render_levels"]
        elif mtype == "SOLIDIFY":
            if "thickness" in s: mod.thickness = s["thickness"]
        elif mtype == "ARRAY":
            if "count" in s: mod.count = s["count"]
            if "offset" in s: mod.relative_offset_displace = s["offset"]
        return None

    if tool == "set_basic_material":
        obj = _find_object(bpy, p["object_name"])
        mat = bpy.data.materials.get(p["material_name"]) or bpy.data.materials.new(name=p["material_name"])
        if hasattr(mat, "use_nodes"):
            mat.use_nodes = True
        if not getattr(mat, "node_tree", None):
            raise RuntimeError(f"Material {mat.name!r} has no node tree")
        bsdf = next((n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
        if bsdf is None:
            raise RuntimeError(f"Material {mat.name!r} has no Principled BSDF node")
        bsdf.inputs["Base Color"].default_value = p["base_color"]
        bsdf.inputs["Metallic"].default_value = p["metallic"]
        bsdf.inputs["Roughness"].default_value = p["roughness"]
        if obj.data.materials:
            obj.data.materials[0] = mat
        else:
            obj.data.materials.append(mat)
        return None

    if tool == "add_light":
        bpy.ops.object.light_add(type=p["light_type"], location=p["location"])
        obj = bpy.context.active_object
        obj.name = p["name"]
        obj.data.energy = p["energy"]
        obj.data.color = p["color"]
        if p["light_type"] == "AREA" and "size" in p:
            obj.data.size = p["size"]
        return obj.name

    if tool == "delete_object":
        if not p.get("confirmed", False):
            raise PermissionError("delete_object blocked without explicit confirmation")
        obj = _find_object(bpy, p["object_name"])
        bpy.data.objects.remove(obj, do_unlink=True)
        return None

    raise ValueError(f"Unsupported tool: {tool!r}")


def execute_action_plan(plan: ActionPlan, *, allow_destructive: bool = False) -> ActionResult:
    """Validate and run an ActionPlan on Blender's main thread inside one undo step."""
    import bpy

    validated = validate_action_plan(plan, allow_destructive=allow_destructive)
    undo_label = f"{APP_NAME}: {validated.summary[:48]}"
    bpy.ops.ed.undo_push(message=undo_label)

    created: list[str] = []
    errors: list[str] = []
    executed = 0
    for action in validated.actions:
        try:
            name = _execute_one(bpy, action)
            if name:
                created.append(name)
            executed += 1
        except Exception as exc:
            errors.append(f"{action.tool}: {exc}")

    return ActionResult(
        ok=not errors,
        summary=validated.summary,
        executed=executed,
        errors=tuple(errors),
        created_objects=tuple(created),
        undo_label=undo_label,
    )
