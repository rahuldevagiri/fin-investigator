# Intelligent Multi-Document Investigation System for SEC Filings

**Technical report, NLP Examination WS2026, SRH Heidelberg. Author: Rahul Devagiri.**

> Every number in this report comes from a script in this repository; the file it is read from is
> named next to each table. Section 13 (AI usage declaration) and `AI_USAGE_LOG.md` state which
> parts were generated with AI assistance and how they were checked.
> **Draft status:** written under time pressure before the examination. Items marked *(not run)*
> were planned but not completed; they are listed in Section 11.

---

## 1. Introduction and problem

Financial analysts answer questions such as "Did Apple's R&D grow faster than its revenue?" or
"Was Microsoft's revenue $105.4 billion in fiscal 2024?" by reading several long filings. The same
number appears in different documents (10-K, 10-Q, 8-K press release, XBRL data), sometimes
restated, sometimes for a segment instead of the company, sometimes for a different fiscal period.
A system that only retrieves passages and lets a language model write an answer can mix these up and
present a wrong number fluently.

This project builds a system that (A) processes heterogeneous filings, (B) retrieves evidence with
several retrievers and a router, (C) uses transformer models for intent and entailment, (D) splits
multi-hop questions into steps and computes in Python, (E) distinguishes real contradictions from
period, entity, scope, terminology and restatement differences, (F) verifies every generated claim
against the evidence and abstains when it cannot, and (G) measures the cost of every choice on a
CPU-only laptop. The design goal was **reliability over fluency**: a number shown to the user must
be traceable to a filing.

## 2. Dataset

Source: `data/DATASET_CARD.md`, `data/manifest.csv`, `results/build_index_report.json`.

| | |
|---|---|
| Companies | Apple (FY ends late September), Microsoft (June 30), NVIDIA (late January) |
| Periods | Fiscal years 2022-2024 |
| Documents | 27 files: 10-K, 10-Q and 8-K earnings releases (Ex. 99.1) as HTML/TXT, and the XBRL company-facts JSON of each company |
| Size | 71.4 MB; 1,941 chunks (512 tokens, 64 overlap), of which 171 near-duplicates are linked and not indexed again |
| Extracted | 18,901 XBRL facts, 41,750 entity mentions, 545 relations |
| Provenance | Downloaded from SEC EDGAR with a declared User-Agent, within the fair-access rate limit; URL, date and SHA-256 of every file in `data/manifest.csv` |
| Licence | SEC filings are public information that may be copied and distributed (SEC privacy and dissemination policy, see `docs/REFERENCES.md`). Raw files are not redistributed: `python -m scripts.download_edgar` rebuilds them |

**Limitations.** Three large-cap technology companies over three years: findings do not transfer to
small companies, other industries or non-US filings. Fiscal years end in different months, so "2023"
means three different calendar periods. Some filings were restated later (e.g. NVIDIA's EPS after the
10-for-1 stock split), which the system must handle.

**Evaluation data.** 60 evaluation questions in 7 categories (`eval/queries.jsonl`, built by
`eval/build_queries.py`; `results/eval_set_build.json`): 10 exact, 10 semantic, 10 temporal,
8 relational, 12 multi-hop, 5 contradiction traps, 5 unanswerable; 76 evidence snippets. The
reference answers were drafted with AI help; 51 numeric answers were cross-checked automatically
against XBRL (all matched) and **all 60 were verified by the student against the source**
(`verification` field). A separate **dev set of 16 questions** (`eval/dev_queries.jsonl`) is used for
every tuning decision; the eval set is used for reporting. Relevance is defined by evidence snippets
(document + character span), not chunk ids, so retrieval metrics stay valid across chunk sizes.

## 3. Architecture

