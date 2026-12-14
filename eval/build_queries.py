"""Build the evaluation set from the hand-edited draft, check it, and write the verification checklist.

Input:  eval/queries_draft.yaml   (written by hand: queries, reference answers, evidence snippets,
                                   numbers to cross-check, and the student's verification record)
Output: eval/queries.jsonl        (one query per line, the format the evaluation reads)
        eval/VERIFICATION_CHECKLIST.md
        results/eval_set_build.json (summary of the automatic checks)

Automatic checks (they do NOT verify an entry; only the student does, in the draft's
`verification` block):
  1. Evidence: every snippet must occur in a document of the given company / form / period
     (whitespace, case and quote style ignored). Its doc_id and section are filled in here, so
     relevance is defined by document + section + snippet, not by chunk id.
  2. XBRL: every number listed under `xbrl` is compared with the XBRL company facts
     (USD values are written in millions in the draft, EPS in USD per share).
  3. Counts per category against config eval.category_targets; ids must be unique.

Run:  python -m eval.build_queries              (eval set)
      python -m eval.build_queries --set dev    (dev set, config eval.dev; adds checks 4 and 5)
  4. Dev set only: no evidence snippet and no id shared with the eval set.
  5. Dev set only: no query closer than eval.dev.max_eval_similarity (cosine, bge-small) to an
     eval query. This catches near-copies only; the facts are kept apart by check 4.
The build stops with an error list if a snippet is not found, so nothing unverifiable is written.
"""
from __future__ import annotations

import argparse
import json
import re
from collections import Counter
from datetime import datetime, timezone

import yaml

from eval.evidence import Corpus
from src.reasoning.facts import lookup
from src.retrieval.temporal import Period
from src.utils.config import PROJECT_ROOT, load_config
from src.utils.logging_setup import get_logger

log = get_logger(__name__)
cfg = load_config()
E = cfg["eval"]
CATEGORIES = list(E["category_targets"])
SETS = {"eval": {"draft": E["draft"], "queries": E["queries"], "checklist": E["checklist"],
                 "category_targets": E["category_targets"], "report": "eval_set_build.json"},
        "dev": {**E["dev"], "report": "dev_set_build.json"}}
PERIOD_RE = re.compile(r"^(?:Q([1-4]) )?FY(\d{4})$")
PER_SHARE_METRICS = {"eps_diluted"}
VERIFICATION_STATUSES = ["pending", "verified", "corrected", "rejected"]


def parse_period(label: str) -> Period:
    m = PERIOD_RE.match(label.strip())
    if not m:
        raise ValueError(f"period must look like 'FY2023' or 'Q2 FY2024', got {label!r}")
    return Period(int(m.group(2)), int(m.group(1)) if m.group(1) else None)


ROW_VALUE_RE = re.compile(r"\(?\$?\s*(\d[\d,]*(?:\.\d+)?)%?\)?")


def table_row(snippet: str) -> tuple[str, str] | None:
    """'Total net sales | 383,285 | 394,328' -> ('Total net sales', '383,285'); None if not a row."""
    cells = [c.strip() for c in snippet.split("|")]
    if len(cells) < 2 or not re.search(r"[A-Za-z]", cells[0]):
        return None
    m = ROW_VALUE_RE.fullmatch(cells[1])
    return (cells[0], m.group(1)) if m else None


def row_occurrences(corpus: Corpus, ticker: str, label: str, value: str) -> list[list[int]]:
    """Every table row (one line of text) that starts with `label` and contains `value` as a cell."""
    pattern = re.compile(r"(?m)^[ \t]*" + re.escape(label) + r"(?: \(\d\))?[ \t]*\|[^\n]*?\|?[ \t]*\(?\$?[ \t]*"
                         + re.escape(value) + r"(?![\d,])[^\n]*$")
    found = []
    for doc_id, d in corpus.docs.items():
        if ticker and d["ticker"] != ticker:
            continue
        found += [[doc_id, m.start(), m.end()] for m in pattern.finditer(corpus.text(doc_id))]
    return found


