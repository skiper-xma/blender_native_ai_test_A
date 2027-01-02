"""Build a self-contained Blender 4.2–5.3+ Extension ZIP (forge3d_extension.zip)."""
from __future__ import annotations

from pathlib import Path
import zipfile

ROOT = Path(__file__).resolve().parents[1]
OUT_ZIP = ROOT / "dist" / "forge3d_extension.zip"


def build_extension_zip(out_path: Path = OUT_ZIP) -> Path:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    ext_dir = ROOT / "blender_extension"
    shared_dir = ROOT / "shared"

    if not (ext_dir / "blender_manifest.toml").is_file():
        raise FileNotFoundError(f"Blender extension manifest not found: {ext_dir / 'blender_manifest.toml'}")
    if not (ext_dir / "__init__.py").is_file():
        raise FileNotFoundError(f"Blender extension entry point not found: {ext_dir / '__init__.py'}")

    with zipfile.ZipFile(out_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for path in sorted(ext_dir.rglob("*")):
            if not path.is_file() or "__pycache__" in path.parts or path.suffix in {".pyc", ".pyo"}:
                continue
            zf.write(path, path.relative_to(ext_dir).as_posix())

        for path in sorted(shared_dir.rglob("*")):
            if not path.is_file() or "__pycache__" in path.parts or path.suffix in {".pyc", ".pyo"}:
                continue
            zf.write(path, (Path("shared") / path.relative_to(shared_dir)).as_posix())

    with zipfile.ZipFile(out_path, "r") as zf:
        names = set(zf.namelist())
        if "blender_manifest.toml" not in names or "__init__.py" not in names:
            raise RuntimeError("Built ZIP is not a valid Blender extension layout: manifest and __init__.py must be at ZIP root.")

    return out_path


if __name__ == "__main__":
    zip_path = build_extension_zip()
    print(f"Built {zip_path} ({zip_path.stat().st_size} bytes)")