```
 SEC EDGAR files ──► ingest (HTML/TXT/PDF/JSON loaders, section splitter, table flattening)
                     ├─► chunker (512 tokens) ─► MinHash/LSH near-duplicate linking
                     ├─► document-type classifier, NER + relation rules ─► SQLite
                     └─► XBRL facts ─► SQLite (facts table)
 indexes:  BM25 (from scratch) │ dense bge-small + FAISS │ entity graph
                                  │
 question ─► intent (rules / DistilBERT) ─► router ─► RRF fusion (from scratch) ─► evidence
          └► decomposition ─► per-sub-question XBRL lookup + retrieval ─► Python arithmetic
                                  │
          numbered evidence ─► LLM (qwen2.5:3b via Ollama) or extractive mode ─► answer [n]
                                  │
          verifier: claim split ─► citation / numeric / row / XBRL / NLI checks ─► coverage
                                  ─► accept │ retry (k=10 router, then hybrid) │ partial │ abstain
          contradictions: structured claims ─► period ─► entity ─► scope ─► terminology ─► units
                          ─► restatement ─► genuine   ─► five-section report
 Streamlit app: Investigate │ Ask (with verified answer) │ Compare retrievers │ Upload │ Corpus
```

| Req. | Brief | Implementation |
|---|---|---|
| A | Heterogeneous document processing | `src/ingest/` (4 formats, sections, tables), `src/storage/` (SQLite), near-duplicates `src/ingest/dedup.py` |
| B | ≥3 retrievers, adaptive selection, one from scratch | BM25 and RRF from scratch (`src/retrieval/bm25.py`, `fusion.py`), dense FAISS, entity graph, rule router and ML router (`search.py`, `router.py`) |
| C | Transformer NLU | fine-tuned DistilBERT intent classifier vs TF-IDF baseline (`src/nlu/`), DeBERTa NLI cross-encoder |
| D | Multi-step reasoning | `src/reasoning/decompose.py`, `multistep.py` |
| E | Contradiction intelligence | `src/reasoning/claims.py`, `contradictions.py`, `report.py` |
| F | Self-verification + independent evaluation | `src/llm/`, `src/verification/verifier.py`, `experiments/verifier_eval.py` |
| G | Resource-constrained optimisation | `experiments/retrieval_grid.py`, `llm_grid.py`, `full_eval.py`, `results/hardware.json` |

## 4. Design rationale per component

**Processing.** Filings are long HTML documents with hundreds of tables. Tables are flattened into
"label | value | value" rows so that a chunk keeps the row label next to its numbers. Chunks of
512 tokens match the embedding model's limit; 64 tokens of overlap keep sentences that cross a
boundary. Each chunk is embedded with a header ("Apple 10-K FY2024 | Item 1A. Risk Factors"),
because many chunks never name the company. Near-duplicates (the same paragraph in the 10-K and the
10-Q) are found with MinHash/LSH (128 permutations, 16 bands, threshold 0.8) and linked, not
indexed twice. On Apple's 463 chunks (106,953 pairs compared exhaustively), 126 of the 129 true
near-duplicate pairs (Jaccard ≥ 0.8) had their later chunk flagged; the MinHash estimate deviated by
0.024 on average from the exact Jaccard (`results/dedup_check.json`).

**BM25 from scratch.** score(q, d) = Σ IDF(t) · tf·(k1+1) / (tf + k1·(1 − b + b·|d|/avgdl)) with
k1 = 1.5, b = 0.75 and the non-negative Lucene IDF log(1 + (N − df + 0.5)/(df + 0.5)). It is exact
for terminology ("diluted earnings per share") and costs 4 ms per query.

**Dense retrieval.** bge-small-en-v1.5 (384 dimensions) with a FAISS exact inner-product index; it
finds paraphrases ("purchase price of Activision").

**Reciprocal Rank Fusion from scratch.** score(d) = Σ_r w_r / (k + rank_r(d)), k = 60. RRF uses
ranks, not scores, so BM25 and cosine scores need no calibration.

**Router.** Rules read the query and set the RRF weights: numbers, quoted terms and line items
weight BM25 2:1 (exact); "why", "how", "explain", "risk" weight dense 2:1 (semantic); a relationship
question that names an entity adds the entity graph (weight 2). Every query also gets a company
filter and a ×1.5 boost for chunks of the asked period (`configs/default.yaml`, `router:`). A DistilBERT intent classifier (router_ml) can replace the rules.
Rules were kept as the default because they are explainable and their MRR is higher (Section 6).

**Transformer NLU.** DistilBERT was fine-tuned on template questions that are strictly disjoint from
the eval questions (no training question has cosine similarity > 0.85 to an eval question). It is
compared with TF-IDF + logistic regression (Section 6). The NLI cross-encoder
(nli-deberta-v3-small) is used by the contradiction checks and the verifier; premises are given the
filing context ("Apple 10-K fiscal 2023:") because without it only 2 of 8 sanity pairs were as
expected (`results/nli_sanity.json`).

