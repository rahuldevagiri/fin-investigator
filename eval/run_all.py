"""One command for the whole evaluation (master prompt, Section 4): every step writes to results/.

Each step runs as its own Python process, one after the other. Why separate processes? The laptop
has 7.4 GB of RAM: when a step ends, its models (embeddings, NLI, LLM client) are freed before the
next step starts.

Run:  python -m eval.run_all --config configs/default.yaml             (everything)
      python -m eval.run_all --no-llm                                    (skip steps that need Ollama)
      python -m eval.run_all --only retrieval_eval verifier_pairs        (chosen steps)
      python -m eval.run_all --list                                      (show the steps)

Steps are added here phase by phase; a step that fails is logged and the next one still runs.
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from dataclasses import dataclass
from datetime import datetime, timezone

from src.utils.config import CONFIG_ENV_VAR, PROJECT_ROOT, load_config
from src.utils.logging_setup import get_logger

log = get_logger(__name__)


@dataclass
class Step:
    name: str
    args: list[str]          # python -m <args>
    llm: bool = False        # needs Ollama
    note: str = ""


STEPS = [
    Step("hardware", ["experiments.hardware"], note="machine and software -> hardware.json"),
    Step("retrieval_dev", ["eval.run_retrieval", "--set", "dev"], note="strategies on dev"),
    Step("retrieval_eval", ["eval.run_retrieval", "--set", "eval"], note="strategies on eval"),
    Step("multistep_ablation", ["experiments.multistep_ablation"], note="single-pass vs multi-step"),
    Step("verifier_pairs", ["experiments.verifier_eval", "--set", "eval"], note="verifier P/R/F1"),
    Step("abstention", ["experiments.verifier_eval", "--abstention"], llm=True, note="abstention accuracy"),
    Step("retrieval_grid", ["experiments.retrieval_grid"], note="embedding / index / chunk size / k (~40 min)"),
    Step("llm_grid", ["experiments.llm_grid", "--fresh"], llm=True, note="LLM size and context (~50 min)"),
    Step("full_eval", ["experiments.full_eval", "--fresh"], llm=True,
         note="full system vs baselines and ablations, 60 questions (~3 h)"),
]


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the full evaluation")
    parser.add_argument("--config", default="configs/default.yaml")
    parser.add_argument("--only", nargs="*", help="run only these steps")
    parser.add_argument("--no-llm", action="store_true", help="skip the steps that need Ollama")
    parser.add_argument("--list", action="store_true", help="list the steps and exit")
    args = parser.parse_args()
    if args.list:
        for s in STEPS:
            print(f"{s.name:20} {'LLM ' if s.llm else '    '} python -m {' '.join(s.args)}   # {s.note}")
        return

    cfg = load_config(args.config)                       # fails early if the file is wrong
    env = dict(os.environ, **{CONFIG_ENV_VAR: cfg["_path"]})
    unknown = set(args.only or []) - {s.name for s in STEPS}
    if unknown:
        parser.error(f"unknown steps: {sorted(unknown)}")
    chosen = [s for s in STEPS if (not args.only or s.name in args.only) and not (args.no_llm and s.llm)]

    runs = []
    for s in chosen:
        log.info("=== %s: python -m %s", s.name, " ".join(s.args))
        start = time.perf_counter()
        code = subprocess.run([sys.executable, "-m", *s.args], cwd=PROJECT_ROOT, env=env).returncode
        seconds = round(time.perf_counter() - start, 1)
        runs.append({"step": s.name, "exit_code": code, "seconds": seconds})
        (log.info if code == 0 else log.error)("%s finished: exit %d, %.1f s", s.name, code, seconds)

    out = cfg.path("results_dir") / "run_all.json"
    out.write_text(json.dumps({"generated": f"{datetime.now(timezone.utc):%Y-%m-%d %H:%M} UTC",
                               "config": cfg["_path"], "config_hash": cfg.hash, "steps": runs}, indent=2),
                   encoding="utf-8")
    failed = [r["step"] for r in runs if r["exit_code"] != 0]
    log.info("all done: %d steps, failed: %s -> %s", len(runs), failed or "none", out)
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
