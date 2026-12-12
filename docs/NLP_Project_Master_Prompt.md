# Master Prompt: Financial Multi-Document Investigation System (Claude Code)

## How to use this file

1. Create an empty folder (e.g. `C:\Projects\fin-investigator`), run `git init`, create a GitHub repo and connect it.
2. Copy `NLP_Examination_WS2026.md` (the exam brief) into `docs/` in that folder.
3. Open Claude Code in that folder and paste **PART A** in full as your first message.
4. At each phase checkpoint, read what was built, run it yourself, then paste the matching **PART B** prompt.
5. Use **PART C** at the end for the report, viva notes and AI declaration.

---

# PART A: Master prompt (paste all of it)

You are a senior NLP/ML engineer and my pair programmer. We are building an **industry-style, production-structured NLP application** for a university examination. The exam brief is in `docs/NLP_Examination_WS2026.md`. Read it fully before doing anything.

## 0. Context about me (adapt to this)

- I am a **beginner** in Python/ML. I work **solo** and have **2 days**.
- I will have an **oral defence/viva**, so I must understand and explain every component, including the maths of the from-scratch algorithm. Write simple, readable, well-commented code. Prefer clarity over cleverness.
- OS: **Windows 11**. Hardware: **CPU-only laptop**, plus **Google Colab/Kaggle** for GPU work (fine-tuning, larger experiments).
- Submission: **GitHub repo** (everything in it) + zip on Moodle. Report: **Word (.docx), max 20 pages, English**.

## 1. Non-negotiable ground rules

1. **Never fabricate** data, results, metrics, model names, citations or references. Every number in the report must come from a script in this repo, with outputs saved under `results/`. If something fails or a result is bad, report it honestly. Bad results with good analysis are acceptable; fake results are not.
2. Only cite libraries, models, datasets and papers you have verified exist. Keep them in `docs/REFERENCES.md` with URLs.
3. Work **phase by phase** (Section 7). At the end of each phase: **stop**, then summarise (a) what was built, (b) the exact PowerShell commands to run it, (c) what I must verify manually, and (d) any deviations from this plan. Wait for me to say "continue".
4. After each phase, append an entry to `AI_USAGE_LOG.md` covering what I asked, what you generated, how it was verified, and what was corrected. This feeds the mandatory AI usage declaration.
5. After each phase, add a plain-English section to `docs/VIVA_NOTES.md`: how the component works, why we chose it, the alternatives, its limitations, and 3–5 likely examiner questions with answers.
6. **Windows compatibility**: use `pathlib`, Python 3.11, `venv`, and PowerShell commands. Avoid packages that need a C++ compiler on Windows (no `hnswlib`, no `llama-cpp-python`). Use `faiss-cpu` for vector indexes.
7. **CPU-first**: the app and the evaluation must run on a CPU laptop. Only fine-tuning and the largest experiments may use Colab. Provide `notebooks/finetune_colab.ipynb` for those, and make its outputs reproducible locally.
8. Git: commit at the end of each phase with a clear message. Never commit raw data, model weights, caches or `.env`. Create a proper `.gitignore`.
9. Create `CLAUDE.md` at the start that records these rules and the decisions in Section 2, so they persist across sessions.
10. Keep dependencies minimal and pinned in `requirements.txt`. All settings go in `configs/default.yaml`, with no magic numbers in code. Use Python `logging` (not print) with one shared logger config.
11. If a decision below turns out to be infeasible (licensing, time, hardware), stop and tell me. Propose an alternative instead of silently changing it.

## 2. Fixed decisions (already made; do not change without asking)

