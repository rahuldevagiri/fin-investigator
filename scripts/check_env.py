"""Phase 0 sanity check: Python version, config, logging, key packages, .env, Ollama.

Run from the project root:
    python -m scripts.check_env
"""
from __future__ import annotations

import importlib
import os
import platform
import sys

import requests

from src.utils.config import load_config
from src.utils.logging_setup import get_logger

log = get_logger("check_env")

# import name -> what we use it for
PACKAGES = {
    "yaml": "config",
    "bs4": "HTML parsing",
    "lxml": "HTML parser backend",
    "pypdf": "PDF parsing",
    "spacy": "NER",
    "sklearn": "TF-IDF + Logistic Regression",
    "numpy": "arrays",
    "pandas": "tables / CSV results",
    "faiss": "vector index",
    "torch": "transformer runtime",
    "transformers": "fine-tuning / NLI",
    "sentence_transformers": "dense embeddings",
    "streamlit": "UI",
    "rapidfuzz": "fuzzy evidence matching",
    "matplotlib": "plots",
    "psutil": "memory measurements",
}


def main() -> int:
    cfg = load_config()
    ok = True

    log.info("Python %s on %s", platform.python_version(), platform.platform())
    if sys.version_info[:2] != (3, 11):
        log.warning("Expected Python 3.11; activate .venv first")
        ok = False

    log.info("Config loaded from %s (hash %s)", cfg["_path"], cfg.hash)

    for module, purpose in PACKAGES.items():
        try:
            mod = importlib.import_module(module)
            log.info("OK   %-22s %-10s (%s)", module, getattr(mod, "__version__", "?"), purpose)
        except ImportError as exc:
            log.error("MISSING %s (%s): %s", module, purpose, exc)
            ok = False

    try:
        import spacy

        spacy.load("en_core_web_sm")
        log.info("OK   spaCy model en_core_web_sm")
    except OSError:
        log.error("spaCy model missing: python -m spacy download en_core_web_sm")
        ok = False

    ua = os.getenv(cfg["edgar"]["user_agent_env"], "")
    if not ua or "example.com" in ua:
        log.error("EDGAR_USER_AGENT not set in .env (needed from Phase 1)")
        ok = False  
    else:
        log.info("OK   EDGAR_USER_AGENT is set")

    base = cfg["llm"]["ollama_base_url"]
    try:
        tags = requests.get(f"{base}/api/tags", timeout=5).json()
        names = [m["name"] for m in tags.get("models", [])]
        log.info("OK   Ollama reachable, models: %s", ", ".join(names) or "(none)")
        if cfg["llm"]["model"] not in names:
            log.warning("Configured model %s is not pulled", cfg["llm"]["model"])
    except requests.RequestException:
        log.warning("Ollama not reachable at %s (the app still works in extractive mode)", base)

    log.info("RESULT: %s", "all checks passed" if ok else "some checks FAILED, see above")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
