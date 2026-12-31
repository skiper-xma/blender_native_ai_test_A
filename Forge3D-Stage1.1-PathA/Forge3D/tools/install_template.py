"""Install the Forge3D Application Template into Blender's user templates folder."""
from __future__ import annotations

import argparse
import os
from pathlib import Path
import shutil
import sys

ROOT = Path(__file__).resolve().parents[1]
TEMPLATE_SRC = ROOT / "app_template" / "Forge3D"


def default_blender_config_root() -> Path:
    if sys.platform == "win32":
        return Path(os.environ.get("APPDATA", Path.home() / "AppData" / "Roaming")) / "Blender Foundation" / "Blender"
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / "Blender"
    return Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config")) / "blender"


def install_template(blender_version: str, *, config_root: Path | None = None) -> Path:
    base = config_root or default_blender_config_root()
    dest = base / blender_version / "scripts" / "startup" / "bl_app_templates_user" / "Forge3D"
    if dest.exists():
        shutil.rmtree(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(TEMPLATE_SRC, dest)
    return dest


def main() -> None:
    parser = argparse.ArgumentParser(description="Install the Forge3D Blender Application Template")
    parser.add_argument("--blender-version", default="5.2", help="Blender major.minor folder (e.g. 4.2, 5.2, 5.3)")
    args = parser.parse_args()
    dest = install_template(args.blender_version)
    print(f"Installed Forge3D template to: {dest}")
    print("Launch with: blender --app-template Forge3D")


if __name__ == "__main__":
    main()