**Multi-step reasoning.** A rule-based decomposer turns a question into sub-questions (company ×
metric × period); each gets an exact XBRL value and its own retrieval, and **all arithmetic is done
in Python**, never by the language model. Rules instead of an LLM planner: our questions have a
fixed shape, rules are deterministic and every plan can be checked by hand.

**Contradictions.** Numbers become structured claims (company, metric, period, scope, value,
source). Two claims are compared by checks in a fixed order: different period → not a
contradiction; different entity (segment vs company) → not; different scope (GAAP vs non-GAAP) →
not; terminology note ("net sales" = revenue); unit and rounding ($383.3 billion = $383,285 million);
restatement (an official value changed in a later filing); only then **genuine contradiction**.
Text statements are compared with NLI in both directions plus a date check.

**Generation.** Evidence items are numbered; the prompt requires a citation in every sentence, exact
copying of numbers, no own arithmetic, and "INSUFFICIENT EVIDENCE" when the evidence does not answer.
A small local model (qwen2.5:3b-instruct, Q4, via Ollama) keeps the system free, private and
reproducible (temperature 0, fixed seed). Without an LLM the system answers extractively.

**Verifier (Requirement F).** The answer is split into sentences (claims). Each claim is checked:
(1) its citations exist; (2) every number appears in the cited evidence or the XBRL facts, compared as
values (0.5% tolerance), **on a line that shares a word with the claim** (row check) and, if the claim
names one company, metric and period, **equal to the XBRL fact** (catches wrong years in multi-year
table rows); (3) the NLI model must entail the claim from at least one evidence sentence (≥ 0.5),
and a contradiction counts only from premises about the same company; (4) coverage: every
sub-question must be answered. The decision is accept, retry with more/other evidence (max. 2),
partial (only supported claims shown) or abstain. The LLM is **never** asked to judge itself: the
model that made a mistake would judge it, and its judgement gives no checkable reason.

## 5. Evaluation setup

- Hardware (`results/hardware.json`): AMD Ryzen 5 4600H (6 cores / 12 threads), 7.4 GB RAM,
  Windows 11, Python 3.11.9, CPU only. Only DistilBERT fine-tuning used Colab.
- Retrieval: Recall@k (k = 1, 3, 5, 10, 20), MRR, nDCG@10 on the 55 answerable eval questions.
- Answers (`eval/answer_metrics.py`): numeric recall and exact match against the reference numbers
  (0.5% tolerance, "$383.3 billion" = "383,285 million"); token F1; citation recall (claims supported
  by their own citations); citation precision; faithfulness (share of claims the verifier supports);
  abstention accuracy (unanswerable questions abstained + answerable questions answered).
- Verifier on its own: 164 labelled claim-evidence pairs (Section 9).
- Runtime: p50/p95 latency per stage, index build time, memory.
- Tuning only on dev (16 questions, 45 verifier pairs); reporting on eval.
- One command: `python -m eval.run_all --config configs/default.yaml`.

## 6. Results incl. baselines

### 6.1 Retrieval (55 answerable eval questions; `results/retrieval_summary.csv`, `retrieval_eval.json`)

| Strategy | R@1 | R@5 | R@10 | R@20 | MRR | nDCG@10 | p50 ms |
|---|---|---|---|---|---|---|---|
| BM25 (from scratch) | 0.136 | 0.373 | 0.509 | 0.573 | 0.269 | 0.306 | 3.9 |
| Dense (bge-small) | 0.164 | 0.439 | 0.555 | 0.742 | 0.307 | 0.339 | 37.1 |
| Graph | 0.045 | 0.091 | 0.109 | 0.127 | 0.073 | 0.075 | 0.4 |
| Hybrid (RRF, fixed weights) | 0.182 | 0.509 | 0.655 | 0.770 | 0.339 | 0.384 | 40.9 |
| **Router (rules, default)** | **0.273** | 0.564 | 0.621 | 0.748 | **0.434** | 0.451 | 40.7 |
| Router (DistilBERT intent) | 0.236 | **0.588** | **0.709** | **0.815** | 0.420 | **0.460** | 93.6 |

