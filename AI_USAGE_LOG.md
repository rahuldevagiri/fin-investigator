# AI Usage Log

Running log of how generative AI was used, one entry per phase. It feeds the final AI usage
declaration required by the exam brief (Section 6). Entries marked **[Student]** must be written
or confirmed by me.

Tool: Claude Code (Anthropic), desktop app, model Claude Opus 5.5.

---

## Phase 0: Project setup (2026-12-12)

**What I asked:** To start the project from my master prompt (`docs/NLP_Project_Master_Prompt.md`,
Part A), Phase 0 only: environment check, repository layout, config, logging, rules file, README
skeleton. I also asked that the AI never commits and is not listed as a co-author.

**What the AI generated:**
- Folder layout (`src/` sub-packages, `scripts/`, `eval/`, `experiments/`, `app/`, `docs/`, `results/`)
- `configs/default.yaml` (all settings, including later-phase defaults), `src/utils/config.py`,
  `src/utils/logging_setup.py`, `scripts/check_env.py`
- `CLAUDE.md`, `.gitignore`, `.env.example`, `.claude/settings.json` (co-author trailer off),
  `README.md` skeleton, this log, `docs/VIVA_NOTES.md`, `docs/REFERENCES.md`
- A Markdown transcription of the exam brief PDF (`docs/NLP_Examination_WS2026.md`)
- `requirements.txt` (versions pinned to what actually installed)

**How it was verified:** The AI checked the machine (Python 3.11 present, Ollama 0.40.22 with
`qwen2.5:3b-instruct`, 6-core Ryzen 5 4600H, 7.4 GB RAM), installed the requirements in a fresh
venv and ran `python -m scripts.check_env`.
**[Student]** I re-ran the check myself: _(write result here)_. I compared the brief transcription
with the PDF: _(OK / differences)_.

**Corrections made:**
- `scripts/check_env.py` printed "all checks passed" even when `EDGAR_USER_AGENT` was missing
  (found while my `.env` line was malformed). I changed the warning to an error and set
  `ok = False`, then tested that the check fails without the variable and passes with it.
- I removed the course brief (PDF + transcription) from the repository (`git rm --cached`,
  added to `.gitignore`) so course material is not republished.

---

## Working mode change (2026-12-12)

From Phase 1 on I asked the AI to **guide** rather than build: it explains each step, I run every
command and review every output, and it writes code only when I ask it to. Rule 12 in `CLAUDE.md`.

---

## Phase 1: Data acquisition (2026-12-12)

**What I asked / did myself:**
- Explored the SEC API by hand in PowerShell (step by step, guided): Apple's submissions JSON, the
  10-K list of all three companies, 8-K item codes, the file index of one filing, and the Exhibit
  99.1 press release, where I read Apple's Q4 and FY2024 net sales myself.
- Wrote the first downloader parts myself from a skeleton: the User-Agent line and the rate-limit
  logic in `fetch()`, and tested the success path and the failure path (404 with a fake CIK).
- Asked the AI to write `to_rows()`, `fiscal_year_of()`, the selection rules (`select_filings()`),
  the download/hash/manifest code and `main()` with `--dry-run`, and to draft
  `data/DATASET_CARD.md` and the Phase 1 documentation for my review.

**What the AI generated:**
- In `scripts/download_edgar.py`: `to_rows`, `fiscal_year_of`, `filing_url`, `make_record`,
  `select_filings`, `make_facts_record`, `local_path_for`, `sha256_of`, `download_one`,
  `write_manifest`, `build_download_list`, `main`
- The selection rules (10-K per fiscal year; first item-2.02 8-K after each year end; first two
  10-Qs of FY2024), proposed by the AI after my manual exploration, approved by me
- Draft `data/DATASET_CARD.md`; Phase 1 sections of `docs/VIVA_NOTES.md` and this log
- SEC terms of use were looked up on the SEC website by an AI sub-agent (pages and quotes listed in
  the dataset card and `docs/REFERENCES.md`)

**How it was verified:**
- Dry-run list of 27 files reviewed by me before downloading; Apple's 8-K dates checked against the
  table I built by hand; NVIDIA's Q1 FY2024 period (2023-04-30) checked against its fiscal calendar
- Rate limit checked from log timestamps (gaps >= 0.2 s)
- Second run: all files served from cache, and `Compare-Object` showed identical SHA-256 hashes for
  all 27 files
- **[Student]** One hash cross-checked with `Get-FileHash`: _(match / no match)_
- **[Student]** I opened one HTML 10-K, one TXT 8-K and one HTML 10-Q from the manifest URLs: _(OK?)_
- **[Student]** I reviewed and corrected the dataset card: _(what I changed)_

**Corrections made:**
- My first `fetch()` test showed request gaps of about 0.05 s: the rate limit was missing. Added
  and re-tested (gaps about 0.33 s).
