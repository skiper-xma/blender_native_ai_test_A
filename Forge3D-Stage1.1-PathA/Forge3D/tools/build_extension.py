"""Build a self-contained Blender 4.2–5.3+ Extension ZIP (forge3d_extension.zip)."""
from __future__ import annotations

from pathlib import Path
import zipfile

ROOT = Path(__file__).resolve().parents[1]
OUT_ZIP = ROOT / "dist" / "forge3d_extension.zip"


def _add_tree(zf: zipfile.ZipFile, source: Path, archive_root: str = "") -> None:
    for path in sorted(source.rglob("*")):
        if not path.is_file() or "__pycache__" in path.parts or path.suffix in {".pyc", ".pyo"}:
            continue
        relative = path.relative_to(source).as_posix()
        archive_name = f"{archive_root}/{relative}" if archive_root else relative
        zf.write(path, archive_name)


def build_extension_zip(out_path: Path = OUT_ZIP) -> Path:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    ext_dir = ROOT / "blender_extension"
    shared_dir = ROOT / "shared"
    orchestrator_dir = ROOT / "orchestrator"

    required = (
        ext_dir / "blender_manifest.toml",
        ext_dir / "__init__.py",
        shared_dir / "__init__.py",
        shared_dir / "schemas.py",
        orchestrator_dir / "__init__.py",
        orchestrator_dir / "__main__.py",
        orchestrator_dir / "planner.py",
        orchestrator_dir / "server.py",
    )
    for path in required:
        if not path.is_file():
            raise FileNotFoundError(f"Required Forge3D runtime file missing: {path}")

    # Blender expects the manifest and extension __init__.py at ZIP root.
    # The extension is installed into a folder named after its manifest ID.
    with zipfile.ZipFile(out_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        _add_tree(zf, ext_dir)
        _add_tree(zf, shared_dir, "shared")
        _add_tree(zf, orchestrator_dir, "orchestrator")

    with zipfile.ZipFile(out_path, "r") as zf:
        names = set(zf.namelist())
        required_archive_files = {
            "blender_manifest.toml",
            "__init__.py",
            "shared/schemas.py",
            "orchestrator/__main__.py",
            "orchestrator/planner.py",
            "orchestrator/server.py",
        }
        missing = required_archive_files - names
        if missing:
            raise RuntimeError(f"Built ZIP is missing required runtime files: {', '.join(sorted(missing))}")

    return out_path


if __name__ == "__main__":
    zip_path = build_extension_zip()
    print(f"Built {zip_path} ({zip_path.stat().st_size} bytes)")
