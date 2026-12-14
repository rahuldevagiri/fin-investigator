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

---

## Phase 3: Retrieval (`src/retrieval/`)

### What it does
`Retriever.search(query, strategy)` in `search.py` offers five strategies:
- `bm25`: lexical; exact words and numbers
- `dense`: semantic; bge-small embeddings in FAISS
- `graph`: entity/relation graph
- `hybrid`: BM25 + dense with equal weights, fused by RRF (the "router off" baseline)
- `router`: the router chooses weights, adds the graph for relationship questions, filters by
  company, boosts the asked period, and records **why**

All indexes are built and updated incrementally by `scripts/build_index.py`. Only original chunks
are indexed (no near-duplicates): 1,770 chunks.

### BM25 (`bm25.py`), from scratch
score(D, Q) = Σ_q IDF(q) · tf·(k₁+1) / (tf + k₁·(1 − b + b·|D|/avgdl)),
IDF(q) = ln(1 + (N − n(q) + 0.5)/(n(q) + 0.5)), with k₁ = 1.5 and b = 0.75.

What each part does:
- **tf**: more mentions of a term mean more relevance.
- **k₁ (saturation)**: the tf part can never exceed k₁ + 1, so repeating a word does not win.
- **b and |D|/avgdl**: long chunks contain words by chance, so length is normalised.
- **IDF**: rare words identify a chunk better than common ones.
- **+0.5**: smoothing.
- **1 + … inside ln**: keeps IDF positive. The classic Robertson IDF turns negative for words in
  more than half of the documents. Lucene uses the same "1 +" form.

**Worked example (redo on paper).** Settings: k₁ = 1.5, b = 0.75, query "apple revenue".
Documents:
- D1 "apple revenue grew" (3 tokens)
- D2 "revenue revenue fell" (3 tokens)
- D3 "microsoft revenue rose in fiscal year" (6 tokens)

So N = 3 and avgdl = 4.

| Step | D1 | D2 | D3 |
|---|---|---|---|
| IDF(apple) = ln(1 + 2.5/1.5) = 0.981; IDF(revenue) = ln(1 + 0.5/3.5) = 0.134 | | | |
| K = k₁(1 − b + b·\|D\|/avgdl) | 1.219 | 1.219 | 2.063 |
| tf part apple | 2.5/2.219 = 1.127 | – | – |
| tf part revenue | 1.127 | 5/3.219 = 1.553 | 2.5/3.063 = 0.816 |
| score | 0.981·1.127 + 0.134·1.127 = **1.256** | 0.134·1.553 = **0.207** | 0.134·0.816 = **0.109** |

What the example shows:
- The rare word decides: D1 wins.
- Saturation: tf 2 gives 1.553, not 2 × 1.127.
- Length penalty: D3's single match counts less.

**Inverted index:** postings[term] = {document: tf}. A query only reads the postings of its own
terms.

**Incremental update:** only counts are stored (postings, lengths, total length). N, n(q) and avgdl
are computed at query time, so adding a chunk never rebuilds anything. This was tested: building in
two halves with save/load in between gives the same top-20 as building in one go.

**Tokens:** lowercase words, and numbers kept whole ("391,035"). No stemming and no stop-word list,
because IDF already makes very common words almost weightless.

### Dense retrieval (`dense.py`)
- **Model:** bge-small-en-v1.5 (384 dimensions, max 512 tokens). Vectors are L2-normalised, so the
  inner product equals the cosine similarity.
- **Indexes:**
  - FAISS `IndexFlatIP` is exact: it compares the query with every vector.
  - `IndexHNSWFlat` is approximate: a graph search that may miss a neighbour, but is much faster on
    large collections.
  - Both are wrapped in `IndexIDMap2`, so each result is a chunk_id.
- **Contextual header:** each chunk is embedded as "Apple Inc. 10-K FY2024 | Item 1A …" + text.
  Many chunks never name their company or section.
- **Query prefix:** bge recommends an instruction in front of short queries only, not in front of
  passages.
- **Cost (measured):** 357 s to embed 1,770 chunks on CPU; 2.7 MB index; about 40–80 ms per query
  after the model has loaded (about 11–20 s for the first query).

### Reciprocal Rank Fusion (`fusion.py`), from scratch
RRF(d) = Σ_r w_r / (k + rank_r(d)), with k = 60 and ranks counted from 1.

Why ranks and not scores: BM25 scores are unbounded (0 to about 25), while cosine similarities lie
between −1 and 1, so adding scores would let BM25 decide alone. k damps the top ranks: rank 1 gives
1/61 and rank 5 gives 1/65.

**Worked example.** BM25 ranks A, B, C; dense ranks B, D, A.

| Document | Calculation | RRF |
|---|---|---|
| A | 1/61 + 1/63 | 0.032266 |
| B | 1/62 + 1/61 | 0.032522 |
| C | 1/63 | 0.015873 |
| D | 1/62 | 0.016129 |

Result: **B, A, D, C**. B is first in neither list but high in both. With BM25 weighted 2, A just
wins: 0.048660 against 0.048651.

### Temporal parser (`temporal.py`)
- **Fiscal year ends** come from the config rules:
  - Apple: last Saturday of September
  - Microsoft: June 30
  - NVIDIA: last Sunday of January

  A fiscal year starts the day after the previous one ends, and is named after the calendar year in
  which it ends.
- **Quarters:**
  - Microsoft: calendar quarters.
  - Apple and NVIDIA: 13 weeks each. In a 53-week year the extra week goes to Q1 (Apple FY2023 Q1
    ended 2022-12-31).