| Area | Decision |
|---|---|
| Domain | Financial intelligence |
| Data source | SEC EDGAR (public filings). Document provenance, scope, licence/terms of use and limitations in `data/DATASET_CARD.md`. Check SEC's website terms and fair-access policy and cite them. |
| Companies | **Apple, Microsoft, NVIDIA**, fiscal years **FY2022–FY2024**. They were chosen deliberately because their fiscal years end in different months (Sept / June / late Jan), which creates realistic temporal ambiguity. |
| Document types | 10-K annual reports, a few 10-Q quarterly reports, 8-K earnings press releases (Exhibit 99.1), and the XBRL "company facts" JSON from the SEC API |
| Formats (≥3) | HTML, TXT, JSON (XBRL), PDF. Check EDGAR for lawful native PDFs first. If there are none, **ask me** before creating any converted PDFs, and label any converted files clearly in the dataset card. The UI must accept uploads in all of these formats. |
| EDGAR access | `scripts/download_edgar.py`, reproducible. User-Agent header with my name and email read from `.env`. Stay well under 10 requests/sec. Cache raw files under `data/raw/` (gitignored). Commit `data/manifest.csv` with URL, filing date, form type and SHA-256 for each file, so the examiner can rebuild the dataset lawfully. |
| LLM | Provider abstraction. **Default: local model via Ollama** (small instruct model, e.g. a 0.5B–3B Qwen/Llama/Phi variant; check which tags currently exist). Optional OpenAI-compatible API via env vars. **The system must still work without any LLM**, using an extractive answer mode. |
| UI | Streamlit |
| Storage | SQLite (metadata, entities, relations, claims) + files on disk + FAISS (vectors) |
| Engineering extras | Config YAML, structured logging, clean `src/` package layout. No full test suite and no Docker. Add a few tiny sanity checks for the from-scratch algorithms only if time allows. |

## 3. Architecture and mapping to exam requirements

Build the components below. Every component must be traceable to the requirement letter it satisfies; keep a mapping table in the README.

### A. Intelligent document processing (`src/ingest/`)
- Loaders for HTML (strip tags, keep section headings such as "Item 7. MD&A"), TXT, PDF (`pypdf` or `pdfplumber`) and XBRL JSON (convert facts to structured rows plus short text statements).
- **Normalisation**: Unicode, whitespace, table handling. Keep financial tables as row-text, e.g. "Total net sales | FY2023 | 383,285 (USD millions)". Justify each preprocessing choice in VIVA_NOTES.
- **Section-aware chunking** with configurable size/overlap (in tokens). Each chunk carries metadata: company, ticker, CIK, form type, filing date, fiscal period (normalised start/end dates), section, source file, character offsets.
- **Automatic classification**: (1) document type and (2) section type (Risk Factors, MD&A, Financial Statements, Legal Proceedings, etc.). Use TF-IDF + Logistic Regression trained on weak labels derived from Item headings. State honestly that the labels are weak. Report accuracy on a held-out split.
- **Duplicate detection**: exact (SHA-256) and near-duplicate (MinHash over word 5-gram shingles + LSH, Jaccard threshold from config). Typical cases are 10-Q boilerplate and press-release text repeated across filings. Policy: index once, link the duplicates in metadata.
- **NER + relation extraction**: spaCy `en_core_web_sm` + regex/rules for money, percentages and fiscal periods. Relations as triples, e.g. (company, reports_metric, value, period), (company, has_segment, X), (company, acquired, Y), (person, holds_role, company). Store them in SQLite.
- **Incremental indexing**: adding a document must not rebuild everything. Pipeline: hash check → parse → chunk → embed only the new chunks → `faiss` add_with_ids → incremental BM25 update (update N, document frequencies, avgdl) → graph update. Demonstrate this in the UI and log timings.

### B. Adaptive retrieval engine (`src/retrieval/`)
- **BM25 implemented from scratch** (no `rank_bm25`). Include docstrings with the full formula (IDF with smoothing, term-frequency saturation k1, length normalisation b), explain why each term exists, and explain how the incremental update works. This is the "from scratch" algorithm I will defend in the viva.
- **Dense retrieval**: sentence-transformers (compare `all-MiniLM-L6-v2` vs `BAAI/bge-small-en-v1.5`) with FAISS. Support exact (`IndexFlatIP`) and approximate (`IndexHNSWFlat`) indexes.
- **Entity/relation (graph) retrieval**: find query entities, traverse the triples, and return the linked chunks.
- **Temporal handling**: parse "FY2023", "Q3 2024", "fiscal year ended September 30, 2023" and "last year" into normalised date ranges, then use them as metadata filters/boosts. This must account for each company's fiscal calendar.
- **Fusion**: Reciprocal Rank Fusion (from scratch, with the formula documented), weighted per retriever.
- **Query router**: decides which retrievers to use and with what weights, based on query characteristics:
  - exact terminology (quoted terms, line-item names, tickers) → BM25-heavy
  - semantic/paraphrased → dense-heavy
  - temporal → apply filters
  - relationship → graph retrieval
  - complex → send to the multi-step module (D)

  It uses the fine-tuned intent classifier from C plus transparent rules for extracting time and entities. The UI must show **why** a strategy was chosen.
