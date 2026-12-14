# fin-investigator: Financial Multi-Document Investigation System

An NLP application that investigates SEC EDGAR filings (10-K, 10-Q, 8-K earnings releases, XBRL
facts) of **Apple, Microsoft and NVIDIA (FY2022-FY2024)**. It connects information across
documents, routes each query to the best retrieval strategy, answers multi-step questions,
separates genuine contradictions from period/scope/terminology differences, and verifies its
own answers against the evidence before showing them.

> Status: **Phase 8 (LLM answers with citations, self-verification with accept / retry / abstain,
> independent verifier evaluation) complete**.
> Sections marked *TODO* are filled in by later phases.

## Requirement mapping (exam brief, Section 4)

| Req. | What the brief asks | Where it lives |
|---|---|---|
| A | Doc processing: >=3 formats, classification, dedup, NER/relations, metadata, incremental indexing | `src/ingest/`, `src/storage/` *(P2)* |
| B | Adaptive retrieval: lexical + semantic + graph, router, temporal, BM25 from scratch | `src/retrieval/` (bm25, dense, fusion, temporal, graph, router, search) *(P3; ML router P6)* |
| C | Transformer NLU: fine-tuned intent classifier vs baseline, NLI, NER | `src/nlu/` (intent data, TF-IDF baseline, DistilBERT, scope rule, NLI), `notebooks/finetune_colab.ipynb` *(P6)*; NER in `src/ingest/extract.py` *(P2)* |
| D | Multi-step retrieval: decomposition, combined evidence | `src/reasoning/decompose.py`, `multistep.py`, `experiments/multistep_ablation.py` *(P7)* |
| E | Contradiction & evidence intelligence | `src/reasoning/claims.py`, `contradictions.py`, `report.py` *(P7)* |
| F | Self-evaluating generation + independent verifier evaluation | `src/llm/`, `src/verification/verifier.py`, `eval/build_verifier_pairs.py`, `experiments/verifier_eval.py` *(P8)* |
| G | Resource-constrained optimisation experiments | `experiments/`, `results/` *(P9)* |
| Eval | >=50 verified queries, metrics, baselines, ablation, failure analysis | `eval/`, `results/` *(P5, P9)* |

## Setup (Windows 11, PowerShell)

