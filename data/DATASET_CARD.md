# Dataset Card: SEC EDGAR filings of Apple, Microsoft and NVIDIA (FY2022-FY2024)

> **DRAFT: to be reviewed by the student.** Statements about SEC terms were checked against the
> SEC pages listed under "Terms of use" on 2026-12-12.

## 1. Summary

| | |
|---|---|
| **Content** | Public regulatory filings and XBRL financial data of three U.S. listed companies |
| **Companies** | Apple Inc. (AAPL, CIK 0000320193), Microsoft Corporation (MSFT, CIK 0000789019), NVIDIA Corporation (NVDA, CIK 0001045810) |
| **Period** | Fiscal years 2022, 2023 and 2024 of each company |
| **Size** | 27 files, 71.4 MB |
| **Formats** | HTML (15 files, 50.6 MB), TXT (9 files, 7.8 MB), JSON (3 files, 12.9 MB) |
| **Source** | U.S. Securities and Exchange Commission (SEC), EDGAR system |
| **Retrieved** | 2026-12-12 (exact time per file in `data/manifest.csv`, column `retrieved_at`) |
| **Built by** | `python -m scripts.download_edgar` |
| **In the repository** | Only `data/manifest.csv` and this card. The raw files are **not** redistributed; they are rebuilt from the SEC with the script. |

## 2. Why this dataset

The project needs heterogeneous documents in which the **same facts appear several times**, in
different formats, wordings, periods and scopes. That is what makes cross-document retrieval,
contradiction analysis and verification meaningful. Company filings provide exactly this:

- the same annual figure appears in the year-end **press release** (8-K), the **annual report**
  (10-K), the **XBRL data**, and again as the prior-year column of the next 10-K;
- the three companies have **different fiscal calendars**, creating realistic temporal ambiguity:

| Company | Fiscal year ends | Example: FY2024 covers |
|---|---|---|
| Apple | last Saturday of September | 2023-10-01 to 2024-09-28 |
| Microsoft | June 30 | 2023-07-01 to 2024-06-30 |
| NVIDIA | last Sunday of January | 2023-01-30 to 2024-01-28 |

  So "2023" can mean different periods for different companies. For NVIDIA, fiscal 2024 mostly
  covers calendar 2023.

## 3. Contents

Per company, 9 files:

| Document | What it is | Which ones | Format | Count (all companies) |
|---|---|---|---|---|
| **10-K** | Audited annual report | FY2022, FY2023, FY2024 | HTML (primary document) | 9 |
| **8-K, item 2.02** | Year-end earnings press release (Exhibit 99.1) | the release reporting Q4 and the full year of FY2022-FY2024 | TXT (complete submission text file) | 9 |
| **10-Q** | Unaudited quarterly report | Q1 and Q2 of FY2024 | HTML (primary document) | 6 |
| **Company facts** | All XBRL-tagged financial values the company ever reported | one per company | JSON | 3 |

The full list, with URL, filing date, period end date, accession number, local path, size and
SHA-256 hash of every file, is in [`manifest.csv`](manifest.csv).

### Selection rules (implemented in `scripts/download_edgar.py`, `select_filings()`)
Filings are selected automatically from the SEC submissions API, not picked by hand:

1. **10-K**: one per fiscal year 2022-2024. The fiscal year is the calendar year of the period end
   date (`reportDate`); this convention holds for all three companies.
