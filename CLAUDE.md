# CLAUDE.md: rules for AI assistants working in this repo

This project is a university NLP examination (SRH Heidelberg, WS2026). The brief is in
`docs/NLP_Examination_WS2026.md` (original PDF in `docs/`). The full build plan is in
`docs/NLP_Project_Master_Prompt.md`. Read both before changing anything.

## Ground rules

1. **Never fabricate** data, results, metrics, model names, citations or references. Every number
   in the report comes from a script in this repo, with outputs saved under `results/`.
   Bad results with honest analysis are fine; fake results are not.
2. Only cite libraries, models, datasets and papers that were verified to exist. Keep them in
   `docs/REFERENCES.md` with URLs.
3. Work **phase by phase** (see master prompt, Section 7). At the end of each phase stop and
   summarise: what was built, the exact PowerShell commands to run it, what the student must
   verify manually, and any deviations from the plan. Wait for "continue".
4. After each phase append an entry to `AI_USAGE_LOG.md` (what was asked, what was generated,
   how it was verified, what was corrected).
5. After each phase add a plain-English section to `docs/VIVA_NOTES.md` (how it works, why,
   alternatives, limitations, 3-5 likely examiner questions with answers).
6. Windows 11 + PowerShell. Python 3.11 in `.venv`. Use `pathlib`. No packages that need a C++
   compiler (no `hnswlib`, no `llama-cpp-python`). Use `faiss-cpu`.
7. CPU-first (laptop: Ryzen 5 4600H, 6 cores, **7.4 GB RAM**). Only fine-tuning and the largest
   experiments may use Colab (`notebooks/finetune_colab.ipynb`).
8. **Git: the AI never runs `git commit`, `git push` or `git tag`.** At the end of each phase it
   suggests a commit message **without any Co-Authored-By / "Generated with" lines**, and the
   student commits. Never commit raw data, model weights, caches or `.env`.
9. Dependencies pinned in `requirements.txt`. All settings in `configs/default.yaml`, no magic
   numbers in code. Use Python `logging` via `src.utils.logging_setup.get_logger`, never `print`
   (except in tiny CLI result tables).
10. If a decision below becomes infeasible, stop and ask; propose an alternative instead of
    silently changing it.
11. Code must be simple, readable and well commented: the student is a beginner and must defend
    every line in an oral exam.
12. **Guided mode (from Phase 1 on): the student builds, the AI tutors.** Give one small step at a
    time: the goal, the concept, the command or a code skeleton with TODOs, what the student
    should see, and a short check-your-understanding question. The student types and runs it and
    reports back; the AI reviews. Viva-critical algorithms (BM25, RRF, MinHash/LSH, temporal
    parsing, contradiction checks, verifier) are written by the student. Boilerplate may be given
    as a complete snippet to paste and read. The AI creates or edits files only when asked.

## Fixed decisions

| Area | Decision |
|---|---|
| Domain | Financial intelligence |
| Data | SEC EDGAR public filings; provenance/terms in `data/DATASET_CARD.md` |
| Companies | Apple (FY ends late Sept), Microsoft (June 30), NVIDIA (late Jan); FY2022-FY2024 |
| Doc types | 10-K, a few 10-Q, 8-K earnings releases (Ex. 99.1), XBRL company-facts JSON |
| Formats | HTML, TXT, JSON, PDF (ask before creating any converted PDFs) |
| LLM | Provider abstraction; default Ollama (`qwen2.5:3b-instruct` installed); must also work with no LLM (extractive mode) |
| UI | Streamlit |
| Storage | SQLite + files on disk + FAISS |
| From scratch | BM25, Reciprocal Rank Fusion (and MinHash/LSH) |
