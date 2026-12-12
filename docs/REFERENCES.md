# References

Only resources actually used in this project. Each entry is checked before being added.

## Data
- U.S. SEC, *Accessing EDGAR Data* (fair-access policy, User-Agent requirement, 10 requests/second): https://www.sec.gov/os/accessing-edgar-data
- U.S. SEC, *EDGAR Application Programming Interfaces* (submissions and XBRL company-facts APIs; no API key; real-time updates): https://www.sec.gov/search-filings/edgar-application-programming-interfaces
- U.S. SEC, *Privacy and Security Policy* ("Website Dissemination": public information that may be copied or distributed; rate-limit enforcement): https://www.sec.gov/privacy
- The 24 filings used are listed with their exact URLs in `data/manifest.csv`.

_SEC pages checked on 2026-12-12._

## Python libraries used so far
- Requests (HTTP client): https://requests.readthedocs.io
- Python standard library `hashlib` (SHA-256), `csv`, `argparse`: https://docs.python.org/3.11/library/

## Software
- Ollama: https://ollama.com
- Qwen2.5 model family (local LLM): https://ollama.com/library/qwen2.5

_Libraries, models and papers are added in the phase where they are first used._
