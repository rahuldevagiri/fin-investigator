# Retrieval strategy comparison

Generated 2026-12-13 12:33 UTC, config ac9dbe17. Top 5 per strategy; `ranks` = position in each retriever's candidate list.

## Apple total net sales FY2023

**bm25** (1 ms)

| # | chunk | doc | ranks | text |
|---|---|---|---|---|
| 1 | 1064 | AAPL 8-K Q4 FY2023 | {'bm25': 1} | -1142 Investor Relations Contact: Investor Relations Apple investor_relations@apple.com (4 |
| 2 | 1729 | AAPL 8-K Q4 FY2024 | {'bm25': 2} | , Mac, AirPods, Apple Watch, and Apple Vision Pro. Apple's six software platforms - iOS, i |
| 3 | 356 | AAPL 8-K Q4 FY2022 | {'bm25': 3} | revolutionized personal technology with the introduction of the Macintosh in 1984. Today,  |
| 4 | 1284 | AAPL 10-Q Q1 FY2024 | {'bm25': 4} | Apple Inc. CONDENSED CONSOLIDATED STATEMENTS OF OPERATIONS (Unaudited) (In millions, excep |
| 5 | 1154 | AAPL 10-K FY2023 | {'bm25': 5} | 's segment operating income to the Consolidated Statements of Operations for 2023, 2022 an |

**dense** (13177 ms)

| # | chunk | doc | ranks | text |
|---|---|---|---|---|
| 1 | 1785 | AAPL 10-K FY2024 | {'dense': 1} | 201,183 / -% / $200,583 / (2)% / $205,489 Mac / 29,984 / 2% / 29,357 / (27)% / 40,177 iPad |
| 2 | 1118 | AAPL 10-K FY2023 | {'dense': 2} | / 85,200 / 9% / 78,129 / 14% / 68,425 Total net sales / $383,285 / (3)% / $394,328 / 8% /  |
| 3 | 1524 | AAPL 10-Q Q2 FY2024 | {'dense': 3} | $211,990 / (1)% iPhone iPhone net sales decreased during the second quarter of 2024 compar |
| 4 | 1302 | AAPL 10-Q Q1 FY2024 | {'dense': 4} | 3 due primarily to higher net sales of iPhone. The weakness in the yen relative to the U.S |
| 5 | 1784 | AAPL 10-K FY2024 | {'dense': 5} | by reportable segment for 2024, 2023 and 2022 (dollars in millions): 2024 / Change / 2023  |

**hybrid** (41 ms)

| # | chunk | doc | ranks | text |
|---|---|---|---|---|
| 1 | 1302 | AAPL 10-Q Q1 FY2024 | {'bm25': 10, 'dense': 4} | 3 due primarily to higher net sales of iPhone. The weakness in the yen relative to the U.S |
| 2 | 450 | AAPL 10-K FY2022 | {'bm25': 6, 'dense': 11} | (in millions): 2022 / 2021 / 2020 Segment operating income / $152,895 / $137,006 / $91,240 |
| 3 | 1284 | AAPL 10-Q Q1 FY2024 | {'bm25': 4, 'dense': 16} | Apple Inc. CONDENSED CONSOLIDATED STATEMENTS OF OPERATIONS (Unaudited) (In millions, excep |
| 4 | 1524 | AAPL 10-Q Q2 FY2024 | {'bm25': 19, 'dense': 3} | $211,990 / (1)% iPhone iPhone net sales decreased during the second quarter of 2024 compar |
| 5 | 1115 | AAPL 10-K FY2023 | {'bm25': 17, 'dense': 8} | The following discussion should be read in conjunction with the consolidated financial sta |

**router** (47 ms)

- why: exact terms (line item 'total net sales') -> BM25-heavy {'bm25': 2.0, 'dense': 1.0}
- why: companies named (AAPL) -> only their documents
- why: periods ['FY2023'] -> boost x1.5 for documents of ['FY2023', 'Q4 FY2023']
- why: 'FY2023' -> FY2023
- why: BM25 query without company/period words (handled by filter/boost): 'total net sales'

| # | chunk | doc | ranks | text |
|---|---|---|---|---|
| 1 | 1118 | AAPL 10-K FY2023 (boost) | {'bm25': 2, 'dense': 2} | / 85,200 / 9% / 78,129 / 14% / 68,425 Total net sales / $383,285 / (3)% / $394,328 / 8% /  |
| 2 | 1065 | AAPL 8-K Q4 FY2023 (boost) | {'bm25': 6, 'dense': 18} | 7 / 113,736 / 119,103 Provision for income taxes / 4,042 / 3,936 / 16,741 / 19,300 Net inc |
| 3 | 1117 | AAPL 10-K FY2023 (boost) | {'bm25': 17, 'dense': 14} | 2022. The weakness in foreign currencies relative to the U.S. dollar accounted for more th |
| 4 | 1134 | AAPL 10-K FY2023 (boost) | {'bm25': 12, 'dense': 33} | amortization of the deferred value of unspecified software upgrade rights, which are bundl |
| 5 | 1064 | AAPL 8-K Q4 FY2023 (boost) | {'bm25': 13, 'dense': 44} | -1142 Investor Relations Contact: Investor Relations Apple investor_relations@apple.com (4 |

## how much did Microsoft pay for Activision Blizzard

**bm25** (3 ms)

| # | chunk | doc | ranks | text |
|---|---|---|---|---|
| 1 | 1709 | MSFT 10-K FY2024 | {'bm25': 1} | Activision Blizzard, Inc.'s 3.400% Senior Notes due 2027 and 4.500% Senior Notes due 2047  |
| 2 | 1611 | MSFT 10-K FY2024 | {'bm25': 2} | revenue increased 22% driven by Azure and other cloud services growth of 30%. -Windows rev |
| 3 | 1708 | MSFT 10-K FY2024 | {'bm25': 3} | , to the Indenture, dated as of May 18, 2009, between Microsoft Corporation and The Bank o |
| 4 | 1279 | MSFT 10-Q Q2 FY2024 | {'bm25': 4} | Incorporated by Reference Exhibit Number / Exhibit Description / Filed Herewith / Form / P |
| 5 | 1548 | MSFT 10-K FY2024 | {'bm25': 5} | PCs that are powered by a neural processing unit. These PCs use on-device AI for enhanced  |

**dense** (43 ms)

| # | chunk | doc | ranks | text |
|---|---|---|---|---|
| 1 | 853 | MSFT 10-K FY2023 | {'dense': 1} | 968 / 6 years Activision Blizzard, Inc. On January 18, 2022, we entered into a definitive  |
| 2 | 1661 | MSFT 10-K FY2024 | {'dense': 2} | ,594 / 8,537 Computer equipment and software / 93,780 / 74,961 Furniture and equipment / 6 |
| 3 | 308 | MSFT 10-K FY2022 | {'dense': 3} | transaction valued at $68.7 billion, inclusive of Activision Blizzard's net cash. Activisi |
| 4 | 1200 | MSFT 10-Q Q2 FY2024 | {'dense': 4} | In millions) / Three Months Ended December 31, / Six Months Ended December 31, 2023 / 2022 |
| 5 | 273 | MSFT 10-K FY2022 | {'dense': 5} | Form 10-K) for further discussion. Other Planned Uses of Capital On January 18, 2022, we e |

**hybrid** (41 ms)

| # | chunk | doc | ranks | text |
|---|---|---|---|---|
| 1 | 853 | MSFT 10-K FY2023 | {'bm25': 6, 'dense': 1} | 968 / 6 years Activision Blizzard, Inc. On January 18, 2022, we entered into a definitive  |
| 2 | 1611 | MSFT 10-K FY2024 | {'bm25': 2, 'dense': 7} | revenue increased 22% driven by Azure and other cloud services growth of 30%. -Windows rev |
| 3 | 1661 | MSFT 10-K FY2024 | {'bm25': 11, 'dense': 2} | ,594 / 8,537 Computer equipment and software / 93,780 / 74,961 Furniture and equipment / 6 |
| 4 | 1220 | MSFT 10-Q Q2 FY2024 | {'bm25': 7, 'dense': 6} | on the planet to achieve more. We strive to create local opportunity, growth, and impact i |
| 5 | 1709 | MSFT 10-K FY2024 | {'bm25': 1, 'dense': 14} | Activision Blizzard, Inc.'s 3.400% Senior Notes due 2027 and 4.500% Senior Notes due 2047  |

**router** (51 ms)

- why: explanatory wording (how) and no exact terms -> dense-heavy {'bm25': 1.0, 'dense': 2.0}
- why: companies named (MSFT) -> only their documents
- why: BM25 query without company/period words (handled by filter/boost): 'how much did pay for Activision Blizzard'

| # | chunk | doc | ranks | text |
|---|---|---|---|---|
| 1 | 853 | MSFT 10-K FY2023 | {'bm25': 7, 'dense': 1} | 968 / 6 years Activision Blizzard, Inc. On January 18, 2022, we entered into a definitive  |
| 2 | 1661 | MSFT 10-K FY2024 | {'bm25': 6, 'dense': 2} | ,594 / 8,537 Computer equipment and software / 93,780 / 74,961 Furniture and equipment / 6 |
| 3 | 1611 | MSFT 10-K FY2024 | {'bm25': 1, 'dense': 7} | revenue increased 22% driven by Azure and other cloud services growth of 30%. -Windows rev |
| 4 | 1200 | MSFT 10-Q Q2 FY2024 | {'bm25': 9, 'dense': 4} | In millions) / Three Months Ended December 31, / Six Months Ended December 31, 2023 / 2022 |
| 5 | 1220 | MSFT 10-Q Q2 FY2024 | {'bm25': 10, 'dense': 6} | on the planet to achieve more. We strive to create local opportunity, growth, and impact i |

## What risks does NVIDIA see from export controls to China?

**bm25** (4 ms)

| # | chunk | doc | ranks | text |
|---|---|---|---|---|
| 1 | 678 | NVDA 10-Q Q1 FY2024 | {'bm25': 1} | systems or boards which incorporate A100 or H100 integrated circuits. Following the 2022 e |
| 2 | 1374 | NVDA 10-K FY2024 | {'bm25': 2} | subject to similar restrictions, creating a competitive disadvantage for us and negatively |
| 3 | 711 | NVDA 10-Q Q1 FY2024 | {'bm25': 3} | the license requirements, effectively excluding us from all or part of the China market. F |
| 4 | 934 | NVDA 10-Q Q2 FY2024 | {'bm25': 4} | over the long term, our results and competitive position may be harmed, and we may be effe |
| 5 | 1378 | NVDA 10-K FY2024 | {'bm25': 5} | ate impact on NVIDIA and may disadvantage us against certain of our competitors that sell  |

**dense** (39 ms)

| # | chunk | doc | ranks | text |
|---|---|---|---|---|
| 1 | 1374 | NVDA 10-K FY2024 | {'dense': 1} | subject to similar restrictions, creating a competitive disadvantage for us and negatively |
| 2 | 969 | NVDA 10-Q Q2 FY2024 | {'dense': 2} | lly change the export control rules at any time and subject a wide range of our products,  |
| 3 | 1378 | NVDA 10-K FY2024 | {'dense': 3} | ate impact on NVIDIA and may disadvantage us against certain of our competitors that sell  |
| 4 | 711 | NVDA 10-Q Q1 FY2024 | {'dense': 4} | the license requirements, effectively excluding us from all or part of the China market. F |
| 5 | 709 | NVDA 10-Q Q1 FY2024 | {'dense': 5} | serve demand, even in markets outside China. Even the possibility of additional export con |

**hybrid** (41 ms)

| # | chunk | doc | ranks | text |
|---|---|---|---|---|
| 1 | 1374 | NVDA 10-K FY2024 | {'bm25': 2, 'dense': 1} | subject to similar restrictions, creating a competitive disadvantage for us and negatively |
| 2 | 711 | NVDA 10-Q Q1 FY2024 | {'bm25': 3, 'dense': 4} | the license requirements, effectively excluding us from all or part of the China market. F |
| 3 | 969 | NVDA 10-Q Q2 FY2024 | {'bm25': 6, 'dense': 2} | lly change the export control rules at any time and subject a wide range of our products,  |
| 4 | 1378 | NVDA 10-K FY2024 | {'bm25': 5, 'dense': 3} | ate impact on NVIDIA and may disadvantage us against certain of our competitors that sell  |
| 5 | 678 | NVDA 10-Q Q1 FY2024 | {'bm25': 1, 'dense': 11} | systems or boards which incorporate A100 or H100 integrated circuits. Following the 2022 e |

**router** (51 ms)

- why: explanatory wording (risks) and no exact terms -> dense-heavy {'bm25': 1.0, 'dense': 2.0}
- why: companies named (NVDA) -> only their documents
- why: BM25 query without company/period words (handled by filter/boost): 'What risks does see from export controls to China?'

| # | chunk | doc | ranks | text |
|---|---|---|---|---|
| 1 | 1374 | NVDA 10-K FY2024 | {'bm25': 3, 'dense': 1} | subject to similar restrictions, creating a competitive disadvantage for us and negatively |
| 2 | 969 | NVDA 10-Q Q2 FY2024 | {'bm25': 5, 'dense': 2} | lly change the export control rules at any time and subject a wide range of our products,  |
| 3 | 711 | NVDA 10-Q Q1 FY2024 | {'bm25': 4, 'dense': 4} | the license requirements, effectively excluding us from all or part of the China market. F |
| 4 | 1378 | NVDA 10-K FY2024 | {'bm25': 10, 'dense': 3} | ate impact on NVIDIA and may disadvantage us against certain of our competitors that sell  |
| 5 | 709 | NVDA 10-Q Q1 FY2024 | {'bm25': 6, 'dense': 5} | serve demand, even in markets outside China. Even the possibility of additional export con |
