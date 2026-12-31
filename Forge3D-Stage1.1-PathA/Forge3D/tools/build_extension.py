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
    with zipfile.ZipFile(out_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for p in sorted(ext_dir.rglob("*")):
            if not p.is_file() or "__pycache__" in p.parts or p.suffix in {".pyc", ".pyo"}:
                continue
            zf.write(p, (Path("forge3d") / p.relative_to(ext_dir)).as_posix())
        for p in sorted(shared_dir.rglob("*")):
            if not p.is_file() or "__pycache__" in p.parts or p.suffix in {".pyc", ".pyo"}:
                continue
            zf.write(p, (Path("forge3d") / "shared" / p.relative_to(shared_dir)).as_posix())
    return out_path


if __name__ == "__main__":
    zip_path = build_extension_zip()
    print(f"Built {zip_path} ({zip_path.stat().st_size} bytes)")
