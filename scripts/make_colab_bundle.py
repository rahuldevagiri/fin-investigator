"""Pack what the Colab notebook needs into one zip (no raw filings, no database, no secrets).

Contents: src/**/*.py, configs/default.yaml, data/nlu/intent_*.csv, eval/queries.jsonl
Run:  python -m scripts.make_colab_bundle     -> colab_bundle.zip in the project root (gitignored)
"""
from __future__ import annotations

import zipfile

from src.utils.config import PROJECT_ROOT, load_config
from src.utils.logging_setup import get_logger

log = get_logger(__name__)
cfg = load_config()


def main() -> None:
    files = sorted((PROJECT_ROOT / "src").rglob("*.py"))
    files += [PROJECT_ROOT / "configs" / "default.yaml", PROJECT_ROOT / cfg["eval"]["queries"]]
    files += sorted((PROJECT_ROOT / cfg["nlu"]["intent_data_dir"]).glob("intent_*.csv"))
    out = PROJECT_ROOT / "colab_bundle.zip"
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for f in files:
            z.write(f, f.relative_to(PROJECT_ROOT).as_posix())
    log.info("wrote %s (%d files, %.0f KB)", out.name, len(files), out.stat().st_size / 1024)


if __name__ == "__main__":
    main()