The router puts the right chunk first far more often (R@1 0.273 vs 0.182 for hybrid; MRR 0.434 vs
0.339), which matters most when only the top passages reach the LLM. Hybrid finds more evidence
further down (R@10 0.655 vs 0.621): the router's company filter and period boost sometimes push
relevant chunks of another period out. The graph alone is weak except for relational questions
(R@5 0.625 on that category).

### 6.2 Intent classification (`results/intent_comparison.csv`, macro-F1)

| Model | Template test (197) | Real eval questions (55) |
|---|---|---|
| TF-IDF + LogReg, 5 labels + scope rule | 0.676 | 0.642 |
| DistilBERT fine-tuned, 5 labels + scope rule | **0.777** | **0.681** |

DistilBERT is better on both, but the gap from template to real questions (0.78 → 0.68) shows that
template training data does not match how people ask. "Exact" questions are the weakest class
(F1 0.18): they look like temporal or multi-hop questions.

### 6.3 Answers: full system vs baselines (60 eval questions; `results/full_eval.csv`)

Same 60 questions, same LLM (qwen2.5:3b, temperature 0), cold prompt cache per system. The
baselines are plain RAG: top 5 passages of one retriever, no decomposition, no verifier, no retry.
Faithfulness and citation scores of the baselines are measured with the same verifier but do not
change their answers. Numeric recall/EM is averaged only over questions whose reference answer
contains numbers.

| (`results/full_eval.csv`) | Full system | BM25 RAG | Dense RAG |
|---|---|---|---|
| Numeric recall | **0.507** | 0.177 | 0.248 |
| Numeric exact match | **0.405** | 0.143 | 0.190 |
| Token F1 | **0.269** | 0.200 | 0.206 |
| Faithfulness (claims supported) | **0.878** | 0.500 | 0.527 |
| Citation recall / precision | **0.373 / 0.864** | 0.233 / 0.350 | 0.301 / 0.440 |
| Answerable questions answered | **47 / 55** | 30 / 55 | 34 / 55 |
| Unanswerable questions abstained | 5 / 5 | 5 / 5 | 5 / 5 |
| Abstention accuracy | **0.867** | 0.583 | 0.650 |
| Latency p50 / p95 (s) | 35.1 / 86.1 | **11.0 / 16.3** | 11.8 / 17.3 |
| Peak memory of the process (MB) | 1,079 | 495 | 488 |

Full-system decisions: 36 accept, 11 partial, 13 abstain (5 of them the unanswerable questions);
37 of 60 questions needed at least one retry.

Numeric recall per category (`results/full_eval_by_category.csv`):

| Category | Full | BM25 RAG | Dense RAG |
|---|---|---|---|
| Exact | **0.69** | 0.38 | 0.32 |
| Temporal | **0.73** | 0.30 | 0.53 |
| Multi-hop | **0.46** | 0.00 | 0.02 |
| Contradiction | 0.32 | 0.12 | **0.33** |

**Interpretation.**
- The largest gain is on **multi-hop** questions (0.46 vs ≤ 0.02): the baselines retrieve once and
  cannot collect four facts; decomposition with exact XBRL lookups can.
- **Faithfulness 0.88 vs 0.50 is partly by construction:** the full system removes unsupported
  claims (partial) or abstains, so the verifier that measures faithfulness also filters it. It is
  not an independent measure of answer quality; the verifier's own error rates are in Section 9.
- **Where the full system is not better:** contradiction questions (0.32 vs 0.33 for dense RAG);
  relational and semantic questions get no numeric gain (few reference numbers; the answers are
  names and explanations); it still abstains on 8 answerable questions; and it is **3x slower**
  (p50 35 s vs 11 s) and **twice the memory**, mostly from retries (LLM time p50 29 s vs 11 s) and
  the NLI model.
- The baselines also abstain on all unanswerable questions, but they "abstain" on 21-25 answerable
  questions too (the LLM writes INSUFFICIENT EVIDENCE when the 5 passages miss the fact).

## 7. Ablation study

**Decomposition (retrieval level; 12 multi-hop eval questions, `results/multistep_ablation.json`).**

| | Recall@5 | Recall@20 | All evidence found @20 | ms per question |
|---|---|---|---|---|
| Single pass (router) | 0.208 | 0.347 | 0.167 | 67 |
| Multi-step (decomposition) | **0.375** | **0.611** | **0.583** | 174 |