2. **8-K**: for each selected 10-K, the first 8-K with item 2.02 ("Results of Operations and
   Financial Condition") filed after that fiscal year ended, i.e. the year-end earnings release.
3. **10-Q**: the first two 10-Qs after the FY2023 period end, i.e. Q1 and Q2 of FY2024.

For 8-Ks, EDGAR's `reportDate` is the date of the event (the release day), not the end of the
period being reported. The manifest therefore stores the matching 10-K's period end in
`report_date` and the release day in `event_date`.

### Format notes
- **HTML** 10-K/10-Q files are inline-XBRL documents. Much of their size is markup (styling and
  XBRL tags) rather than text: Microsoft's FY2023 10-K is 10.0 MB against 1.6 MB for Apple's.
- **TXT** files are the SEC's "complete submission text file". Each contains every document of
  the filing (8-K cover, Exhibit 99.1, other exhibits, XBRL files, encoded images). Only the
  Exhibit 99.1 section is the press release; ingestion extracts it.
- **JSON** company facts are a live API answer (see Limitations).
- **PDF**: EDGAR offers no native PDFs for these filings. The corpus contains **no** PDF files.
  The application's PDF loader is tested with a separately stored, clearly labelled converted
  file that is not part of this dataset.

## 4. Provenance and reproducibility

- Every file is downloaded directly from `www.sec.gov` / `data.sec.gov`. URLs are in the manifest.
- `manifest.csv` records the SHA-256 hash of each file. Anyone can re-run the script and compare
  hashes to confirm they have the identical files.
- Checked on 2026-12-12: a second run reused all cached files and produced identical hashes for
  all 27 files. **[Student: after running the check, confirm here]** One hash was cross-checked
  with Windows' independent `Get-FileHash` tool and matched.
- To rebuild:
  ```powershell
  python -m scripts.download_edgar --dry-run   # list the files
  python -m scripts.download_edgar             # download them and rewrite manifest.csv
  ```

## 5. Terms of use and access policy

- **Reuse:** the SEC states that information on its website is public and may be copied or further
  distributed without the SEC's permission, and asks for appropriate citation of the SEC as the
  source ([SEC Privacy and Security Policy, "Website Dissemination"](https://www.sec.gov/privacy)).
- **Fair access:** at most 10 requests per second, and automated clients must declare a
  User-Agent ([Accessing EDGAR Data](https://www.sec.gov/os/accessing-edgar-data)). The script
  sends a User-Agent with a name and email (read from `.env`, never committed) and limits itself
  to 5 requests per second (`configs/default.yaml`, `edgar.max_requests_per_second`).
- **No crawling:** the SEC does not allow automated tools to crawl the site. The script does not
  crawl: it requests 3 submission lists, then 27 specific, pre-selected URLs, once each, and
  caches them so repeated runs make no further file requests.
- **APIs:** the submissions and company-facts APIs need no key or authentication
  ([EDGAR APIs](https://www.sec.gov/search-filings/edgar-application-programming-interfaces)).
- **Copyright in the filings:** the SEC pages above do not address copyright in the text written by
  the filing companies. As a precaution, the raw filings are **not** redistributed in this
  repository: it contains only the manifest (URLs and hashes) and the script, so every user obtains
  the documents directly from the SEC.

## 6. Personal data and ethics

- The documents are public corporate disclosures intended for publication.
- They contain names of executives and directors in their official roles (e.g. signatures, officer
  lists). These are used only for role relations such as (person, holds_role, company), never to
  profile individuals.
- No confidential, non-public or private personal data is collected. The only personal data in the
  pipeline is the student's own name and email in the User-Agent, stored in `.env` (gitignored).

## 7. Limitations

- **Small and narrow:** 3 companies, 3 years, 27 files, all large U.S. technology companies.
  Results may not transfer to other industries, smaller companies or non-U.S. reporting.
- **Partial year coverage:** 10-Qs only for Q1 and Q2 of FY2024; earnings releases only for year
  ends. Questions about other quarters may be unanswerable from this corpus by design.
- **Live company facts:** the company-facts JSON is updated by the SEC as new filings arrive, so a
  later download will contain more facts and a different hash. The 24 filing documents do not
  change.
- **Fiscal-year convention:** "fiscal year = calendar year of the period end date" is true for
  these three companies but not a universal rule.
- **Unaudited figures:** press releases and 10-Qs are unaudited; numbers can be revised in later
  filings. This is intended, because it creates realistic restatement cases.
- **English only, financial register only.**

## 8. Citation

U.S. Securities and Exchange Commission. *EDGAR: Electronic Data Gathering, Analysis, and Retrieval
system*. Filings of Apple Inc., Microsoft Corporation and NVIDIA Corporation, fiscal years
2022-2024, and XBRL company-facts API. https://www.sec.gov/os/accessing-edgar-data.
Retrieved 2026-12-12.
