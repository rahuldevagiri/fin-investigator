# Viva Notes

Plain-English explanations of every component, written so I can defend them in the oral exam.
One section per phase.

---

## Phase 0: Project setup and engineering choices

### What was built
A clean Python package (`src/`) with one sub-package per exam requirement, a single YAML config,
one shared logger, and an environment check script.

### Why these choices
- **One config file (`configs/default.yaml`)**: every tunable number (chunk size, BM25 k1/b,
  thresholds) is in one place. Experiments change the config, not the code, and each result file
  stores the config's hash, so every number in the report can be traced to the exact settings.
- **Logging instead of print**: log lines have a timestamp, level and module name, and are also
  written to `logs/app.log`. That gives us timings for the runtime measurements (requirement G)
  and a record of what happened in each run.
- **Plain libraries, no LangChain/LlamaIndex**: the brief allows frameworks only if I can explain
  their internals. Writing the pipeline myself keeps every step visible, and two retrieval
  algorithms (BM25 and Reciprocal Rank Fusion) must be written from scratch anyway.
- **CPU-first, Python 3.11, faiss-cpu**: the examiner must be able to run it on a normal laptop.
  Python 3.11 has wheels for all our packages on Windows; newer versions (3.14) may not.
- **Local LLM via Ollama + no-LLM mode**: no API costs or keys, data stays local, and the system
  still runs (extractive answers) if no LLM is available.

### Hardware (measured)
AMD Ryzen 5 4600H (6 cores / 12 threads), 7.4 GB RAM, no CUDA GPU. Implication: small embedding
models (bge-small, MiniLM), LLMs of at most ~3B parameters, fine-tuning on Colab.

### Likely examiner questions
1. **Why not use LangChain?** It would hide retrieval, fusion and prompting behind abstractions I
   would then have to explain anyway; my own code is shorter for the custom parts (router,
   verifier, contradiction checks) and fully explainable.
2. **How do you make results reproducible?** Pinned dependencies, one seed in the config, a config
   hash saved with each result, scripts that regenerate every number, and a manifest with
   SHA-256 hashes of every downloaded filing.
3. **Why a local small LLM?** It runs on the target hardware, costs nothing, avoids sending data
   to third parties, and the generation step is verified independently anyway (requirement F).

---

## Phase 1: Data acquisition (`scripts/download_edgar.py`)

### What it does, step by step
1. **Gets each company's filing list** from `data.sec.gov/submissions/CIK##########.json`. The list
   is stored by column (a list of forms, a list of dates, ...); `to_rows()` turns it into one dict
   per filing.
2. **Selects the filings with three rules** (`select_filings()`):
   - one 10-K per fiscal year 2022-2024;
   - for each, the first 8-K with item 2.02 filed after that year ended (= the year-end earnings
     release);
   - the first two 10-Qs after the FY2023 year end (= Q1 and Q2 FY2024).
3. **Downloads each file politely** (`fetch()`): declared User-Agent, at least 0.2 s between
   requests, error on any HTTP failure.
4. **Saves and fingerprints it** (`download_one()`): writes to a `.part` file and renames it when
   complete, computes SHA-256, reuses existing files (cache).
5. **Writes `data/manifest.csv`**: URL, dates, accession number, path, size, hash, retrieval time.

### Key concepts
- **CIK**: the SEC's permanent ID for a company. **Accession number**: the ID of one filing; its
  first part is whoever *submitted* it (sometimes a filing agent), so it does not identify the
  company.
- **Fiscal year**: named after the calendar year it ends in. NVIDIA's FY2024 ends 2024-01-28, so it
  mostly covers calendar 2023. That is the temporal ambiguity the project is built around.
- **8-K items**: 2.02 = results of operations (earnings), 9.01 = exhibits attached, 5.02 =
  officer changes, 5.07 = shareholder votes, 7.01/8.01 = other disclosures.
- **8-K reportDate is an event date**, not a fiscal period. We store the matching 10-K's period end
  instead and keep the release day as `event_date`.
- **SHA-256**: same bytes give the same 64-character hash; one changed byte gives a completely
  different one; it cannot be reversed. Used for reproducibility now and exact-duplicate detection
  in Phase 2.
- **Rate limiting**: `wait = MIN_INTERVAL - (now - last_request_time)`; sleep only if positive. The
  gap is measured from the end of one request to the start of the next, so the real rate is always
  below the limit.

### Why these choices
- **Rules instead of a hand-picked list**: the selection is reproducible and explainable, and works
  for all three fiscal calendars without hard-coded dates.
- **HTML for 10-K/10-Q, TXT for 8-K, JSON for XBRL**: three genuine formats that EDGAR itself
  provides, instead of converting files ourselves.
- **Year-end releases only (9, not 36)**: they hold the full-year figures that can be compared with
  the 10-K, which is what contradiction analysis needs. Keeps the corpus small for a CPU laptop.
- **Do not commit raw files, commit the manifest**: lawful (every user downloads from the SEC
  directly), small, and verifiable via the hashes.
- **Raw bytes, not decoded text**: decoding could change characters and break the hash comparison.
- **`.part` then rename**: a crash never leaves a truncated file under the real name, which the
  cache would otherwise skip forever.

### Alternatives considered
- **EDGAR full-text search or bulk ZIP downloads**: far more data than we need, and bulk crawling
  conflicts with the SEC's no-crawling rule.
- **Third-party datasets (e.g. pre-scraped 10-K collections)**: less transparent provenance, and the
  exam asks us to acquire and prepare our own dataset.
- **Converting files to PDF to get a fourth format**: rejected; the corpus stays 100% original SEC
  files. PDF support is tested with a separate, labelled file.

### Limitations
- Only 3 companies x 3 years; partial quarterly coverage (Q1-Q2 FY2024).
- Company-facts JSON is a live API answer; its hash changes when the SEC adds facts.
- The fiscal-year convention is true for these companies, not universally.
- The `recent` list in the submissions JSON holds about 1,000 filings; enough for 2022-2024 here,
  but older filings would need the additional files the API links to.

### Likely examiner questions
1. **Is your dataset legally usable?** Yes. The SEC states its website information is public and may
   be copied or distributed without permission, asking for citation. We follow the fair-access
   policy (User-Agent, 5 of 10 allowed requests per second, no crawling). Because the pages do not
   address copyright in the companies' own text, we do not redistribute the raw filings, only URLs
   and hashes.
2. **How can I rebuild exactly your data?** Run `python -m scripts.download_edgar` and compare the
   SHA-256 values with `data/manifest.csv`. The 24 filings will match exactly; the 3 company-facts
   files may differ because the SEC updates them.
3. **Why did you pick these filings?** By three rules, not by hand. The 8-K rule uses item 2.02 and
   the year end, so it automatically finds the year-end release for each fiscal calendar.
4. **What is a "fiscal year" and why does it matter?** The company's own 12-month accounting year.
   Apple, Microsoft and NVIDIA end theirs in September, June and January, so "2023" means different
   periods for each. The system must normalise this before comparing numbers.
5. **What did you find surprising?** File size reflects markup, not content (Microsoft 10-K 10 MB vs
   Apple 1.6 MB); 8-K TXT files contain the whole submission, so the press release must be extracted;
   an 8-K's reportDate is the event date, not the reporting period.
