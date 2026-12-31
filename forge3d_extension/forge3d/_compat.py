"""Resolve shared contracts inside a standalone extension ZIP or from the repo root."""
from __future__ import annotations

try:
    from .shared import config as shared_config  # type: ignore[import-not-found]
    from .shared import schemas as shared_schemas  # type: ignore[import-not-found]
except ImportError:
    from shared import config as shared_config
    from shared import schemas as shared_schemas

__all__ = ["shared_config", "shared_schemas"]