- Reviewing the dry-run list, the 8-K periods showed the release date instead of the fiscal period
  end (EDGAR's `reportDate` for an 8-K is the event date). Fixed: 8-Ks store the matching 10-K's
  period end as `report_date` and the release day as `event_date`.
- The `get_logger` label had been changed to `"download_edgar.py"`; reverted to `"download_edgar"`.

---

## Phase 2: Document processing (2026-12-12 to 2026-12-13)

**What I asked / did myself:**
- Inspected the raw HTML in the Python REPL (guided): hidden inline-XBRL metadata, the table of
  contents inside tables, the page furniture between pages.
- Asked the AI to write the loaders (2.1-2.3), the chunker file (2.4) and then also to fill in its
  TODOs (`window_starts`, `chunk_section`), the storage layer (2.5), MinHash/LSH (2.6), the
  classifiers (2.7), the extractor (2.8) and the pipeline (2.9). The plan had MinHash/LSH and the
  chunking logic as my own code; I chose to have them generated and to study them with paper
  exercises instead (window starts by hand; shingles and Jaccard of two sentences; the LSH
  S-curve value for J = 0.5).
- Labelled the 30-relation sample (`results/relation_sample.csv`) by hand in Excel.

**What the AI generated:**
- `src/ingest/`: `models.py`, `normalize.py`, `html_loader.py`, `txt_loader.py`, `pdf_loader.py`,
  `xbrl_loader.py`, `loader.py`, `chunker.py`, `metadata.py`, `dedup.py`, `section_labels.py`,
  `classify.py`, `extract.py`
- `src/storage/db.py` (schema, views, one-transaction insert)
- `scripts/train_classifiers.py`, `scripts/build_index.py`, `experiments/dedup_check.py`,
  `experiments/extraction_sample.py`
- Phase 2 sections of this log, `docs/VIVA_NOTES.md`, `docs/REFERENCES.md` and the README
- Library and paper references were checked by an AI sub-agent fetching the official pages; the
  ones it could not open are marked **[Student]** in `docs/REFERENCES.md`

**How it was verified:**
- Loader outlines printed and read for Apple's 10-K and NVIDIA's 10-Q (Item structure correct;
  NVIDIA's financial statements really are in Item 15); Apple's press-release table row checked
  against the numbers I read myself in Phase 1 (Q4 net sales 94,930; FY2024 391,035 million)
- XBRL: Apple FY2024 revenue 391,035 and NVIDIA FY2024 revenue 60,922 million USD, matching the
  filings; NVIDIA's split-restated EPS (1.74 vs 0.17) seen in the facts
- Chunker: built-in asserts (window starts, character offsets give back the chunk text);
  113 chunks for Apple's FY2024 10-K, max 512 tokens
- Storage: duplicate insert refused by the `sha256 UNIQUE` constraint
- MinHash/LSH: compared with exact Jaccard on all 106,953 Apple chunk pairs: recall 126/129
  (97.7%), precision of flagged pairs 199/208 (95.7%), mean estimation error 0.0235
  (`results/dedup_check.json`)
- Classifiers: time split (section) and leave-one-document-out (document type), each compared
  with a majority baseline (`results/classification_report.json`)
- Relations: my manual check of 30 sampled relations, 28 correct (precision 0.93)
- Pipeline: full build (27 documents, 180 s) and a second run that skipped all 27 by hash (3 s);
  I ran both and the three SQL queries myself and compared with the AI's numbers
- **[Student]** _(anything else you checked by hand)_

**Corrections made:**
- Page furniture (page numbers, "Table of Contents", "Apple Inc. | 2024 Form 10-K | 21") ended up
  in chunks; a sixth cleaning rule was added and re-checked on all 15 HTML files.
- A horizontal-bar character (U+2015) was not normalised; added to the character map.
- Windows kept the test database locked; `print_query` now closes its connection.
- **MinHash bug found by evaluation:** the first hash functions (p = 2^61 - 1 with a, b < 2^32)
  were correlated; the measured error (0.094) was 3x the theoretical value. Replaced by standard
  universal hashing (p = 2^31 - 1); error dropped to 0.0235.
- Dedup linked identical one-liners ("Not applicable.") across companies; policy changed to same
  company only and chunks of at least 20 tokens.
- Relation extraction: about ten wrong extractions found by reading the output (deferred revenue
  read as revenue, a charge linked to net income, a terminated deal read as an acquisition,
  table-of-contents lines read as people, segment names split at "and"); each fixed with a rule.
- My first labels were lost: re-running `experiments/extraction_sample.py` overwrote the CSV. The
  script now refuses to overwrite a labelled sample.
- Review of my labels: the AI pointed out that 5 of my `n` labels were wrong (Microsoft "gross
  margin" is gross profit in dollars; Apple's reportable segments are geographic regions) and that
  my note column held predicate names instead of reasons. **[Student]** I checked the five evidence
  sentences and agreed: _(confirm)_. The corrected labels were written to the file by the AI at my
  request.

---

## Phase 3: Retrieval (2026-12-13)

**What I asked / did myself:**
- Worked through the BM25 formula on a 3-document paper example and the RRF formula on a 2-list
  paper example before the code existed; both examples became the code's self-tests.
- Asked the AI to write BM25, RRF and the temporal parser. CLAUDE.md lists these as student-written;
  I chose to have them generated and to check them (paper examples, XBRL dates, my own queries).
- Chose the router weights for exact queries (BM25 2, dense 1).
- Ran the temporal checks myself: compared the parser's fiscal year ends with the `report_date` of
  all nine 10-Ks, checked NVIDIA's Q1 FY2024 with a calendar, and tried my own queries.

**What the AI generated:**
- `src/retrieval/bm25.py` (inverted index, incremental update, persistence), `dense.py`
  (bge-small + FAISS flat/HNSW, contextual headers, incremental embedding), `fusion.py` (RRF),
  `temporal.py` (fiscal calendars, query parsing), `graph.py` (entity/relation graph, 2-hop
  traversal), `router.py` (rule-based strategy choice with reasons), `search.py` (one entry point
  for all strategies)
- BM25 and embedding stages in `scripts/build_index.py`
- `experiments/compare_strategies.py` and `results/strategy_comparison.md`
- Phase 3 sections of this log, `docs/VIVA_NOTES.md`, `docs/REFERENCES.md` and the README
- References checked by an AI sub-agent fetching the official pages; the RRF paper page refused
  access and is marked **[Student]** in `docs/REFERENCES.md`

**How it was verified:**
- BM25: self-test equals my paper example (1.256 / 0.207 / 0.109); an index built in two halves
  with save/load in between gives identical top-20 results to one built in one go
- RRF: self-test equals my paper example (B, A, D, C)
- Temporal: all 49 annual and quarterly periods of the three companies in the XBRL facts equal the
  computed ranges; 16 example queries; my own check against the 10-K report dates
- Graph and router: test queries with known answers (Microsoft's acquisitions, Apple's segments,
  NVIDIA's CFO, the 2-hop "CFO of the company that acquired Activision Blizzard")
- **[Student]** _(anything else you checked by hand)_

**Corrections made:**
- Temporal: my own query "Q2 FY24 vs the prior year" returned FY2023 instead of Q2 FY2023. Fixed
  (same quarter one year earlier) and added as a test case.
- Router: the first comparison showed BM25 ranking an investor-contacts chunk first for "Apple
  total net sales FY2023" ("FY2023" never occurs in the text, "Apple" occurs everywhere). The BM25
  query now leaves out company and period words, which the filter and boost already handle; the
  correct chunk ($383,285) moved to rank 1.
- Graph: the chunk naming the answer of a 2-hop query (Amy Hood) was ranked behind chunks of the
  first hop. Chunks are now ranked round-robin over the facts of the path.
- Router: "Why did NVIDIA's gross margin improve?" was routed as exact because of the line item;
  line items now count as exact only without explanatory wording.
- A comment claimed k = 60 is "the value of Cormack et al. 2009" before the paper was checked;
  reworded until the reference is verified.

---

## Phase 4: Streamlit app v1 and extractive answers (2026-12-13)

**What I asked / did myself:**
- Asked the AI to build the first app version and the no-LLM answer mode.
- **[Student]** _(what you tried in the app yourself: your questions, the file you uploaded)_

**What the AI generated:**
- `app/app.py` (tabs: Ask, Compare retrievers, Upload, Corpus)
- `src/reasoning/facts.py` (XBRL fact lookup by company, metric and period, with restatements)
- `src/reasoning/extractive.py` (best evidence sentences, ranked with our own BM25 class)
- `scripts/build_index.py`: indexing moved into `index_files()` so the app can call it; skipped
  files are reported with their reason; uploads get their company from the text
- small changes: `connect(check_same_thread=False)` for the app, `upload_dir` and `upload` in the
  config, `data/uploads/` gitignored, `.claude/launch.json` to start the app in the preview pane
- the Phase 4 sections of this log, `docs/VIVA_NOTES.md` and the README

**How it was verified:**
- The AI ran the app in a browser and tested each tab:
  - Ask, "What was NVIDIA diluted EPS in FY2024?": 11.93 (FY2024 10-K) and 1.19 (latest filing,
    after the 10-for-1 split), with the restatement warning. Top sentence: "GAAP earnings per
    diluted share was $11.93"
  - Compare showed the overlap table
  - Corpus showed the build totals: 27 documents, 1,941 chunks, 171 near-duplicates
- Fact lookup run from the command line for NVIDIA EPS and revenue FY2024, Apple revenue FY2023
  (383,285 million USD, the same as the 10-K table) and Microsoft revenue Q2 FY2024
- Upload path: an existing Apple 8-K under a new file name was skipped as an exact duplicate of
  doc_id 5; the company guess gave AAPL (35 mentions)
- **[Student]** _(confirm the upload of a real file through the page)_

**Corrections made:**
- The top evidence sentences were fragments cut off at chunk boundaries ("... (XBRL us"), which
  BM25 favours because they are short. Pieces cut off at the start or end of a chunk are now
  dropped; the chunk overlap means the complete sentence is in the neighbouring chunk.
- Streamlit markdown changed filing text (`$` is read as maths); evidence is now shown with
  `st.html` after HTML-escaping.
- A nested f-string caused a syntax error in the app; fixed.
- Replaced Streamlit's deprecated `use_container_width` argument with `width="stretch"`.

---

## Phase 5: Evaluation set and retrieval metrics (2026-12-14)

**What I asked / did myself:**
- Asked the AI to draft the 60 evaluation queries (master prompt Section 4), with the planned
  number per category.
- **Verified all 60 entries myself** against the SEC sources using `eval/VERIFICATION_CHECKLIST.md`,
  and found no errors. I then asked the AI to write my verification into the draft file. Each entry
  records `verified_by`, the date, and a note saying the record was written by the AI at my request.
- **[Student]** _(how you checked: which entries you opened in the source, anything that was hard
  to find)_

**What the AI generated:**
- `eval/queries_draft.yaml`: 60 queries with reference answers, evidence snippets and the numbers
  to cross-check against XBRL
- `eval/evidence.py`: rebuilds each document's text from its chunks and finds snippets
- `eval/build_queries.py`: checks the draft and builds `eval/queries.jsonl`, the checklist and
  `results/eval_set_build.json`
- `eval/metrics.py`: relevance by evidence span, Recall@k, MRR, nDCG@k
- `eval/run_retrieval.py`: evaluates all five strategies, with results in
  `results/retrieval_*.csv|json`
- The Phase 5 sections of this log, `docs/VIVA_NOTES.md` and the README

**How it was verified:**
- Every evidence snippet is found automatically in the stated company, form and period: 76 of 76.
- Every number listed under `xbrl` equals the XBRL company facts: 51 of 51.
- Every multi-hop query has evidence from at least 2 documents.
- Every evidence item is covered by at least one indexed chunk, so no item is impossible to
  retrieve.
- The rebuilt document text has exactly the parsed length (3,608,538 characters), and overlapping
  chunks never disagree.
- `metrics.py` has a self-test with a hand-calculated nDCG example (0.920).
- Unanswerable queries were checked by searching the corpus (Tesla and AMD appear only as
  competitor mentions; there are no FY2025 facts and no 2030 forecast).
- The multi-hop percentages were computed in Python, not by the AI.
- I verified all 60 entries against the sources.

**Disclosures and corrections:**
- **The relevance rule was widened after the first run.** With exact-snippet relevance, e01 scored
  0 for the router, although the router returned a correct table showing the same number. Now any
  table row in the same company's filings with the same line-item label and the same value also
  counts. The rule is applied automatically to every table-row snippet and was never chosen per
  query. First-run results for the record: router R@5 0.491 and MRR 0.381; hybrid R@5 0.409 and MRR
  0.283. After the change: router 0.564 / 0.434, hybrid 0.509 / 0.339.
- **The router is not tuned on held-out data.** Its rules (Phase 3) were developed with example
  queries that are close to e01 ("Apple total net sales FY2023") and r02 (the Activision CFO), so its
  scores on those two are optimistic. Later tuning will use a separate dev set.
- **Snippets use the parser's table format** ("label | value | ..."). In the SEC HTML the same text
  appears as table cells.
- **Build bug:** YAML read the verification date as a date object, which JSON could not write. The
  build crashed and left `queries.jsonl` empty. Now dates are written as text, the status is
  checked, and the file is written only once it is complete.

## Phase 6: NLU, intent routing, NLI and the dev set (2026-12-14)

**What I asked / did myself:**
- Asked the AI to build the Phase 6 NLU parts (master prompt Section 7): intent training data, a
  TF-IDF baseline, a fine-tuned DistilBERT, plugging the classifier into the router, an NLI wrapper,
  and a small dev set for tuning.
- Spot-checked 30 generated intent questions (round 1, `results/intent_spot_check_round1.csv`).
- Ran the DistilBERT fine-tuning on Google Colab (free T4 GPU) with `notebooks/finetune_colab.ipynb`,
  because it was too slow on my laptop CPU. I then evaluated the models on my laptop.
- Chose option B (scope rule plus 5-label classifier) and option A for the dev-set similarity limit
  (see below).
- Verified the 16 dev-set entries with the checklist.
- **[Student]** _(how you checked the spot-check rows and the dev entries, in your own words)_

**What the AI generated:**
- `src/nlu/intent_data.py`: question templates for 6 intents and the generated train/val/test data
  in `data/nlu/` (template-level split: 18 templates held out for the test set)
- `src/nlu/overlap.py`: drops generated questions too close to an eval query (bge-small cosine
  above `nlu.overlap_threshold` 0.85)
- `src/nlu/intent_baseline.py` (TF-IDF + logistic regression), `src/nlu/intent_finetune.py`
  (DistilBERT), `src/nlu/intent_classifier.py`, `src/nlu/intent_eval.py`
- `src/nlu/scope.py`: rule that marks a question out of scope (future fiscal year, or a company that
  is not in the corpus)
- `router_ml` strategy in `src/retrieval/router.py` and `src/retrieval/search.py`
- `src/nlu/nli.py`: NLI wrapper around `cross-encoder/nli-deberta-v3-small`, with 8 sanity pairs
- `scripts/make_colab_bundle.py` and the Colab notebook
- The dev set: `eval/dev_queries_draft.yaml`, plus `--set dev` in `eval/build_queries.py` and
  `eval/run_retrieval.py`
- The Phase 6 sections of this log, `docs/VIVA_NOTES.md` and the README

**How it was verified:**
- Intent data: 1,006 questions generated, 223 dropped by the overlap filter, final split 498 train,
  88 validation, 197 test (`results/intent_data_report.json`). I spot-checked 30 rows.
- Classifiers are scored on two test sets: held-out templates (197) and the 55 eval queries outside the
  contradiction category, with their gold intent. Main metric: macro-F1
  (`results/intent_comparison.csv`).
- The DistilBERT run on Colab logged the same config hash as my laptop (40dec8cd), so it was trained
  with the same settings and data.
- The NLI model's label order was read from the model's own config, not assumed. The model card's
  own examples gave the expected labels before our pairs were tried.
- `router_ml` was evaluated with the same script and metrics as the other strategies; all earlier
  strategies reproduced their Phase 5 numbers exactly.
- Dev set: every snippet found (18 of 18), XBRL numbers equal (7 of 7), no id or snippet shared
  with the eval set. The AI cross-checked all 16 entries; I then marked every checklist box.

**Results (all from scripts, files in `results/`):**
- Intent macro-F1, held-out templates / eval queries:
  - TF-IDF baseline, 6 labels: 0.725 / 0.626
  - TF-IDF baseline, 5 labels + scope rule: 0.676 / 0.642
  - DistilBERT, 6 labels: 0.753 / 0.627
  - DistilBERT, 5 labels + scope rule: 0.777 / 0.681 (38 ms per query on my CPU, p50)
- Retrieval on the eval set: `router_ml` R@10 0.709 vs 0.621 for the rule router, but MRR 0.420 vs
  0.434 and p50 latency 93.6 ms vs 40.7 ms.
- NLI sanity pairs: 2 of 8 as expected without source context, 6 of 8 with it
  (`results/nli_sanity.json`). This is a sanity check, not an evaluation.

**Disclosures and corrections:**
- **My spot-check (round 1): 27 `y`, 3 `n`.** At first I marked rows 5, 6, 7 and 16 as wrong (I
  expected `unanswerable` or `multi_hop`). The AI explained why they are `semantic`, and I agreed and
  changed them. I missed 3 generator bugs that the AI pointed out: a comparison of the same year with
  itself, the same company twice ("NVDA" vs "NVIDIA"), and a false premise ("the company that
  acquired Arm"; NVIDIA's deal was cancelled). These became the 3 `n` rows. My `note` column was
  empty, so the AI wrote the 3 notes, each marked as written by the AI from my review. The generator
  was fixed and the data regenerated.
- **The AI overwrote my labelled spot-check file** when it regenerated the data (the file was not
  committed yet; the same mistake happened in Phase 2). It rebuilt my 30 rows by rerunning the old,
  deterministic generator logic, attached my labels, and checked them against my screenshot: all 30
  matched. A guard now stops a rerun from overwriting a labelled file.
- **The templates and the eval queries have the same author (the AI).** Similar phrasing could make
  the classifier look better on the eval queries than on real users' questions. The overlap filter
  reduces this, but cannot remove a shared style.
- **The overlap filter removed the typical `exact` wording from training** (65 of the 223 dropped
  questions were `exact`), because the eval set contains such questions. Result: DistilBERT gets only
  1 of 10 `exact` eval queries right; 8 are predicted `temporal`.
- **Option B and the scope rule were adjusted using eval queries.** The first scope rule flagged any
  year before 2022 and gave a false alarm on eval query r06 ("…NVIDIA acquire in 2020?"). The corpus
  does contain earlier years, so the rule now checks only years after 2024. The scope rule's eval
  numbers (precision 1.0, recall 0.8) are therefore optimistic.
- **A bug in the scope rule found on the held-out templates:** owner names were cut short ("Apple
  Inc." became "Inc."), giving 2 false alarms. Fixed.
- **Encoding incident:** reading `scope.py` through PowerShell turned the curly apostrophe into
  `â€™s`. Fixed; the code now writes it as `"’s"`.
- **NLI context wording and a script bug.** The AI tried three ways of putting the source (company,
  report, period) in front of the evidence sentence on the same 8 pairs. The last wording was first
  recorded as 4 of 8. While writing these docs the AI found that the sanity script passed the
  arguments in the wrong order, so the premises were garbled ("10-K, FY2023 for …: AAPL"). After the
  fix the same wording gives 6 of 8. The wording is not tuned further here; it will be checked on the
  Phase 8 verifier pairs.
- **Dev set: the similarity limit was changed after the first build failed.** The first build used
  the intent-training limit `nlu.overlap_threshold` (0.85, bge-small cosine). 11 of 16 dev queries
  were rejected (0.868 to 0.942), although each asks a different fact than its closest eval query.
  Example: "What was Microsoft's operating income for fiscal year 2024?" vs eval e05 (Microsoft net
  income FY2023), 0.908. Short questions with the same pattern embed close together whatever the
  fact.
  - Options considered: (A) a dev-only limit of 0.95 that catches only near-copies, (B) rewording
    the 11 queries until they fall below 0.85, (C) dropping them. **I chose A**: rewording would make
    the dev queries unnatural (for example "bottom line" instead of "net income"), which would favour
    dense over BM25 on dev and give tuning results that do not carry over to eval. Facts stay
    separate through the id and snippet checks. Config: `eval.dev.max_eval_similarity: 0.95`.
  - Every dev query's highest similarity to an eval query and the closest eval id are stored in
    `eval/dev_queries.jsonl` (`max_eval_similarity`, `closest_eval_query`). The highest is d-e03,
    0.942 (closest e03, NVIDIA revenue FY2024; d-e03 asks NVIDIA net income FY2024).
  - Consequence: dev and eval share question patterns, so dev scores are expected to be close to
    eval scores.
- **Dev set verification:** the AI first cross-checked all 16 entries against the indexed filing
  text: the column headers above every table row, the percentages (recomputed in Python), the text
  answers, and for d-u01 that no Microsoft document mentions fiscal 2027. It found no errors. I then
  went through `eval/DEV_VERIFICATION_CHECKLIST.md` and marked all three boxes for every entry. My
  marked copy is kept as `eval/DEV_VERIFICATION_CHECKLIST_marked_2026-12-14.md`. At my request, the
  AI recorded the 16 entries as verified in the draft.
- **Not yet checked by me:** the DistilBERT paper (arXiv:1910.01108; the "~97% of BERT's quality
  with 40% fewer parameters" claim in the `intent_finetune.py` docstring) and the DeBERTaV3 paper
  (arXiv:2111.09543) are listed under "to verify" in `docs/REFERENCES.md`.


## Phase 7: Multi-step reasoning, claims, contradictions and the report (2026-12-14)

**What I asked / did myself:**
- Asked the AI to build Phase 7 (master prompt Sections D/E) step by step: rule-based question
  decomposition, a multi-step executor, structured claims, the contradiction checks and the
  five-section report with a UI demo. I asked the AI to write the contradiction checks itself
  (CLAUDE.md lists them as student-written; this is a deviation I chose).
- Judged all 15 decomposition plans (`results/decomposition_plans.csv`): 15 of 15 correct.
- Labelled the 30-claim sample (`results/claims_sample.csv`), see the disclosures below.
- **[Student]** _(how you checked the plans and the claims, in your own words)_

**What the AI generated:**
- `src/reasoning/decompose.py`: splits a question into sub-questions (company x metric x period),
  finds the operations (compare, change, ratio, sum) from cue words in `configs/default.yaml`
  (`reasoning.operations`), "first N quarters", and a segment check ("Data Center revenue" is not
  the company's total revenue)
- `src/reasoning/multistep.py`: per sub-question an exact XBRL lookup plus its own retrieval; all
  arithmetic in Python (growth, percentage points for ratios, sums, rankings); every step and source
  written out
- `src/reasoning/claims.py`: structured claims (entity, metric, period, value, unit, scope, kind,
  precision, source) from three sources: XBRL facts (one claim per filing), the Phase 2 text
  relations (scope and period resolved from the claim's own line and the lines above), and the
  segment rows of Microsoft's 10-K tables. Amounts that only affected a metric (provisions,
  amortization, "an increase in operating income of $135 million") are kept as kind `effect`.
- `src/reasoning/contradictions.py`: the ordered checks period, entity, scope, terminology,
  units/rounding, restatement, then genuine; NLI plus a date check for sentences without numbers
- `src/reasoning/report.py`: the five sections (supported facts, conflicting evidence, inferences,
  missing information, uncertainty) and a yes/no check of a number stated in the question
- The Investigate tab in `app/app.py` with 4 demo questions (2 multi-hop, 2 contradiction cases)
- `experiments/decomposition_check.py`, `experiments/multistep_ablation.py`,
  `experiments/claims_sample.py`, `experiments/contradiction_cases.py`
- The Phase 7 sections of this log, `docs/VIVA_NOTES.md` and the README

**How it was verified:**
- Decomposition: eval multi-hop questions 12 of 12 with the right companies, 12 of 12 multi-step,
  9 of 12 with every number available in XBRL; dev 3/3/2. I judged every plan.
- Multi-step answers were compared with the filings: Apple R&D +14.0% vs revenue -2.8% (FY2022 to
  FY2023); Microsoft Q1+Q2 FY2024 revenue $56,517M + $62,020M = $118,537M (matches the 10-Q); gross
  margin FY2024 NVIDIA 72.7% vs Apple 46.2%.
- Claims: every fix was tested on the sentence that showed the problem (list below), then the
  30-claim random sample (seed 42) was labelled.
- Contradiction checks: run on the eval contradiction questions c01-c05 plus Microsoft's FY2022
  segment recast; each got the label the eval reference answer gives. The two Activision Blizzard
  sentences were checked to appear word for word in Microsoft's 10-Ks.
- Report and UI: the 4 demo questions were run from the command line; the $105.4 billion question
  was run in the app.

**Results (all from scripts, files in `results/`):**
- Single-pass vs multi-step retrieval, 12 eval multi-hop questions (`multistep_ablation.json`):
  - Recall@5 0.208 to 0.375; Recall@20 0.347 to 0.611; all-evidence-found@20 0.167 to 0.583
  - MRR 0.151 to 0.284; time per question 67 ms to 174 ms
  - The single-pass numbers equal the Phase 5 router numbers for this category.
- The same on the 3 dev multi-hop questions (`multistep_ablation_dev.json`) is mixed: MRR 0.500 to
  0.778 and Recall@10 0.667 to 0.833, but all-evidence-found@5 0.667 to 0.333.
- Claims: 192 claims, 72 from tables, 0 with an unknown period (`claims_stats.json`). Labelled
  sample: 24 of 30 correct; table claims 7 of 7, text claims 17 of 23.
- Corpus-wide contradiction scan (3 companies x key metrics x FY2022-FY2024,
  `contradiction_cases.json`): 141 consistent, 60 entity, 13 restatement, 10 scope, 3 genuine. All 3
  genuine pairs are text-extraction errors, not disagreements between filings.
- c01 (Activision Blizzard $68.7B vs $75.4B): NLI says contradiction (p = 0.99); the date check
  labels it a period difference (January 2022 agreement vs October 2023 completion).

**Disclosures and corrections:**
- **The decomposition rules were written while seeing the eval multi-hop questions.** The 12/12
  results on eval are therefore optimistic; the 3 dev questions are the fairer check.
- **No LLM decomposition yet.** The master prompt describes an optional LLM decomposition with a
  rule fallback; only the rules exist. Planned for Phase 8, together with the LLM.
- **The claim rules were fixed one example at a time** (12 fixes), each on a sentence the AI
  noticed while testing, for example: a segment name after "revenue" was missed; a CFO quote's
  "fiscal year" set the period of an unrelated number; "during 2023" was overridden by the line
  above; "(In millions)" above the table header was missed; a truncated last table row ("$77") was
  read. Then the random sample measured the result.
- **Claims sample labels: AI-corrected, accepted by me.** I first marked the 6 table rows `n`
  because I compared the table's numbers in millions with the `value` column in full dollars. I
  also marked 6 wrong rows `y`: 4 amounts that are not the metric (inventory provisions,
  amortization), 1 wrong period (the $550M is fiscal 2022), 1 wrong scope ($88.5B is GAAP, not
  non-GAAP). The AI explained both, I agreed, and the AI changed the 12 labels plus row 21 (another
  table row) and wrote the notes. My first labels are kept in the column `correct_student_first`,
  and every changed note ends with "[AI label, accepted by the student]". So this sample is not an
  independent check by me.
- **The effect filter was tuned on the contradiction scan.** The first scan had 16 genuine pairs,
  all effect amounts; the filter reduced them to 3. On the labelled sample it removes exactly rows
  4, 9 and 27 (all `n`) and no correct row. The labelled sample was drawn before the filter (213
  claims); the stats now show 192.
- **No percentage tolerance in the contradiction checks.** The 0.5% tolerance `verification.numeric_rel_tolerance` first hid Microsoft's
  segment recast (Intelligent Cloud FY2022 $75,251M vs $74,965M, 0.4%). Only the rounding of the
  shorter number counts as equal now.
- **The check order was corrected:** the first version compared the values before the period and
  entity checks, so $105.4 billion matched the Intelligent Cloud number as "consistent". Now the
  differences are checked first.
- **The contradiction checks and the report were written while seeing c01-c05**, so the demo cases
  show that the method works, not how well it generalises. The corpus-wide scan is the broader
  check.
- **Bugs found and fixed while testing:** `claims_from_text(kinds=("effect",))` crashed with a
  `KeyError`; choosing a demo question in the app did not reach the question box (a keyed text box
  keeps its own value).
- **Known limitations:** segment tables are only read for Microsoft (NVIDIA's and Apple's tables use
  another layout); "compare" always ranks the highest first, also for questions like "which was
  lower"; sub-questions without a metric are answered by retrieved passages only; segment growth
  uses rounded press-release numbers.
- The ablation ran under config hash 203af486. Later Phase 7 changes only added config entries that
  retrieval does not read (`reasoning.context_lines` and the `contradictions` section), so the hash
  changed but the ablation numbers do not depend on it.


## Phase 8: LLM answer generation and self-verification (2026-12-14 to 2026-12-15)

**What I asked / did myself:**
- Asked the AI to build Phase 8 (master prompt Section F) step by step: an LLM provider layer, cited
  answer generation, the verifier with accept / retry / abstain, the verifier test set and its
  evaluation, and the verified answer in the app. I asked the AI to write the verifier itself
  (CLAUDE.md lists it as student-written; a deviation I chose, as for the contradiction checks).
- Asked whether the slow verifier run could go to Colab; the AI made the verifier faster instead
  (see below).
- Spot-checked 20 random verifier pairs (`eval/verifier_spotcheck.csv`): 20 of 20 labels correct.
- **[Student]** _(how you checked the 20 pairs, in your own words)_

**What the AI generated:**
- `src/llm/providers.py`: one interface for `ollama` (default `qwen2.5:3b-instruct`),
  `openai_compatible` (URL, key and model from `.env`) and `none` (extractive); falls back to
  extractive mode if Ollama is not running; records time and token counts
- `src/llm/generate.py`: numbered evidence (XBRL numbers, Python calculations including their
  result, retrieved passages) and a prompt that requires a citation in every sentence, numbers copied
  exactly and no own arithmetic; extractive answers use the same evidence and citation format
- `src/verification/verifier.py`: splits an answer into claims; checks citation, numbers (against
  the cited evidence, the XBRL facts and, for table numbers, the same row), NLI entailment and
  contradiction; coverage of the sub-questions; decision accept / retry (k=10 router, then k=10
  hybrid) / partial / abstain
- `eval/verifier_claims_draft.yaml` (one supported claim per answerable eval/dev entry, written by
  the AI from the reference answers I verified), `eval/build_verifier_pairs.py`,
  `eval/verifier_spotcheck.py`, `experiments/verifier_eval.py`, `experiments/prompt_order_dev.py`
- The verified-answer box in the Ask tab of `app/app.py`
- The Phase 8 sections of this log, `docs/VIVA_NOTES.md` and the README

**How it was verified:**
- The LLM was tested on single-number and multi-step questions; generation speed was measured
  (about 53 tokens/s; reading a prompt of about 2,100 tokens takes most of the ~14 s per answer).
- Every verifier rule was tried on dev questions first, and each fix was retested on the sentence
  that showed the problem.
- The verifier test set: labels known by construction; dev pairs (45) for tuning, eval pairs (164)
  for the final numbers; I spot-checked 20 eval pairs, and the AI cross-checked the same 20 by
  searching each pair's gold chunks for the claim's key facts.
- The verified answer was run in the app on the NVIDIA operating-expenses question.

**Results (all from scripts, files in `results/`):**
- Evidence order in the prompt, 6 dev questions (`prompt_order_dev.csv`): numbers last gave cited
  0.67 vs 0.50 and grounded 1.00 vs 0.92, so `llm.evidence_order: numbers_last`.
- Verifier on its own, 164 eval pairs (`verifier_eval.json`): precision 0.946, recall 0.972, F1
  0.959, accuracy 0.945. Recall per perturbation type: wrong number 1.0, wrong company 1.0,
  unsupported statement 1.0, wrong period 0.875. Supported claims wrongly rejected: 6 of 55 (10.9%).
  Dev pairs: F1 0.951.
- Abstention (`verifier_abstention.json`): the full pipeline abstained on all 5 unanswerable eval
  questions and answered all 5 answerable controls (e01-e05): 10 of 10.
- The 3 cases with re-retrieval or abstention (dev questions, verifier run output): d-m01 NVIDIA
  operating expenses (partial after 2 retries), d-m03 NVIDIA net income (partial after 2 retries,
  FY2023 not covered), d-u01 Intelligent Cloud FY2027 (abstained after 2 retries).

**Disclosures and corrections:**
- **The 3B model rarely cites in multi-step answers.** My first multi-step test of the LLM used an
  eval question (before the dev set was used for this); it was not used for any choice. Most correct
  multi-step claims are "supported, uncited": the verifier checks them against all evidence and adds the citation itself.
  The retries never fixed this, because the problem was the model's wording, not missing evidence.
- **Speed:** the first verifier run took over 15 minutes for 7 questions (NLI on every sentence of
  every passage) and was stopped. NLI now reads only the 12 premises that share most words with the
  claim, with a cache: 5.6 minutes for the same 7 questions.
- **Fixes made on dev results, before the eval pairs:** a premise about another company counted as
  a contradiction (a Microsoft sentence against a claim about Apple); NLI could not read "ranked: A x, B y", so calculations are now written as sentences;
  lead-in sentences ("To determine ...") were checked as claims; the day in "December 31" was read as
  a claimed number.
- **The XBRL fact check was added after dev showed that wrong periods were missed** (1 of 6): a
  table row holds the numbers of several years. Segment claims and multi-quarter spans are skipped
  by this check, after two false alarms on dev.
- **Generator bugs:** the pair builder changed the day of a date ("March 30" to "March 34"), which
  crashed the date parser in the first eval run before any result was written. Both were fixed, the
  pairs rebuilt and dev rerun before the eval run. The first abstention run crashed after 8 of 10
  questions; the cause was not found (the two remaining questions ran fine on their own). Errors are
  now recorded per question, and the rerun was clean.
- **The eval pairs were run twice.** After the first run (F1 0.959) the app showed a miss on dev
  d-m01: "$7,280 million" of operating expenses was accepted, but $7,280 million is NVIDIA's cash and
  cash equivalents. The row check was added, and both pair sets were run again: the numbers did not
  change. The first run is kept as `results/verifier_eval_v1_before_row_check.json`.
- **Known misses:** the year column inside a table row for metrics without an XBRL fact (d-m01 said
  FY2024 operating expenses were $11,132 million, the FY2023 figure); tables and lists of executives
  and auditors (4 of the 6 wrongly rejected supported claims); segment claims with a wrong year.
- **Possible label errors outside the spot-check sample:** s06 (Apple's Services growth in FY2023
  may have the same drivers, so the "wrong period" copy could be true), m05 (NVIDIA's gross profit of
  $44,301 million may not be in its gold chunks), t10 (the period change produced an odd sentence).
- **No LLM decomposition** (an optional extra from Phase 7) was built.
- `seconds_per_pair` in `verifier_eval_dev.json` is 0.0 because the grid had already filled the NLI
  cache; the eval figure (1.23 s per pair) is the real cost.


## Phase 9: Experiments, full evaluation and report (2026-12-15)

**What I asked:** run the resource grids, the full evaluation with baselines and ablations, and,
two hours before the examination, a report draft with what was finished.

**What the AI generated:** `src/utils/profiling.py`, `experiments/hardware.py`, `eval/run_all.py`,
`experiments/retrieval_grid.py`, `eval/answer_metrics.py`, `experiments/llm_grid.py`,
`experiments/full_eval.py`, switches in `generate()` / `answer_verified()` (decomposition on/off,
fixed strategy, stage timing, `OllamaProvider.reset()`), and the draft `docs/report/report.md`.

**How it was verified:** the retrieval grid's base variant reproduced the Phase 5 numbers exactly;
I reran the whole retrieval grid and the LLM grid myself (recall identical; 3B runs identical,
0.5B within 0.05); smoke tests on 2 questions before every long run; report numbers copied from
`results/` files named in each table.

**Corrections and disclosures:**
- Timing bug: FAISS p50 rounded to whole ms (fixed, rerun).
- Number parser read "$24,512M" as $24; fixed, verifier pair results unchanged (byte-identical).
- NLI crashed on claims longer than 256 tokens (from small LLMs); now both sides are truncated.
- LLM grid CSV columns shifted for rows with fewer fields; fixed, grid restarted from scratch.
- Ollama prompt cache and the verifier's NLI cache distorted latency comparisons between runs;
  fixed for the full evaluation (model unloaded before each system, NLI cache cleared per question).
  The LLM grid latencies are affected and are not used as comparisons in the report.
- The first full evaluation run was killed (exit code 4, probably out of memory; 2 questions had
  PyTorch out-of-memory errors) and resumed from its saved rows.
- The answer-level router ablation (`no_router`) completed for all 60 questions and is in the
  report. Not completed: the answer-level no-decomposition (6 of 60) and no-verifier (0 of 60) runs,
  stopped to free memory for the demonstration, and the LLM grid rerun.
- **[Student]** _(your own check of the report, in your words)_
