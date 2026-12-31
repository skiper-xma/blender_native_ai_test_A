"""Forge3D Blender 4.2–5.3+ extension entrypoint (GPL-compatible boundary)."""
from __future__ import annotations

from ._compat import shared_config

bl_info = {
    "name": f"{shared_config.APP_NAME} AI Studio",
    "author": "Forge3D Contributors",
    "version": (0, 2, 0),
    "blender": (4, 2, 0),
    "location": f"View3D > Sidebar > {shared_config.APP_NAME}",
    "description": "Prompt-driven, undo-safe native Blender actions via local AI daemon.",
    "category": "3D View",
}


def register() -> None:
    from . import ui
    ui.register()


def unregister() -> None:
    from . import ui
    ui.unregister()
