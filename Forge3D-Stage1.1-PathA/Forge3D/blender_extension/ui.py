"""Lightweight 3D Viewport sidebar panel (N-panel) for Forge3D (Blender 4.2–5.3+)."""
from __future__ import annotations

import threading
import bpy

from ._compat import shared_config, shared_schemas
from .client import request_plan
from .daemon import DaemonManager, check_daemon_health
from .executor import execute_action_plan
from .serializer import serialize_scene

APP_NAME = shared_config.APP_NAME
DEFAULT_HOST = shared_config.DEFAULT_HOST
DEFAULT_PORT = shared_config.DEFAULT_PORT
ActionPlan = shared_schemas.ActionPlan

_PENDING_PLAN: ActionPlan | None = None
_STATUS_LOCK = threading.Lock()
_DAEMON = DaemonManager()


class Forge3DProperties(bpy.types.PropertyGroup):
    prompt: bpy.props.StringProperty(name="Prompt", default="", description="Describe what to build or modify")
    host: bpy.props.StringProperty(name="Host", default=DEFAULT_HOST)
    port: bpy.props.IntProperty(name="Port", default=DEFAULT_PORT, min=1, max=65535)
    provider: bpy.props.EnumProperty(
        name="Provider",
        items=[
            ("mock", "Mock (Offline)", "Deterministic offline planner"),
            ("ollama", "Ollama (Local)", "Local OpenAI-compatible Ollama model"),
            ("openrouter", "OpenRouter", "Cloud models via OPENROUTER_API_KEY"),
        ],
        default="mock",
    )
    auto_start_daemon: bpy.props.BoolProperty(name="Auto-start Daemon", default=True)
    preview_before_run: bpy.props.BoolProperty(name="Preview & Approve", default=True)
    confirm_destructive: bpy.props.BoolProperty(name="Allow Delete", default=False)
    status_text: bpy.props.StringProperty(name="Status", default="Ready")


class FORGE3D_OT_daemon_start(bpy.types.Operator):
    bl_idname = "forge3d.daemon_start"
    bl_label = "Start Daemon"
    bl_description = "Start or connect to the local Forge3D AI orchestrator daemon"

    def execute(self, context):
        props = context.scene.forge3d
        host, port, provider = props.host, props.port, props.provider
        props.status_text = f"Starting {provider} daemon..."

        def worker():
            ok, msg = _DAEMON.ensure_started(host=host, port=port, provider=provider)
            bpy.app.timers.register(lambda: _set_status(msg if ok else f"Daemon error: {msg}"))

        threading.Thread(target=worker, daemon=True).start()
        return {"FINISHED"}


class FORGE3D_OT_daemon_stop(bpy.types.Operator):
    bl_idname = "forge3d.daemon_stop"
    bl_label = "Stop Daemon"
    bl_description = "Stop the Forge3D daemon managed by this Blender session"

    def execute(self, context):
        _DAEMON.stop()
        context.scene.forge3d.status_text = "Daemon stopped."
        return {"FINISHED"}


class FORGE3D_OT_daemon_health(bpy.types.Operator):
    bl_idname = "forge3d.daemon_health"
    bl_label = "Check"
    bl_description = "Check whether the local Forge3D AI daemon is reachable"

    def execute(self, context):
        props = context.scene.forge3d
        health = check_daemon_health(props.host, props.port)
        if health is None:
            props.status_text = f"Offline ({props.host}:{props.port})"
        else:
            props.status_text = f"Online ({health.get('provider', '?')} · v{health.get('version', '?')})"
        return {"FINISHED"}


