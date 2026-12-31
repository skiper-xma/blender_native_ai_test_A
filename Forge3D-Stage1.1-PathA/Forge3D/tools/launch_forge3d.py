"""One-click Path A launcher: starts local AI daemon, launches Blender, cleans up on exit."""
from __future__ import annotations

import argparse
import os
from pathlib import Path
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from blender_extension.daemon import DaemonManager
from shared.config import APP_NAME, APP_VERSION, DEFAULT_HOST, DEFAULT_PORT


def find_blender_executable(explicit: str | None = None) -> str | None:
    if explicit:
        p = Path(explicit)
        return str(p) if p.is_file() else None
    found = shutil.which("blender")
    if found:
        return found
    candidates: list[Path] = []
    if sys.platform == "win32":
        pf = Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "Blender Foundation"
        if pf.is_dir():
            for child in sorted(pf.glob("Blender *"), reverse=True):
                candidates.append(child / "blender.exe")
    elif sys.platform == "darwin":
        candidates.append(Path("/Applications/Blender.app/Contents/MacOS/Blender"))
    else:
        for base in (Path("/opt"), Path.home() / "Applications"):
            if base.is_dir():
                for child in sorted(base.glob("blender*"), reverse=True):
                    candidates.append(child / "blender")
    for cand in candidates:
        if cand.is_file():
            return str(cand)
    return None


def main() -> int:
    parser = argparse.ArgumentParser(description=f"Launch {APP_NAME} v{APP_VERSION} (Path A standalone wrapper)")
    parser.add_argument("--blender", default=None, help="Explicit path to Blender executable")
    parser.add_argument("--provider", choices=("mock", "ollama", "openrouter"), default="mock")
    parser.add_argument("--host", default=DEFAULT_HOST)
    parser.add_argument("--port", type=int, default=DEFAULT_PORT)
    parser.add_argument("--no-template", action="store_true", help="Launch stock startup instead of --app-template Forge3D")
    args = parser.parse_args()

    blender_exe = find_blender_executable(args.blender)
    if not blender_exe:
        print("Blender executable not found. Pass --blender /path/to/blender or add Blender to PATH.")
        return 1

    manager = DaemonManager(repo_root=ROOT)
    ok, msg = manager.ensure_started(host=args.host, port=args.port, provider=args.provider)
    print(f"[{APP_NAME}] Daemon: {msg}")
    if not ok:
        return 1

    cmd = [blender_exe]
    if not args.no_template:
        cmd.extend(["--app-template", APP_NAME])
    try:
        print(f"[{APP_NAME}] Launching: {' '.join(cmd)}")
        return subprocess.call(cmd)
    finally:
        manager.stop()
        print(f"[{APP_NAME}] Daemon stopped.")


if __name__ == "__main__":
    raise SystemExit(main())
