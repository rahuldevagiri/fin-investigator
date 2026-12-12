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