def check_evidence(corpus: Corpus, entry: dict, errors: list[str]) -> list[dict]:
    """Locate every evidence snippet; return the evidence list with doc_id and section filled in."""
    located = []
    for ev in entry.get("evidence", []):
        matches = corpus.find(ev["snippet"], ev.get("ticker", ""), ev.get("form", ""), ev.get("period", ""))
        if not matches:
            errors.append(f"{entry['id']}: snippet not found in {ev.get('ticker')} {ev.get('form')} "
                          f"{ev.get('period')}: {ev['snippet']!r}")
            continue
        first = matches[0]
        doc = corpus.docs[first.doc_id]
        # every place in the same company's documents with this exact text (e.g. a FY2023 number
        # repeated in the FY2024 10-K and the 8-K): a chunk covering any of them is relevant
        occurrences = [[m.doc_id, m.start, m.start + len(m.text)] for m in corpus.find(ev["snippet"], ev.get("ticker", ""))]
        # a table row states a fact that other tables repeat in another layout ("Total net sales |
        # $383,285 | (3)%" in MD&A, "Total net sales | 383,285 | 394,328" in Item 8): every row with
        # the same line-item label that contains the same value counts too (also as a comparative
        # column of a later filing, which states the same fact). Applied to ALL table-row
        # snippets by this rule, never chosen per query.
        row = table_row(ev["snippet"])
        if row:
            occurrences += [o for o in row_occurrences(corpus, ev.get("ticker", ""), *row) if o not in occurrences]
        located.append({"doc_id": first.doc_id, "ticker": first.ticker, "form": first.form,
                        "period": first.fiscal_period, "section": first.section, "snippet": ev["snippet"],
                        "url": doc["url"], "n_occurrences": len(matches),
                        "occurrences": occurrences, "context": first.context})
    return located


def check_xbrl(conn, entry: dict) -> list[dict]:
    """Compare each draft number with the XBRL facts (all filings, restatements included)."""
    results = []
    for x in entry.get("xbrl", []):
        expected = float(x["value"]) * (1 if x["metric"] in PER_SHARE_METRICS else 1_000_000)
        facts = lookup(conn, [x["ticker"]], [x["metric"]], [parse_period(x["period"])])
        values = [f.raw_value for f in facts]
        close = [v for v in values if v and abs(v - expected) / abs(v) <= E["numeric_rel_tolerance"]]
        status = "no_fact" if not values else ("match" if close else "MISMATCH")
        results.append({**x, "status": status, "xbrl_values": values,
                        "notes": [f"{f.value} ({f.form} filed {f.filed}, {f.note})" for f in facts]})
    return results


def verification_record(d: dict) -> dict:
    """The student's verification from the draft, with defaults. YAML reads 2026-12-14 as a date
    object, so every value is turned into text for JSON."""
    record = {"method": "xbrl_auto" if d.get("xbrl") else "manual",
              "status": "pending", "verified_by": None, "date": None, "notes": ""}
    record.update({k: (str(v) if v is not None else None) for k, v in (d.get("verification") or {}).items()})
    if record["status"] not in VERIFICATION_STATUSES:
        raise SystemExit(f"{d['id']}: verification status must be one of {VERIFICATION_STATUSES}")
    return record


def checklist(entries: list[dict], draft_path: str) -> str:
    lines = [f"# Verification checklist for {draft_path}", "",
             f"Generated {datetime.now(timezone.utc):%Y-%m-%d %H:%M} UTC by `python -m eval.build_queries`.",
             "",
             "For EVERY entry: open the source (link), find the snippet, and check that the reference "
             "answer is correct and complete. Then record the result in `" + draft_path + "` under "
             "`verification` (status: verified / corrected / rejected, verified_by, date, notes) and "
             "rebuild. The automatic checks below only show that the snippet exists and that the "
             "numbers equal the XBRL facts; they do not verify the entry.", ""]
    for e in entries:
        v = e["verification"]
        lines += [f"## {e['id']} ({e['category']}): {e['query']}", "",
                  f"- **Reference answer:** {e['reference_answer']}",
                  f"- **Answerable:** {e['answerable']}; documents needed: {e['requires_docs']}",
                  f"- **Status:** {v.get('status', 'pending')}"]
        for i, ev in enumerate(e["evidence"], start=1):
            lines += [f"- Evidence {i}: doc {ev['doc_id']} {ev['ticker']} {ev['form']} {ev['period']}, "
                      f"section *{ev['section']}* ({ev['n_occurrences']} occurrence(s)), [source]({ev['url']})",
                      f"  - snippet: `{ev['snippet']}`",
                      f"  - context: ...{ev['context']}..."]
        for x in e["xbrl_check"]:
            lines.append(f"- XBRL {x['ticker']} {x['metric']} {x['period']} = {x['value']}: **{x['status']}** "
                         f"({'; '.join(x['notes']) or 'no fact'})")
        if e.get("notes"):
            lines.append(f"- Drafting notes: {e['notes']}")
        lines += ["", "- [ ] answer correct and complete   - [ ] evidence supports it   "
                      "- [ ] category right", ""]
    return "\n".join(lines)


