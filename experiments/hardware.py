"""Record the machine all Phase 9 measurements were taken on -> results/hardware.json.

Also lists the local Ollama models (name and size), because the LLM grid depends on them.

Run:  python -m experiments.hardware
"""
from __future__ import annotations

import json
from datetime import datetime, timezone

import requests

from src.utils.config import load_config
from src.utils.logging_setup import get_logger
from src.utils.profiling import hardware_info

log = get_logger(__name__)
cfg = load_config()


def ollama_models() -> list[dict] | str:
    """Installed Ollama models, or a short note if Ollama is not running."""
    try:
        reply = requests.get(f"{cfg['llm']['ollama_base_url'].rstrip('/')}/api/tags", timeout=5)
        reply.raise_for_status()
    except requests.RequestException as err:
        return f"Ollama not reachable: {type(err).__name__}"
    return [{"name": m["name"], "size_mb": round(m["size"] / 2**20)} for m in reply.json()["models"]]


def main() -> None:
    info = hardware_info()
    info["ollama_models"] = ollama_models()
    info["generated"] = f"{datetime.now(timezone.utc):%Y-%m-%d %H:%M} UTC"
    info["config_hash"] = cfg.hash
    out = cfg.path("results_dir") / "hardware.json"
    out.write_text(json.dumps(info, indent=2), encoding="utf-8")
    log.info("wrote %s", out)
    print(json.dumps(info, indent=2))                # small CLI table


if __name__ == "__main__":
    main()
