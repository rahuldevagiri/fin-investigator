"""One shared logging setup for the whole project.

Every module does:
    from src.utils.logging_setup import get_logger
    log = get_logger(__name__)
    log.info("Indexed %d chunks in %.2f s", n, seconds)

Messages go to the console and to logs/app.log (format and level come from the config).
"""
from __future__ import annotations

import logging

from src.utils.config import Config, load_config

_configured = False


def setup_logging(cfg: Config | None = None) -> None:
    """Configure the root logger once (later calls do nothing)."""
    global _configured
    if _configured:
        return
    cfg = cfg or load_config()
    log_cfg = cfg["logging"]

    logs_dir = cfg.path("logs_dir")
    logs_dir.mkdir(parents=True, exist_ok=True)

    formatter = logging.Formatter(log_cfg["format"])

    console = logging.StreamHandler()
    console.setFormatter(formatter)

    file_handler = logging.FileHandler(logs_dir / log_cfg["file_name"], encoding="utf-8")
    file_handler.setFormatter(formatter)

    root = logging.getLogger()
    root.setLevel(log_cfg["level"])
    root.addHandler(console)
    root.addHandler(file_handler)

    # Third-party libraries are very chatty at INFO level.
    for noisy in ("urllib3", "httpx", "httpx2", "huggingface_hub", "filelock",
                  "sentence_transformers", "transformers", "faiss.loader", "pypdf"):
        logging.getLogger(noisy).setLevel(logging.WARNING)

    _configured = True


def get_logger(name: str) -> logging.Logger:
    """Return a named logger, setting up logging on first use."""
    setup_logging()
    return logging.getLogger(name)