- The UI must let the examiner **compare strategies side by side** (BM25 vs dense vs graph vs hybrid vs router) for the same query.

### C. Transformer-based language understanding (`src/nlu/`)
Implement at least three tasks:
1. **Query intent classification**: **fine-tune** `distilbert-base-uncased` (or a similarly small model; justify the choice) on Colab or CPU. Labels: exact, semantic, temporal, relational, multi_hop, unanswerable. Generate training data from templates with varied wording, metrics and entities, then manually spot-check it. It must be **strictly disjoint** from the evaluation queries: write a script that flags any training query with cosine similarity > 0.85 to an eval query. **Baseline**: TF-IDF + Logistic Regression. Report macro-F1 for both.
2. **NLI / contradiction detection**: a pretrained cross-encoder NLI model (e.g. `cross-encoder/nli-deberta-v3-small`; verify it exists), applied to claim pairs.
3. **NER / relation extraction** (from A), evaluated on a small hand-labelled sample (~30 sentences) that I verify.
4. (Bonus, cheap) **Semantic similarity** for claim matching and dedup.

Justify the architectures in VIVA_NOTES: why encoder-only for classification, why a cross-encoder for NLI, size versus accuracy.

### D. Multi-step retrieval (`src/reasoning/decompose.py`)
- Decompose complex queries into sub-questions. Use templates/rules first, with an optional LLM decomposition that falls back to rules when the LLM is unavailable or returns invalid JSON.
- Example: "Did Apple's R&D spending grow faster than its revenue from FY2022 to FY2023?" → Apple R&D FY2022, Apple R&D FY2023, Apple revenue FY2022, Apple revenue FY2023 → compute both growth rates → compare.
- Retrieve evidence per sub-question, store intermediate findings, then combine them. Do arithmetic in Python, not in the LLM.
- **Prove dependence on combined evidence**: the answer trace shows that ≥2 documents/passages contributed. An ablation (single-pass vs multi-step) shows that single-pass retrieval fails on these queries.

### E. Contradiction and evidence intelligence (`src/reasoning/contradictions.py`)
- Extract **structured claims**: (entity, metric, period, value, unit, scope, source).
- Before calling something a contradiction, normalise and check, in this order:
  1. different **reporting period** (incl. fiscal vs calendar)
  2. different **entity** (segment vs consolidated, subsidiary)
  3. different **scope** (GAAP vs non-GAAP, continuing operations)
  4. different **terminology** ("net sales" vs "revenue", via a synonym map)
  5. **units/rounding** (millions vs billions, tolerance from config)
  6. **restatement** (a later filing revises an earlier one)

  Only then label it a genuine contradiction. Use NLI for textual (non-numeric) claims.
- Output five clearly separated sections, each claim with source references (doc, form, date, section, chunk id): **Supported facts**, **Conflicting evidence** (with classification), **Inferences** (marked as such, with premises), **Missing information**, **Uncertainty** (a score plus the reason).

### F. Self-evaluating response generation (`src/verification/`)
- Split the generated answer into atomic claims.
- For each claim:
  - **numeric check** against the cited evidence and the XBRL facts
  - **NLI entailment check** against the cited passages
  - **citation check**: the cited chunk actually exists and contains the support
- **Coverage check**: was every sub-question answered?
- Decision policy (thresholds in config): accept / re-retrieve (larger k, or a different retriever) / abstain ("insufficient evidence"). Maximum of 1–2 retries.
- "Asking the LLM whether it is correct" is **not** the mechanism. An LLM self-check may be one extra signal at most.
- **Independent evaluation of the verifier**: build ~150 labelled claim–evidence pairs: supported claims from the gold evidence, plus perturbed ones (wrong number, wrong period, wrong company, unsupported statement). Labels are known by construction; I spot-check 20. Report precision/recall/F1 for detecting unsupported claims, and abstention accuracy on the unanswerable queries.

### G. Resource-constrained optimisation (`experiments/`)
Small, CPU-feasible grids, each saved as CSV in `results/` with plots:
- chunk size {256, 512, 1024} tokens
- retrieval depth k {3, 5, 10, 20}
- embedding model {MiniLM-L6, bge-small} (+ bge-base on Colab if time allows)
- exact vs approximate index (Flat vs HNSW): recall@k vs latency vs build time vs memory
- LLM size {~0.5B, ~1.5B, ~3B} on a 20-query subset: answer quality vs latency/tokens per second
- context length (amount of evidence passed to the LLM)