- **Tested** against all 49 annual and quarterly periods of the three companies in the XBRL facts.
- **Query phrases:** FY2023 / FY23 / fiscal 2023, Q3 FY24, "third quarter of fiscal 2024",
  "calendar 2023", "from FY2022 to FY2024", "fiscal year ended September 30, 2023", "latest" / "last
  year", "last three years", "prior year".
- **Choices:**
  - A bare "2023" is read as the fiscal year.
  - "Latest" means the newest year in the corpus (FY2024), not today's date.
  - "Prior year" next to a quarter means the same quarter one year earlier.
  - Every interpretation is written to `notes`, so the UI can show it.

### Graph retrieval (`graph.py`)
- **Nodes** are normalised names: "Nuance Communications, Inc." becomes "nuance", and "Amy E. Hood"
  becomes "amy hood".
- **Edges** are the extracted relations (acquired, has_segment, holds_role).
- **Support** is the number of chunks a fact was extracted from. True facts repeat across filings;
  extraction errors are usually one-offs.
- **Search:**
  1. Find the query entities and the wanted relations (keywords).
  2. Traverse up to 2 hops.
  3. Rank chunks round-robin over the path's facts.

  Example: "CFO of the company that acquired Activision Blizzard" → hop 1: Microsoft acquired
  Activision; hop 2: Amy Hood is Microsoft's CFO.
- **Fallback:** chunks whose spaCy entities mention a query name.

### Router (`router.py`)
| Signal | Decision |
|---|---|
| Number, "quoted term", ticker, or a line item without explanatory words | exact: BM25 2, dense 1 |
| why / how / risks / impact | semantic: BM25 1, dense 2 |
| Relationship word + a known entity | graph added, weight 2 |
| Company named | filter to that company |
| Period found | ×1.5 boost for documents of that period |
| Comparison wording, several companies, or several periods with a metric | multi_hop (Phase 7) |

The BM25 query leaves out company and period words, because the filter and the boost already
handle them.

### Strategy comparison (`results/strategy_comparison.md`, `python -m experiments.compare_strategies`)
| Query | bm25 | dense | hybrid | router |
|---|---|---|---|---|
| Apple total net sales FY2023 | rank 1: an investor-contacts chunk ("Apple" repeated) | rank 2: the FY2023 sales table ($383,285) | rank 1: a 10-Q FY2024 chunk | **rank 1: the FY2023 sales table** (both retrievers rank it 2nd once company/period words are removed) |
| how much did Microsoft pay for Activision Blizzard | rank 1: Activision's senior notes (word match, wrong topic) | rank 1: the acquisition agreement | rank 1: acquisition agreement | rank 1: acquisition agreement |
| What risks does NVIDIA see from export controls to China? | export-control risk factors | export-control risk factors | same, merged | same, merged |

Lessons from the comparison:
- BM25 alone is fooled by frequent names.
- Dense alone cannot read exact numbers.
- Equal-weight hybrid can rank a chunk that is mediocre in both lists above one that is excellent
  in one list.
- The router's filters and weights fixed the first query. The third query is easy for every
  method.

This is an illustration only. The measured comparison on 60 verified queries comes in Phase 5/9.

### Alternatives considered
- `rank_bm25` (not allowed: from scratch was required).
- A cross-encoder re-ranker (more accurate, slower on CPU; possible in Phase 9).
- Score normalisation (min-max) instead of RRF (fragile across queries).
- A graph database such as Neo4j (a server for about 550 relations is unnecessary).
- An LLM router (slow, harder to explain); the trained intent classifier comes in Phase 6.

### Limitations
- BM25 has no synonyms ("game company" ≠ "Activision"). Dense also failed that paraphrase in an
  earlier test.
- Dense cannot match exact numbers; MiniLM would truncate 512-token chunks to 256 tokens.
- The graph only knows the relations that the step-2.8 rules extracted. "Tim Cook" and "Timothy D.
  Cook" are separate nodes, and relation direction is not checked.
- The router's keyword lists are hand-made. A question about a company outside the corpus ("AMD")
  is not yet recognised as unanswerable.
- The temporal parser does not handle "first half of 2024", "year to date" or "since 2022".

### Likely examiner questions
1. **Walk me through BM25. Why k₁ and b?** Use the worked example. k₁ saturates tf, b normalises
   length, IDF rewards rare terms. Explain why "1 +" keeps IDF positive.
2. **How is BM25 incremental?** Counts are stored, not scores. N, n(q) and avgdl are computed at
   query time. Tested by building in two halves.
3. **Why RRF and not adding scores?** The scales are incomparable. Ranks mean the same in every
   list. k damps the top ranks. Use the worked example.
4. **How do you handle "FY2023" for companies with different fiscal years?** Per-company calendar
   rules, tested against all 49 XBRL periods. Point out the 53-week Apple year.
5. **Why is the period a boost but the company a filter?** A FY2024 10-K also reports FY2023
   numbers, so filtering by period would drop valid evidence. A question about Apple never needs
   NVIDIA text.
6. **How does the router decide, and how do I see it?** Transparent rules. Every decision adds a
   reason that the UI shows.
7. **What does the 2-hop graph query show?** Combining two facts from different chunks: the
   acquisition, then the CFO.

---

## Phase 4: Streamlit app v1 and extractive answers (`app/app.py`, `src/reasoning/`)

### What it does
`streamlit run app/app.py` opens four tabs:

| Tab | What it shows |
|---|---|
| Ask | Router search, then an extractive answer: exact XBRL numbers (if the question names a metric) and the 5 best evidence sentences, each with its chunk citation. The router's reasons and the evidence chunks are shown below. |
| Compare retrievers | One question, several strategies: a table of which strategy found which chunk, then each strategy's top k |
| Upload | HTML / TXT / PDF / JSON files are saved to `data/uploads/` and indexed by the same incremental pipeline as the dataset |
| Corpus | The `document_summary` view: documents, chunks, near-duplicates, relations |