Requirements: Python 3.11, Git, and optionally [Ollama](https://ollama.com) for answer generation
(the app also works without an LLM, in extractive mode).

```powershell
git clone <this repo URL>
cd fin-investigator
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python -m spacy download en_core_web_sm
Copy-Item .env.example .env      # then edit .env: set EDGAR_USER_AGENT to "Your Name your@email"
ollama pull qwen2.5:3b-instruct  # optional
python -m scripts.check_env      # should end with "all checks passed"
```

## Run

Activate the venv first (`.\.venv\Scripts\Activate.ps1`).

```powershell
python -m scripts.download_edgar --dry-run   # list the 27 files that would be downloaded
python -m scripts.download_edgar             # download (cached; SHA-256 in data/manifest.csv)
python -m scripts.train_classifiers          # section + document-type classifiers (~70 s)
python -m scripts.build_index                # parse, chunk, classify, dedup, extract -> SQLite,
                                             # then BM25 + FAISS indexes (~9 min the first time)
python -m src.storage.db "SELECT * FROM document_summary"   # inspect the database
```

`build_index` is incremental: files already in the database (same SHA-256) are skipped. Add
`--rebuild` to start from an empty database, or `--files <path>` to index extra files.

Phase 2 experiments (results in `results/`):

```powershell
python -m experiments.dedup_check            # MinHash/LSH vs exact Jaccard
python -m experiments.extraction_sample      # relation counts + sample for manual checking
```

Search (Phase 3): compare strategies for one query, or one strategy alone:

```powershell
python -m src.retrieval.search "Apple total net sales FY2023"            # bm25, dense, graph, hybrid, router
python -m src.retrieval.search "What risks does Apple see in China?" router
python -m experiments.compare_strategies     # results/strategy_comparison.md
```

Self-tests of the from-scratch parts: `python -m src.retrieval.bm25`, `python -m src.retrieval.fusion`,
`python -m src.retrieval.temporal`.

Start the app (Phase 4). It opens at http://localhost:8501; the first question takes about
10-15 s while the indexes and the embedding model load:

```powershell
streamlit run app/app.py
```

- **Investigate:** multi-step answer and contradiction checks as a five-section report (supported
  facts, conflicting evidence, inferences, missing information, uncertainty). Pick a demo question
  or type your own (company, metric and fiscal year, e.g. "Which had higher R&D expense in fiscal
  2023, Microsoft or NVIDIA?").
- **Ask:** an extractive answer (exact XBRL numbers + the best evidence sentences, with citations),
  the router's reasons and the evidence chunks. No LLM is needed. The **Verified answer** box (Phase 8)
  writes an answer with the local LLM (or extractively), checks every claim and shows the decision
  (accepted, partly verified or abstained), the retries and each claim's check. It takes 10-80 s;
  Ollama must be running for LLM mode.
- **Compare retrievers:** one question, several strategies side by side.
- **Upload:** add HTML/TXT/PDF/JSON filings; they are indexed incrementally.
- **Corpus:** what is indexed.

XBRL fact lookup from the command line: `python -m src.reasoning.facts`.

Transformer NLU (Phase 6). Results go to `results/intent_*.json|csv` and `results/nli_sanity.json`:

```powershell
python -m src.nlu.intent_data                # generate template questions -> data/nlu/ (train/val/test)
python -m src.nlu.intent_baseline            # TF-IDF + logistic regression, both variants
python -m src.nlu.intent_finetune --variant scope_rule   # DistilBERT; slow on CPU, see Colab below
python -m src.nlu.intent_classifier          # evaluate the DistilBERT models -> results/intent_comparison.csv
python -m src.nlu.scope "What will Apple's revenue be in fiscal 2027?"   # scope rule for one question
python -m src.nlu.nli                        # NLI sanity pairs (without / with source context)
python -m src.retrieval.search "Apple total net sales FY2023" router_ml  # router driven by the classifier
```

Multi-step reasoning and contradictions (Phase 7). Results go to `results/`:

```powershell
python -m experiments.decomposition_check    # plans for the multi-hop questions -> decomposition_plans.csv
python -m src.reasoning.multistep "Did Apple's R&D spending grow faster than its revenue from fiscal 2022 to fiscal 2023?"
python -m experiments.multistep_ablation     # single-pass vs multi-step retrieval -> multistep_ablation.json (--set dev for dev)
python -m src.reasoning.claims NVDA eps_diluted FY2024   # structured claims for one number
python -m experiments.claims_sample          # claim stats + a 30-claim sample to label
python -m experiments.contradiction_cases    # eval contradiction cases + corpus scan -> contradiction_cases.json
python -m src.reasoning.report "Was Microsoft's revenue $105.4 billion in fiscal 2024?"   # five-section report
```

LLM answers and verification (Phase 8). Ollama must be running (`ollama serve`) with
`qwen2.5:3b-instruct`; close the app first, the laptop has too little memory for both. Results go to
`results/`:

```powershell
python -m src.llm.generate "What was Apple's total net sales in fiscal 2023?"   # cited LLM answer
python -m src.verification.verifier "How did NVIDIA's total operating expenses change from fiscal 2022 to fiscal 2024?"   # verified answer, every attempt
python -m experiments.prompt_order_dev      # evidence order in the prompt -> prompt_order_dev.csv
python -m eval.build_verifier_pairs         # verifier test pairs -> eval/verifier_pairs*.jsonl
python -m experiments.verifier_eval --set dev   # threshold grid on dev pairs -> verifier_grid_dev.csv
python -m experiments.verifier_eval --set eval  # final verifier numbers -> verifier_eval.json
python -m experiments.verifier_eval --abstention   # 5 unanswerable + 5 answerable questions -> verifier_abstention.json
python -m eval.verifier_spotcheck           # 20 random pairs to check by hand -> eval/verifier_spotcheck.csv
```

Labelled files (`decomposition_plans.csv`, `claims_sample.csv`) are never overwritten: a rerun
writes a `_new.csv` file instead.

Fine-tuning on Google Colab: run `python -m scripts.make_colab_bundle` (writes `colab_bundle.zip`),
upload it in `notebooks/finetune_colab.ipynb`, run the cells, download the model zip and unpack it
into `models/`:

```powershell
Expand-Archive -Path "$env:USERPROFILE\Downloads\intent_distilbert_scope_rule.zip" -DestinationPath models -Force
```

The models in `models/` are not committed.

## Reproduce the evaluation

The evaluation set is 60 queries in 7 categories, each with a reference answer, evidence snippets
and an XBRL cross-check, all verified by the student. It is edited in `eval/queries_draft.yaml`
and built into `eval/queries.jsonl` plus `eval/VERIFICATION_CHECKLIST.md`:

```powershell
python -m eval.build_queries                 # check snippets + XBRL numbers, build the set
python -m eval.run_retrieval                 # Recall@k, MRR, nDCG@10 for bm25/dense/graph/hybrid/router/router_ml
python -m eval.evidence "total net sales" --ticker AAPL --form 10-K --period FY2023   # find evidence
```

Results go to `results/retrieval_summary.csv`, `results/retrieval_per_query.csv` and
`results/retrieval_eval.json`.

A separate **dev set** (16 queries, also verified by the student) is used for tuning, so the eval
set stays untouched until the final numbers. It asks different facts from the eval set (no shared
evidence snippet or id):

```powershell
python -m eval.build_queries --set dev       # eval/dev_queries.jsonl + eval/DEV_VERIFICATION_CHECKLIST.md
python -m eval.run_retrieval --set dev       # results/dev_retrieval_*.csv|json
```

*TODO (P9)*: one command for everything, `python -m eval.run_all --config configs/default.yaml`.

## Repository layout

```
configs/      all settings (default.yaml)
data/         DATASET_CARD.md, manifest.csv (raw/ and processed/ are rebuilt by scripts)
scripts/      data download, index build, environment check
src/          ingest, retrieval, nlu, reasoning, verification, llm, storage, utils
app/          Streamlit UI
eval/         evaluation queries, metrics, run_all
experiments/  resource-constrained optimisation grids
notebooks/    Colab fine-tuning notebook
results/      CSVs, plots, run logs
docs/         exam brief, viva notes, references, report
```

## AI usage

Generative AI (Claude Code) was used as a pair programmer. Every significant prompt, generated
component, verification step and correction is logged in [AI_USAGE_LOG.md](AI_USAGE_LOG.md) and
summarised in the AI usage declaration (`docs/AI_USAGE_DECLARATION.md`, final phase).
