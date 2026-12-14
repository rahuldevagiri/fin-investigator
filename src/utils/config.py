"""Load the YAML config and resolve project paths.

Usage:
    from src.utils.config import load_config, PROJECT_ROOT
    cfg = load_config()                 # configs/default.yaml
    raw_dir = cfg.path("raw_dir")       # absolute pathlib.Path
"""
from __future__ import annotations

import hashlib
import os
from pathlib import Path
from typing import Any

import yaml
from dotenv import load_dotenv

# This file is src/utils/config.py, so the project root is two folders up from src/.
PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CONFIG = PROJECT_ROOT / "configs" / "default.yaml"
# eval/run_all.py sets this, so every script it starts reads the same config file
CONFIG_ENV_VAR = "FININV_CONFIG"


class Config(dict):
    """A plain dict with two helpers: path lookup and a short hash for result files."""

    def path(self, key: str) -> Path:
        """Return paths.<key> as an absolute path under the project root."""
        return PROJECT_ROOT / self["paths"][key]

    @property
    def hash(self) -> str:
        """First 8 hex chars of the SHA-256 of the config file.

        Saved next to every result so we always know which settings produced it.
        """
        return self["_hash"]


def load_config(config_path: str | Path | None = None) -> Config:
    """Read the YAML config and load secrets from .env into environment variables."""
    path = Path(config_path or os.environ.get(CONFIG_ENV_VAR) or DEFAULT_CONFIG)
    if not path.is_absolute():
        path = PROJECT_ROOT / path

    raw_text = path.read_text(encoding="utf-8")
    data: dict[str, Any] = yaml.safe_load(raw_text)

    cfg = Config(data)
    cfg["_hash"] = hashlib.sha256(raw_text.encode("utf-8")).hexdigest()[:8]
    cfg["_path"] = str(path)

    # .env holds the EDGAR User-Agent and optional API keys; it is never committed.
    load_dotenv(PROJECT_ROOT / ".env")
    return cfg
