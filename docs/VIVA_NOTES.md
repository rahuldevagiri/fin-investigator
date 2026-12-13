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

---

## Phase 2: Document processing (`src/ingest/`, `src/storage/`, `scripts/build_index.py`)

### What it does, step by step
For every file, `scripts/build_index.py` runs:
1. **Hash** (SHA-256). If the hash is already in the database, skip the file. This is the exact
   duplicate check and what makes the pipeline incremental.
2. **Parse** into a `ParsedDocument` (sections with title, part, item, text):
   - HTML: BeautifulSoup + lxml. Remove scripts, styles and hidden (`display:none`) inline-XBRL
     metadata; turn tables into `cell | cell` rows; find `PART`/`Item` headings outside tables;
     drop page furniture (page numbers, "Table of Contents", running headers).
   - TXT (EDGAR submission): split the SGML container into `<DOCUMENT>`s, keep `EX-99.1` (the
     press release) and parse its HTML with the same code.
   - PDF: pypdf, one section per page (format support; no PDF filings in the corpus).
   - JSON (XBRL company facts): keep facts whose period lies in FY2022-FY2024 and write one
     readable "statement" section per key metric, so numbers are also searchable as text.
   - All text: Unicode NFKC normalisation plus a character map (curly quotes, dashes, minus).
3. **Chunk**: 512-token windows (bge-small tokenizer) with 64 tokens overlap, never across a section
   border. Each chunk keeps its exact character offsets for citations.
4. **Classify**: document type (majority vote of chunk predictions) and section type per chunk,
   both TF-IDF + Logistic Regression.
5. **Deduplicate**: MinHash signature (128 hashes over word 5-gram shingles), LSH with 16 bands x 8
   rows; a chunk with estimated Jaccard >= 0.8 to an earlier chunk of the same company is linked
   to it (`near_duplicate_of`) instead of being treated as new evidence.
6. **Extract**: spaCy entities + rule-based relations with the evidence sentence.
7. **Store**: one SQLite transaction per document (all or nothing).

### Key concepts
- **Jaccard similarity** J(A, B) = |A ∩ B| / |A ∪ B| of two shingle sets.
- **MinHash**: P[min h(A) = min h(B)] = J(A, B), because the smallest hash in A ∪ B is equally
  likely to belong to any element, and the minima are equal exactly when it lies in A ∩ B. The
  share of equal positions in two 128-number signatures estimates J (std. dev. sqrt(J(1-J)/128),
  about 0.04 at J = 0.5).
- **LSH banding**: P[candidate] = 1 - (1 - J^r)^b. With b = 16, r = 8: 0.06 at J = 0.5, 0.95 at
  J = 0.8, 0.9999 at J = 0.9; threshold about (1/b)^(1/r) = 0.71. Only candidates are compared, not
  all n(n-1)/2 pairs.
- **Universal hashing**: h(x) = (a·x + b) mod p with random a, b < p and p prime.
- **TF-IDF**: weight = (1 + log tf) x idf; rare, distinctive terms count most.
- **Weak labels**: training labels derived automatically (from the SEC item heading), not by a
  person, so they contain known noise.
- **Precision vs recall**: share of extracted items that are correct vs share of true items found.

### Why these choices
- **Section-aware chunking**: a chunk never mixes risk factors with MD&A, so its section label and
  its citation stay meaningful.
- **512 tokens / 64 overlap**: 512 is the embedding model's maximum; the overlap keeps a sentence
  that crosses a window border complete in at least one chunk.
- **MinHash + LSH instead of all pairs**: linear in the number of chunks, and it works
  incrementally (a new chunk is only compared with its LSH candidates).
- **Link duplicates, do not delete them**: the text stays citable in its own filing, but repeated
  boilerplate does not crowd the search results.
- **TF-IDF + LR for sections**: vocabulary-driven task, trains in seconds on a CPU, inspectable
  weights. The transformer component is the query-intent classifier (Phase 6).