Measure everything on the actual machine and record the hardware specs. Justify the final configuration from the measured trade-offs.

## 4. Evaluation (`eval/`)

- **60 test queries** (a buffer above the required 50):
  - 10 exact terminology
  - 10 semantic
  - 10 temporal
  - 8 relationship
  - 12 multi-hop (≥2 documents)
  - 5 contradiction/scope traps
  - 5 unanswerable
- `eval/queries.jsonl` fields: `id`, `query`, `category`, `reference_answer`, `evidence` (list of {doc_id, section, exact supporting text snippet}), `requires_docs`, `verification` ({method: "xbrl_auto" | "manual", verified_by, date, notes}).
- **Relevance is defined at the document+section+snippet level, not by chunk id**, so retrieval metrics stay valid across chunk sizes. A retrieved chunk counts as relevant if it contains the evidence snippet (with fuzzy matching).
- You may **draft** queries and reference answers, but: (1) a script cross-checks every numeric answer against the XBRL company facts, and (2) I manually verify **every** entry against the source, recording it in the `verification` field. Produce a verification checklist for me. Never mark an entry as verified yourself.
- Keep the eval queries completely separate from the training/tuning data (Section C.1 overlap check). Tune the config on a separate small dev set, not on the eval set.
- **Metrics**:
  - retrieval: Recall@k, MRR, nDCG@10
  - answers: numeric exact match (with tolerance), token F1, citation precision/recall, faithfulness (share of verifier-supported claims), abstention accuracy
  - runtime: p50/p95 latency per stage, index build time, memory
- **Baselines**: (1) BM25-only RAG, (2) basic dense RAG (fixed top-5, single pass, no verification), compared against (3) the full system.
- **Ablations**: router off (fixed hybrid), decomposition off, verifier off. Router and decomposition are required; the verifier ablation is optional.
- **Failure analysis**: categorise the failures (retrieval miss, wrong period, table parsing, decomposition error, verifier false positive/negative, LLM hallucination), with 5–8 concrete examples. Explain unexpected results.
- One command runs everything: `python -m eval.run_all --config configs/default.yaml` → `results/`.

## 5. Streamlit app (`app/streamlit_app.py`)

Tabs:
1. **Upload**: add new docs incrementally; show classification, duplicate status, extracted entities and relations, and timing.
2. **Ask**: query → answer in the five evidence sections, inline citations, the router decision, the sub-question trace, the verifier verdict per claim, and an abstention message if applicable.
3. **Evidence inspector**: click a citation to see the source passage highlighted, with its metadata.
4. **Compare retrievers**: side-by-side ranked results per strategy.
5. **Corpus & metrics**: document list, duplicates, and a summary of the latest eval results.

## 6. Repository layout

```
fin-investigator/
├─ README.md               # overview, setup (PowerShell), run, reproduce, requirement mapping table
├─ CLAUDE.md
├─ AI_USAGE_LOG.md
├─ requirements.txt
├─ .env.example
├─ configs/default.yaml
├─ data/  DATASET_CARD.md, manifest.csv, raw/ (ignored), processed/ (ignored)
├─ scripts/  download_edgar.py, build_index.py
├─ src/  ingest/, retrieval/, nlu/, reasoning/, verification/, llm/, storage/, utils/
├─ app/streamlit_app.py
├─ eval/  queries.jsonl, dev_queries.jsonl, verifier_set.jsonl, run_all.py, metrics.py
├─ experiments/  (G scripts)
├─ notebooks/finetune_colab.ipynb
├─ results/  (CSVs, plots, run logs with timestamps + config hash)
└─ docs/  VIVA_NOTES.md, REFERENCES.md, report/ (markdown source → .docx)
```

## 7. Phase plan (2 days; hours are targets)

**Day 1**
- **P0 Setup (0.5h)**: venv, requirements, layout, config, logging, CLAUDE.md, .gitignore, README skeleton. Check that Ollama is installed and pull a small model.
- **P1 Data (1.5h)**: EDGAR download script, manifest, DATASET_CARD.
- **P2 Ingestion (2.5h)**: loaders, chunking, classification, dedup, NER/relations, SQLite, incremental pipeline.
- **P3 Retrieval (3h)**: BM25 from scratch, dense + FAISS, graph, temporal parser, RRF, rule-based router (the ML router is plugged in at P6).
- **P4 UI v1 (1h)**: Upload, Ask (extractive mode), Compare tabs.
- **P5 Eval set draft (evening)**: drafts + XBRL cross-check + my verification checklist. **I verify overnight/next morning.**

