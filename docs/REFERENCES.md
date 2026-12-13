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
- Python standard library `hashlib` (SHA-256), `csv`, `argparse`, `sqlite3`: https://docs.python.org/3.11/library/
- Beautiful Soup 4 (HTML parsing): https://www.crummy.com/software/BeautifulSoup/bs4/doc/
- lxml (parser used by Beautiful Soup): https://lxml.de/
- pypdf (PDF text extraction): https://pypdf.readthedocs.io/en/stable/
- Hugging Face Transformers tokenizers (`return_offsets_mapping`, fast tokenizers only): https://huggingface.co/docs/transformers/main_classes/tokenizer
- scikit-learn `TfidfVectorizer` (`sublinear_tf`): https://scikit-learn.org/stable/modules/generated/sklearn.feature_extraction.text.TfidfVectorizer.html
- scikit-learn `LogisticRegression` (`class_weight="balanced"`): https://scikit-learn.org/stable/modules/generated/sklearn.linear_model.LogisticRegression.html
- joblib (saving models): https://joblib.readthedocs.io/
- spaCy English pipelines, `en_core_web_sm` 3.8.0: https://spacy.io/models/en. NER training data
  OntoNotes 5 (https://catalog.ldc.upenn.edu/LDC2013T19), read from the installed model's `meta.json`.

## Models
- BAAI/bge-small-en-v1.5 (English embedding model, 384 dimensions, max. 512 tokens; its tokenizer
  is used for chunking): https://huggingface.co/BAAI/bge-small-en-v1.5

## Regulation
- U.S. SEC, *Cybersecurity Risk Management, Strategy, Governance, and Incident Disclosure*, final
  rule, Release 33-11216, 26 July 2023 (adds Form 10-K Item 1C): https://www.sec.gov/rules-regulations/2023/07/s7-09-22

## Papers and books (to verify)
**[Student]** The checker could not open these pages automatically. Open them yourself, check
author, title and year, then move each entry up and delete this note.
- A. Z. Broder, "On the resemblance and containment of documents", *Proc. Compression and
  Complexity of SEQUENCES 1997*, IEEE. DOI: https://doi.org/10.1109/SEQUEN.1997.666900 (MinHash)
- J. Leskovec, A. Rajaraman, J. D. Ullman, *Mining of Massive Datasets*, Chapter 3 "Finding Similar
  Items" (shingling, MinHash, LSH banding). Book site: http://www.mmds.org/ (the address gave a
  certificate error; look for the official Stanford copy)
- Compliance date of 10-K Item 1C (believed to be fiscal years ending on or after 15 December 2023):
  check Section II.I of https://www.sec.gov/files/rules/final/2023/33-11216.pdf

_Library and model pages checked on 2026-12-13._

## Software
- Ollama: https://ollama.com
- Qwen2.5 model family (local LLM): https://ollama.com/library/qwen2.5

_Libraries, models and papers are added in the phase where they are first used._
