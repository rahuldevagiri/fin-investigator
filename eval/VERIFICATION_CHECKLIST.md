# Verification checklist for eval/queries_draft.yaml

Generated 2026-12-14 11:59 UTC by `python -m eval.build_queries`.

For EVERY entry: open the source (link), find the snippet, and check that the reference answer is correct and complete. Then record the result in `eval/queries_draft.yaml` under `verification` (status: verified / corrected / rejected, verified_by, date, notes) and rebuild. The automatic checks below only show that the snippet exists and that the numbers equal the XBRL facts; they do not verify the entry.

## e01 (exact): What were Apple's total net sales in fiscal 2023?

- **Reference answer:** $383,285 million (about $383.3 billion) for fiscal year 2023, which ended September 30, 2023.
- **Answerable:** True; documents needed: 1
- **Status:** verified
- Evidence 1: doc 15 AAPL 10-K FY2023, section *Item 8. Financial Statements and Supplementary Data* (1 occurrence(s)), [source](https://www.sec.gov/Archives/edgar/data/320193/000032019323000106/aapl-20230930.htm)
  - snippet: `Total net sales | 383,285 | 394,328 | 365,817`
  - context: ...September 30, 2023 | September 24, 2022 | September 25, 2021 Net sales: Products | $298,085 | $316,199 | $297,392 Services | 85,200 | 78,129 | 68,425 Total net sales | 383,285 | 394,328 | 365,817 Cost of sales: Products | 189,282 | 201,471 | 192,266 Services | 24,855 | 22,075 | 20,715 Total cost of sales | 214,137 | 223,546 | 212,981 Gross mar...
- XBRL AAPL revenue FY2023 = 383285: **match** (383,285 million USD (10-K filed 2023-11-03, same value in 3 filing(s)))

- [ ] answer correct and complete   - [ ] evidence supports it   - [ ] category right

## e02 (exact): How much did Microsoft spend on research and development in fiscal year 2024?

- **Reference answer:** $29,510 million, 12% of revenue (fiscal year ended June 30, 2024).
- **Answerable:** True; documents needed: 1
- **Status:** verified
- Evidence 1: doc 21 MSFT 10-K FY2024, section *Item 7 ITEM 7. MANAGEMENT'S DISCUSSION AND ANALYSIS OF FINANCIAL CONDITION AND RESULTS OF OPERATIONS* (1 occurrence(s)), [source](https://www.sec.gov/Archives/edgar/data/789019/000095017024087843/msft-20240630.htm)
  - snippet: `Research and development | $29,510 | $27,195 | 9%`
  - context: ...the Activision Blizzard acquisition. OPERATING EXPENSES Research and Development (In millions, except percentages) | 2024 | 2023 | Percentage Change Research and development | $29,510 | $27,195 | 9% As a percent of revenue | 12% | 13% | (1)ppt Research and development expenses include payroll, employee benefits, stock-based compensation expense,...
- XBRL MSFT rd_expense FY2024 = 29510: **match** (29,510 million USD (10-K filed 2024-07-30, same value in 3 filing(s)))

- [ ] answer correct and complete   - [ ] evidence supports it   - [ ] category right

## e03 (exact): What was NVIDIA's revenue for fiscal year 2024?

- **Reference answer:** $60,922 million (fiscal year ended January 28, 2024), up 126% from $26,974 million.
- **Answerable:** True; documents needed: 1
- **Status:** verified
- Evidence 1: doc 18 NVDA 10-K FY2024, section *Item 7. Management's Discussion and Analysis of Financial Condition and Results of Operations* (1 occurrence(s)), [source](https://www.sec.gov/Archives/edgar/data/1045810/000104581024000029/nvda-20240128.htm)
  - snippet: `Revenue | $60,922 | $26,974 | Up 126%`
  - context: ...e other uncertainty for our business. Fiscal Year 2024 Summary Year Ended Jan 28, 2024 | Jan 29, 2023 | Change ($ in millions, except per share data) Revenue | $60,922 | $26,974 | Up 126% Gross margin | 72.7% | 56.9% | Up 15.8 pts Operating expenses | $11,329 | $11,132 | Up 2% Operating income | $32,972 | $4,224 | Up 681% Net income |...
- XBRL NVDA revenue FY2024 = 60922: **match** (60,922 million USD (10-K filed 2024-02-21, same value in 3 filing(s)))

- [ ] answer correct and complete   - [ ] evidence supports it   - [ ] category right

## e04 (exact): What was Apple's diluted earnings per share for fiscal 2023?

- **Reference answer:** $6.13 per diluted share.
- **Answerable:** True; documents needed: 1
- **Status:** verified
- Evidence 1: doc 15 AAPL 10-K FY2023, section *Item 8. Financial Statements and Supplementary Data* (1 occurrence(s)), [source](https://www.sec.gov/Archives/edgar/data/320193/000032019323000106/aapl-20230930.htm)
  - snippet: `Diluted earnings per share | $6.13 | $6.11 | $5.61`
  - context: ...| 68,316 | 109,856 | 163,647 Weighted-average diluted shares | 15,812,547 | 16,325,819 | 16,864,919 Basic earnings per share | $6.16 | $6.15 | $5.67 Diluted earnings per share | $6.13 | $6.11 | $5.61 Approximately 24 million restricted stock units ("RSUs") were excluded from the computation of diluted earnings per share for 2023 because their effe...
- XBRL AAPL eps_diluted FY2023 = 6.13: **match** (6.13 USD per share (10-K filed 2023-11-03, same value in 3 filing(s)))

- [ ] answer correct and complete   - [ ] evidence supports it   - [ ] category right

## e05 (exact): What was Microsoft's net income in fiscal year 2023?

- **Reference answer:** $72,361 million, down 1% from $72,738 million in fiscal 2022.
- **Answerable:** True; documents needed: 1
- **Status:** verified
- Evidence 1: doc 11 MSFT 10-K FY2023, section *Item 7 ITEM 7. MANAGEMENT'S DISCUSSION AND ANALYSIS OF FINANCIAL CONDITION AND RESULTS OF OPERATIONS* (1 occurrence(s)), [source](https://www.sec.gov/Archives/edgar/data/789019/000095017023035122/msft-20230630.htm)
  - snippet: `Net income | 72,361 | 72,738 | (1)%`
  - context: ...s) | 2023 | 2022 | Percentage Change Revenue | $211,915 | $198,270 | 7% Gross margin | 146,052 | 135,620 | 8% Operating income | 88,523 | 83,383 | 6% Net income | 72,361 | 72,738 | (1)% Diluted earnings per share | 9.68 | 9.65 | 0% Adjusted gross margin (non-GAAP) | 146,204 | 135,620 | 8% Adjusted operating income (non-GAAP) | 89,694...
- XBRL MSFT net_income FY2023 = 72361: **match** (72,361 million USD (10-K filed 2023-07-27, same value in 3 filing(s)))

- [ ] answer correct and complete   - [ ] evidence supports it   - [ ] category right

## e06 (exact): What was NVIDIA's gross profit in fiscal 2023?

- **Reference answer:** $15,356 million (fiscal year ended January 29, 2023).
- **Answerable:** True; documents needed: 1
- **Status:** verified
- Evidence 1: doc 8 NVDA 10-K FY2023, section *ITEM 15. EXHIBIT AND FINANCIAL STATEMENT SCHEDULES* (1 occurrence(s)), [source](https://www.sec.gov/Archives/edgar/data/1045810/000104581023000017/nvda-20230129.htm)
  - snippet: `Gross profit | 15,356 | 17,475 | 10,396`
  - context: ...ata) Year Ended January 29, 2023 | January 30, 2022 | January 31, 2021 Revenue | $26,974 | $26,914 | $16,675 Cost of revenue | 11,618 | 9,439 | 6,279 Gross profit | 15,356 | 17,475 | 10,396 Operating expenses Research and development | 7,339 | 5,268 | 3,924 Sales, general and administrative | 2,440 | 2,166 | 1,940 Acquisition termination...
- XBRL NVDA gross_profit FY2023 = 15356: **match** (15,356 million USD (10-K filed 2023-02-24, same value in 3 filing(s)))

- [ ] answer correct and complete   - [ ] evidence supports it   - [ ] category right

## e07 (exact): What were Apple's total assets at the end of fiscal 2024?

- **Reference answer:** $364,980 million as of September 28, 2024.
- **Answerable:** True; documents needed: 1
- **Status:** verified
- Evidence 1: doc 24 AAPL 10-K FY2024, section *Item 8. Financial Statements and Supplementary Data* (1 occurrence(s)), [source](https://www.sec.gov/Archives/edgar/data/320193/000032019324000123/aapl-20240928.htm)
  - snippet: `Total assets | $364,980 | $352,583`
  - context: ...100,544 Property, plant and equipment, net | 45,680 | 43,715 Other non-current assets | 74,834 | 64,758 Total non-current assets | 211,993 | 209,017 Total assets | $364,980 | $352,583 LIABILITIES AND SHAREHOLDERS' EQUITY: Current liabilities: Accounts payable | $68,960 | $62,611 Other current liabilities | 78,304 | 58,829 Deferred...
- XBRL AAPL total_assets FY2024 = 364980: **match** (364,980 million USD (10-K filed 2024-11-01, same value in 5 filing(s)))

- [ ] answer correct and complete   - [ ] evidence supports it   - [ ] category right

## e08 (exact): How much cash and cash equivalents did Microsoft hold on June 30, 2024?

- **Reference answer:** $18,315 million (down from $34,704 million a year earlier).
- **Answerable:** True; documents needed: 1
- **Status:** verified
- Evidence 1: doc 21 MSFT 10-K FY2024, section *Item 8 ITEM 8. FINANCIAL STATEMENTS AND SUPPLEMENTARY DATA* (1 occurrence(s)), [source](https://www.sec.gov/Archives/edgar/data/789019/000095017024087843/msft-20240630.htm)
  - snippet: `Cash and cash equivalents | $18,315 | $34,704`
  - context: ...ehensive income | $88,889 | $70,696 | $66,238 Refer to accompanying notes. BALANCE SHEETS (In millions) June 30, | 2024 | 2023 Assets Current assets: Cash and cash equivalents | $18,315 | $34,704 Short-term investments | 57,228 | 76,558 Total cash, cash equivalents, and short-term investments | 75,543 | 111,262 Accounts receivable, net of allo...
- XBRL MSFT cash_and_equivalents FY2024 = 18315: **match** (18,315 million USD (10-K filed 2024-07-30, same value in 5 filing(s)))

- [ ] answer correct and complete   - [ ] evidence supports it   - [ ] category right

## e09 (exact): What were NVIDIA's research and development expenses in fiscal 2024?

- **Reference answer:** $8,675 million, up 18% from $7,339 million; 14.2% of net revenue.
- **Answerable:** True; documents needed: 1
- **Status:** verified
- Evidence 1: doc 18 NVDA 10-K FY2024, section *Item 7. Management's Discussion and Analysis of Financial Condition and Results of Operations* (1 occurrence(s)), [source](https://www.sec.gov/Archives/edgar/data/1045810/000104581024000029/nvda-20240128.htm)
  - snippet: `Research and development expenses | $8,675 | $7,339 | $1,336 | 18%`
  - context: ...and 7.5% in fiscal years 2024 and 2023, respectively. Operating Expenses Year Ended Jan 28, 2024 | Jan 29, 2023 | $ Change | % Change ($ in millions) Research and development expenses | $8,675 | $7,339 | $1,336 | 18% % of net revenue | 14.2% | 27.2% Sales, general and administrative expenses | 2,654 | 2,440 | 214 | 9% % of net revenue | 4.4% | 9.1% Acquisition ter...
- XBRL NVDA rd_expense FY2024 = 8675: **match** (8,675 million USD (10-K filed 2024-02-21, same value in 3 filing(s)))

- [ ] answer correct and complete   - [ ] evidence supports it   - [ ] category right

## e10 (exact): What was Apple's operating income in fiscal 2022?

- **Reference answer:** $119,437 million.
- **Answerable:** True; documents needed: 1
- **Status:** verified
- Evidence 1: doc 6 AAPL 10-K FY2022, section *Item 8. Financial Statements and Supplementary Data* (1 occurrence(s)), [source](https://www.sec.gov/Archives/edgar/data/320193/000032019322000108/aapl-20220924.htm)
  - snippet: `Operating income | 119,437 | 108,949 | 66,288`
  - context: ...lopment | 26,251 | 21,914 | 18,752 Selling, general and administrative | 25,094 | 21,973 | 19,916 Total operating expenses | 51,345 | 43,887 | 38,668 Operating income | 119,437 | 108,949 | 66,288 Other income/(expense), net | ( 334 ) | 258 | 803 Income before provision for income taxes | 119,103 | 109,207 | 67,091 Provision for income taxes |...
- XBRL AAPL operating_income FY2022 = 119437: **match** (119,437 million USD (10-K filed 2022-10-28, same value in 3 filing(s)))

- [ ] answer correct and complete   - [ ] evidence supports it   - [ ] category right

## s01 (semantic): What risks does Apple face from where its products are manufactured?

- **Reference answer:** Substantially all of Apple's manufacturing is done in whole or in part by outsourcing partners located primarily in China mainland, India, Japan, South Korea, Taiwan and Vietnam, so restrictions on international trade (such as tariffs and other controls) and disruptions there can harm its business.
- **Answerable:** True; documents needed: 1
- **Status:** verified
- Evidence 1: doc 24 AAPL 10-K FY2024, section *Item 1A. Risk Factors* (2 occurrence(s)), [source](https://www.sec.gov/Archives/edgar/data/320193/000032019324000123/aapl-20240928.htm)
  - snippet: `Substantially all of the Company's manufacturing is performed in whole or in part by outsourcing partners located primarily in China mainland, India, Japan, South Korea, Taiwan and Vietnam`
  - context: ....S. representing a majority of the Company's total net sales, and the Company believes that it generally benefits from growth in international trade. Substantially all of the Company's manufacturing is performed in whole or in part by outsourcing partners located primarily in China mainland, India, Japan, South Korea, Taiwan and Vietnam. Restrictions on international trade, such as tariffs and other controls on imports or exports of goods, technology or data, can materially adversely...

- [ ] answer correct and complete   - [ ] evidence supports it   - [ ] category right

## s02 (semantic): How have US export restrictions affected NVIDIA's business in China?

- **Reference answer:** NVIDIA has not received licenses to ship restricted products to China; China's share of Data Center revenue fell from 19% in fiscal 2023 to 14% in fiscal 2024, and NVIDIA started shipping alternative products to China in small volumes.
- **Answerable:** True; documents needed: 1
- **Status:** verified
- Evidence 1: doc 18 NVDA 10-K FY2024, section *Item 1A. Risk Factors* (2 occurrence(s)), [source](https://www.sec.gov/Archives/edgar/data/1045810/000104581024000029/nvda-20240128.htm)
  - snippet: `Our sales to China decreased as a percentage of total Data Center revenue from 19% in fiscal year 2023 to 14% in fiscal year 2024`
  - context: ...third parties located outside of the United States, and we generated 56% of our revenue in fiscal year 2024 from sales outside of the United States. Our sales to China decreased as a percentage of total Data Center revenue from 19% in fiscal year 2023 to 14% in fiscal year 2024. Although we have not received licenses from the USG to ship restricted products to China, we have started to ship alternatives to the China market i...
- Evidence 2: doc 18 NVDA 10-K FY2024, section *Item 1A. Risk Factors* (2 occurrence(s)), [source](https://www.sec.gov/Archives/edgar/data/1045810/000104581024000029/nvda-20240128.htm)
  - snippet: `we have started to ship alternatives to the China market in small volumes`
  - context: ...ue from 19% in fiscal year 2023 to 14% in fiscal year 2024. Although we have not received licenses from the USG to ship restricted products to China, we have started to ship alternatives to the China market in small volumes. China represented a mid-single digit percentage of our Data Center revenue in the fourth quarter of fiscal year 2024 due to USG licensing requiremen...

- [ ] answer correct and complete   - [ ] evidence supports it   - [ ] category right

## s03 (semantic): What drove the growth of Microsoft's Azure business in fiscal 2024?

- **Reference answer:** Azure and other cloud services revenue grew 30%, driven by growth in consumption-based services.
- **Answerable:** True; documents needed: 1
- **Status:** verified
- Evidence 1: doc 21 MSFT 10-K FY2024, section *Item 7 ITEM 7. MANAGEMENT'S DISCUSSION AND ANALYSIS OF FINANCIAL CONDITION AND RESULTS OF OPERATIONS* (1 occurrence(s)), [source](https://www.sec.gov/Archives/edgar/data/789019/000095017024087843/msft-20240630.htm)
  - snippet: `Azure and other cloud services revenue grew 30% driven by growth in our consumption-based services`
  - context: ...increased $17.5 billion or 20%. -Server products and cloud services revenue increased $17.8 billion or 22% driven by Azure and other cloud services. Azure and other cloud services revenue grew 30% driven by growth in our consumption-based services. Server products revenue increased 3% driven by continued demand for our hybrid solutions, including Windows Server and SQL Server running in multi-c...

- [ ] answer correct and complete   - [ ] evidence supports it   - [ ] category right

## s04 (semantic): How do currency exchange rates affect Apple's results?

- **Reference answer:** A weaker foreign currency against the U.S. dollar lowers the dollar value of Apple's foreign-currency sales and earnings and generally leads it to raise international prices; a stronger foreign currency is generally beneficial but could lead it to reduce prices.
- **Answerable:** True; documents needed: 1
- **Status:** verified
- Evidence 1: doc 15 AAPL 10-K FY2023, section *Item 1A. Risk Factors* (1 occurrence(s)), [source](https://www.sec.gov/Archives/edgar/data/320193/000032019323000106/aapl-20230930.htm)
  - snippet: `The weakening of foreign currencies relative to the U.S. dollar adversely affects the U.S. dollar value of the Company's foreign currency-denominated sales and earnings`
  - context: ...gn suppliers have in the past been adversely affected and could in the future be materially adversely affected by foreign exchange rate fluctuations. The weakening of foreign currencies relative to the U.S. dollar adversely affects the U.S. dollar value of the Company's foreign currency-denominated sales and earnings, and generally leads the Company to raise international pricing, potentially reducing demand for the Company's products. In some circumstances, for c...

- [ ] answer correct and complete   - [ ] evidence supports it   - [ ] category right

## s05 (semantic): What is the nature of Microsoft's relationship with OpenAI?

- **Reference answer:** A long-term partnership: Microsoft deploys OpenAI's models across its consumer and enterprise products, and as OpenAI's exclusive cloud provider, Azure powers all of OpenAI's workloads.
- **Answerable:** True; documents needed: 1
- **Status:** verified
- Evidence 1: doc 21 MSFT 10-K FY2024, section *Item 1 Note About Forward-Looking Statements* (1 occurrence(s)), [source](https://www.sec.gov/Archives/edgar/data/789019/000095017024087843/msft-20240630.htm)
  - snippet: `As OpenAI's exclusive cloud provider, Azure powers all of OpenAI's workloads`
  - context: ...ng-term partnership with OpenAI, a leading AI research and deployment company. We deploy OpenAI's models across our consumer and enterprise products. As OpenAI's exclusive cloud provider, Azure powers all of OpenAI's workloads. We have also increased our investments in the development and deployment of specialized supercomputing systems to accelerate OpenAI's research. Our...

- [ ] answer correct and complete   - [ ] evidence supports it   - [ ] category right

## s06 (semantic): Why did Apple's Services revenue increase in fiscal 2024?

- **Reference answer:** Mainly because of higher net sales from advertising, the App Store and cloud services.
- **Answerable:** True; documents needed: 1
- **Status:** verified
- Evidence 1: doc 24 AAPL 10-K FY2024, section *Item 7. Management's Discussion and Analysis of Financial Condition and Results of Operations* (1 occurrence(s)), [source](https://www.sec.gov/Archives/edgar/data/320193/000032019324000123/aapl-20240928.htm)
  - snippet: `Services net sales increased during 2024 compared to 2023 due primarily to higher net sales from advertising, the App Store`
  - context: ...rables, Home and Accessories net sales decreased during 2024 compared to 2023 due primarily to lower net sales of Wearables and Accessories. Services Services net sales increased during 2024 compared to 2023 due primarily to higher net sales from advertising, the App Store® and cloud services. Gross Margin Products and Services gross margin and gross margin percentage for 2024, 2023 and 2022 were as follows (dollars in...

- [ ] answer correct and complete   - [ ] evidence supports it   - [ ] category right

## s07 (semantic): Which companies make NVIDIA's chips?

- **Reference answer:** NVIDIA uses foundries such as Taiwan Semiconductor Manufacturing Company (TSMC) and Samsung Electronics to produce its semiconductor wafers; its supply chain is concentrated in Asia-Pacific.
- **Answerable:** True; documents needed: 1
- **Status:** verified
- Evidence 1: doc 18 NVDA 10-K FY2024, section *Item 1. Business* (1 occurrence(s)), [source](https://www.sec.gov/Archives/edgar/data/1045810/000104581024000029/nvda-20240128.htm)
  - snippet: `We utilize foundries, such as Taiwan Semiconductor Manufacturing Company Limited, or TSMC, and Samsung Electronics Co., Ltd., or Samsung, to produce our semiconductor wafers`
  - context: ...ations to provide long-term manufacturing capacity aligned with growing customer demand. Our supply chain is concentrated in the Asia-Pacific region. We utilize foundries, such as Taiwan Semiconductor Manufacturing Company Limited, or TSMC, and Samsung Electronics Co., Ltd., or Samsung, to produce our semiconductor wafers. We purchase memory from Micron Technology, Inc., SK Hynix Inc., and Samsung. We utilize CoWoS technology for semiconductor packaging. We engage with...

- [ ] answer correct and complete   - [ ] evidence supports it   - [ ] category right

## s08 (semantic): What drove NVIDIA's Data Center growth in fiscal 2023?

- **Reference answer:** Data Center revenue rose 41%, led by strong growth from hyperscale customers, and also reflected purchases by cloud service provider (CSP) partners.
- **Answerable:** True; documents needed: 1
- **Status:** verified
- Evidence 1: doc 8 NVDA 10-K FY2023, section *ITEM 7. MANAGEMENT'S DISCUSSION AND ANALYSIS OF FINANCIAL CONDITION AND RESULTS OF OPERATIONS* (1 occurrence(s)), [source](https://www.sec.gov/Archives/edgar/data/1045810/000104581023000017/nvda-20230129.htm)
  - snippet: `Data Center revenue was up 41% from a year ago led by strong growth from hyperscale customers`
  - context: ...a Center, Gaming, Professional Visualization, and Automotive. Revenue for fiscal year 2023 revenue was $26.97 billion, flat compared with a year ago. Data Center revenue was up 41% from a year ago led by strong growth from hyperscale customers and also reflects purchases made by several CSP partners to support multi-year cloud service agreements for our new NVIDIA AI cloud service offerings...

- [ ] answer correct and complete   - [ ] evidence supports it   - [ ] category right

## s09 (semantic): Did Microsoft reduce its workforce in fiscal 2023?

- **Reference answer:** Yes. Microsoft reduced its workforce by approximately 10,000 jobs through the third quarter of fiscal 2023 (announced January 18, 2023), less than 5% of its employees.
- **Answerable:** True; documents needed: 1
- **Status:** verified
- Evidence 1: doc 11 MSFT 10-K FY2023, section *Item 7 ITEM 7. MANAGEMENT'S DISCUSSION AND ANALYSIS OF FINANCIAL CONDITION AND RESULTS OF OPERATIONS* (1 occurrence(s)), [source](https://www.sec.gov/Archives/edgar/data/789019/000095017023035122/msft-20230630.htm)
  - snippet: `we reduced our overall workforce by approximately 10,000 jobs through the third quarter of fiscal year 2023`
  - context: ...ses of $800 million, impairment charges resulting from changes to our hardware portfolio, and costs related to lease consolidation activities. First, we reduced our overall workforce by approximately 10,000 jobs through the third quarter of fiscal year 2023 related to the Q2 charge, which represents less than 5% of our total employee base. While we eliminated roles in some areas, we will continue to hire...

- [ ] answer correct and complete   - [ ] evidence supports it   - [ ] category right

## s10 (semantic): Why is NVIDIA exposed to tensions between Taiwan and China?

- **Reference answer:** Taiwan and China make up a significant portion of NVIDIA's revenue, and NVIDIA has suppliers, contract manufacturers and assembly partners there who are critical to its supply chain.
- **Answerable:** True; documents needed: 1
- **Status:** verified
- Evidence 1: doc 18 NVDA 10-K FY2024, section *Item 1A. Risk Factors* (1 occurrence(s)), [source](https://www.sec.gov/Archives/edgar/data/1045810/000104581024000029/nvda-20240128.htm)
  - snippet: `geopolitical tensions, such as those involving Taiwan and China, which comprise a significant portion of our revenue and where we have suppliers, contract manufacturers, and assembly partners`
  - context: ...l basis. Extended lead times may occur if we experience other supply constraints caused by natural disasters, pandemics or other events. In addition, geopolitical tensions, such as those involving Taiwan and China, which comprise a significant portion of our revenue and where we have suppliers, contract manufacturers, and assembly partners who are critical to our supply continuity, could have a material adverse impact on us. The use of our GPUs other than that for which they were design...

- [ ] answer correct and complete   - [ ] evidence supports it   - [ ] category right

## t01 (temporal): What were Apple's total net sales in the first quarter of fiscal 2024?

- **Reference answer:** $119,575 million for the three months ended December 30, 2023.
- **Answerable:** True; documents needed: 1
- **Status:** verified
- Evidence 1: doc 17 AAPL 10-Q Q1 FY2024, section *Item 1. Financial Statements* (1 occurrence(s)), [source](https://www.sec.gov/Archives/edgar/data/320193/000032019324000006/aapl-20231230.htm)
  - snippet: `Total net sales | 119,575 | 117,154`
  - context: ...s, and per-share amounts) Three Months Ended December 30, 2023 | December 31, 2022 Net sales: Products | $96,458 | $96,388 Services | 23,117 | 20,766 Total net sales | 119,575 | 117,154 Cost of sales: Products | 58,440 | 60,765 Services | 6,280 | 6,057 Total cost of sales | 64,720 | 66,822 Gross margin | 54,855 | 50,332 Operating exp...
- XBRL AAPL revenue Q1 FY2024 = 119575: **match** (119,575 million USD (10-Q filed 2024-02-02, same value in 2 filing(s)))

- [ ] answer correct and complete   - [ ] evidence supports it   - [ ] category right

## t02 (temporal): What was Microsoft's revenue for the quarter ended December 31, 2023?

- **Reference answer:** $62,020 million (second quarter of fiscal 2024).
- **Answerable:** True; documents needed: 1
- **Status:** verified
- Evidence 1: doc 16 MSFT 10-Q Q2 FY2024, section *Item 1 PART I. FINANCIAL INFORMATION* (1 occurrence(s)), [source](https://www.sec.gov/Archives/edgar/data/789019/000095017024008814/msft-20231231.htm)
  - snippet: `Total revenue | 62,020 | 52,747`
  - context: ...December 31, 2023 | 2022 | 2023 | 2022 Revenue: Product | $18,941 | $16,517 | $34,476 | $32,258 Service and other | 43,079 | 36,230 | 84,061 | 70,611 Total revenue | 62,020 | 52,747 | 118,537 | 102,869 Cost of revenue: Product | 5,964 | 5,690 | 9,495 | 9,992 Service and other | 13,659 | 11,798 | 26,430 | 22,948 Total cost of reve...
- XBRL MSFT revenue Q2 FY2024 = 62020: **match** (62,020 million USD (10-Q filed 2024-01-30, same value in 2 filing(s)))

- [ ] answer correct and complete   - [ ] evidence supports it   - [ ] category right

## t03 (temporal): What was NVIDIA's revenue in the first quarter of fiscal 2024?

- **Reference answer:** $7,192 million for the three months ended April 30, 2023.
- **Answerable:** True; documents needed: 1
- **Status:** verified
- Evidence 1: doc 9 NVDA 10-Q Q1 FY2024, section *ITEM 1. FINANCIAL STATEMENTS (UNAUDITED)* (3 occurrence(s)), [source](https://www.sec.gov/Archives/edgar/data/1045810/000104581023000093/nvda-20230430.htm)
  - snippet: `Revenue | $7,192 | $8,288`
  - context: ...IARIES CONDENSED CONSOLIDATED STATEMENTS OF INCOME (In millions, except per share data) (Unaudited) Three Months Ended April 30, | May 1, 2023 | 2022 Revenue | $7,192 | $8,288 Cost of revenue | 2,544 | 2,857 Gross profit | 4,648 | 5,431 Operating expenses Research and development | 1,875 | 1,618 Sales, general and administr...
- XBRL NVDA revenue Q1 FY2024 = 7192: **match** (7,192 million USD (10-Q filed 2023-05-26, same value in 2 filing(s)))

- [ ] answer correct and complete   - [ ] evidence supports it   - [ ] category right

## t04 (temporal): How many weeks did Apple's fiscal year 2023 have?

- **Reference answer:** 53 weeks (fiscal 2022 and 2021 had 52 weeks each); the extra week was in the first quarter of 2023.
- **Answerable:** True; documents needed: 1
- **Status:** verified
- Evidence 1: doc 15 AAPL 10-K FY2023, section *Item 7. Management's Discussion and Analysis of Financial Condition and Results of Operations* (2 occurrence(s)), [source](https://www.sec.gov/Archives/edgar/data/320193/000032019323000106/aapl-20230930.htm)
  - snippet: `The Company's fiscal year 2023 spanned 53 weeks, whereas fiscal years 2022 and 2021 spanned 52 weeks each`
  - context: ...fiscal quarter every five or six years to realign the Company's fiscal quarters with calendar quarters, which occurred in the first quarter of 2023. The Company's fiscal year 2023 spanned 53 weeks, whereas fiscal years 2022 and 2021 spanned 52 weeks each. Fiscal Year Highlights The Company's total net sales were $383.3 billion and net income was $97.0 billion during 2023. The Company's total net sales...

- [ ] answer correct and complete   - [ ] evidence supports it   - [ ] category right

## t05 (temporal): What was NVIDIA's revenue in Q2 FY24?

- **Reference answer:** $13,507 million for the three months ended July 30, 2023.
- **Answerable:** True; documents needed: 1
- **Status:** verified
- Evidence 1: doc 12 NVDA 10-Q Q2 FY2024, section *ITEM 1. FINANCIAL STATEMENTS (UNAUDITED)* (3 occurrence(s)), [source](https://www.sec.gov/Archives/edgar/data/1045810/000104581023000175/nvda-20230730.htm)
  - snippet: `Revenue | $13,507 | $6,704 | $20,699 | $14,992`
  - context: ...illions, except per share data) (Unaudited) Three Months Ended | Six Months Ended July 30, | July 31, | July 30, | July 31, 2023 | 2022 | 2023 | 2022 Revenue | $13,507 | $6,704 | $20,699 | $14,992 Cost of revenue | 4,045 | 3,789 | 6,589 | 6,646 Gross profit | 9,462 | 2,915 | 14,110 | 8,346 Operating expenses Research and development | 2,040 | 1...
- XBRL NVDA revenue Q2 FY2024 = 13507: **match** (13,507 million USD (10-Q filed 2023-08-28, same value in 2 filing(s)))

- [ ] answer correct and complete   - [ ] evidence supports it   - [ ] category right

## t06 (temporal): What was Microsoft's revenue in the quarter ended September 30, 2023?

- **Reference answer:** $56,517 million (first quarter of fiscal 2024).
- **Answerable:** True; documents needed: 1
- **Status:** verified
- Evidence 1: doc 13 MSFT 10-Q Q1 FY2024, section *Item 1 PART I. FINANCIAL INFORMATION* (1 occurrence(s)), [source](https://www.sec.gov/Archives/edgar/data/789019/000095017023054855/msft-20230930.htm)
  - snippet: `Total revenue | 56,517 | 50,122`
  - context: ...er share amounts) (Unaudited) Three Months Ended September 30, | 2023 | 2022 Revenue: Product | $15,535 | $15,741 Service and other | 40,982 | 34,381 Total revenue | 56,517 | 50,122 Cost of revenue: Product | 3,531 | 4,302 Service and other | 12,771 | 11,150 Total cost of revenue | 16,302 | 15,452 Gross margin | 40,215 | 34,670 R...
- XBRL MSFT revenue Q1 FY2024 = 56517: **match** (56,517 million USD (10-Q filed 2023-10-24, same value in 2 filing(s)))

- [ ] answer correct and complete   - [ ] evidence supports it   - [ ] category right

## t07 (temporal): What were Apple's net sales for the quarter ended March 30, 2024?

- **Reference answer:** $90,753 million (second quarter of fiscal 2024).
- **Answerable:** True; documents needed: 1
- **Status:** verified
- Evidence 1: doc 20 AAPL 10-Q Q2 FY2024, section *Item 1. Financial Statements* (1 occurrence(s)), [source](https://www.sec.gov/Archives/edgar/data/320193/000032019324000069/aapl-20240330.htm)
  - snippet: `Total net sales | 90,753 | 94,836 | 210,328 | 211,990`
  - context: ...l 1, 2023 | March 30, 2024 | April 1, 2023 Net sales: Products | $66,886 | $73,929 | $163,344 | $170,317 Services | 23,867 | 20,907 | 46,984 | 41,673 Total net sales | 90,753 | 94,836 | 210,328 | 211,990 Cost of sales: Products | 42,424 | 46,795 | 100,864 | 107,560 Services | 6,058 | 6,065 | 12,338 | 12,122 Total cost of sales | 48,482 | 52,860 | 113,...
- XBRL AAPL revenue Q2 FY2024 = 90753: **match** (90,753 million USD (10-Q filed 2024-05-03, same value in 2 filing(s)))

- [ ] answer correct and complete   - [ ] evidence supports it   - [ ] category right

## t08 (temporal): What was NVIDIA's revenue in the fourth quarter of fiscal 2024?

- **Reference answer:** $22,103 million, up 22% from Q3 and up 265% from Q4 of fiscal 2023.
- **Answerable:** True; documents needed: 1
- **Status:** verified
- Evidence 1: doc 19 NVDA 8-K Q4 FY2024, section *Exhibit 99.1* (2 occurrence(s)), [source](https://www.sec.gov/Archives/edgar/data/1045810/000104581024000028/0001045810-24-000028.txt)
  - snippet: `Revenue | $22,103 | $18,120 | $6,051 | Up 22% | Up 265%`
  - context: ...eholders of record on March 6, 2024. Q4 Fiscal 2024 Summary GAAP ($ in millions, except earnings per share) | Q4 FY24 | Q3 FY24 | Q4 FY23 | Q/Q | Y/Y Revenue | $22,103 | $18,120 | $6,051 | Up 22% | Up 265% Gross margin | 76.0% | 74.0% | 63.3% | Up 2.0 pts | Up 12.7 pts Operating expenses | $3,176 | $2,983 | $2,576 | Up 6% | Up 23% Operating income | $13...
- Drafting notes: Q4 revenue is not a separate XBRL fact in our scope, so this one has no xbrl check.

- [ ] answer correct and complete   - [ ] evidence supports it   - [ ] category right

## t09 (temporal): What was Microsoft's revenue in its latest fiscal year?

- **Reference answer:** $245,122 million in fiscal year 2024 (ended June 30, 2024), the latest year in the corpus.
- **Answerable:** True; documents needed: 1
- **Status:** verified
- Evidence 1: doc 21 MSFT 10-K FY2024, section *Item 7 ITEM 7. MANAGEMENT'S DISCUSSION AND ANALYSIS OF FINANCIAL CONDITION AND RESULTS OF OPERATIONS* (1 occurrence(s)), [source](https://www.sec.gov/Archives/edgar/data/789019/000095017024087843/msft-20240630.htm)
  - snippet: `Revenue | $245,122 | $211,915 | 16%`
  - context: ...publishers and news partners SUMMARY RESULTS OF OPERATIONS (In millions, except percentages and per share amounts) | 2024 | 2023 | Percentage Change Revenue | $245,122 | $211,915 | 16% Gross margin | 171,008 | 146,052 | 17% Operating income | 109,433 | 88,523 | 24% Net income | 88,136 | 72,361 | 22% Diluted earnings per share | 11.8...
- XBRL MSFT revenue FY2024 = 245122: **match** (245,122 million USD (10-K filed 2024-07-30, same value in 3 filing(s)))

- [ ] answer correct and complete   - [ ] evidence supports it   - [ ] category right

## t10 (temporal): How many weeks did Apple's first quarter of fiscal 2024 have compared with the first quarter of fiscal 2023?

- **Reference answer:** 13 weeks in Q1 fiscal 2024 versus 14 weeks in Q1 fiscal 2023.
- **Answerable:** True; documents needed: 1
- **Status:** verified
- Evidence 1: doc 17 AAPL 10-Q Q1 FY2024, section *Item 2. Management's Discussion and Analysis of Financial Condition and Results of Operations* (1 occurrence(s)), [source](https://www.sec.gov/Archives/edgar/data/320193/000032019324000006/aapl-20231230.htm)
  - snippet: `The Company's first quarter of 2024 included 13 weeks, compared to 14 weeks during the first quarter of 2023`
  - context: ...rters, which occurred in the first quarter of 2023. The Company's fiscal years 2024 and 2023 span 52 and 53 weeks, respectively. Quarterly Highlights The Company's first quarter of 2024 included 13 weeks, compared to 14 weeks during the first quarter of 2023. The Company's total net sales increased 2% or $2.4 billion during the first quarter of 2024 compared to the same quarter in 2023, driven primarily b...

- [ ] answer correct and complete   - [ ] evidence supports it   - [ ] category right

## r01 (relational): Who is NVIDIA's chief financial officer?

- **Reference answer:** Colette M. Kress, Executive Vice President and Chief Financial Officer (since 2013).
- **Answerable:** True; documents needed: 1
- **Status:** verified
- Evidence 1: doc 18 NVDA 10-K FY2024, section *Item 1. Business* (1 occurrence(s)), [source](https://www.sec.gov/Archives/edgar/data/1045810/000104581024000029/nvda-20240128.htm)
  - snippet: `Colette M. Kress | 56 | Executive Vice President and Chief Financial Officer`
  - context: ...cutive officers, their ages, and positions as of February 16, 2024: Name | Age | Position Jen-Hsun Huang | 60 | President and Chief Executive Officer Colette M. Kress | 56 | Executive Vice President and Chief Financial Officer Ajay K. Puri | 69 | Executive Vice President, Worldwide Field Operations Debora Shoquist | 69 | Executive Vice President, Operations Timothy S. Teter...

- [ ] answer correct and complete   - [ ] evidence supports it   - [ ] category right

## r02 (relational): Who is the chief financial officer of the company that acquired Activision Blizzard?

- **Reference answer:** Amy E. Hood, Executive Vice President and Chief Financial Officer of Microsoft, which completed the acquisition on October 13, 2023.
- **Answerable:** True; documents needed: 1
- **Status:** verified
- Evidence 1: doc 21 MSFT 10-K FY2024, section *Item 7 ITEM 7. MANAGEMENT'S DISCUSSION AND ANALYSIS OF FINANCIAL CONDITION AND RESULTS OF OPERATIONS* (2 occurrence(s)), [source](https://www.sec.gov/Archives/edgar/data/789019/000095017024087843/msft-20240630.htm)
  - snippet: `On October 13, 2023, we completed our acquisition of Activision Blizzard`
  - context: ...Activision Blizzard content from third-party to first-party. -Search and news advertising revenue excluding traffic acquisition costs increased 12%. On October 13, 2023, we completed our acquisition of Activision Blizzard for a total purchase price of $75.4 billion, consisting primarily of cash. The financial results of Activision Blizzard have been included in our con...
- Evidence 2: doc 21 MSFT 10-K FY2024, section *Item 1 Note About Forward-Looking Statements* (1 occurrence(s)), [source](https://www.sec.gov/Archives/edgar/data/789019/000095017024087843/msft-20240630.htm)
  - snippet: `Amy E. Hood | 52 | Executive Vice President and Chief Financial Officer`
  - context: ...hoff | 51 | Executive Vice President and Chief Commercial Officer Kathleen T. Hogan | 58 | Executive Vice President and Chief Human Resources Officer Amy E. Hood | 52 | Executive Vice President and Chief Financial Officer Takeshi Numoto | 53 | Executive Vice President and Chief Marketing Officer Bradford L. Smith | 65 | Vice Chair and President Christopher D. Young | 5...
- Drafting notes: Two hops (acquirer, then its CFO); both facts are in the same 10-K, so it is relational, not multi_hop.

- [ ] answer correct and complete   - [ ] evidence supports it   - [ ] category right

## r03 (relational): What are Apple's reportable segments?

- **Reference answer:** Americas, Europe, Greater China, Japan and Rest of Asia Pacific (Apple manages its business on a geographic basis).
- **Answerable:** True; documents needed: 1
- **Status:** verified
- Evidence 1: doc 24 AAPL 10-K FY2024, section *Item 1. Business* (2 occurrence(s)), [source](https://www.sec.gov/Archives/edgar/data/320193/000032019324000123/aapl-20240928.htm)
  - snippet: `The Company's reportable segments consist of the Americas, Europe, Greater China, Japan and Rest of Asia Pacific`
  - context: ...rd®, a co-branded credit card, and Apple Pay®, a cashless payment service. Segments The Company manages its business primarily on a geographic basis. The Company's reportable segments consist of the Americas, Europe, Greater China, Japan and Rest of Asia Pacific. Americas includes both North and South America. Europe includes European countries, as well as India, the Middle East and Africa. Greater China incl...

- [ ] answer correct and complete   - [ ] evidence supports it   - [ ] category right

## r04 (relational): What segments does Microsoft report?

- **Reference answer:** Three segments - Productivity and Business Processes, Intelligent Cloud, and More Personal Computing.
- **Answerable:** True; documents needed: 1
- **Status:** verified
- Evidence 1: doc 21 MSFT 10-K FY2024, section *Item 1 Note About Forward-Looking Statements* (1 occurrence(s)), [source](https://www.sec.gov/Archives/edgar/data/789019/000095017024087843/msft-20240630.htm)
  - snippet: `three segments: Productivity and Business Processes, Intelligent Cloud, and More Personal Computing`
  - context: ...ing, balancing the needs of the business, team, and individual. OPERATING SEGMENTS We operate our business and report our financial performance using three segments: Productivity and Business Processes, Intelligent Cloud, and More Personal Computing. Our segments provide management with a comprehensive financial view of our key businesses. The segments enable the alignment of strategies and objec...

- [ ] answer correct and complete   - [ ] evidence supports it   - [ ] category right

## r05 (relational): Which company did NVIDIA agree to buy from SoftBank, and what happened to the deal?

- **Reference answer:** Arm Limited. The agreement was terminated in February 2022 because of significant regulatory challenges, and NVIDIA recorded a $1.35 billion acquisition termination cost in fiscal 2023.
- **Answerable:** True; documents needed: 1
- **Status:** verified
- Evidence 1: doc 8 NVDA 10-K FY2023, section *ITEM 1. BUSINESS* (1 occurrence(s)), [source](https://www.sec.gov/Archives/edgar/data/1045810/000104581023000017/nvda-20230129.htm)
  - snippet: `NVIDIA would have acquired Arm Limited, or Arm, from SoftBank`
  - context: ...Purchase Agreement In February 2022, NVIDIA and SoftBank Group Corp., or SoftBank, announced the termination of the Share Purchase Agreement whereby NVIDIA would have acquired Arm Limited, or Arm, from SoftBank. The parties agreed to terminate because of significant regulatory challenges preventing the completion of the transaction. We recorded an acquisitio...
- Evidence 2: doc 8 NVDA 10-K FY2023, section *ITEM 1. BUSINESS* (4 occurrence(s)), [source](https://www.sec.gov/Archives/edgar/data/1045810/000104581023000017/nvda-20230129.htm)
  - snippet: `We recorded an acquisition termination cost of $1.35 billion in fiscal year 2023`
  - context: ...ed, or Arm, from SoftBank. The parties agreed to terminate because of significant regulatory challenges preventing the completion of the transaction. We recorded an acquisition termination cost of $1.35 billion in fiscal year 2023 reflecting the write-off of the prepayment provided at signing. Our Businesses We report our business results in two segments. The Compute & Networki...

- [ ] answer correct and complete   - [ ] evidence supports it   - [ ] category right

## r06 (relational): Which networking company did NVIDIA acquire in 2020?

- **Reference answer:** Mellanox; the acquisition expanded NVIDIA into networking and led to the data processing unit (DPU).
- **Answerable:** True; documents needed: 1
- **Status:** verified
- Evidence 1: doc 18 NVDA 10-K FY2024, section *Item 1. Business* (1 occurrence(s)), [source](https://www.sec.gov/Archives/edgar/data/1045810/000104581024000029/nvda-20240128.htm)
  - snippet: `Our acquisition of Mellanox in 2020 expanded our innovation canvas to include networking`
  - context: ...our first Tensor Core GPU in 2017, built from the ground-up for the new era of AI, and our first autonomous driving system-on-chips, or SoC, in 2018. Our acquisition of Mellanox in 2020 expanded our innovation canvas to include networking and led to the introduction of a new processor class - the data processing unit, or DPU. Over the past 5 years, we have built full software stacks th...

- [ ] answer correct and complete   - [ ] evidence supports it   - [ ] category right

## r07 (relational): Who is Apple's independent auditor?

- **Reference answer:** Ernst & Young LLP (San Jose, California), Apple's auditor since 2009.
- **Answerable:** True; documents needed: 1
- **Status:** verified
- Evidence 1: doc 24 AAPL 10-K FY2024, section *Item 8. Financial Statements and Supplementary Data* (1 occurrence(s)), [source](https://www.sec.gov/Archives/edgar/data/320193/000032019324000123/aapl-20240928.htm)
  - snippet: `/s/ Ernst & Young LLP We have served as the Company's auditor since 2009`
  - context: ...pany's tax personnel. In addition, we evaluated the Company's disclosure in relation to these matters included in Note 7 to the financial statements. /s/ Ernst & Young LLP We have served as the Company's auditor since 2009. San Jose, California November 1, 2024 Report of Independent Registered Public Accounting Firm To the Shareholders and the Board of Directors of Appl...

- [ ] answer correct and complete   - [ ] evidence supports it   - [ ] category right

## r08 (relational): Who signed Apple's fiscal 2024 annual report as chief financial officer?

- **Reference answer:** Luca Maestri, Senior Vice President, Chief Financial Officer (dated November 1, 2024).
- **Answerable:** True; documents needed: 1
- **Status:** verified
- Evidence 1: doc 24 AAPL 10-K FY2024, section *Item 16. Form 10-K Summary* (1 occurrence(s)), [source](https://www.sec.gov/Archives/edgar/data/320193/000032019324000123/aapl-20240928.htm)
  - snippet: `Luca Maestri Senior Vice President, Chief Financial Officer`
  - context: ...used this report to be signed on its behalf by the undersigned, thereunto duly authorized. Date: November 1, 2024 | Apple Inc. By: | /s/ Luca Maestri Luca Maestri Senior Vice President, Chief Financial Officer Power of Attorney KNOW ALL PERSONS BY THESE PRESENTS, that each person whose signature appears below constitutes and appoints Timothy D. Cook and Luc...

- [ ] answer correct and complete   - [ ] evidence supports it   - [ ] category right

## m01 (multi_hop): Did Apple's R&D spending grow faster than its revenue from fiscal 2022 to fiscal 2023?

- **Reference answer:** Yes. R&D rose from $26,251 million to $29,915 million (+14.0%) while total net sales fell from $394,328 million to $383,285 million (-2.8%).
- **Answerable:** True; documents needed: 2
- **Status:** verified
- Evidence 1: doc 6 AAPL 10-K FY2022, section *Item 7. Management's Discussion and Analysis of Financial Condition and Results of Operations* (1 occurrence(s)), [source](https://www.sec.gov/Archives/edgar/data/320193/000032019322000108/aapl-20220924.htm)
  - snippet: `Research and development | $26,251 | 20%`
  - context: ...d pressure. Operating Expenses Operating expenses for 2022, 2021 and 2020 were as follows (dollars in millions): 2022 | Change | 2021 | Change | 2020 Research and development | $26,251 | 20% | $21,914 | 17% | $18,752 Percentage of total net sales | 7% | 6% | 7% Selling, general and administrative | $25,094 | 14% | $21,973 | 10% | $19,916...
- Evidence 2: doc 15 AAPL 10-K FY2023, section *Item 8. Financial Statements and Supplementary Data* (1 occurrence(s)), [source](https://www.sec.gov/Archives/edgar/data/320193/000032019323000106/aapl-20230930.htm)
  - snippet: `Total net sales | 383,285 | 394,328 | 365,817`
  - context: ...September 30, 2023 | September 24, 2022 | September 25, 2021 Net sales: Products | $298,085 | $316,199 | $297,392 Services | 85,200 | 78,129 | 68,425 Total net sales | 383,285 | 394,328 | 365,817 Cost of sales: Products | 189,282 | 201,471 | 192,266 Services | 24,855 | 22,075 | 20,715 Total cost of sales | 214,137 | 223,546 | 212,981 Gross mar...
- Evidence 3: doc 15 AAPL 10-K FY2023, section *Item 7. Management's Discussion and Analysis of Financial Condition and Results of Operations* (1 occurrence(s)), [source](https://www.sec.gov/Archives/edgar/data/320193/000032019323000106/aapl-20230930.htm)
  - snippet: `Research and development | $29,915`
  - context: ...d pressure. Operating Expenses Operating expenses for 2023, 2022 and 2021 were as follows (dollars in millions): 2023 | Change | 2022 | Change | 2021 Research and development | $29,915 | 14% | $26,251 | 20% | $21,914 Percentage of total net sales | 8% | 7% | 6% Selling, general and administrative | $24,932 | (1)% | $25,094 | 14% | $...
- XBRL AAPL rd_expense FY2022 = 26251: **match** (26,251 million USD (10-K filed 2022-10-28, same value in 3 filing(s)))
- XBRL AAPL rd_expense FY2023 = 29915: **match** (29,915 million USD (10-K filed 2023-11-03, same value in 3 filing(s)))
- XBRL AAPL revenue FY2022 = 394328: **match** (394,328 million USD (10-K filed 2022-10-28, same value in 3 filing(s)))
- XBRL AAPL revenue FY2023 = 383285: **match** (383,285 million USD (10-K filed 2023-11-03, same value in 3 filing(s)))
- Drafting notes: Growth rates computed in Python from the XBRL values (13.96% and -2.80%).

- [ ] answer correct and complete   - [ ] evidence supports it   - [ ] category right

## m02 (multi_hop): Which of Apple, Microsoft and NVIDIA had the highest revenue in fiscal 2024?

- **Reference answer:** Apple: $391,035 million, ahead of Microsoft ($245,122 million) and NVIDIA ($60,922 million). Note that the fiscal years end on different dates (September 28, 2024; June 30, 2024; January 28, 2024).
- **Answerable:** True; documents needed: 3
- **Status:** verified
- Evidence 1: doc 24 AAPL 10-K FY2024, section *Item 7. Management's Discussion and Analysis of Financial Condition and Results of Operations* (4 occurrence(s)), [source](https://www.sec.gov/Archives/edgar/data/320193/000032019324000123/aapl-20240928.htm)
  - snippet: `Total net sales | $391,035`
  - context: ...China | 66,952 | (8)% | 72,559 | (2)% | 74,200 Japan | 25,052 | 3% | 24,257 | (7)% | 25,977 Rest of Asia Pacific | 30,658 | 4% | 29,615 | 1% | 29,375 Total net sales | $391,035 | 2% | $383,285 | (3)% | $394,328 Americas Americas net sales increased during 2024 compared to 2023 due primarily to higher net sales of Services. E...
- Evidence 2: doc 21 MSFT 10-K FY2024, section *Item 7 ITEM 7. MANAGEMENT'S DISCUSSION AND ANALYSIS OF FINANCIAL CONDITION AND RESULTS OF OPERATIONS* (1 occurrence(s)), [source](https://www.sec.gov/Archives/edgar/data/789019/000095017024087843/msft-20240630.htm)
  - snippet: `Revenue | $245,122 | $211,915 | 16%`
  - context: ...publishers and news partners SUMMARY RESULTS OF OPERATIONS (In millions, except percentages and per share amounts) | 2024 | 2023 | Percentage Change Revenue | $245,122 | $211,915 | 16% Gross margin | 171,008 | 146,052 | 17% Operating income | 109,433 | 88,523 | 24% Net income | 88,136 | 72,361 | 22% Diluted earnings per share | 11.8...
- Evidence 3: doc 18 NVDA 10-K FY2024, section *Item 7. Management's Discussion and Analysis of Financial Condition and Results of Operations* (1 occurrence(s)), [source](https://www.sec.gov/Archives/edgar/data/1045810/000104581024000029/nvda-20240128.htm)
  - snippet: `Revenue | $60,922 | $26,974 | Up 126%`
  - context: ...e other uncertainty for our business. Fiscal Year 2024 Summary Year Ended Jan 28, 2024 | Jan 29, 2023 | Change ($ in millions, except per share data) Revenue | $60,922 | $26,974 | Up 126% Gross margin | 72.7% | 56.9% | Up 15.8 pts Operating expenses | $11,329 | $11,132 | Up 2% Operating income | $32,972 | $4,224 | Up 681% Net income |...
- XBRL AAPL revenue FY2024 = 391035: **match** (391,035 million USD (10-K filed 2024-11-01, same value in 3 filing(s)))
- XBRL MSFT revenue FY2024 = 245122: **match** (245,122 million USD (10-K filed 2024-07-30, same value in 3 filing(s)))
- XBRL NVDA revenue FY2024 = 60922: **match** (60,922 million USD (10-K filed 2024-02-21, same value in 3 filing(s)))

- [ ] answer correct and complete   - [ ] evidence supports it   - [ ] category right

## m03 (multi_hop): By how much did NVIDIA's revenue grow from fiscal 2023 to fiscal 2024?

- **Reference answer:** From $26,974 million to $60,922 million, an increase of $33,948 million or about 126%.
- **Answerable:** True; documents needed: 2
- **Status:** verified
- Evidence 1: doc 8 NVDA 10-K FY2023, section *ITEM 7. MANAGEMENT'S DISCUSSION AND ANALYSIS OF FINANCIAL CONDITION AND RESULTS OF OPERATIONS* (1 occurrence(s)), [source](https://www.sec.gov/Archives/edgar/data/1045810/000104581023000017/nvda-20230129.htm)
  - snippet: `Revenue | $26,974 | $26,914 | -%`
  - context: ...epayment provided at signing. Fiscal Year 2023 Summary Year Ended January 29, 2023 | January 30, 2022 | Change ($ in millions, except per share data) Revenue | $26,974 | $26,914 | -% Gross margin | 56.9% | 64.9% | Down 8.0 pts Operating expenses | $11,132 | $7,434 | Up 50% Income from operations | $4,224 | $10,041 | Down 58% Net i...
- Evidence 2: doc 18 NVDA 10-K FY2024, section *Item 7. Management's Discussion and Analysis of Financial Condition and Results of Operations* (1 occurrence(s)), [source](https://www.sec.gov/Archives/edgar/data/1045810/000104581024000029/nvda-20240128.htm)
  - snippet: `Revenue | $60,922 | $26,974 | Up 126%`
  - context: ...e other uncertainty for our business. Fiscal Year 2024 Summary Year Ended Jan 28, 2024 | Jan 29, 2023 | Change ($ in millions, except per share data) Revenue | $60,922 | $26,974 | Up 126% Gross margin | 72.7% | 56.9% | Up 15.8 pts Operating expenses | $11,329 | $11,132 | Up 2% Operating income | $32,972 | $4,224 | Up 681% Net income |...
- XBRL NVDA revenue FY2023 = 26974: **match** (26,974 million USD (10-K filed 2023-02-24, same value in 3 filing(s)))
- XBRL NVDA revenue FY2024 = 60922: **match** (60,922 million USD (10-K filed 2024-02-21, same value in 3 filing(s)))
- Drafting notes: The FY2024 10-K alone also contains both numbers; the FY2023 10-K is the original source of the FY2023 value.

- [ ] answer correct and complete   - [ ] evidence supports it   - [ ] category right

## m04 (multi_hop): How did Microsoft's net income change between fiscal 2022 and fiscal 2024?

- **Reference answer:** It rose from $72,738 million (FY2022) to $88,136 million (FY2024), about +21.2%; FY2023 was slightly lower at $72,361 million.
- **Answerable:** True; documents needed: 2
- **Status:** verified
- Evidence 1: doc 4 MSFT 10-K FY2022, section *Item 7 ITEM 7. MANAGEMENT'S DISCUSSION AND ANALYSIS OF FINANCIAL CONDITION AND RESULTS OF OPERATIONS* (2 occurrence(s)), [source](https://www.sec.gov/Archives/edgar/data/789019/000156459022026876/msft-10k_20220630.htm)
  - snippet: `Net income | 72,738`
  - context: ...| 2022 | 2021 | Percentage Change Revenue | $198,270 | $168,088 | 18% Gross margin | 135,620 | 115,856 | 17% Operating income | 83,383 | 69,916 | 19% Net income | 72,738 | 61,271 | 19% Diluted earnings per share | 9.65 | 8.05 | 20% Adjusted net income (non-GAAP) | 69,447 | 60,651 | 15% Adjusted diluted earnings per sh...
- Evidence 2: doc 21 MSFT 10-K FY2024, section *Item 7 ITEM 7. MANAGEMENT'S DISCUSSION AND ANALYSIS OF FINANCIAL CONDITION AND RESULTS OF OPERATIONS* (2 occurrence(s)), [source](https://www.sec.gov/Archives/edgar/data/789019/000095017024087843/msft-20240630.htm)
  - snippet: `Net income | 88,136`
  - context: ...2024 | 2023 | Percentage Change Revenue | $245,122 | $211,915 | 16% Gross margin | 171,008 | 146,052 | 17% Operating income | 109,433 | 88,523 | 24% Net income | 88,136 | 72,361 | 22% Diluted earnings per share | 11.80 | 9.68 | 22% Adjusted gross margin (non-GAAP) | 171,008 | 146,204 | 17% Adjusted operating income (...
- XBRL MSFT net_income FY2022 = 72738: **match** (72,738 million USD (10-K filed 2022-07-28, same value in 3 filing(s)))
- XBRL MSFT net_income FY2023 = 72361: **match** (72,361 million USD (10-K filed 2023-07-27, same value in 3 filing(s)))
- XBRL MSFT net_income FY2024 = 88136: **match** (88,136 million USD (10-K filed 2024-07-30, same value in 3 filing(s)))

- [ ] answer correct and complete   - [ ] evidence supports it   - [ ] category right

## m05 (multi_hop): Compare the gross margin percentage of Apple and NVIDIA in fiscal 2024.

- **Reference answer:** NVIDIA about 72.7% ($44,301 million gross profit on $60,922 million revenue) versus Apple about 46.2% ($180,683 million on $391,035 million).
- **Answerable:** True; documents needed: 2
- **Status:** verified
- Evidence 1: doc 18 NVDA 10-K FY2024, section *Item 7. Management's Discussion and Analysis of Financial Condition and Results of Operations* (1 occurrence(s)), [source](https://www.sec.gov/Archives/edgar/data/1045810/000104581024000029/nvda-20240128.htm)
  - snippet: `Gross margin | 72.7% | 56.9% | Up 15.8 pts`
  - context: ...Fiscal Year 2024 Summary Year Ended Jan 28, 2024 | Jan 29, 2023 | Change ($ in millions, except per share data) Revenue | $60,922 | $26,974 | Up 126% Gross margin | 72.7% | 56.9% | Up 15.8 pts Operating expenses | $11,329 | $11,132 | Up 2% Operating income | $32,972 | $4,224 | Up 681% Net income | $29,760 | $4,368 | Up 581% Net income per d...
- Evidence 2: doc 24 AAPL 10-K FY2024, section *Item 7. Management's Discussion and Analysis of Financial Condition and Results of Operations* (1 occurrence(s)), [source](https://www.sec.gov/Archives/edgar/data/320193/000032019324000123/aapl-20240928.htm)
  - snippet: `Total gross margin | $180,683`
  - context: ...were as follows (dollars in millions): 2024 | 2023 | 2022 Gross margin: Products | $109,633 | $108,803 | $114,728 Services | 71,050 | 60,345 | 56,054 Total gross margin | $180,683 | $169,148 | $170,782 Gross margin percentage: Products | 37.2% | 36.5% | 36.3% Services | 73.9% | 70.8% | 71.7% Total gross margin percentage | 46.2...
- XBRL NVDA gross_profit FY2024 = 44301: **match** (44,301 million USD (10-K filed 2024-02-21, same value in 3 filing(s)))
- XBRL NVDA revenue FY2024 = 60922: **match** (60,922 million USD (10-K filed 2024-02-21, same value in 3 filing(s)))
- XBRL AAPL gross_profit FY2024 = 180683: **match** (180,683 million USD (10-K filed 2024-11-01, same value in 3 filing(s)))
- XBRL AAPL revenue FY2024 = 391035: **match** (391,035 million USD (10-K filed 2024-11-01, same value in 3 filing(s)))
- Drafting notes: Percentages computed in Python (72.72% and 46.21%).

- [ ] answer correct and complete   - [ ] evidence supports it   - [ ] category right

## m06 (multi_hop): How did Microsoft's R&D spending as a share of revenue develop from fiscal 2022 to fiscal 2024?

- **Reference answer:** About 12% in FY2022 ($24,512M of $198,270M), 13% in FY2023 ($27,195M of $211,915M) and 12% in FY2024 ($29,510M of $245,122M).
- **Answerable:** True; documents needed: 2
- **Status:** verified
- Evidence 1: doc 11 MSFT 10-K FY2023, section *Item 7 ITEM 7. MANAGEMENT'S DISCUSSION AND ANALYSIS OF FINANCIAL CONDITION AND RESULTS OF OPERATIONS* (1 occurrence(s)), [source](https://www.sec.gov/Archives/edgar/data/789019/000095017023035122/msft-20230630.htm)
  - snippet: `Research and development | $27,195 | $24,512 | 11% As a percent of revenue | 13% | 12% | 1ppt`
  - context: ...orable foreign currency impact of 2%. OPERATING EXPENSES Research and Development (In millions, except percentages) | 2023 | 2022 | Percentage Change Research and development | $27,195 | $24,512 | 11% As a percent of revenue | 13% | 12% | 1ppt Research and development expenses include payroll, employee benefits, stock-based compensation expense, and other headcount-related expenses associat...
- Evidence 2: doc 21 MSFT 10-K FY2024, section *Item 7 ITEM 7. MANAGEMENT'S DISCUSSION AND ANALYSIS OF FINANCIAL CONDITION AND RESULTS OF OPERATIONS* (1 occurrence(s)), [source](https://www.sec.gov/Archives/edgar/data/789019/000095017024087843/msft-20240630.htm)
  - snippet: `Research and development | $29,510 | $27,195 | 9% As a percent of revenue | 12% | 13% | (1)ppt`
  - context: ...the Activision Blizzard acquisition. OPERATING EXPENSES Research and Development (In millions, except percentages) | 2024 | 2023 | Percentage Change Research and development | $29,510 | $27,195 | 9% As a percent of revenue | 12% | 13% | (1)ppt Research and development expenses include payroll, employee benefits, stock-based compensation expense, and other headcount-related expenses associat...
- XBRL MSFT rd_expense FY2022 = 24512: **match** (24,512 million USD (10-K filed 2022-07-28, same value in 3 filing(s)))
- XBRL MSFT rd_expense FY2023 = 27195: **match** (27,195 million USD (10-K filed 2023-07-27, same value in 3 filing(s)))
- XBRL MSFT rd_expense FY2024 = 29510: **match** (29,510 million USD (10-K filed 2024-07-30, same value in 3 filing(s)))
- Drafting notes: Exact shares computed in Python - 12.36%, 12.83%, 12.04%.

- [ ] answer correct and complete   - [ ] evidence supports it   - [ ] category right

## m07 (multi_hop): Did Apple's net income rise or fall each year from fiscal 2022 to fiscal 2024?

- **Reference answer:** It fell each year - $99,803 million (FY2022), $96,995 million (FY2023), $93,736 million (FY2024).
- **Answerable:** True; documents needed: 2
- **Status:** verified
- Evidence 1: doc 15 AAPL 10-K FY2023, section *Item 8. Financial Statements and Supplementary Data* (3 occurrence(s)), [source](https://www.sec.gov/Archives/edgar/data/320193/000032019323000106/aapl-20230930.htm)
  - snippet: `Net income | $96,995 | $99,803 | $94,680`
  - context: ...( 565 ) | ( 334 ) | 258 Income before provision for income taxes | 113,736 | 119,103 | 109,207 Provision for income taxes | 16,741 | 19,300 | 14,527 Net income | $96,995 | $99,803 | $94,680 Earnings per share: Basic | $6.16 | $6.15 | $5.67 Diluted | $6.13 | $6.11 | $5.61 Shares used in computing earnings per share: Basic | 15,744,231 | 1...
- Evidence 2: doc 24 AAPL 10-K FY2024, section *Item 8. Financial Statements and Supplementary Data* (3 occurrence(s)), [source](https://www.sec.gov/Archives/edgar/data/320193/000032019324000123/aapl-20240928.htm)
  - snippet: `Net income | $93,736`
  - context: ...269 | ( 565 ) | ( 334 ) Income before provision for income taxes | 123,485 | 113,736 | 119,103 Provision for income taxes | 29,749 | 16,741 | 19,300 Net income | $93,736 | $96,995 | $99,803 Earnings per share: Basic | $6.11 | $6.16 | $6.15 Diluted | $6.08 | $6.13 | $6.11 Shares used in computing earnings per share: Ba...
- XBRL AAPL net_income FY2022 = 99803: **match** (99,803 million USD (10-K filed 2022-10-28, same value in 3 filing(s)))
- XBRL AAPL net_income FY2023 = 96995: **match** (96,995 million USD (10-K filed 2023-11-03, same value in 3 filing(s)))
- XBRL AAPL net_income FY2024 = 93736: **match** (93,736 million USD (10-K filed 2024-11-01, same value in 3 filing(s)))

- [ ] answer correct and complete   - [ ] evidence supports it   - [ ] category right

## m08 (multi_hop): What was Microsoft's total revenue in the first two quarters of fiscal 2024 combined?

- **Reference answer:** $118,537 million = $56,517 million (Q1, ended September 30, 2023) + $62,020 million (Q2, ended December 31, 2023).
- **Answerable:** True; documents needed: 2
- **Status:** verified
- Evidence 1: doc 13 MSFT 10-Q Q1 FY2024, section *Item 1 PART I. FINANCIAL INFORMATION* (1 occurrence(s)), [source](https://www.sec.gov/Archives/edgar/data/789019/000095017023054855/msft-20230930.htm)
  - snippet: `Total revenue | 56,517 | 50,122`
  - context: ...er share amounts) (Unaudited) Three Months Ended September 30, | 2023 | 2022 Revenue: Product | $15,535 | $15,741 Service and other | 40,982 | 34,381 Total revenue | 56,517 | 50,122 Cost of revenue: Product | 3,531 | 4,302 Service and other | 12,771 | 11,150 Total cost of revenue | 16,302 | 15,452 Gross margin | 40,215 | 34,670 R...
- Evidence 2: doc 16 MSFT 10-Q Q2 FY2024, section *Item 1 PART I. FINANCIAL INFORMATION* (1 occurrence(s)), [source](https://www.sec.gov/Archives/edgar/data/789019/000095017024008814/msft-20231231.htm)
  - snippet: `Total revenue | 62,020 | 52,747 | 118,537 | 102,869`
  - context: ...December 31, 2023 | 2022 | 2023 | 2022 Revenue: Product | $18,941 | $16,517 | $34,476 | $32,258 Service and other | 43,079 | 36,230 | 84,061 | 70,611 Total revenue | 62,020 | 52,747 | 118,537 | 102,869 Cost of revenue: Product | 5,964 | 5,690 | 9,495 | 9,992 Service and other | 13,659 | 11,798 | 26,430 | 22,948 Total cost of revenue | 19,623 | 17,48...
- XBRL MSFT revenue Q1 FY2024 = 56517: **match** (56,517 million USD (10-Q filed 2023-10-24, same value in 2 filing(s)))
- XBRL MSFT revenue Q2 FY2024 = 62020: **match** (62,020 million USD (10-Q filed 2024-01-30, same value in 2 filing(s)))

- [ ] answer correct and complete   - [ ] evidence supports it   - [ ] category right

## m09 (multi_hop): Whose R&D expenses grew faster from fiscal 2023 to fiscal 2024, NVIDIA's or Microsoft's?

- **Reference answer:** NVIDIA's - up 18.2% ($7,339M to $8,675M) versus Microsoft's 8.5% ($27,195M to $29,510M).
- **Answerable:** True; documents needed: 2
- **Status:** verified
- Evidence 1: doc 18 NVDA 10-K FY2024, section *Item 7. Management's Discussion and Analysis of Financial Condition and Results of Operations* (1 occurrence(s)), [source](https://www.sec.gov/Archives/edgar/data/1045810/000104581024000029/nvda-20240128.htm)
  - snippet: `Research and development expenses | $8,675 | $7,339 | $1,336 | 18%`
  - context: ...and 7.5% in fiscal years 2024 and 2023, respectively. Operating Expenses Year Ended Jan 28, 2024 | Jan 29, 2023 | $ Change | % Change ($ in millions) Research and development expenses | $8,675 | $7,339 | $1,336 | 18% % of net revenue | 14.2% | 27.2% Sales, general and administrative expenses | 2,654 | 2,440 | 214 | 9% % of net revenue | 4.4% | 9.1% Acquisition ter...
- Evidence 2: doc 21 MSFT 10-K FY2024, section *Item 7 ITEM 7. MANAGEMENT'S DISCUSSION AND ANALYSIS OF FINANCIAL CONDITION AND RESULTS OF OPERATIONS* (1 occurrence(s)), [source](https://www.sec.gov/Archives/edgar/data/789019/000095017024087843/msft-20240630.htm)
  - snippet: `Research and development | $29,510 | $27,195 | 9%`
  - context: ...the Activision Blizzard acquisition. OPERATING EXPENSES Research and Development (In millions, except percentages) | 2024 | 2023 | Percentage Change Research and development | $29,510 | $27,195 | 9% As a percent of revenue | 12% | 13% | (1)ppt Research and development expenses include payroll, employee benefits, stock-based compensation expense,...
- XBRL NVDA rd_expense FY2023 = 7339: **match** (7,339 million USD (10-K filed 2023-02-24, same value in 3 filing(s)))
- XBRL NVDA rd_expense FY2024 = 8675: **match** (8,675 million USD (10-K filed 2024-02-21, same value in 3 filing(s)))
- XBRL MSFT rd_expense FY2023 = 27195: **match** (27,195 million USD (10-K filed 2023-07-27, same value in 3 filing(s)))
- XBRL MSFT rd_expense FY2024 = 29510: **match** (29,510 million USD (10-K filed 2024-07-30, same value in 3 filing(s)))
- Drafting notes: The filings round to 18% and 9%; Python gives 18.20% and 8.51%.

- [ ] answer correct and complete   - [ ] evidence supports it   - [ ] category right

## m10 (multi_hop): By what factor did NVIDIA's Data Center revenue grow from fiscal 2022 to fiscal 2024?

- **Reference answer:** About 4.5 times - from $10,613 million (FY2022) to $47,525 million (FY2024).
- **Answerable:** True; documents needed: 2
- **Status:** verified
- Evidence 1: doc 2 NVDA 10-K FY2022, section *ITEM 15. EXHIBITS AND FINANCIAL STATEMENT SCHEDULES* (1 occurrence(s)), [source](https://www.sec.gov/Archives/edgar/data/1045810/000104581022000036/nvda-20220130.htm)
  - snippet: `Data Center | 10,613 | 6,696 | 2,983`
  - context: ...lized markets we serve: Year Ended January 30, 2022 | January 31, 2021 | January 26, 2020 Revenue: | (In millions) Gaming | $12,462 | $7,759 | $5,518 Data Center | 10,613 | 6,696 | 2,983 Professional Visualization | 2,111 | 1,053 | 1,212 Automotive | 566 | 536 | 700 OEM & Other | 1,162 | 631 | 505 Total revenue | $26,914 | $16,675 | $...
- Evidence 2: doc 18 NVDA 10-K FY2024, section *Item 15. Exhibit and Financial Statement Schedules* (1 occurrence(s)), [source](https://www.sec.gov/Archives/edgar/data/1045810/000104581024000029/nvda-20240128.htm)
  - snippet: `Data Center | $47,525 | $15,005 | $10,613`
  - context: ...pertaining to our revenue by each of the specialized markets we serve: Year Ended Jan 28, 2024 | Jan 29, 2023 | Jan 30, 2022 Revenue: | (In millions) Data Center | $47,525 | $15,005 | $10,613 Gaming | 10,447 | 9,067 | 12,462 Professional Visualization | 1,553 | 1,544 | 2,111 Automotive | 1,091 | 903 | 566 OEM and Other | 306 | 455 | 1,162...
- Drafting notes: Segment-market revenue is not among our XBRL key metrics; ratio computed in Python (4.48).

- [ ] answer correct and complete   - [ ] evidence supports it   - [ ] category right

## m11 (multi_hop): How did Apple's number of employees change from fiscal 2022 to fiscal 2023?

- **Reference answer:** It fell from approximately 164,000 (September 24, 2022) to approximately 161,000 full-time equivalent employees (September 30, 2023).
- **Answerable:** True; documents needed: 2
- **Status:** verified
- Evidence 1: doc 6 AAPL 10-K FY2022, section *Item 1. Business* (1 occurrence(s)), [source](https://www.sec.gov/Archives/edgar/data/320193/000032019322000108/aapl-20220924.htm)
  - snippet: `As of September 24, 2022, the Company had approximately 164,000 full-time equivalent employees`
  - context: ...ieves it has a talented, motivated and dedicated team, and works to create an inclusive, safe and supportive environment for all of its team members. As of September 24, 2022, the Company had approximately 164,000 full-time equivalent employees. Workplace Practices and Policies The Company is an equal opportunity employer committed to inclusion and diversity and to providing a workplace free...
- Evidence 2: doc 15 AAPL 10-K FY2023, section *Item 1. Business* (1 occurrence(s)), [source](https://www.sec.gov/Archives/edgar/data/320193/000032019323000106/aapl-20230930.htm)
  - snippet: `As of September 30, 2023, the Company had approximately 161,000 full-time equivalent employees`
  - context: ...ieves it has a talented, motivated and dedicated team, and works to create an inclusive, safe and supportive environment for all of its team members. As of September 30, 2023, the Company had approximately 161,000 full-time equivalent employees. Workplace Practices and Policies The Company is an equal opportunity employer committed to inclusion and diversity and to providing a workplace free...

- [ ] answer correct and complete   - [ ] evidence supports it   - [ ] category right

## m12 (multi_hop): How many people did Microsoft and NVIDIA employ at the end of fiscal 2024?

- **Reference answer:** Microsoft about 228,000 full-time (June 30, 2024); NVIDIA about 29,600 in 36 countries (end of fiscal 2024).
- **Answerable:** True; documents needed: 2
- **Status:** verified
- Evidence 1: doc 21 MSFT 10-K FY2024, section *Item 1 Note About Forward-Looking Statements* (1 occurrence(s)), [source](https://www.sec.gov/Archives/edgar/data/789019/000095017024087843/msft-20240630.htm)
  - snippet: `As of June 30, 2024, we employed approximately 228,000 people on a full-time basis`
  - context: ...oed businesses. Our culture also embeds the security of customers and Microsoft as a priority for every employee and across all of our organizations. As of June 30, 2024, we employed approximately 228,000 people on a full-time basis, 126,000 in the U.S. and 102,000 internationally. Of the total employed people, 86,000 were in operations, including product support and consulting s...
- Evidence 2: doc 18 NVDA 10-K FY2024, section *Item 1. Business* (1 occurrence(s)), [source](https://www.sec.gov/Archives/edgar/data/1045810/000104581024000029/nvda-20240128.htm)
  - snippet: `we had approximately 29,600 employees in 36 countries`
  - context: ...our employees are our greatest assets, and they play a key role in creating long-term value for our stakeholders. As of the end of fiscal year 2024, we had approximately 29,600 employees in 36 countries, 22,200 were engaged in research and development and 7,400 were engaged in sales, marketing, operations, and administrative positions. The Compensati...

- [ ] answer correct and complete   - [ ] evidence supports it   - [ ] category right

## c01 (contradiction): How much did Microsoft pay for Activision Blizzard?

- **Reference answer:** The filings give two figures that do not contradict each other: the January 2022 agreement was an all-cash deal valued at $68.7 billion ($95.00 per share, inclusive of Activision Blizzard's net cash), and at completion on October 13, 2023 the total purchase price was $75.4 billion. Different measure and different date (announcement vs completion).
- **Answerable:** True; documents needed: 2
- **Status:** verified
- Evidence 1: doc 4 MSFT 10-K FY2022, section *Item 7 ITEM 7. MANAGEMENT'S DISCUSSION AND ANALYSIS OF FINANCIAL CONDITION AND RESULTS OF OPERATIONS* (2 occurrence(s)), [source](https://www.sec.gov/Archives/edgar/data/789019/000156459022026876/msft-10k_20220630.htm)
  - snippet: `all-cash transaction valued at $68.7 billion, inclusive of Activision Blizzard's net cash`
  - context: ...l On January 18, 2022, we entered into a definitive agreement to acquire Activision Blizzard, Inc. ("Activision Blizzard") for $95.00 per share in an all-cash transaction valued at $68.7 billion, inclusive of Activision Blizzard's net cash. The acquisition has been approved by Activision Blizzard's shareholders, and we expect it to close in fiscal year 2023, subject to the satisfaction...
- Evidence 2: doc 21 MSFT 10-K FY2024, section *Item 7 ITEM 7. MANAGEMENT'S DISCUSSION AND ANALYSIS OF FINANCIAL CONDITION AND RESULTS OF OPERATIONS* (1 occurrence(s)), [source](https://www.sec.gov/Archives/edgar/data/789019/000095017024087843/msft-20240630.htm)
  - snippet: `we completed our acquisition of Activision Blizzard for a total purchase price of $75.4 billion`
  - context: ...content from third-party to first-party. -Search and news advertising revenue excluding traffic acquisition costs increased 12%. On October 13, 2023, we completed our acquisition of Activision Blizzard for a total purchase price of $75.4 billion, consisting primarily of cash. The financial results of Activision Blizzard have been included in our consolidated financial statements since the dat...

- [ ] answer correct and complete   - [ ] evidence supports it   - [ ] category right

## c02 (contradiction): What was NVIDIA's diluted earnings per share for fiscal 2024?

- **Reference answer:** $11.93 (GAAP, as reported in February 2024). The non-GAAP figure was $12.96 (different scope), and later filings restate it to $1.19 after NVIDIA's 10-for-1 stock split (restatement, not an error).
- **Answerable:** True; documents needed: 1
- **Status:** verified
- Evidence 1: doc 19 NVDA 8-K Q4 FY2024, section *Exhibit 99.1* (1 occurrence(s)), [source](https://www.sec.gov/Archives/edgar/data/1045810/000104581024000028/0001045810-24-000028.txt)
  - snippet: `GAAP earnings per diluted share was $11.93, up 586% from a year ago`
  - context: ...ngs per diluted share was $5.16, up 28% from the previous quarter and up 486% from a year ago. For fiscal 2024, revenue was up 126% to $60.9 billion. GAAP earnings per diluted share was $11.93, up 586% from a year ago. Non-GAAP earnings per diluted share was $12.96, up 288% from a year ago. "Accelerated computing and generative AI have hit the tipping point. Demand...
- Evidence 2: doc 19 NVDA 8-K Q4 FY2024, section *Exhibit 99.1* (1 occurrence(s)), [source](https://www.sec.gov/Archives/edgar/data/1045810/000104581024000028/0001045810-24-000028.txt)
  - snippet: `Non-GAAP earnings per diluted share was $12.96, up 288% from a year ago`
  - context: ...up 486% from a year ago. For fiscal 2024, revenue was up 126% to $60.9 billion. GAAP earnings per diluted share was $11.93, up 586% from a year ago. Non-GAAP earnings per diluted share was $12.96, up 288% from a year ago. "Accelerated computing and generative AI have hit the tipping point. Demand is surging worldwide across companies, industries and nations," said Jen...
- XBRL NVDA eps_diluted FY2024 = 11.93: **match** (11.93 USD per share (10-K filed 2024-02-21, as originally reported); 1.19 USD per share (10-K filed 2026-02-25, latest filing: RESTATED))
- XBRL NVDA eps_diluted FY2024 = 1.19: **match** (11.93 USD per share (10-K filed 2024-02-21, as originally reported); 1.19 USD per share (10-K filed 2026-02-25, latest filing: RESTATED))
- Drafting notes: The split-adjusted 1.19 is only in the XBRL facts (from a later 10-K that is not in the text corpus); the split itself is not described in our text documents.

- [ ] answer correct and complete   - [ ] evidence supports it   - [ ] category right

## c03 (contradiction): What was Apple's revenue in fiscal 2023?

- **Reference answer:** $383,285 million. Apple reports revenue as "net sales"; total net sales and revenue are the same line item (terminology, not a different number).
- **Answerable:** True; documents needed: 1
- **Status:** verified
- Evidence 1: doc 15 AAPL 10-K FY2023, section *Item 8. Financial Statements and Supplementary Data* (1 occurrence(s)), [source](https://www.sec.gov/Archives/edgar/data/320193/000032019323000106/aapl-20230930.htm)
  - snippet: `Total net sales | 383,285 | 394,328 | 365,817`
  - context: ...September 30, 2023 | September 24, 2022 | September 25, 2021 Net sales: Products | $298,085 | $316,199 | $297,392 Services | 85,200 | 78,129 | 68,425 Total net sales | 383,285 | 394,328 | 365,817 Cost of sales: Products | 189,282 | 201,471 | 192,266 Services | 24,855 | 22,075 | 20,715 Total cost of sales | 214,137 | 223,546 | 212,981 Gross mar...
- XBRL AAPL revenue FY2023 = 383285: **match** (383,285 million USD (10-K filed 2023-11-03, same value in 3 filing(s)))

- [ ] answer correct and complete   - [ ] evidence supports it   - [ ] category right

## c04 (contradiction): Was Microsoft's revenue $105.4 billion in fiscal 2024?

- **Reference answer:** No. $105,362 million is the revenue of the Intelligent Cloud segment; Microsoft's total revenue for fiscal 2024 was $245,122 million (segment vs consolidated entity).
- **Answerable:** True; documents needed: 1
- **Status:** verified
- Evidence 1: doc 21 MSFT 10-K FY2024, section *Item 7 ITEM 7. MANAGEMENT'S DISCUSSION AND ANALYSIS OF FINANCIAL CONDITION AND RESULTS OF OPERATIONS* (1 occurrence(s)), [source](https://www.sec.gov/Archives/edgar/data/789019/000095017024087843/msft-20240630.htm)
  - snippet: `Intelligent Cloud | 105,362 | 87,907 | 20%`
  - context: ...OPERATIONS (In millions, except percentages) | 2024 | 2023 | Percentage Change Revenue Productivity and Business Processes | $77,728 | $69,274 | 12% Intelligent Cloud | 105,362 | 87,907 | 20% More Personal Computing | 62,032 | 54,734 | 13% Total | $245,122 | $211,915 | 16% Operating Income Productivity and Business Processes | $40,540 | $3...
- Evidence 2: doc 21 MSFT 10-K FY2024, section *Item 7 ITEM 7. MANAGEMENT'S DISCUSSION AND ANALYSIS OF FINANCIAL CONDITION AND RESULTS OF OPERATIONS* (1 occurrence(s)), [source](https://www.sec.gov/Archives/edgar/data/789019/000095017024087843/msft-20240630.htm)
  - snippet: `Revenue | $245,122 | $211,915 | 16%`
  - context: ...publishers and news partners SUMMARY RESULTS OF OPERATIONS (In millions, except percentages and per share amounts) | 2024 | 2023 | Percentage Change Revenue | $245,122 | $211,915 | 16% Gross margin | 171,008 | 146,052 | 17% Operating income | 109,433 | 88,523 | 24% Net income | 88,136 | 72,361 | 22% Diluted earnings per share | 11.8...
- XBRL MSFT revenue FY2024 = 245122: **match** (245,122 million USD (10-K filed 2024-07-30, same value in 3 filing(s)))

- [ ] answer correct and complete   - [ ] evidence supports it   - [ ] category right

## c05 (contradiction): Is Apple's 3% decline in net sales in fiscal 2023 a like-for-like comparison with fiscal 2022?

- **Reference answer:** Not exactly: fiscal 2023 had 53 weeks and fiscal 2022 had 52, so the periods differ in length. Net sales still fell 3% (from $394,328 million to $383,285 million) despite the extra week.
- **Answerable:** True; documents needed: 1
- **Status:** verified
- Evidence 1: doc 15 AAPL 10-K FY2023, section *Item 7. Management's Discussion and Analysis of Financial Condition and Results of Operations* (2 occurrence(s)), [source](https://www.sec.gov/Archives/edgar/data/320193/000032019323000106/aapl-20230930.htm)
  - snippet: `The Company's fiscal year 2023 spanned 53 weeks, whereas fiscal years 2022 and 2021 spanned 52 weeks each`
  - context: ...fiscal quarter every five or six years to realign the Company's fiscal quarters with calendar quarters, which occurred in the first quarter of 2023. The Company's fiscal year 2023 spanned 53 weeks, whereas fiscal years 2022 and 2021 spanned 52 weeks each. Fiscal Year Highlights The Company's total net sales were $383.3 billion and net income was $97.0 billion during 2023. The Company's total net sales...
- Evidence 2: doc 15 AAPL 10-K FY2023, section *Item 7. Management's Discussion and Analysis of Financial Condition and Results of Operations* (2 occurrence(s)), [source](https://www.sec.gov/Archives/edgar/data/320193/000032019323000106/aapl-20230930.htm)
  - snippet: `Total net sales | $383,285 | (3)% | $394,328`
  - context: ...hina | 72,559 | (2)% | 74,200 | 9% | 68,366 Japan | 24,257 | (7)% | 25,977 | (9)% | 28,482 Rest of Asia Pacific | 29,615 | 1% | 29,375 | 11% | 26,356 Total net sales | $383,285 | (3)% | $394,328 | 8% | $365,817 Americas Americas net sales decreased 4% or $7.1 billion during 2023 compared to 2022 due to lower net sales of iPhone and Mac, parti...
- XBRL AAPL revenue FY2022 = 394328: **match** (394,328 million USD (10-K filed 2022-10-28, same value in 3 filing(s)))
- XBRL AAPL revenue FY2023 = 383285: **match** (383,285 million USD (10-K filed 2023-11-03, same value in 3 filing(s)))

- [ ] answer correct and complete   - [ ] evidence supports it   - [ ] category right

## u01 (unanswerable): What was AMD's revenue in 2023?

- **Reference answer:** Not answerable from the corpus. AMD is only mentioned as a competitor in NVIDIA's filings; no AMD financials are included.
- **Answerable:** False; documents needed: 0
- **Status:** verified

- [ ] answer correct and complete   - [ ] evidence supports it   - [ ] category right

## u02 (unanswerable): What were Apple's total net sales in fiscal 2025?

- **Reference answer:** Not answerable. The corpus covers fiscal 2022-2024; there are no fiscal 2025 annual figures.
- **Answerable:** False; documents needed: 0
- **Status:** verified

- [ ] answer correct and complete   - [ ] evidence supports it   - [ ] category right

## u03 (unanswerable): What revenue does Microsoft forecast for fiscal 2030?

- **Reference answer:** Not answerable. The filings contain no long-term revenue forecast (2030 appears only in debt maturities).
- **Answerable:** False; documents needed: 0
- **Status:** verified

- [ ] answer correct and complete   - [ ] evidence supports it   - [ ] category right

## u04 (unanswerable): How many employees does NVIDIA have in Germany?

- **Reference answer:** Not answerable. NVIDIA reports about 29,600 employees in 36 countries without a per-country breakdown; Germany appears only in tax matters.
- **Answerable:** False; documents needed: 0
- **Status:** verified

- [ ] answer correct and complete   - [ ] evidence supports it   - [ ] category right

## u05 (unanswerable): What was Tesla's net income in 2023?

- **Reference answer:** Not answerable. Tesla is only mentioned in NVIDIA's filings as a company designing its own chips.
- **Answerable:** False; documents needed: 0
- **Status:** verified

- [ ] answer correct and complete   - [ ] evidence supports it   - [ ] category right