### Extractive answering
- **Numbers from XBRL** (`facts.py`):
  - The metric comes from the query words. The terminology map says that "net sales", "revenue"
    and "total revenue" are all `revenue`; "cost of revenue" is excluded.
  - Company and period come from the router, and the period's exact dates come from the temporal
    parser.
  - The lookup matches facts on those dates. Balance-sheet metrics (total assets, cash) are
    "as of" the period end.
- **Restatements:** the same period appears in several filings. If the values differ, both are
  shown: "as originally reported" and "latest filing: RESTATED". Example: NVIDIA FY2024 diluted EPS
  was 11.93 in the FY2024 10-K and 1.19 in later filings, after the 10-for-1 stock split. They are
  never merged silently. This is the first step towards contradiction handling (Phase 7).
- **Evidence sentences** (`extractive.py`):
  1. Split the retrieved chunks into sentences and table rows.
  2. Drop the pieces cut off at a chunk's start or end.
  3. Rank the sentences with our BM25 class, built on the fly over these few hundred sentences.
  4. Remove duplicates (chunks overlap) and show the top 5 with their citations.
- **Why extractive:** nothing is generated, so nothing can be hallucinated, and it works without
  Ollama. The price is that the user reads and combines the evidence. The LLM mode (Phase 7/8)
  writes a fluent answer from the same evidence, and the verifier checks it against this evidence.

### Uploads
- Exact duplicates are skipped (same SHA-256), and the reason is shown. Near-duplicate chunks are
  flagged by MinHash/LSH, as in the build.
- An uploaded file has no manifest row:
  - Its **form** is predicted by the TF-IDF classifier from Phase 2.
  - Its **company** is the configured company named most often in the text, if it is named at
    least `upload.min_company_mentions` (5) times. Otherwise the company is unknown.
- After an upload, the cached retriever is cleared, so the next question uses the new BM25, FAISS
  and graph data.

### Design choices
- **Streamlit:** fixed in CLAUDE.md. One Python file, no web front-end to write.
- **`st.cache_resource`:** the retriever (indexes plus the embedding model, about 10-15 s to load)
  is loaded once per app process, not on every click.
- **`st.html` for filing text:** markdown would read `$...$` as maths and could change the text.
  Evidence must be shown exactly as written.

### Limitations
- Short table captions such as "(In millions, except per share data)" can still rank in the top 5
  sentences, because BM25 favours short text.
- A sentence longer than the 64-token chunk overlap that crosses a chunk boundary is lost.
- The company guess for uploads uses only the first word of each company name. Mentions of a
  competitor can outnumber mentions of the filer.
- Fact lookup covers only the 8 key metrics loaded from the XBRL file, and only fiscal periods
  (not "calendar 2023").
- The app is for one user: there are no accounts and no concurrent uploads.

### Likely examiner questions
1. **What happens between typing a question and seeing the answer?** The router decides the
   weights, filter and boost. BM25 and dense (plus the graph, if relational) produce ranked lists.
   RRF fuses them, then the filter and boost are applied. Then XBRL lookup and sentence ranking.
2. **Why show both the XBRL number and the sentences?** The XBRL number is exact and structured but
   has no context. The sentences give context and come from different documents (8-K, 10-K). If
   they disagree, the user sees it instead of the system hiding it.
3. **Why does NVIDIA's EPS have two values?** The 10-for-1 stock split in 2024: later filings
   restate earlier per-share numbers. Both are correct for their filing. A system must say which
   one it uses.
4. **Why were sentence fragments ranked first, and how did you fix it?** BM25 length
   normalisation favours short text, and chunk boundaries create short fragments. The fix drops
   the cut pieces; the overlap keeps the full sentence in the neighbouring chunk.
5. **What happens if I upload the same filing twice, or under a new name?** It is skipped: the
   SHA-256 of the content is the same, whatever the file is called.

---

## Phase 5: Evaluation set and retrieval metrics (`eval/`)

### The evaluation set
There are 60 queries, all verified by me against the SEC sources:

| Category | Number | Example |
|---|---|---|
| exact | 10 | Apple total net sales FY2023 ($383,285M) |
| semantic | 10 | Why did Apple's Services revenue increase in FY2024? |
| temporal | 10 | Microsoft revenue for the quarter ended Dec 31, 2023 (= Q2 FY2024) |
| relational | 8 | CFO of the company that acquired Activision Blizzard |
| multi_hop | 12 | Did Apple's R&D grow faster than revenue FY2022 to FY2023? (evidence from 2+ documents) |
| contradiction | 5 | Activision price: $68.7B announced vs $75.4B at completion |
| unanswerable | 5 | Tesla's net income (Tesla is only mentioned as a competitor) |

Each entry has: the query, a reference answer, evidence (document, section, exact snippet), the
number of documents needed, an XBRL cross-check of every number, and my verification record.

**How it is built:** `eval/queries_draft.yaml` is edited by hand. `python -m eval.build_queries`
checks it and writes `eval/queries.jsonl` and the checklist. The build stops if any check fails:
- a snippet is not found
- a number differs from XBRL
- a multi-hop query has fewer than 2 documents
- an id is duplicated

### Relevance (how we decide that a retrieved chunk is "right")
- **Not by chunk id:** chunk ids change when the chunk size changes (Phase 9 grid). Instead,
  relevance uses positions in the document text. Each snippet has its occurrences (document, start,
  end). A chunk is relevant if it covers at least 50% of the snippet's characters at one occurrence.
