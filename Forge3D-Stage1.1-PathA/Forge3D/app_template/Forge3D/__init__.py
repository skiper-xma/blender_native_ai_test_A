"""Forge3D branded Blender Application Template (Path A standalone experience).

Install with: python3 tools/install_template.py
Launch with:  blender --app-template Forge3D
"""
from __future__ import annotations


def _apply_forge3d_defaults(_scene=None) -> None:
    import bpy

    # Clean studio-friendly startup defaults without locking out pro Blender tools.
    for screen in getattr(bpy.data, "screens", ()):
        for area in getattr(screen, "areas", ()):
            if area.type == "VIEW_3D":
                for space in getattr(area, "spaces", ()):
                    if space.type == "VIEW_3D":
                        space.show_region_ui = True
    try:
        if "forge3d" not in bpy.context.preferences.addons:
            bpy.ops.preferences.addon_enable(module="forge3d")
    except Exception as exc:
        print(f"[Forge3D Template] Could not auto-enable extension: {exc}")


def register() -> None:
    import bpy
    if _apply_forge3d_defaults not in bpy.app.handlers.load_factory_startup_post:
        bpy.app.handlers.load_factory_startup_post.append(_apply_forge3d_defaults)


def unregister() -> None:
    import bpy
    if _apply_forge3d_defaults in bpy.app.handlers.load_factory_startup_post:
        bpy.app.handlers.load_factory_startup_post.remove(_apply_forge3d_defaults)
