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

- Sentence Transformers (embedding models): https://www.sbert.net/
- FAISS (`IndexFlatIP` exact inner product, `IndexHNSWFlat` HNSW graph): https://github.com/facebookresearch/faiss/wiki/Faiss-indexes

## Models
- BAAI/bge-small-en-v1.5 (English embedding model, 384 dimensions, max. 512 tokens; its tokenizer
  is used for chunking; query instruction "Represent this sentence for searching relevant
  passages:" recommended for short queries, not for passages): https://huggingface.co/BAAI/bge-small-en-v1.5
- sentence-transformers/all-MiniLM-L6-v2 (384 dimensions; input longer than 256 word pieces is
  truncated): https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2
- distilbert-base-uncased (6-layer encoder, base of the fine-tuned intent classifier; config
  confirmed by loading it): https://huggingface.co/distilbert-base-uncased
- cross-encoder/nli-deberta-v3-small (NLI cross-encoder based on microsoft/deberta-v3-small,
  trained on SNLI and MultiNLI; outputs contradiction / entailment / neutral, in that order, as on
  the card and in the model's `id2label`; card reports 91.65 accuracy on SNLI-test and 87.55 on
  MNLI mismatched; Apache-2.0; the card cites no paper): https://huggingface.co/cross-encoder/nli-deberta-v3-small
- Base model of the above: https://huggingface.co/microsoft/deberta-v3-small
- NLI training data named on the card: SNLI https://nlp.stanford.edu/projects/snli/ and MultiNLI
  https://cims.nyu.edu/~sbowman/multinli/

## Retrieval methods
- S. Robertson, H. Zaragoza, "The Probabilistic Relevance Framework: BM25 and Beyond",
  *Foundations and Trends in Information Retrieval*, 2009 (BM25): https://doi.org/10.1561/1500000019
  _(the publisher's landing page shows "Vol. 4 No. 1-2, pp. 1-174", which looks inconsistent with
  other listings; **[Student]** check volume and issue on the PDF's first page before citing them)_
- Apache Lucene 9.0.0, `BM25Similarity` (IDF = log(1 + (docCount − docFreq + 0.5)/(docFreq + 0.5)),
  the "1 +" form used here): https://lucene.apache.org/core/9_0_0/core/org/apache/lucene/search/similarities/BM25Similarity.html
- Yu. A. Malkov, D. A. Yashunin, "Efficient and robust approximate nearest neighbor search using
  Hierarchical Navigable Small World graphs", arXiv:1603.09320 (HNSW): https://arxiv.org/abs/1603.09320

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
- G. V. Cormack, C. L. A. Clarke, S. Büttcher, "Reciprocal rank fusion outperforms Condorcet and
  individual rank learning methods", *SIGIR 2009* (RRF; check that k = 60 is the paper's value).
  DOI: https://doi.org/10.1145/1571941.1572114 (the ACM page refused automated access)
- V. Sanh, L. Debut, J. Chaumond, T. Wolf, "DistilBERT, a distilled version of BERT: smaller,
  faster, cheaper and lighter", 2019, arXiv:1910.01108 (check the "97% of BERT, 40% smaller" claim
  in the abstract before quoting it): https://arxiv.org/abs/1910.01108
- P. He, J. Gao, W. Chen, "DeBERTaV3: Improving DeBERTa using ELECTRA-Style Pre-Training with
  Gradient-Disentangled Embedding Sharing", 2021, arXiv:2111.09543: https://arxiv.org/abs/2111.09543
- Compliance date of 10-K Item 1C (believed to be fiscal years ending on or after 15 December 2023):
  check Section II.I of https://www.sec.gov/files/rules/final/2023/33-11216.pdf

_Library and model pages checked on 2026-12-13._

## Software
- Ollama: https://ollama.com
- Qwen2.5 model family (local LLM): https://ollama.com/library/qwen2.5

_Libraries, models and papers are added in the phase where they are first used._
