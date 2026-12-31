# Forge3D — Stage 1 (Path A: Standalone Wrapper & Auto-Daemon)

Forge3D wraps **stock Blender 4.2–5.3+** (including **5.2 LTS** and **5.3**) with a managed local AI daemon, a drag-and-drop Blender Extension, and a branded **Application Template** — giving you a one-click standalone experience without a C/C++ Blender fork.

## Quick Start (One-Click Path A)

1. Build & install the Extension into Blender 4.2–5.3+:
   ```bash
   python3 tools/build_extension.py
   ```
   Drag `dist/forge3d_extension.zip` into Blender (or **Edit → Preferences → Get Extensions → Install from Disk**).

2. Install the branded Application Template (optional but recommended):
   ```bash
   python3 tools/install_template.py --blender-version 5.2
   ```

3. Launch **Forge3D** (auto-starts daemon, opens Blender, stops daemon on exit):
   ```bash
   python3 tools/launch_forge3d.py --provider mock
   ```
   Use `--provider ollama` for free local models or `--provider openrouter` (with `OPENROUTER_API_KEY`).

## Manual Extension-Only Workflow
Inside the 3D Viewport sidebar (`N` → **Forge3D** tab):
- Pick your provider (`Mock`, `Ollama`, or `OpenRouter`) and click **Start Daemon** (or just click **Plan / Run AI** — auto-start is enabled by default).
- Test prompt: `Create a matte dark-blue rounded cube with a soft area light above it`
- Click **Apply Plan**, then press **`Ctrl+Z`** to undo the entire turn cleanly.

## Run Headless Tests (No Blender Required)
```bash
python3 -m compileall -q .
python3 -m unittest discover -s tests -v
```
