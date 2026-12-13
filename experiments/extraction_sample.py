"""Run entity + relation extraction over the whole corpus and draw a sample to verify by hand.

Writes:
- results/extraction_stats.json   counts of entities and relations per company and type
- results/relation_sample.csv     30 relations (stratified by predicate, seeded) with empty
                                  columns "correct" (y/n) and "note" for MANUAL checking.
Precision = share of "y" in the sample; it is computed by the student after labelling,
not by this script (a script cannot know whether an extraction is right).

XBRL company-facts documents are skipped: their numbers are already structured (facts table).

Run:  python -m experiments.extraction_sample
"""
from __future__ import annotations

import csv
import json
import random
import time
from collections import Counter, defaultdict

from src.ingest.chunker import chunk_document
from src.ingest.extract import dedupe_relations, extract
from src.ingest.loader import load_document
from src.ingest.metadata import metadata_for
from src.utils.config import load_config
from src.utils.logging_setup import get_logger

log = get_logger("extraction_sample")
cfg = load_config()
SAMPLE_SIZE = 30


def main() -> None:
    with cfg.path("manifest").open(encoding="utf-8") as f:
        manifest = [r for r in csv.DictReader(f) if r["form"] != "XBRL-FACTS"]

    start = time.monotonic()
    entity_counts = defaultdict(Counter)
    relations = []
    for row in manifest:
        meta = metadata_for(row["local_path"])
        chunks = chunk_document(load_document(row["local_path"]))
        for entities, rels in extract([c.text for c in chunks], meta["company"]):
            entity_counts[row["ticker"]].update(e["label"] for e in entities)
            for r in rels:
                relations.append({"ticker": row["ticker"], "doc": row["local_path"], **r})
        log.info("%s %s %s: %d chunks", row["ticker"], row["form"], row["fiscal_period"], len(chunks))
    # dedupe per document (chunk overlap repeats sentences)
    unique = []
    for doc in dict.fromkeys(r["doc"] for r in relations):
        unique += dedupe_relations([r for r in relations if r["doc"] == doc])
    seconds = time.monotonic() - start

    stats = {
        "documents": len(manifest), "seconds": round(seconds, 1),
        "entities_per_company": {t: dict(c.most_common()) for t, c in entity_counts.items()},
        "relations_per_predicate": dict(Counter(r["predicate"] for r in unique).most_common()),
        "relations_per_company": dict(Counter(r["ticker"] for r in unique).most_common()),
        "config_hash": cfg.hash,
    }

    # stratified sample: up to SAMPLE_SIZE / n_predicates per predicate, rest filled at random
    rng = random.Random(cfg["project"]["seed"])
    by_predicate = defaultdict(list)
    for r in unique:
        by_predicate[r["predicate"]].append(r)
    per_predicate = SAMPLE_SIZE // len(by_predicate)
    sample = []
    for rels in by_predicate.values():
        sample += rng.sample(rels, min(per_predicate, len(rels)))
    rest = [r for r in unique if r not in sample]
    sample += rng.sample(rest, SAMPLE_SIZE - len(sample))

    results = cfg.path("results_dir")
    fields = ["ticker", "predicate", "subject", "object", "scope", "value", "period", "evidence", "doc",
              "correct", "note"]
    with (results / "relation_sample.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        for r in sample:
            writer.writerow({**r, "evidence": r["evidence"].replace("\n", " / "), "correct": "", "note": ""})
    (results / "extraction_stats.json").write_text(json.dumps(stats, indent=2), encoding="utf-8")
    log.info("Stats: %s", json.dumps({k: stats[k] for k in ("seconds", "relations_per_predicate",
                                                           "relations_per_company")}))


if __name__ == "__main__":
    main()
