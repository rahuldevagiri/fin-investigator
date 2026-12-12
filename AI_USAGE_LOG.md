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
