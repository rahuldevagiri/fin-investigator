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

**Corrections made:** _(none yet / list)_