- **Rules for relations**: no labelled relation data exists for this domain; rules are transparent,
  and every relation keeps its evidence sentence so it can be checked.
- **SQLite**: one file, no server, in the standard library; one transaction per document.

### Results (all in `results/`)
| Component | Result | Baseline / reference |
|---|---|---|
| Near-duplicates (Apple, all 106,953 pairs) | recall 97.7%, precision 95.7%, estimation error 0.0235 | theory: recall >= 94.7% at J = 0.8, error about 0.03 |
| Section classifier (newest filings) | accuracy 92.9%, macro-F1 0.86; novel chunks only 91.3% | majority class 26.8%, macro-F1 0.03 |
| Document-type classifier (leave-one-document-out) | 26/27 documents | majority class 9/27 |
| Relations (30 hand-checked) | precision 28/30 = 0.93 | — |
| Pipeline | 180 s full build (spaCy 85%), 3 s re-run | — |

### Alternatives considered
- Fixed-size chunks ignoring sections (simpler, but chunks mix topics); sentence-based chunks
  (uneven lengths).
- Exact pairwise Jaccard (quadratic); SimHash (cosine-based, a different similarity).
- A transformer section classifier (slower, no clear need given 93% accuracy).
- A trained relation extractor or an LLM for extraction (needs labelled data or is slow and
  harder to verify on CPU).
- PostgreSQL or a document store (a server for 27 documents is unnecessary).

### Limitations
- Weak labels: NVIDIA's financial statements sit under Item 15, so the classifier learned
  "exhibits = NVIDIA statements" (14 test errors).
- `cybersecurity` F1 = 0: Item 1C is a new section (SEC rule of 2023), so the training filings
  have almost no examples: concept drift.
- The doc-type error: Microsoft's Q1 10-Q classified as a 10-K (48.8% of votes) because it repeats
  the 10-K risk factors almost word for word.
- Relation rules were tuned on the same corpus the sample comes from: precision 0.93 is optimistic.
  Small-caps names come out mangled ("C ARLOS A. R ODRIGUEZ"). Both errors in the sample are spaCy
  NER errors ("Company" as an organisation, "Grant Notice" as a person).
- Recall of relation extraction was not measured (would need every true relation in a filing).
- spaCy dominates indexing time.

### Likely examiner questions
1. **Why does MinHash estimate Jaccard?** Over the union of both sets every element is equally
   likely to have the smallest hash. Both minima are equal exactly when that element is in the
   intersection, which has probability |A ∩ B| / |A ∪ B|. Averaging over 128 independent hash
   functions gives the estimate.
2. **How did you know your MinHash implementation was correct?** I compared it with exact Jaccard
   on all Apple pairs. The first version's error was 3x the theory, which revealed correlated hash
   functions; after switching to universal hashing modulo 2^31 - 1 it matched the theory.
3. **Why is the section classifier tested on the newest filings?** Filings repeat text every year.
   A random chunk split would put near-identical chunks in train and test and overstate accuracy.
   A time split simulates a new filing; I also report accuracy on test chunks with MinHash
   similarity < 0.5 to all training chunks (91.3%).
4. **Why is macro-F1 of the majority baseline 0.03 when accuracy is 27%?** Macro-F1 averages F1 over
   all 13 classes; the baseline gets F1 > 0 only for the one class it always predicts.
5. **Why keep the evidence sentence with every relation?** So every fact in an answer can be traced
   back to the text, checked by a person, and later checked by the verifier (Phase 8).
6. **Why are "revenue increased $8.3 billion" and "revenue was $8.3 billion" different relations?**
   The first is a change, the second a level. Mixing them would create false contradictions.
7. **What makes the pipeline incremental?** The SHA-256 lookup before parsing; and the LSH index is
   rebuilt from stored chunks, so new documents are deduplicated against everything indexed.