class FORGE3D_OT_request_plan(bpy.types.Operator):
    bl_idname = "forge3d.request_plan"
    bl_label = "Plan / Run AI"
    bl_description = "Send prompt and compact scene snapshot to the local AI daemon"

    def execute(self, context):
        props = context.scene.forge3d
        if not props.prompt.strip():
            props.status_text = "Enter a prompt first."
            return {"CANCELLED"}
        snapshot = serialize_scene(context)
        prompt = props.prompt
        host, port, provider = props.host, props.port, props.provider
        auto_start = props.auto_start_daemon
        confirm = props.confirm_destructive
        preview = props.preview_before_run
        props.status_text = "Planning off main thread..."

        def worker():
            try:
                if auto_start:
                    ok, msg = _DAEMON.ensure_started(host=host, port=port, provider=provider)
                    if not ok:
                        bpy.app.timers.register(lambda: _set_status(f"Daemon error: {msg}"))
                        return
                plan = request_plan(prompt, snapshot, host=host, port=port, confirm_destructive=confirm)
            except Exception as exc:
                msg = f"Error: {exc}"
                bpy.app.timers.register(lambda: _set_status(msg))
                return

            def apply_on_main():
                global _PENDING_PLAN
                if preview:
                    with _STATUS_LOCK:
                        _PENDING_PLAN = plan
                    _set_status(f"Ready: {len(plan.actions)} action(s). Click Apply Plan.")
                    return None
                result = execute_action_plan(plan, allow_destructive=confirm)
                _set_status(f"Done: {result.executed} action(s)" if result.ok else f"Errors: {'; '.join(result.errors)}")
                return None

            bpy.app.timers.register(apply_on_main)

        threading.Thread(target=worker, daemon=True).start()
        return {"FINISHED"}


class FORGE3D_OT_apply_plan(bpy.types.Operator):
    bl_idname = "forge3d.apply_plan"
    bl_label = "Apply Plan"
    bl_description = "Execute the previewed AI action plan inside one undo checkpoint"

    def execute(self, context):
        global _PENDING_PLAN
        props = context.scene.forge3d
        with _STATUS_LOCK:
            plan = _PENDING_PLAN
            _PENDING_PLAN = None
        if plan is None:
            props.status_text = "No pending plan."
            return {"CANCELLED"}
        result = execute_action_plan(plan, allow_destructive=props.confirm_destructive)
        props.status_text = (
            f"Applied {result.executed} action(s) (Ctrl+Z to undo)"
            if result.ok else f"Errors: {'; '.join(result.errors)}"
        )
        return {"FINISHED"}


class FORGE3D_OT_undo(bpy.types.Operator):
    bl_idname = "forge3d.undo"
    bl_label = "Undo Last"
    bl_description = "Undo the most recent Blender / AI action"

    def execute(self, context):
        bpy.ops.ed.undo()
        context.scene.forge3d.status_text = "Undone."
        return {"FINISHED"}


class FORGE3D_PT_panel(bpy.types.Panel):
    bl_label = APP_NAME
    bl_idname = "FORGE3D_PT_panel"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = APP_NAME

    def draw(self, context):
        layout = self.layout
        props = context.scene.forge3d

        box = layout.box()
        box.label(text="Local AI Daemon", icon="WORLD")
        box.prop(props, "provider", text="")
        row = box.row(align=True)
        row.operator("forge3d.daemon_start", icon="PLAY")
        row.operator("forge3d.daemon_stop", icon="PAUSE")
        row.operator("forge3d.daemon_health", icon="FILE_REFRESH")

        layout.separator()
        layout.prop(props, "prompt", text="")
        row = layout.row(align=True)
        row.prop(props, "preview_before_run")
        row.prop(props, "confirm_destructive")
        row = layout.row(align=True)
        row.operator("forge3d.request_plan", icon="SHADERFX")
        row.operator("forge3d.apply_plan", icon="CHECKMARK")
        layout.operator("forge3d.undo", icon="LOOP_BACK")
        layout.label(text=props.status_text)


_CLASSES = (
    Forge3DProperties,
    FORGE3D_OT_daemon_start,
    FORGE3D_OT_daemon_stop,
    FORGE3D_OT_daemon_health,
    FORGE3D_OT_request_plan,
    FORGE3D_OT_apply_plan,
    FORGE3D_OT_undo,
    FORGE3D_PT_panel,
)


def _set_status(text: str):
    if bpy.context.scene and hasattr(bpy.context.scene, "forge3d"):
        bpy.context.scene.forge3d.status_text = text[:180]
    return None


def register() -> None:
    for cls in _CLASSES:
        bpy.utils.register_class(cls)
    bpy.types.Scene.forge3d = bpy.props.PointerProperty(type=Forge3DProperties)


def unregister() -> None:
    _DAEMON.stop()
    if hasattr(bpy.types.Scene, "forge3d"):
        del bpy.types.Scene.forge3d
    for cls in reversed(_CLASSES):
        bpy.utils.unregister_class(cls)
