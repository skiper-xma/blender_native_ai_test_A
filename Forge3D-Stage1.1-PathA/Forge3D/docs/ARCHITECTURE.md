# Forge3D Stage 0 Architecture

Forge3D keeps Blender's engine intact and separates AI orchestration across a clean local process boundary.

## Process Boundary
```
Blender 4.x (blender_extension/)  <-- localhost HTTP JSON (127.0.0.1:8765) -->  orchestrator/ (Python daemon)
                 \                                                               /
                  +------------------- shared/ (pure-Python schemas) ------------+
```

## Layers
1. **`shared/` (UI- & Blender-agnostic, zero `bpy` imports)**
   - `config.py`: single display-name constant (`APP_NAME = "Forge3D"`), version, default host/port/token budget.
   - `schemas.py`: `ObjectSummary`, `SceneSnapshot`, `ActionCall`, `ActionPlan`, `ActionResult`, `ProviderConfig`, and strict validators (`validate_action_call`, `validate_action_plan`).
2. **`orchestrator/` (out-of-process daemon, zero `bpy` imports)**
   - `compressor.py`: sorts active/selected/prompt-mentioned objects first, trims `SceneSnapshot` to token budget, and provides a bounded LRU `PlanCache`.
   - `planner.py`: `MockProvider` (deterministic offline), `OpenAICompatibleProvider` (OpenRouter / Ollama), and `ActionPlanner`.
   - `server.py`: stdlib `ThreadingHTTPServer` exposing `GET /health` and `POST /plan`.
3. **`blender_extension/` (Blender 4.x Python Extension)**
   - `serializer.py`: extracts compact scene snapshots without raw vertex or node-graph dumps.
   - `executor.py`: executes the 6 typed actions on Blender's main thread inside one `bpy.ops.ed.undo_push(...)` checkpoint. **No blind `exec()`.**
   - `client.py`: localhost HTTP client invoked off the UI thread.
   - `ui.py`: minimal 3D Viewport sidebar (`N` panel) with prompt input, preview/approve toggle, delete confirmation toggle, execute/apply/undo buttons, and status readout.

## Stage 0 Typed Actions
- `create_primitive` (`cube`, `sphere`, `cylinder`, `plane`, `torus`)
- `transform_object` (`absolute` or `delta`)
- `add_modifier` (`BEVEL`, `SUBSURF`, `SOLIDIFY`, `ARRAY`)
- `set_basic_material` (Principled BSDF base color, metallic, roughness)
- `add_light` (`POINT`, `AREA`, `SUN`, `SPOT`)
- `delete_object` (blocked unless `confirmed=True` / explicit confirmation)
