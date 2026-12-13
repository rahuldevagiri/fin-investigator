"""Evaluate the from-scratch MinHash + LSH near-duplicate detector on the real corpus.

1. Chunk every document in the manifest, MinHash every chunk, add chunks to the LSH index in
   filing-date order and record near-duplicates (estimated Jaccard >= threshold).
2. Ground truth for ONE company (all pairs, exact Jaccard): how many true near-duplicate pairs
   did LSH find (recall), and how close is the MinHash estimate to the exact value?

Run:  python -m experiments.dedup_check
Writes results/dedup_pairs.csv and results/dedup_check.json
"""
from __future__ import annotations

import csv
import itertools
import json
import time

from src.ingest.chunker import chunk_document
from src.ingest.dedup import (LSHIndex, MinHasher, candidate_probability, estimated_jaccard,
                              jaccard, shingles)
from src.ingest.loader import load_document
from src.utils.config import load_config
from src.utils.logging_setup import get_logger

log = get_logger("dedup_check")
cfg = load_config()
THRESHOLD = cfg["dedup"]["jaccard_threshold"]
GROUND_TRUTH_TICKER = "AAPL"


def main() -> None:
    with cfg.path("manifest").open(encoding="utf-8") as f:
        manifest = sorted(csv.DictReader(f), key=lambda r: (r["filing_date"] or "9999", r["local_path"]))

    hasher, lsh = MinHasher(), LSHIndex()
    items = []                     # one dict per chunk
    pairs = []                     # detected near-duplicates
    start = time.monotonic()
    for row in manifest:
        doc = load_document(row["local_path"])
        for chunk in chunk_document(doc):
            item_id = len(items)
            sh = shingles(chunk.text)
            sig = hasher.signature(sh)
            match = lsh.find_duplicate(sig, THRESHOLD)
            if match:
                original, est = match
                pairs.append({"chunk": item_id, "duplicate_of": original, "estimated_jaccard": round(est, 3),
                              "exact_jaccard": round(jaccard(sh, items[original]["shingles"]), 3),
                              "doc": row["local_path"], "doc_of_original": items[original]["doc"],
                              "section": chunk.section_title[:60], "text_start": chunk.text[:80]})
            lsh.add(item_id, sig)
            items.append({"doc": row["local_path"], "ticker": row["ticker"], "shingles": sh, "sig": sig})
    seconds = time.monotonic() - start
    log.info("%d chunks, %d near-duplicates found in %.1f s", len(items), len(pairs), seconds)

    # Ground truth on one company: exact Jaccard for ALL pairs of its chunks
    ids = [i for i, it in enumerate(items) if it["ticker"] == GROUND_TRUTH_TICKER]
    true_pairs, errors = set(), []
    for i, j in itertools.combinations(ids, 2):
        exact = jaccard(items[i]["shingles"], items[j]["shingles"])
        if exact >= THRESHOLD:
            true_pairs.add((i, j))
        if exact >= 0.5:
            errors.append(abs(estimated_jaccard(items[i]["sig"], items[j]["sig"]) - exact))
    found_pairs = {(p["duplicate_of"], p["chunk"]) for p in pairs}
    # a chunk is linked to ONE original; count a true pair as found if either chunk was linked to the other
    found = sum(1 for (i, j) in true_pairs if (i, j) in found_pairs or (j, i) in found_pairs)
    covered = sum(1 for (i, j) in true_pairs
                  if any(p["chunk"] == j for p in pairs))      # later chunk flagged at all

    summary = {
        "n_chunks": len(items), "n_near_duplicates": len(pairs), "seconds": round(seconds, 1),
        "threshold": THRESHOLD, "bands": cfg["dedup"]["lsh_bands"], "num_perm": cfg["dedup"]["minhash_num_perm"],
        "ground_truth_company": GROUND_TRUTH_TICKER, "ground_truth_chunks": len(ids),
        "ground_truth_pairs_compared": len(ids) * (len(ids) - 1) // 2,
        "true_near_duplicate_pairs": len(true_pairs),
        "pairs_linked_directly": found,
        "pairs_whose_later_chunk_was_flagged": covered,
        "minhash_mean_abs_error_for_pairs_with_J_ge_0.5": round(sum(errors) / len(errors), 4) if errors else None,
        "n_pairs_for_error": len(errors),
        "s_curve": {str(j): round(candidate_probability(j), 4) for j in (0.3, 0.5, 0.7, 0.8, 0.9)},
        "config_hash": cfg.hash,
    }
    results = cfg.path("results_dir")
    results.mkdir(exist_ok=True)
    with (results / "dedup_pairs.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(pairs[0]) if pairs else ["chunk"])
        writer.writeheader()
        writer.writerows(pairs)
    (results / "dedup_check.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    log.info("Summary: %s", json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