- **The same fact in another table:** a table-row snippet also matches every row in the same
  company's filings with the same line-item label and the same value. Example: "Total net sales |
  $383,285 | (3)%" in MD&A states the same fact as "Total net sales | 383,285 | 394,328" in Item 8.
  This rule was added after the first run showed a correct result scored as wrong (see
  AI_USAGE_LOG). It is applied to every table row automatically.

### Metrics (`eval/metrics.py`)
- **Recall@k:** the share of the query's evidence items covered by the top k chunks. A two-item
  multi-hop question needs both items for 1.0.
- **MRR:** 1 / the rank of the first relevant chunk. It measures how quickly the user sees
  something useful.
- **nDCG@10:** each chunk gains 1 if it covers an evidence item that no higher chunk has covered
  yet (a duplicate earns nothing), discounted by 1/log2(rank+1). It is divided by the best possible
  score.

**Worked example (redo on paper).** Two evidence items, covered by the chunks at ranks 1 and 3:

| Metric | Calculation | Result |
|---|---|---|
| Recall@5 | both items in the top 5 | 1.0 |
| MRR | first relevant chunk at rank 1 | 1.0 |
| DCG | 1/log2(2) + 1/log2(4) = 1 + 0.5 | 1.5 |
| Ideal DCG | 1 + 1/log2(3) = 1 + 0.631 | 1.631 |
| nDCG@10 | 1.5 / 1.631 | **0.92** |

### First results (55 answerable queries, `results/retrieval_summary.csv`)
| strategy | R@1 | R@5 | R@10 | R@20 | MRR | nDCG@10 | p50 ms |
|---|---|---|---|---|---|---|---|
| bm25 | 0.14 | 0.37 | 0.51 | 0.57 | 0.27 | 0.31 | 6 |
| dense | 0.16 | 0.44 | 0.56 | 0.74 | 0.31 | 0.34 | 51 |
| graph | 0.05 | 0.09 | 0.11 | 0.13 | 0.07 | 0.08 | 1 |
| hybrid (router off) | 0.18 | 0.51 | **0.66** | **0.77** | 0.34 | 0.38 | 58 |
| router | **0.27** | **0.56** | 0.62 | 0.75 | **0.43** | **0.45** | 52 |

What the table shows:
- **The router is best at the top of the list** (R@1, MRR, nDCG), which is what the user sees. The
  company filter and the period boost push the right filing up.
- **Fixed hybrid is better deeper down** (R@10, R@20) and on temporal questions. The company filter
  removes candidates, and the router has no recall advantage beyond the top 5.
- **Dense beats BM25 here,** unlike on the "391,035" example in Phase 3. Most queries are worded
  in natural language, not as exact numbers.
- **Graph alone is weak:** it only helps relationship questions (R@5 0.62 there).
- **Multi-hop recall is about 0.2 for every strategy.** One retrieval pass rarely finds all the
  evidence for a question that needs two or three documents. This is the measured motivation for
  decomposition (Phase 7).

Caveats:
- 55 queries is a small sample: one query changes R@5 by about 0.02.
- The router's rules were written while looking at queries similar to two eval queries.
- The full comparison with baselines and ablations comes in Phase 9.

### Limitations
- One reference answer per query, which the AI drafted and I verified. A second annotator would
  give inter-annotator agreement.
- Relevance counts only the listed evidence (plus equivalent table rows). Another passage that also
  answers the question counts as wrong, so the metrics are a lower bound.
- The 50% overlap threshold is a choice (config `eval.min_snippet_overlap`).
- There is no separate dev set yet; it is needed before any tuning.

### Likely examiner questions
1. **Why not define relevance by chunk id?** Chunk ids change when the chunk size changes, so the
   chunk-size experiment would need new labels. Document positions do not change.
2. **How do you know the reference answers are right?** Three checks: every snippet is found
   automatically, every number is cross-checked against XBRL, and I verified every entry against
   the SEC source.
3. **You changed the relevance rule after seeing results. Isn't that cheating?** The first rule
   scored a correct answer (the same number in a different table) as wrong. The fix is a general
   rule applied to all table rows, not a per-query choice. Both results are reported.
4. **Why is multi-hop recall so low?** A single query embedding or keyword set cannot point to two
   different filings at once. Decomposition retrieves per sub-question.
5. **Why does hybrid beat the router at k = 20?** The company filter shrinks the candidate list,
   and the period boost reorders the top. This helps precision at the top, not depth.
6. **Why the unanswerable and trap queries?** To test whether the system abstains or notices
   different periods and scopes, instead of always giving an answer (Phases 7 and 8).

## Phase 6: Transformer NLU (`src/nlu/`), ML router, NLI and the dev set

### What it does
1. **Intent classifier:** labels each question as `exact`, `semantic`, `temporal`, `relational`,
   `multi_hop` or `unanswerable`. The router uses the label to pick the retrieval weights
   (strategy `router_ml`).
2. **Scope rule:** decides `unanswerable` with two rules instead of the classifier (option B).
3. **NLI model:** says whether an evidence sentence supports (entailment), contradicts or does not
   decide (neutral) a claim. It will be used by the contradiction checks (Phase 7) and the verifier
   (Phase 8).
4. **Dev set:** 16 extra queries for tuning, so the 60 eval queries are only used for final
   numbers.

### Training data (`intent_data.py`)
- There is no labelled intent data for SEC questions, so questions are **generated from templates**
  (for example "What was {company}'s {metric} in {year}?"), with companies, metrics and years filled
  in. 1,006 were generated.
- **Template-level split:** 18 whole templates (3 per label) are held out for the test set. If the
  same template appeared in train and test, the test would only measure memorising the template.
