# Verification checklist for eval/dev_queries_draft.yaml

Generated 2026-12-14 17:48 UTC by `python -m eval.build_queries`.

For EVERY entry: open the source (link), find the snippet, and check that the reference answer is correct and complete. Then record the result in `eval/dev_queries_draft.yaml` under `verification` (status: verified / corrected / rejected, verified_by, date, notes) and rebuild. The automatic checks below only show that the snippet exists and that the numbers equal the XBRL facts; they do not verify the entry.

## d-e01 (exact): How much did Apple spend on research and development in fiscal 2024?

- **Reference answer:** $31,370 million in fiscal 2024 (up 5% from $29,915 million in fiscal 2023).
- **Answerable:** True; documents needed: 1
- **Status:** verified
- Evidence 1: doc 24 AAPL 10-K FY2024, section *Item 8. Financial Statements and Supplementary Data* (1 occurrence(s)), [source](https://www.sec.gov/Archives/edgar/data/320193/000032019324000123/aapl-20240928.htm)
  - snippet: `Research and development | 31,370 | 29,915 | 26,251`
  - context: ...Services | 25,119 | 24,855 | 22,075 Total cost of sales | 210,352 | 214,137 | 223,546 Gross margin | 180,683 | 169,148 | 170,782 Operating expenses: Research and development | 31,370 | 29,915 | 26,251 Selling, general and administrative | 26,097 | 24,932 | 25,094 Total operating expenses | 57,467 | 54,847 | 51,345 Operating income | 123,216 | 114,3...
- XBRL AAPL rd_expense FY2024 = 31370: **match** (31,370 million USD (10-K filed 2024-11-01, same value in 3 filing(s)))

- [ ] answer correct and complete   - [ ] evidence supports it   - [ ] category right

## d-e02 (exact): What was Microsoft's operating income for fiscal year 2024?

- **Reference answer:** $109,433 million (fiscal year ended June 30, 2024), up 24% from $88,523 million.
- **Answerable:** True; documents needed: 1
- **Status:** verified
- Evidence 1: doc 21 MSFT 10-K FY2024, section *Item 8 ITEM 8. FINANCIAL STATEMENTS AND SUPPLEMENTARY DATA* (1 occurrence(s)), [source](https://www.sec.gov/Archives/edgar/data/789019/000095017024087843/msft-20240630.htm)
  - snippet: `Operating income | 109,433 | 88,523 | 83,383`
  - context: ...Research and development | 29,510 | 27,195 | 24,512 Sales and marketing | 24,456 | 22,759 | 21,825 General and administrative | 7,609 | 7,575 | 5,900 Operating income | 109,433 | 88,523 | 83,383 Other income (expense), net | ( 1,646) | 788 | 333 Income before income taxes | 107,787 | 89,311 | 83,716 Provision for income taxes | 19,651 | 16,95...
- XBRL MSFT operating_income FY2024 = 109433: **match** (109,433 million USD (10-K filed 2024-07-30, same value in 3 filing(s)))

- [ ] answer correct and complete   - [ ] evidence supports it   - [ ] category right

## d-e03 (exact): What net income did NVIDIA report for fiscal 2024?

- **Reference answer:** $29,760 million (fiscal year ended January 28, 2024), up 581% from $4,368 million.
- **Answerable:** True; documents needed: 1
- **Status:** verified
- Evidence 1: doc 18 NVDA 10-K FY2024, section *Item 15. Exhibit and Financial Statement Schedules* (4 occurrence(s)), [source](https://www.sec.gov/Archives/edgar/data/1045810/000104581024000029/nvda-20240128.htm)
  - snippet: `Net income | $29,760 | $4,368 | $9,752`
  - context: ...income (expense), net | 846 | ( 43 ) | ( 100 ) Income before income tax | 33,818 | 4,181 | 9,941 Income tax expense (benefit) | 4,058 | ( 187 ) | 189 Net income | $29,760 | $4,368 | $9,752 Net income per share: Basic | $12.05 | $1.76 | $3.91 Diluted | $11.93 | $1.74 | $3.85 Weighted average shares used in per share computation: Basic |...
- XBRL NVDA net_income FY2024 = 29760: **match** (29,760 million USD (10-K filed 2024-02-21, same value in 3 filing(s)))

- [ ] answer correct and complete   - [ ] evidence supports it   - [ ] category right

## d-s01 (semantic): How does the holiday season affect Apple's sales across its fiscal quarters?

- **Reference answer:** Apple has historically had higher net sales in its first fiscal quarter (October to December), due in part to seasonal holiday demand; new product introductions also affect quarterly results.
- **Answerable:** True; documents needed: 1
- **Status:** verified
- Evidence 1: doc 24 AAPL 10-K FY2024, section *Item 1. Business* (2 occurrence(s)), [source](https://www.sec.gov/Archives/edgar/data/320193/000032019324000123/aapl-20240928.htm)
  - snippet: `The Company has historically experienced higher net sales in its first quarter compared to other quarters in its fiscal year due in part to seasonal holiday demand.`
  - context: ...here is no guarantee that such licenses could be obtained in the future on reasonable terms or at all. Business Seasonality and Product Introductions The Company has historically experienced higher net sales in its first quarter compared to other quarters in its fiscal year due in part to seasonal holiday demand. Additionally, new product and service introductions can significantly impact net sales, cost of sales and operating expenses. The timing of product i...

- [ ] answer correct and complete   - [ ] evidence supports it   - [ ] category right

## d-s02 (semantic): Why did NVIDIA's Gaming revenue decline in fiscal 2023?

- **Reference answer:** Gaming revenue fell 27% to $9.07 billion because the rapid change in economic conditions left channel partners with excess inventory; NVIDIA introduced pricing programs and undershipped GPUs.
- **Answerable:** True; documents needed: 1
- **Status:** verified
- Evidence 1: doc 8 NVDA 10-K FY2023, section *ITEM 7. MANAGEMENT'S DISCUSSION AND ANALYSIS OF FINANCIAL CONDITION AND RESULTS OF OPERATIONS* (1 occurrence(s)), [source](https://www.sec.gov/Archives/edgar/data/1045810/000104581023000017/nvda-20230129.htm)
  - snippet: `Gaming results were influenced by the rapid change in economic conditions causing excess inventory with our channel partners.`
  - context: ...orking platform and began shipping Quantum-2 in December 2022. Gaming revenue for fiscal year 2023 was $9.07 billion, down 27% from fiscal year 2022. Gaming results were influenced by the rapid change in economic conditions causing excess inventory with our channel partners. We introduced pricing programs for our channel partners and started undershipping GPU supply to the partners so that we could lower inventory in the...

- [ ] answer correct and complete   - [ ] evidence supports it   - [ ] category right

## d-s03 (semantic): What risks does Microsoft see in building AI into its products?

- **Reference answer:** Microsoft states that issues in the development and use of AI may result in reputational or competitive harm or liability (for example flawed algorithms or data, or harmful content).
- **Answerable:** True; documents needed: 1
- **Status:** verified
- Evidence 1: doc 21 MSFT 10-K FY2024, section *Item 1A ITEM 1A. RISK FACTORS* (1 occurrence(s)), [source](https://www.sec.gov/Archives/edgar/data/789019/000095017024087843/msft-20240630.htm)
  - snippet: `Issues in the development and use of AI may result in reputational or competitive harm or liability.`
  - context: ...laims or enforcement actions. These risks, if realized, may increase our costs, damage our reputation, or adversely affect our results of operations. Issues in the development and use of AI may result in reputational or competitive harm or liability. We are building AI into many of our offerings, including our productivity services, and we are also making AI available for our customers to use in s...

- [ ] answer correct and complete   - [ ] evidence supports it   - [ ] category right

## d-t01 (temporal): What was NVIDIA's net income for the quarter ended July 30, 2023?

- **Reference answer:** $6,188 million in the second quarter of fiscal 2024 (vs $656 million a year earlier).
- **Answerable:** True; documents needed: 1
- **Status:** verified
- Evidence 1: doc 12 NVDA 10-Q Q2 FY2024, section *ITEM 1. FINANCIAL STATEMENTS (UNAUDITED)* (3 occurrence(s)), [source](https://www.sec.gov/Archives/edgar/data/1045810/000104581023000175/nvda-20230730.htm)
  - snippet: `Net income | $6,188 | $656 | $8,232 | $2,274`
  - context: ...nse), net | 181 | ( 24 ) | 249 | ( 87 ) Income before income tax | 6,981 | 475 | 9,190 | 2,280 Income tax expense (benefit) | 793 | ( 181 ) | 958 | 6 Net income | $6,188 | $656 | $8,232 | $2,274 Net income per share: Basic | $2.50 | $0.26 | $3.33 | $0.91 Diluted | $2.48 | $0.26 | $3.30 | $0.90 Weighted average shares used in per share computa...
- Drafting notes: Q2 FY2024 runs from May 1 to July 30, 2023.

- [ ] answer correct and complete   - [ ] evidence supports it   - [ ] category right

## d-t02 (temporal): How much net income did Microsoft earn in the second quarter of fiscal 2024?

- **Reference answer:** $21,870 million for the quarter ended December 31, 2023 (vs $16,425 million a year earlier).
- **Answerable:** True; documents needed: 1
- **Status:** verified
- Evidence 1: doc 16 MSFT 10-Q Q2 FY2024, section *Item 1 PART I. FINANCIAL INFORMATION* (3 occurrence(s)), [source](https://www.sec.gov/Archives/edgar/data/789019/000095017024008814/msft-20231231.htm)
  - snippet: `Net income | $21,870 | $16,425 | $44,161 | $33,981`
  - context: ...06) | ( 60) | ( 117) | ( 6) Income before income taxes | 26,526 | 20,339 | 53,810 | 41,911 Provision for income taxes | 4,656 | 3,914 | 9,649 | 7,930 Net income | $21,870 | $16,425 | $44,161 | $33,981 Earnings per share: Basic | $2.94 | $2.20 | $5.94 | $4.56 Diluted | $2.93 | $2.20 | $5.92 | $4.54 Weighted average shares outstanding: Basic | 7,432...

- [ ] answer correct and complete   - [ ] evidence supports it   - [ ] category right

## d-t03 (temporal): What was Apple's net income in the six months ended March 30, 2024?

- **Reference answer:** $57,552 million for the first two quarters of fiscal 2024 (vs $54,158 million a year earlier).
- **Answerable:** True; documents needed: 1
- **Status:** verified
- Evidence 1: doc 20 AAPL 10-Q Q2 FY2024, section *Item 1. Financial Statements* (3 occurrence(s)), [source](https://www.sec.gov/Archives/edgar/data/320193/000032019324000069/aapl-20240330.htm)
  - snippet: `Net income | $23,636 | $24,160 | $57,552 | $54,158`
  - context: ...08 | ( 329 ) Income before provision for income taxes | 28,058 | 28,382 | 68,381 | 64,005 Provision for income taxes | 4,422 | 4,222 | 10,829 | 9,847 Net income | $23,636 | $24,160 | $57,552 | $54,158 Earnings per share: Basic | $1.53 | $1.53 | $3.72 | $3.42 Diluted | $1.53 | $1.52 | $3.71 | $3.41 Shares used in computing earnings per share: Basic...
- Drafting notes: The six-month figure is the third column of the row.

- [ ] answer correct and complete   - [ ] evidence supports it   - [ ] category right

## d-r01 (relational): Who is Microsoft's chief executive officer?

- **Reference answer:** Satya Nadella, Chairman and Chief Executive Officer (age 56 in the FY2024 10-K).
- **Answerable:** True; documents needed: 1
- **Status:** verified
- Evidence 1: doc 21 MSFT 10-K FY2024, section *Item 1 Note About Forward-Looking Statements* (1 occurrence(s)), [source](https://www.sec.gov/Archives/edgar/data/789019/000095017024087843/msft-20240630.htm)
  - snippet: `Satya Nadella | 56 | Chairman and Chief Executive Officer`
  - context: ...rm 10-K). INFORMATION ABOUT OUR EXECUTIVE OFFICERS Our executive officers as of July 30, 2024 were as follows: Name | Age | Position with the Company Satya Nadella | 56 | Chairman and Chief Executive Officer Judson B. Althoff | 51 | Executive Vice President and Chief Commercial Officer Kathleen T. Hogan | 58 | Executive Vice President and Chief Human Reso...

- [ ] answer correct and complete   - [ ] evidence supports it   - [ ] category right

## d-r02 (relational): Which healthcare AI company did Microsoft acquire in March 2022?

- **Reference answer:** Nuance Communications, Inc. ("Nuance"), completed in March 2022.
- **Answerable:** True; documents needed: 1
- **Status:** verified
- Evidence 1: doc 4 MSFT 10-K FY2022, section *Item 1 Note About Forward-Looking Statements* (1 occurrence(s)), [source](https://www.sec.gov/Archives/edgar/data/789019/000156459022026876/msft-10k_20220630.htm)
  - snippet: `In March 2022, we completed our acquisition of Nuance Communications, Inc.`
  - context: ...ompliance, identity, and management underlie our entire tech stack. We offer integrated, end-to-end capabilities to protect people and organizations. In March 2022, we completed our acquisition of Nuance Communications, Inc. ("Nuance"). Together, Microsoft and Nuance will enable organizations across industries to accelerate their business goals with security-focused, clou...

- [ ] answer correct and complete   - [ ] evidence supports it   - [ ] category right

## d-m01 (multi_hop): How did NVIDIA's total operating expenses change from fiscal 2022 to fiscal 2024?

- **Reference answer:** From $7,434 million in fiscal 2022 to $11,132 million in fiscal 2023 and $11,329 million in fiscal 2024: up about 52% over the two years, almost all of it in fiscal 2023.
- **Answerable:** True; documents needed: 2
- **Status:** verified
- Evidence 1: doc 2 NVDA 10-K FY2022, section *ITEM 15. EXHIBITS AND FINANCIAL STATEMENT SCHEDULES* (1 occurrence(s)), [source](https://www.sec.gov/Archives/edgar/data/1045810/000104581022000036/nvda-20220130.htm)
  - snippet: `Total operating expenses | 7,434 | 5,864 | 3,922`
  - context: ...17,475 | 10,396 | 6,768 Operating expenses Research and development | 5,268 | 3,924 | 2,829 Sales, general and administrative | 2,166 | 1,940 | 1,093 Total operating expenses | 7,434 | 5,864 | 3,922 Income from operations | 10,041 | 4,532 | 2,846 Interest income | 29 | 57 | 178 Interest expense | ( 236 ) | ( 184 ) | ( 52 ) Other, net | 107 | 4 |...
- Evidence 2: doc 18 NVDA 10-K FY2024, section *Item 15. Exhibit and Financial Statement Schedules* (1 occurrence(s)), [source](https://www.sec.gov/Archives/edgar/data/1045810/000104581024000029/nvda-20240128.htm)
  - snippet: `Total operating expenses | 11,329 | 11,132 | 7,434`
  - context: ...search and development | 8,675 | 7,339 | 5,268 Sales, general and administrative | 2,654 | 2,440 | 2,166 Acquisition termination cost | - | 1,353 | - Total operating expenses | 11,329 | 11,132 | 7,434 Operating income | 32,972 | 4,224 | 10,041 Interest income | 866 | 267 | 29 Interest expense | ( 257 ) | ( 262 ) | ( 236 ) Other, net | 237 | ( 48 )...

- [ ] answer correct and complete   - [ ] evidence supports it   - [ ] category right

## d-m02 (multi_hop): Which had the larger operating income in fiscal 2023, Apple or Microsoft?

- **Reference answer:** Apple: $114,301 million (fiscal year ended September 30, 2023) vs Microsoft $88,523 million (fiscal year ended June 30, 2023). Note the different fiscal year ends.
- **Answerable:** True; documents needed: 2
- **Status:** verified
- Evidence 1: doc 15 AAPL 10-K FY2023, section *Item 8. Financial Statements and Supplementary Data* (1 occurrence(s)), [source](https://www.sec.gov/Archives/edgar/data/320193/000032019323000106/aapl-20230930.htm)
  - snippet: `Operating income | 114,301 | 119,437 | 108,949`
  - context: ...lopment | 29,915 | 26,251 | 21,914 Selling, general and administrative | 24,932 | 25,094 | 21,973 Total operating expenses | 54,847 | 51,345 | 43,887 Operating income | 114,301 | 119,437 | 108,949 Other income/(expense), net | ( 565 ) | ( 334 ) | 258 Income before provision for income taxes | 113,736 | 119,103 | 109,207 Provision for income tax...
- Evidence 2: doc 11 MSFT 10-K FY2023, section *Item 8 ITEM 8. FINANCIAL STATEMENTS AND SUPPLEMENTARY DATA* (1 occurrence(s)), [source](https://www.sec.gov/Archives/edgar/data/789019/000095017023035122/msft-20230630.htm)
  - snippet: `Operating income | 88,523 | 83,383 | 69,916`
  - context: ...Research and development | 27,195 | 24,512 | 20,716 Sales and marketing | 22,759 | 21,825 | 20,117 General and administrative | 7,575 | 5,900 | 5,107 Operating income | 88,523 | 83,383 | 69,916 Other income, net | 788 | 333 | 1,186 Income before income taxes | 89,311 | 83,716 | 71,102 Provision for income taxes | 16,950 | 10,978 | 9,831 Net...
- XBRL AAPL operating_income FY2023 = 114301: **match** (114,301 million USD (10-K filed 2023-11-03, same value in 3 filing(s)))
- XBRL MSFT operating_income FY2023 = 88523: **match** (88,523 million USD (10-K filed 2023-07-27, same value in 3 filing(s)))

- [ ] answer correct and complete   - [ ] evidence supports it   - [ ] category right

## d-m03 (multi_hop): How did NVIDIA's net income develop between fiscal 2022 and fiscal 2024?

- **Reference answer:** $9,752 million in fiscal 2022, $4,368 million in fiscal 2023 (down about 55%), then $29,760 million in fiscal 2024 (up 581%).
- **Answerable:** True; documents needed: 2
- **Status:** verified
- Evidence 1: doc 2 NVDA 10-K FY2022, section *ITEM 15. EXHIBITS AND FINANCIAL STATEMENT SCHEDULES* (4 occurrence(s)), [source](https://www.sec.gov/Archives/edgar/data/1045810/000104581022000036/nvda-20220130.htm)
  - snippet: `Net income | $9,752 | $4,332 | $2,796`
  - context: ...4 | ( 2 ) Other income (expense), net | ( 100 ) | ( 123 ) | 124 Income before income tax | 9,941 | 4,409 | 2,970 Income tax expense | 189 | 77 | 174 Net income | $9,752 | $4,332 | $2,796 Net income per share: Basic | $3.91 | $1.76 | $1.15 Diluted | $3.85 | $1.73 | $1.13 Weighted average shares used in per share computation: Basic | 2,...
- Evidence 2: doc 18 NVDA 10-K FY2024, section *Item 15. Exhibit and Financial Statement Schedules* (4 occurrence(s)), [source](https://www.sec.gov/Archives/edgar/data/1045810/000104581024000029/nvda-20240128.htm)
  - snippet: `Net income | $29,760 | $4,368 | $9,752`
  - context: ...income (expense), net | 846 | ( 43 ) | ( 100 ) Income before income tax | 33,818 | 4,181 | 9,941 Income tax expense (benefit) | 4,058 | ( 187 ) | 189 Net income | $29,760 | $4,368 | $9,752 Net income per share: Basic | $12.05 | $1.76 | $3.91 Diluted | $11.93 | $1.74 | $3.85 Weighted average shares used in per share computation: Basic |...
- XBRL NVDA net_income FY2022 = 9752: **match** (9,752 million USD (10-K filed 2022-03-18, same value in 3 filing(s)))
- XBRL NVDA net_income FY2023 = 4368: **match** (4,368 million USD (10-K filed 2023-02-24, same value in 3 filing(s)))

- [ ] answer correct and complete   - [ ] evidence supports it   - [ ] category right

## d-c01 (contradiction): By what percentage did Microsoft's revenue grow in the fourth quarter of fiscal 2024?

- **Reference answer:** 15% as reported ($64.7 billion), 16% in constant currency. Two measures of the same growth, not a contradiction: constant currency removes exchange-rate effects.
- **Answerable:** True; documents needed: 1
- **Status:** verified
- Evidence 1: doc 22 MSFT 8-K Q4 FY2024, section *Exhibit 99.1* (1 occurrence(s)), [source](https://www.sec.gov/Archives/edgar/data/789019/000095017024087835/0000950170-24-087835.txt)
  - snippet: `Revenue was $64.7 billion and increased 15% (up 16% in constant currency)`
  - context: ...rosoft Corp. today announced the following results for the quarter ended June 30, 2024, as compared to the corresponding period of last fiscal year: -Revenue was $64.7 billion and increased 15% (up 16% in constant currency) -Operating income was $27.9 billion and increased 15% (up 16% in constant currency) -Net income was $22.0 billion and increased 10% (up 11% in consta...

- [ ] answer correct and complete   - [ ] evidence supports it   - [ ] category right

## d-u01 (unanswerable): How much revenue will Microsoft's Intelligent Cloud segment generate in fiscal 2027?

- **Reference answer:** Not answerable from the corpus; the filings end with fiscal 2024 and give no fiscal 2027 figures.
- **Answerable:** False; documents needed: 0
- **Status:** verified

- [ ] answer correct and complete   - [ ] evidence supports it   - [ ] category right