Without decomposition, a question about two companies and two years retrieves the evidence of
all four facts in only 2 of 12 cases; with it, in 7 of 12. It costs 2.6× the retrieval time
(still under 0.2 s).

**Router (retrieval level, Section 6.1).** Replacing the router with fixed hybrid fusion lowers MRR
from 0.434 to 0.339 and R@1 from 0.273 to 0.182, but raises R@10 from 0.621 to 0.655. The router is
an early-precision component, not a recall component.

**Verifier.** Section 9 and the no-verifier system in Section 6.3.

*(not run)* Answer-level ablations of router and decomposition with the LLM: the script supports
them (`experiments/full_eval.py`, systems `no_router`, `no_decomposition`) but they could not be run
before the deadline (about 35 min each on the laptop).

## 8. Resource-constrained optimisation and final configuration

### 8.1 Retrieval grid (`results/retrieval_grid.csv`, `results/plots/retrieval_grid_*.png`)

Each variant changes one setting; dev (16 questions) chooses, eval is reported.

| Variant | Eval router R@5 / R@10 | Eval dense R@10 | Embed corpus (s) | FAISS search p50 (ms) |
|---|---|---|---|---|
| **base: bge-small, flat, 512** | 0.564 / 0.621 | 0.555 | 327 | 3.0 |
| MiniLM-L6 | 0.491 / 0.536 | 0.406 | 65 | 3.0 |
| HNSW index | 0.564 / 0.621 | 0.555 | 262 | 0.09 |
| 256-token chunks | 0.409 / 0.527 | 0.439 | 272 | 3.2 |
| 1024-token chunks | 0.612 / 0.658 | 0.633 | 138 | 2.9 |

- **Embedding model:** MiniLM embeds 5× faster but loses 15 points of dense recall (and reads only
  256 tokens). Embedding happens once; query cost is similar. Keep bge-small.
- **Index:** HNSW is 33× faster per search with identical recall, but at 1,770 vectors the search is
  under 10% of a 35 ms dense query (the query embedding dominates). Keep the exact flat index.
- **Chunk size:** 1024 looks best, but a 1024-token chunk holds twice the text, so Recall@10 gives it
  twice the reading. At an equal number of words retrieved (`retrieval_grid_chunk_budget.png`), 512 is
  as good or better up to ~2,000 words on both sets, the range the LLM actually reads (5 passages of
  ≤1,200 characters). Keep 512.
- **Depth k:** recall rises up to k = 20 for all variants at almost no retrieval cost; the real cost of
  a larger k is the LLM prompt (8.2).
- Embedding time varied 15-30% between identical runs (e.g. 277 s and 344 s for base).

### 8.2 LLM size and context length (`results/llm_grid.csv`; 16 dev + 20 eval questions, one attempt each)

| Run | Numeric recall dev / eval | Faithfulness dev / eval | Citation recall dev / eval | Unanswerable abstained | tokens/s |
|---|---|---|---|---|---|
| qwen2.5 0.5B, 5 passages | 0.34 / 0.42 | 0.56 / 0.65 | 0.00 / 0.00 | 1 of 3 | 176 |
| qwen2.5 1.5B, 5 passages | 0.24 / 0.27 | 0.55 / 0.64 | 0.02 / 0.00 | 0 of 3 | 88 |
| **qwen2.5 3B, 5 passages** | 0.24 / 0.44 | **0.84** / 0.68 | 0.52 / 0.29 | **3 of 3** | 54 |
| qwen2.5 3B, 3 passages | 0.24 / 0.38 | 0.74 / 0.64 | 0.63 / 0.50 | 3 of 3 | 54 |
| qwen2.5 3B, 8 passages | 0.30 / 0.46 | 0.76 / 0.50 | 0.29 / 0.08 | 3 of 3 | 51 |
| extractive (no LLM) | 0.38 / 0.58 | 0.98 / 0.94 | 0.63 / 0.52 | 0 of 3 | - |

- Only the 3B model follows the citation rule and abstains on unanswerable questions; the 1.5B model
  is not better than the 0.5B model.
- **More context hurts the small model:** with 8 passages faithfulness on eval drops to 0.50 and
  citations almost disappear.