- **Overlap filter (`overlap.py`):** a generated question is dropped if its bge-small cosine to
  any eval query is above 0.85, so the classifier cannot learn the eval questions in advance. 223
  were dropped. Final split: 498 train, 88 validation, 197 test.
- **Side effect:** 65 of the dropped questions were `exact`, because the eval set contains the most
  typical exact wording. This is why `exact` is the weakest label (below).

### Two classifiers
- **Baseline: TF-IDF + logistic regression** (`intent_baseline.py`). Word 1-2-grams, C chosen on the
  validation set. Fast and explainable: the top features per label are saved.
- **DistilBERT, fine-tuned** (`intent_finetune.py`). A pretrained encoder (67.0 M parameters,
  counted) with a classification layer on the [CLS] position. Trained 6 epochs on a Colab T4 GPU;
  the best epoch (2) was kept by validation macro-F1.

**Why an encoder-only model?** Classification needs one label for the whole question. An encoder
reads the whole question in both directions at once and gives one vector per question. A decoder
(GPT-style) is built to generate text, which we do not need here, and it is larger and slower.
DistilBERT is a smaller, distilled version of BERT, so it runs on the laptop CPU at about 38 ms per
question.

### Scope rule vs classifier (option B) (`scope.py`)
- A question is out of scope if it asks about a fiscal year after 2024 (the last year in the
  corpus), or if it asks about something owned by a company that is not in the corpus (spaCy finds
  the owner: "Tesla's ..." or "... of Amazon").
- **Why a rule here?** `unanswerable` is not a style of question but a fact about the corpus. A
  classifier only sees the words; the rule checks the question against what we actually have.