def separate_from_eval(entries: list[dict]) -> list[str]:
    """Dev set checks: nothing shared with the eval set (ids, evidence snippets, near-identical wording)."""
    from src.nlu.overlap import max_similarity                       # loads the embedding model
    with (PROJECT_ROOT / E["queries"]).open(encoding="utf-8") as f:
        eval_set = [json.loads(line) for line in f if line.strip()]
    errors = []
    eval_ids = {q["id"] for q in eval_set}
    eval_snippets = {ev["snippet"].strip().lower() for q in eval_set for ev in q["evidence"]}
    for e in entries:
        if e["id"] in eval_ids:
            errors.append(f"{e['id']}: id also used in the eval set")
        errors += [f"{e['id']}: evidence snippet also used in the eval set: {ev['snippet']!r}"
                   for ev in e["evidence"] if ev["snippet"].strip().lower() in eval_snippets]
    sims, closest = max_similarity([e["query"] for e in entries], [q["query"] for q in eval_set])
    for e, sim, j in zip(entries, sims, closest):
        e["max_eval_similarity"] = round(float(sim), 3)       # kept in the output for disclosure
        e["closest_eval_query"] = eval_set[j]["id"]
        if sim > E["dev"]["max_eval_similarity"]:
            errors.append(f"{e['id']}: too close to eval query {eval_set[j]['id']} "
                          f"(cosine {sim:.3f}): {eval_set[j]['query']!r}")
    return errors


def main() -> None:
    parser = argparse.ArgumentParser(description="Build and check a query set")
    parser.add_argument("--set", choices=list(SETS), default="eval")
    S = SETS[parser.parse_args().set]
    draft = yaml.safe_load((PROJECT_ROOT / S["draft"]).read_text(encoding="utf-8"))
    corpus = Corpus()
    errors, entries = [], []
    ids = Counter(d["id"] for d in draft)
    errors += [f"duplicate id {i}" for i, n in ids.items() if n > 1]
    for d in draft:
        if d["category"] not in CATEGORIES:
            errors.append(f"{d['id']}: unknown category {d['category']!r}")
        evidence = check_evidence(corpus, d, errors)
        answerable = d["category"] != "unanswerable"
        if answerable and not evidence:
            errors.append(f"{d['id']}: an answerable query needs evidence")
        entries.append({
            "id": d["id"], "query": d["query"], "category": d["category"],
            "reference_answer": d["reference_answer"], "answerable": answerable,
            "evidence": evidence,
            "requires_docs": len({ev["doc_id"] for ev in evidence}),
            "xbrl_check": check_xbrl(corpus.conn, d),
            "verification": verification_record(d),
            "notes": d.get("notes", ""),
        })
    for e in entries:
        if e["category"] == "multi_hop" and e["requires_docs"] < 2:
            errors.append(f"{e['id']}: multi_hop needs evidence from >= 2 documents")
        errors += [f"{e['id']}: XBRL {x['metric']} {x['period']} {x['status']} (draft {x['value']}, "
                   f"facts {x['xbrl_values']})" for x in e["xbrl_check"] if x["status"] != "match"]
    if S is SETS["dev"]:
        errors += separate_from_eval(entries)

    counts = Counter(e["category"] for e in entries)
    summary = {"n_queries": len(entries), "per_category": dict(counts),
               "targets": S["category_targets"],
               "missing_vs_target": {c: S["category_targets"][c] - counts.get(c, 0)
                                     for c in CATEGORIES if counts.get(c, 0) < S["category_targets"][c]},
               "n_evidence": sum(len(e["evidence"]) for e in entries),
               "xbrl_checks": dict(Counter(x["status"] for e in entries for x in e["xbrl_check"])),
               "verification": dict(Counter(e["verification"]["status"] for e in entries)),
               "errors": errors, "config_hash": cfg.hash}
    (cfg.path("results_dir") / S["report"]).write_text(json.dumps(summary, indent=2), encoding="utf-8")
    if errors:
        for err in errors:
            log.error(err)
        raise SystemExit(f"{len(errors)} error(s): fix the draft; nothing written except results/{S['report']}")

    # build the whole file in memory first, so a failure never leaves a half-written queries.jsonl
    lines = "".join(json.dumps(e, ensure_ascii=False) + "\n" for e in entries)
    (PROJECT_ROOT / S["queries"]).write_text(lines, encoding="utf-8")
    (PROJECT_ROOT / S["checklist"]).write_text(checklist(entries, S["draft"]), encoding="utf-8")
    log.info("%s: %s", S["queries"], json.dumps({k: v for k, v in summary.items() if k != "errors"}))


if __name__ == "__main__":
    main()