- **Unexpected result:** extractive mode (no LLM) has the best numeric recall and faithfulness,
  because it quotes instead of rewriting; but it writes worse prose (token F1 0.16-0.21 vs
  0.24-0.32) and **never abstains**. The LLM's value here is abstention and readable answers, not
  accuracy.
- The 3B runs reproduced exactly in a second run; the 0.5B run within 0.05.
- **Latency caveat:** Ollama caches recent prompts (a repeated prompt costs 2.4 s instead of 8.3 s).
  The 3- and 8-passage runs followed the 5-passage run with the same model and shared prompt starts,
  so their latencies (not their quality) are affected; this was found and fixed (model unloaded
  before each run) after the grid. Latencies of this grid are therefore not reported as comparisons.

### 8.3 Final configuration (`configs/default.yaml`)

bge-small-en-v1.5, flat FAISS index, 512-token chunks with 64 overlap, rule router with RRF (k = 60),
decomposition on, qwen2.5:3b-instruct with 5 passages and numbers last in the prompt, verifier with
entailment threshold 0.5, at most 2 retries. Peak memory per Python process about 1 GB; the whole
pipeline with Ollama runs within 7.4 GB but leaves almost no free memory (Section 11).

## 9. Verifier evaluation

**Test set** (`eval/build_verifier_pairs.py`): for each answerable question, one true claim written
from its verified reference answer, plus perturbed copies with labels known by construction: wrong
number (×1.15), wrong period (year − 1), wrong company, or a true statement from another question
(unsupported). Evidence = the question's gold chunks. 45 dev pairs (tuning), **164 eval pairs**
(55 supported, 109 unsupported). The student checked 20 random eval labels: 20 of 20 correct
(`eval/verifier_spotcheck.csv`). Positive class = unsupported (the verifier's job is to catch it).

| (`results/verifier_eval.json`) | Eval (164) | Dev (45) |
|---|---|---|
| Precision | 0.946 | 0.935 |
| Recall | 0.972 | 0.967 |
| F1 | **0.959** | 0.951 |
| Supported claims wrongly rejected | 6 of 55 (10.9%) | 13.3% |
| Recall: wrong number / company / unsupported | 1.0 / 1.0 / 1.0 | |
| Recall: wrong period | 0.875 | |

**Abstention** (`results/verifier_abstention.json`): the full pipeline abstained on all 5
unanswerable eval questions and answered all 5 answerable controls: 10 of 10.

**Caveats.** Perturbations such as "×1.15" are easier than real LLM errors, so 0.959 is probably
optimistic for real answers; the miss below (Section 10, case 1) is a real error that passed the
first version. Several rules (row check, XBRL check, company rule) were added after dev results; the
eval pairs were run twice (before and after the row check) with identical scores.

## 10. Failure analysis

1. **Number from the wrong row (verifier false negative, fixed).** For "How did NVIDIA's total
   operating expenses change from FY2022 to FY2024?" (dev) the model wrote "$7,280 million" for
   FY2024 opex. $7,280 million is NVIDIA's *cash and cash equivalents*. The number was in the
   evidence and NLI entailed it (0.97), so the first verifier accepted it. Fix: the row check.
2. **Right row, wrong year column (verifier false negative, open).** The same question: "$11,132
   million for FY2024" is the FY2023 value in the same table row. The XBRL check catches this only for
   metrics with an XBRL fact; total operating expenses has none in our metric list.
3. **Tables of names (verifier false positive).** 4 of the 6 wrongly rejected true claims are about
   executives and auditors (eval r01, r02, r05, r07): NLI reads flattened name lists poorly.
4. **Segment claims (verifier false negative).** A wrong-period claim about NVIDIA's Data Center
   segment (c04) passed: segments have no single XBRL fact, so only NLI checks the year.
5. **Small LLMs ignore instructions (LLM failure).** The 0.5B and 1.5B models almost never cite and
   do not abstain on unanswerable questions; the 3B model's claims are supported by their own
   citations in only 29-52% of cases (citation recall, Section 8.2), so the verifier often adds the
   citation itself.
6. **Retries rarely help.** In most retried dev cases the second and third attempts had the same
   problem (wording or missing citations), because more evidence does not change the model's habits;
   retries add 20-60 s.
7. **Template training data (NLU).** The intent classifier loses 0.10 macro-F1 from template test to
   real questions; "exact" questions are confused with temporal ones.
8. **Possible label errors.** Three verifier pairs outside the spot-check sample may be mislabelled
   (s06, m05, t10); they are counted as they are.

## 11. Limitations and ethics

- **Not completed before the deadline:** the answer-level ablations without router and without
  decomposition (Section 7); a rerun of the LLM grid with a cold prompt cache for clean latencies;
  *(Section 6.3 is filled only if the full evaluation finished)*.
- **Memory:** on 7.4 GB RAM the LLM, embedding and NLI models together leave about 0.2-0.7 GB free;
  one long evaluation run was killed by the operating system and resumed from saved rows.
- Small sets: 16 dev and 60 eval questions; one question moves a mean by 2-7 points.
- Reference answers were drafted with AI and verified by one person.
- Fixed scope: three companies, three years, English, US filings.
- **Ethics.** The system does not give investment advice; it reports what filings say and abstains
  when it cannot verify. Filings are public; no personal data beyond executives named in public
  filings is processed. The main risk is over-trust in a fluent answer: this is why only verified
  claims are shown, each with its source, and why "partial" and "abstain" are visible decisions.

## 12. Final recommendations

1. Use the rule router with decomposition and the verifier as configured; show only verified claims.
2. For number questions, prefer the exact XBRL value and the extractive answer; use the LLM for
   readable summaries and for abstention, never for arithmetic.
3. Keep the context small (5 passages) for a 3B model; more evidence made it less faithful.
4. Extend the XBRL check to more metrics and add a column-aware table check (failure 2).
5. With more memory or a GPU: a 7B model, answer-level ablations, and a larger, independently
   labelled test set of real LLM errors for the verifier.

## References

All libraries, models, datasets and papers used are listed with URLs in `docs/REFERENCES.md`.
Main ones: SEC EDGAR access and API documentation; BM25 (Robertson & Zaragoza, "The Probabilistic
Relevance Framework: BM25 and Beyond"); Reciprocal Rank Fusion (Cormack, Clarke & Büttcher);
MinHash (Broder; Leskovec, Rajaraman & Ullman, *Mining of Massive Datasets*, ch. 3); HNSW (Malkov &
Yashunin); DistilBERT (Sanh et al.); DeBERTaV3 (He, Gao & Chen); models BAAI/bge-small-en-v1.5,
sentence-transformers/all-MiniLM-L6-v2, distilbert-base-uncased, cross-encoder/nli-deberta-v3-small,
qwen2.5 via Ollama; libraries Sentence Transformers, FAISS, Hugging Face Transformers, spaCy,
scikit-learn, Streamlit. Entries under "Papers and books (to verify)" in `docs/REFERENCES.md` still
need the student's final check.

## 13. AI usage declaration

Generative AI (Claude, Anthropic, through Claude Code) was used throughout development. The full
log per phase is `AI_USAGE_LOG.md`; per-phase explanations are in `docs/VIVA_NOTES.md`.

- **Significant prompts:** the build plan `docs/NLP_Project_Master_Prompt.md` and phase-by-phase
  requests ("start Phase 8", "you write them" for the contradiction checks, "start 9.4").
- **Generated components:** most code was written or drafted by the AI in a guided mode; in later
  phases the AI wrote the contradiction checks and the verifier at the student's request (a
  deviation from the original plan, in which the student writes those). The AI drafted the eval and
  dev questions with reference answers, the verifier test claims, the documentation and this report.
- **Verification by the student:** every eval and dev entry checked against the SEC source; 30-claim
  and 20-pair label samples labelled by hand; outputs of every phase run and inspected; numbers in
  the documents cross-checked against `results/`.
- **Corrections** (examples; full list in the log): wrong labels in the claims sample corrected;
  sentences first written from memory replaced by verbatim filing text; a verifier miss found in the
  app ($7,280 million cash accepted as operating expenses) fixed by the row check; a number parser
  that read "$24,512M" as $24 fixed; evaluation bugs (shifted CSV columns, NLI crash on long claims,
  prompt and NLI caches distorting latencies) found and fixed before results were reported.
- The student remains responsible for correctness and can explain every component in the oral exam.