- **Measured:** precision 1.0 on both test sets (it never flags a good question); recall 0.65 on
  held-out templates and 0.8 on eval. It misses questions about undisclosed details ("employees in
  Germany"), which the verifier must catch later.
- With option B the classifier is trained on the other 5 labels only.

### Results (macro-F1, `results/intent_comparison.csv`)
| Model | Labels | Held-out templates | Eval queries |
|---|---|---|---|
| TF-IDF + LR | 6 | 0.725 | 0.626 |
| TF-IDF + LR | 5 + rule | 0.676 | 0.642 |
| DistilBERT | 6 | 0.753 | 0.627 |
| **DistilBERT** | **5 + rule** | **0.777** | **0.681** |

- **Macro-F1** = the average F1 over the labels, so a small label counts as much as a large one.
  Accuracy would hide a weak label.
- All scores drop on the eval queries: real questions are worded differently from templates.
- `exact` is the weak point: 1 of 10 eval exact questions right; 8 are predicted `temporal`.
  Cause: the overlap filter (above). It is not very harmful, because the temporal route still
  keeps the year filter.
- Validation macro-F1 reached 1.0 at epoch 2: the validation set uses the same templates as
  training, so it overestimates. That is why the separate held-out templates exist.

### The ML router (`router_ml`)
- The DistilBERT label picks the retrieval weights from `router.ml_intent_weights` in the config.
  The company filter, the period boost and the BM25 query stay rule-based.
- Eval set (`results/retrieval_summary.csv`):

| strategy | R@1 | R@5 | R@10 | R@20 | MRR | nDCG@10 | p50 ms |
|---|---|---|---|---|---|---|---|
| router (rules) | **0.273** | 0.564 | 0.621 | 0.748 | **0.434** | 0.451 | 40.7 |
| router_ml | 0.236 | **0.588** | **0.709** | **0.815** | 0.420 | **0.460** | 93.6 |

- **R@10 vs MRR:** `router_ml` finds more of the evidence in the top 10 and 20 (recall), but the
  first correct chunk is slightly lower on average (MRR). For a verifier that reads the top 10,
  recall matters more; for a user reading the first result, MRR matters more. The differences are
  small for 55 queries and are tested for significance in Phase 9.
- Cost: about 50 ms more per query (the classifier).

### NLI (`nli.py`)
- **Model:** `cross-encoder/nli-deberta-v3-small` (141.9 M parameters, counted), trained on SNLI
  and MultiNLI. The label order is read from the model's config.
- **Cross-encoder vs bi-encoder:** a bi-encoder (like our bge-small for search) encodes the two
  texts separately and compares two vectors; fast, because the vectors can be stored. A
  cross-encoder reads both texts together, so attention can compare words directly ("fell" vs
  "grew"). That is much more accurate for entailment, but it needs one model run per pair. That is
  fine for checking about 10 evidence sentences, and far too slow for searching all 1,941 chunks for every query.
- **Source context:** filings say "we" or "the Company", not "Apple". Without context the model
  correctly says "neutral" to "Apple's net sales fell". So `with_context` puts the source in front:
  "Apple Inc., annual report for fiscal 2023: Total net sales decreased ...".
- **Sanity pairs (8, hand-written, `results/nli_sanity.json`):** 2/8 as expected without context,
  6/8 with it. The 2 remaining errors: a claim about iPhone sales judged a contradiction instead of
  neutral, and a claim with the total ($383.3 billion) when the sentence gives only the change.
  The model does not do arithmetic, which is why the verifier also checks numbers directly
  (Phase 8).

### Size vs accuracy
- Small models were chosen on purpose: 7.4 GB RAM and no GPU on the laptop. DistilBERT (67.0 M) and
  DeBERTa-v3-small (141.9 M) both run on the CPU. A larger model (BERT-large, DeBERTa-large) would
  probably be more accurate, but would be slower for every query and would need more memory.
- The trade-off is measured, not assumed: 38 ms per question for intent, and the router's extra
  latency is in the table above.

### Dev set
- 16 queries (exact 3, semantic 3, temporal 3, relational 2, multi-hop 3, contradiction 1,
  unanswerable 1), same format and checks as the eval set, verified by me.
- **Kept apart from eval by facts:** no shared id or evidence snippet. A similarity limit of 0.95
  only catches near-copies; 0.85 rejected 11 of 16 queries that ask different facts with the same
  sentence pattern (see AI_USAGE_LOG).

### Limitations
- The templates and the eval queries have the same author (the AI), so they may share a style.
- Only 55 eval queries for intent; one question changes a label's F1 a lot.
- The scope rule was adjusted after a false alarm on an eval query, so its eval numbers are
  optimistic.
- The NLI check is 8 pairs: a sanity check, not an evaluation. The real test is the Phase 8
  verifier set.

### Likely examiner questions
1. **Why fine-tune DistilBERT instead of using an LLM to classify?** An LLM call takes seconds on
   this laptop; DistilBERT takes 38 ms and gives a probability. It is also a measured comparison
   against a TF-IDF baseline, which the brief asks for.
2. **Your validation score is 1.0. Is the model perfect?** No. Validation uses the same templates as
   training. The held-out templates (0.777) and the real eval queries (0.681) are the honest numbers.
3. **Why decide `unanswerable` with a rule?** Whether a question can be answered depends on the
   corpus, not on the wording. The rule checks the corpus years and companies; it never raised a
   false alarm in either test set.
4. **Why a cross-encoder for NLI but a bi-encoder for search?** Search must compare one query with
   1,941 stored chunk vectors, so the texts are encoded separately. NLI compares a few pairs and needs
   word-to-word attention between them.
5. **`router_ml` has better R@10 but worse MRR. Which is better?** It depends on the reader: the
   verifier reads the top 10, so recall matters there. Both are reported, and Phase 9 tests whether
   the difference is significant.
6. **Why a separate dev set?** If settings are tuned on the eval set, the eval numbers are no longer
   a fair test. The dev set asks different facts, so tuning on it does not leak eval answers.

## Phase 7: Multi-step reasoning and contradictions (`src/reasoning/`)

### What it does
For one question the system now:
1. **Decomposes** it into sub-questions (`decompose.py`).
2. **Answers each sub-question** with an exact XBRL lookup plus its own retrieval, and does all
   arithmetic in Python (`multistep.py`).
3. **Turns numbers into structured claims** (`claims.py`).
4. **Checks the claims against each other** and explains every disagreement
   (`contradictions.py`).
5. **Writes a five-section report** (`report.py`), shown in the app's Investigate tab.

### 1. Decomposition (`decompose.py`)
- Rule-based: companies x metrics x periods. "Did Apple's R&D grow faster than its revenue from
  fiscal 2022 to fiscal 2023?" becomes 4 sub-questions (2 metrics x 2 years).
- **Operations** come from cue words in the config: compare ("which", "higher"), change ("grow",
  "decline"), ratio ("as a percentage of"), sum ("combined"). "First two quarters" expands to Q1, Q2.
- **Segment check:** "Data Center revenue" is a part of NVIDIA, not its total revenue, so it is not
  looked up as total revenue.
- **Why rules, not an LLM?** Our questions have a fixed shape (company, metric, period), the rules
  are fast, deterministic and explainable, and every plan can be checked by hand (15 of 15 judged
  correct). An LLM decomposition with a rule fallback is planned with the LLM in Phase 8.

### 2. Multi-step execution (`multistep.py`)
- Each sub-question gets an exact number from the XBRL facts and passages from its own short query
  ("Apple Inc. R&D FY2023").
- **Arithmetic in Python, never in the language model:** a model can produce a plausible but wrong
  number; Python cannot. Every calculation is written out in the trace.
- **Ratios change in percentage points:** a margin going from 12.4% to 12.0% is -0.4 pp. A "growth
  rate of a percentage" (-3.2%) would be misleading.
- **Restated numbers:** the latest filing's value is used, so all numbers in a comparison share one
  basis (NVIDIA EPS after the 10-for-1 split), and the restatement is reported.
- **Ablation, single-pass vs multi-step** (12 eval multi-hop questions, same k; the sub-question
  lists are merged round-robin):

  | metric | single-pass | multi-step |
  |---|---|---|
  | Recall@5 | 0.208 | 0.375 |
  | Recall@20 | 0.347 | 0.611 |
  | all evidence found @20 | 0.167 | 0.583 |
  | MRR | 0.151 | 0.284 |
  | time per question | 67 ms | 174 ms |

  One query for "Apple R&D and revenue in 2022 and 2023" finds passages for some parts only; a
  query per part finds each part. The price is about 2.6x the time. On the 3 dev questions the
  result is mixed (MRR better, all-found@5 worse), and I report that too.

### 3. Structured claims (`claims.py`)
A claim is: entity, metric, period, value, unit, scope, kind, precision, source. Three sources:
- **XBRL facts:** one claim per filing that reports the number, so a restatement becomes two
  claims with different filing dates.
- **Text sentences** from the Phase 2 relations. The period is read from the claim's own line, else
  a full period in the 2 lines above, else the document's period. The scope comes from a known
  segment name on the line or in the first heading above; GAAP/non-GAAP from the line itself;
  "outlook" for forecasts.
- **10-K segment tables** (Microsoft): the year comes from the header column, values only if
  "(In millions)" is stated.
- **precision** is the place value of the last written digit: "$64.7 billion" has precision 0.1
  billion. The rounding check needs it.
- **kind "effect"**: "an increase in operating income of $135 million" is an amount that affected
  operating income, not operating income itself. These are kept apart.
- Measured on a random sample of 30: 24 correct; tables 7 of 7, text 17 of 23. Text errors come
  from the Phase 2 extraction (a nearby amount taken as the metric).

### 4. Contradiction checks (`contradictions.py`)
Two numbers that disagree are explained by the **first** check that applies, in this order:

| order | check | example |
|---|---|---|
| 1 | period | FY2023 vs FY2024; also 53- vs 52-week years |
| 2 | entity | $105,362M is Intelligent Cloud, not Microsoft |
| 3 | scope | NVIDIA EPS $11.93 GAAP vs $12.96 non-GAAP |
| 4 | terminology | "total net sales" = revenue (handled by the terminology map, a note only) |
| 5 | units / rounding | $383.3 billion = $383,285 million within rounding |
| 6 | restatement | NVIDIA EPS FY2024: $11.93 (Feb 2024), $1.19 after the split (Feb 2025) |
| 7 | genuine | nothing explains it: check both sources |

- **Why this order?** The cheap, common explanations come first, and a difference only counts as
  "the same number" once period, entity and scope match. The first version compared values first,
  and $105.4 billion "matched" the Intelligent Cloud segment.
- **Equal within rounding, not within a percentage.** Microsoft recast its FY2022 Intelligent Cloud
  revenue from $75,251M to $74,965M (0.4%). A 0.5% tolerance hid that restatement, so only half the
  precision of the more rounded number counts as equal.
- **Restatement = two official numbers** (XBRL or 10-K table) for the same period from different
  filing dates.
- **Sentences without numbers:** NLI both ways round (a small model is not symmetric), then a date
  check. For Activision Blizzard, NLI says "contradiction" (p = 0.99) for $68.7 billion vs $75.4
  billion, but the sentences name different dates (January 2022 agreement, October 2023
  completion), so it is a period difference.
- **Corpus scan** (3 companies x key metrics x FY2022-24): 141 consistent, 60 entity, 13
  restatement, 10 scope, 3 genuine. All 3 genuine pairs are extraction errors. So with this data
  "genuine" mostly means "one claim was read wrongly", and the report says so.

### 5. The report (`report.py`)
| section | content |
|---|---|
| Supported facts | quoted numbers, each with filing and accession |
| Conflicting evidence | disagreeing claims with their label and explanation |
| Inferences | our own calculations (growth, ratio, ranking): not stated in any filing |
| Missing information | numbers the corpus does not give; text-only steps |
| Uncertainty | restated values, unequal period lengths, rounding, likely extraction errors |

If the question states a number ("Was Microsoft's revenue $105.4 billion in fiscal 2024?") the
report answers yes or no and says what the number really is.

### Limitations
- The decomposition rules, the claim fixes and the contradiction checks were developed while seeing
  the eval questions; the 3 dev multi-hop questions and the corpus scan are the fairer checks.
- Segment tables are only read for Microsoft.
- "Compare" always ranks the highest first, also for "which was lower".
- Questions without a known metric are answered with passages only.
- The claims sample labels were corrected by the AI and accepted by me (see AI_USAGE_LOG).

### Likely examiner questions
1. **Why not let the LLM do the maths?** Language models predict text and can write a plausible
   wrong number. Python computes exactly, and the trace shows every step.
2. **How do you know at least 2 documents contributed?** The result lists every source (filing and
   accession, or chunk), and the multi-hop answers use several (for example the FY2022 and FY2023
   10-Ks for the R&D question).
3. **NVIDIA's EPS is $11.93 in one filing and $1.19 in another. Is that a contradiction?** No, a
   restatement: the 10-for-1 stock split in 2024. Both claims are official and from different
   filing dates, which is how the check recognises it.
4. **Why does the period check come before the value comparison?** An 8-K quarter number can equal a
   number from another year by chance; equal values only mean "the same fact" once period, entity
   and scope match.
5. **Why keep "Inferences" apart from "Supported facts"?** A fact is quoted and can be checked in the
   filing; an inference is our calculation. Mixing them would make a computed +14.0% look like a
   number the company reported.
6. **Your multi-step retrieval is 2.6x slower. Is it worth it?** For multi-hop questions, yes:
   all-evidence-found@20 rises from 0.167 to 0.583. Single-pass questions still use one search.

## Phase 8: LLM answers and self-verification (`src/llm/`, `src/verification/`)

### What it does
1. **Generation** (`src/llm/generate.py`): the evidence from Phases 3-7 is numbered ([1] XBRL
   number, [2] Python calculation, [3] passage, ...) and given to a small local model
   (`qwen2.5:3b-instruct` through Ollama). The prompt says: use only this evidence, cite every
   sentence with [n], copy numbers exactly, never compute, otherwise answer "INSUFFICIENT EVIDENCE".
2. **Verification** (`src/verification/verifier.py`): the answer is split into claims and every
   claim is checked. Only checked claims are shown.
3. **Decision:** accept, or retry with more evidence (k=10 router, then k=10 hybrid), then show the
   best attempt as partly verified, or abstain.

### The provider layer (`src/llm/providers.py`)
- One function, `get_provider()`, returns Ollama, any OpenAI-compatible server (settings in `.env`)
  or nothing. With nothing (or Ollama not running) the system answers in extractive mode: quoted
  evidence, same citations, no generated text.
- **Why a small local model?** Runs on the laptop (7.4 GB RAM), free, private, reproducible
  (temperature 0, fixed seed). The price: it rarely cites in multi-step answers and sometimes takes a
  number from the wrong row, which is exactly why the verifier exists.
- **Speed:** about 53 tokens per second to write; most of the ~14 s per answer is reading the prompt
  (about 2,100 tokens).
- **Evidence order:** numbers last in the prompt cited better on 6 dev questions (0.67 vs 0.50) and
  were always grounded (1.00 vs 0.92), so that order is in the config.

### The checks per claim
1. **Split into claims:** one sentence = one claim. Lead-ins ("To determine ...", sentences ending
   in ":") and pieces under 3 words state nothing and are skipped.
2. **Citation check:** every [n] must exist, and a passage's chunk must exist in the database. A claim
   with no citation is checked against all evidence; if supported it is shown as "supported,
   citation added by the verifier".
3. **Numeric check:** every number in the claim must appear in the cited evidence or the XBRL facts,
   compared as values ($383.3 billion = 383,285 million) within 0.5%. Years and the day of a date
   ("December 31") are not claimed numbers.
   - **Row check:** a number from a table only counts if its line shares a word with the claim.
     Without it, "operating expenses were $7,280 million" passed, because $7,280 million is in the
     evidence, but in the row "Cash and cash equivalents".
   - **XBRL fact check:** if a claim names one company, one metric, one fiscal period and an amount,
     the amount must equal the reported XBRL value. A table row holds several years, so the number
     check alone cannot catch a wrong year.
4. **NLI check:** the same DeBERTa NLI model as in Phase 6 reads (evidence sentence, claim) pairs.
   Entailment of 0.5 or more from at least one premise is needed. Only the 12 premises that share
   most words with the claim are read (otherwise one question took minutes). Calculations are
   written as sentences first ("Apple is higher than Microsoft"), because the model cannot read
   "ranked: A x, B y".
   - **Contradiction** (0.5 or more) only counts from premises about the same companies: a sentence
     about Microsoft does not contradict a claim about Apple.
5. **Verdict:** contradicted, supported, supported (uncited) or unsupported.
6. **Coverage:** every sub-question of the plan must be answered by a supported claim (e.g. both
   years of a change question).

### The decision
- **Accept:** every claim supported and every sub-question covered.
- **Retry:** otherwise, up to 2 times, with more evidence and another retriever.
- **Partial:** at least half the claims supported: only those are shown, with a warning.
- **Abstain:** "Insufficient evidence: the answer could not be verified against the sources."
- **Why not ask the LLM "is your answer correct?"** The same model that made the mistake would judge
  it, and its judgement cannot be explained. Our checks are separate (numbers, a different model,
  the database), and every rejection has a reason that can be shown.

### Evaluating the verifier on its own
- **Test set** (`eval/build_verifier_pairs.py`): for each answerable question, one true claim from
  its verified reference answer, plus broken copies: wrong number (x1.15), wrong period (year -1),
  wrong company, or a true sentence from another question (unsupported). The labels are known by
  construction. Each pair uses the question's gold chunks as evidence. Dev: 45 pairs (for tuning);
  eval: 164 pairs (final numbers). I checked 20 random eval labels by hand: 20 of 20 correct.
- **Positive class = unsupported**, because the verifier's job is to catch bad claims.
- **Results on the 164 eval pairs:** precision 0.946, recall 0.972, F1 0.959. Recall per type: wrong
  number 1.0, wrong company 1.0, unsupported 1.0, wrong period 0.875. 6 of 55 true claims (10.9%) were
  wrongly rejected.
- **Abstention:** the full pipeline abstained on all 5 unanswerable eval questions and answered all
  5 answerable controls (10 of 10).

### Three cases where it retried or abstained (dev)
1. **NVIDIA operating expenses FY2022 to FY2024:** attempt 1 said "INSUFFICIENT EVIDENCE"; later
   attempts gave numbers from the wrong rows. Partly verified after 2 retries.
2. **NVIDIA net income FY2022-FY2024:** "developed significantly" was unsupported and FY2023 was not
   covered. Partly verified after 2 retries.
3. **Intelligent Cloud revenue FY2027:** the model said INSUFFICIENT EVIDENCE every time. Abstained.

### Limitations
- **Wrong year column in the right row** is missed when there is no XBRL fact (an operating-expense
  answer said $11,132 million for FY2024, the FY2023 figure).
- **Lists and tables of names** (executives, auditors) are poorly read by NLI: 4 of the 6 wrongly
  rejected true claims.
- **Retries rarely help** with a 3B model: the problem is usually the model's wording or missing
  citations, not missing evidence.
- **The test set is built from our own claims.** Real LLM errors are often subtler than "x 1.15"
  (a number from the wrong row), so 0.959 is probably optimistic for real answers.
- The rules (row check, XBRL check, company rule) were tuned on dev; the eval pairs were run twice
  (the second time after the row check), with the same scores.
- It is slow on the CPU: 10 s to 80 s per question, mostly the LLM and the retries.

### Likely examiner questions
1. **Why is "unsupported" the positive class, and why does recall matter most?** The verifier is a
   safety net: a missed bad claim reaches the user as a "verified" fact, while a wrongly rejected
   good claim only makes the answer shorter. So recall on bad claims is the priority; precision
   tells how often good content is thrown away.
2. **The number was in the evidence and NLI said entailed. How could the answer still be wrong?**
   The number came from another row (cash, not operating expenses). NLI reads meaning, not which
   cell a number is in, and the plain number check only asks "is it somewhere". The row check ties
   the number to its line; the XBRL check ties it to the year.
3. **How do you know your labels are right?** They are set when the pair is made (we changed the
   number, so it is wrong). Errors can still enter if a changed claim happens to be true; I checked
   20 random pairs (20 correct), and 3 suspect pairs outside the sample are listed as possible errors.
4. **Why does the verifier not just ask the LLM?** The model that made the error would judge it; it
   is slow; and it gives no checkable reason. Our checks use exact numbers, a separate NLI model and
   the database.
5. **What happens without an LLM?** Extractive mode: the same numbered evidence is shown as quotes,
   so nothing is generated and every number is copied from a source.
