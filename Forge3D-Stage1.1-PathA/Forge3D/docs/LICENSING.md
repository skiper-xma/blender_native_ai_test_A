# Forge3D Licensing & GPL Boundary Notes

Blender is licensed under the **GNU General Public License (GPL)**. Because Forge3D Stage 0 runs as a **Blender Python extension** communicating with an **out-of-process local daemon** over localhost HTTP JSON:

1. `blender_extension/` imports `bpy` and is designed to remain GPL-compatible.
2. `orchestrator/` and `shared/` have **zero `bpy` imports** and run as a separate process over a documented JSON protocol.
3. If you later fork and distribute a modified Blender binary, you must comply with Blender's GPL source-code obligations for the distributed fork and any code linked into it.
4. Keep provider SDKs, API keys, and cloud billing services strictly outside the Blender process.

*Note: This document is an engineering architecture note, not legal advice.*