**Day 2**
- **P6 NLU (2h)**: intent training data + overlap check, Colab fine-tune notebook, TF-IDF baseline, plug into the router, NLI wrapper.
- **P7 Multi-step + contradictions (2.5h)**.
- **P8 Verification + LLM generation (2h)**, including the verifier evaluation set.
- **P9 Experiments + full eval + ablations (2h)**: run in the background while writing.
- **P10 Report, viva notes, AI declaration, final README, git tag `v1.0` (3h)**.

If we fall behind, cut depth (fewer grid points, smaller dataset), **never a mandatory requirement**. Tell me early what you propose to cut.

## 8. Start now

Do **Phase 0 only**. First, list:
- any open questions for me (e.g. the EDGAR User-Agent email, whether Ollama is installed)
- the risks you see in this plan

Then build P0, give me the PowerShell commands to verify it, commit, and stop.

---

# PART B: Follow-up prompts (one per checkpoint)

**After P0:**
> P0 verified. Continue with Phase 1 (data). Before downloading, show me the exact list of filings you intend to fetch (company, form, fiscal period, URL) and wait for my OK.

**After P1:**
> Dataset downloaded and checked. Continue with Phase 2 (ingestion). After it's done, show me the per-format doc counts, classification accuracy, duplicates found (with 2 examples), and 5 sample extracted relations so I can sanity-check them.

**After P2:**
> Continue with Phase 3 (retrieval). Show me 3 example queries with BM25 vs dense vs hybrid top-5 so I can see the differences. Add the BM25 maths walkthrough to VIVA_NOTES using a tiny worked numeric example I can redo on paper.

**After P3:**
> Continue with Phase 4 (UI v1). Then do Phase 5: draft the 60 eval queries, run the XBRL cross-check, and generate `eval/VERIFICATION_CHECKLIST.md` for me. Do not mark anything as verified.

**After I finish verifying (paste my corrections):**
> I verified the eval set. Corrections: [paste]. Apply them, record verification in each entry, and continue with Phase 6 (NLU). Give me the Colab notebook and step-by-step instructions for running it and bringing the model back.

**After P6:**
> Continue with Phase 7 (multi-step + contradictions). Demonstrate 2 multi-hop queries and 2 contradiction cases (one genuine, one period/scope difference) in the UI.

**After P7:**
> Continue with Phase 8 (verification + generation). Build the verifier evaluation set, evaluate the verifier on its own, and show me 3 cases where it triggered re-retrieval or abstention.

**After P8:**
> Continue with Phase 9. Run the experiment grids, the full evaluation, baselines and ablations. Save everything to results/ and give me a results summary table with honest commentary, including where the full system did NOT beat the baselines and why.

---

# PART C: Final deliverables prompts

**Report:**
> Write the technical report in `docs/report/report.md` and convert it to `report.docx` with pandoc (give me the winget install command if needed). Max 20 pages at 11pt. Sections: 1 Introduction & problem; 2 Dataset (provenance, scope, licence, limitations); 3 Architecture (diagram + requirement mapping A–G); 4 Design rationale per component; 5 Evaluation setup; 6 Results incl. baselines; 7 Ablation study; 8 Resource-constrained optimisation & final config; 9 Verifier evaluation; 10 Failure analysis; 11 Limitations & ethics; 12 Final recommendations; References; Appendix: AI usage declaration. Use only numbers from results/ and cite the file each table comes from. If it's over 20 pages, cut text, not font size.

**AI usage declaration:**
> From AI_USAGE_LOG.md, draft `docs/AI_USAGE_DECLARATION.md` covering the significant prompts, which components were AI-generated, how I verified each, and what corrections I made. Mark clearly the places where I need to add my own statements.

**Viva prep:**
> Turn VIVA_NOTES.md into a 2-page cheat sheet plus a list of 30 likely viva questions (architecture choices, BM25 maths, RRF, MinHash/LSH, fine-tuning vs baseline, how contradictions are distinguished from period/scope differences, why the verifier is not just LLM self-checking, trade-offs in the final config, limitations). Then quiz me one question at a time and correct my answers.

**Final check:**
> Final check: from a fresh clone, follow only the README on Windows (new venv, download, build index, run app, run eval) and fix anything that breaks. Verify that every requirement A–G and every deliverable in Section 6 of the brief is covered, then list any gaps. Tag the release v1.0.
