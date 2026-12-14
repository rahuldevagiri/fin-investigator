"""Generate training data for the query-intent classifier from templates.

Labels (config nlu.intent_labels) and what they mean, so every template is labelled by one rule:
  exact         the value of a named line item / exact term, for a plain fiscal year or none
                ("What was Microsoft's net income in fiscal 2023?")
  semantic      an explanation, reason, risk, strategy or description: no single number
                ("Why did NVIDIA's gross margin improve?")
  temporal      the PERIOD is the hard part: quarters, dates, "latest", "prior year", calendar
                vs fiscal, length of a period ("revenue for the quarter ended December 31, 2023")
  relational    who / which entity is linked to whom: officers, acquisitions, segments, auditor
                ("Who is Apple's CFO?")
  multi_hop     needs several facts combined: comparisons, growth between years, rankings
                ("Did Apple's R&D grow faster than its revenue from FY2022 to FY2023?")
  unanswerable  outside the corpus: other companies, future years, undisclosed details
                ("What was Amazon's revenue in 2023?")
A query gets ONE label (its main difficulty); "Apple revenue in Q2 FY2024" is temporal, not exact.

Splits: the TEST split uses templates that never occur in train/validation (held out per label),
so the test measures generalisation to new wording, not memorised templates. Train and
validation are a random split of the remaining queries.

Every query is compared with the evaluation queries (eval/queries.jsonl); any with cosine
similarity > nlu.overlap_threshold is dropped (src/nlu/overlap.py), so the eval set stays unseen.

Run:  python -m src.nlu.intent_data
Output: data/nlu/intent_{train,val,test}.csv, results/intent_data_report.json,
        data/nlu/intent_spot_check.csv (30 random rows for the manual check)
"""
from __future__ import annotations

import json
import random
import re
from collections import Counter
from string import Formatter

import pandas as pd

from src.nlu.overlap import drop_overlaps
from src.utils.config import PROJECT_ROOT, load_config
from src.utils.logging_setup import get_logger

log = get_logger(__name__)
cfg = load_config()
N = cfg["nlu"]
LABELS = N["intent_labels"]

# ------------------------------------------------------------------ slot fillers
SLOTS = {
    "company": ["Apple", "Microsoft", "NVIDIA", "Nvidia", "AAPL", "MSFT", "NVDA", "Apple Inc.",
                "Microsoft Corporation", "NVIDIA Corporation"],
    "metric": ["revenue", "total revenue", "net sales", "total net sales", "net income", "operating income",
               "gross profit", "gross margin", "diluted EPS", "diluted earnings per share",
               "research and development expenses", "R&D spending", "total assets",
               "cash and cash equivalents", "operating expenses", "income tax expense",
               "long-term debt", "share repurchases", "dividends paid", "deferred revenue",
               "Services net sales", "Data Center revenue", "Intelligent Cloud revenue",
               "iPhone net sales", "cost of sales", "capital expenditures"],
    "year": ["FY2022", "FY2023", "FY2024", "fiscal 2022", "fiscal 2023", "fiscal 2024", "fiscal year 2023",
             "FY22", "FY23", "FY24", "2023", "2024", "fiscal year 2022"],
    "quarter": ["Q1 FY2024", "Q2 FY2024", "Q3 FY2023", "Q4 FY2023", "Q1 FY23", "Q2 FY24", "Q4 FY2022",
                "the first quarter of fiscal 2024", "the second quarter of fiscal 2024",
                "the third quarter of fiscal 2023", "the fourth quarter of fiscal 2022"],
    "date": ["December 31, 2023", "September 30, 2023", "March 30, 2024", "June 30, 2024", "April 30, 2023",
             "July 30, 2023", "December 30, 2023", "January 28, 2024", "September 24, 2022"],
    "relative": ["the latest fiscal year", "the most recent quarter", "last fiscal year", "the prior year",
                 "the previous quarter", "the most recent year", "the last three years", "the latest quarter"],
    "calendar": ["calendar 2023", "calendar year 2022", "the calendar year 2023", "calendar 2022"],
    "topic": ["supply chain", "competition", "export controls", "China", "foreign exchange rates",
              "artificial intelligence", "cybersecurity", "climate change", "interest rates", "tariffs",
              "regulation", "data privacy", "antitrust investigations", "inflation", "customer concentration",
              "manufacturing partners", "the gaming business", "cloud services", "intellectual property",
              "talent retention", "geopolitical tensions", "macroeconomic conditions"],
    "role": ["CFO", "CEO", "chief financial officer", "chief executive officer", "general counsel",
             "chief accounting officer", "chief operating officer", "chairman"],
    # only acquisitions that were completed AND are described in the corpus (spot check round 1:
    # "the company that acquired Arm" has a false premise; LinkedIn, GitHub and Beats were bought
    # before FY2022 and appear only as products)
    "relation_target": ["Activision Blizzard", "Nuance", "Nuance Communications", "Mellanox", "ZeniMax",
                        "ZeniMax Media"],
    "other_company": ["Amazon", "Alphabet", "Google", "Meta", "Intel", "AMD", "Tesla", "Samsung", "IBM",
                      "Oracle", "Netflix", "Qualcomm", "Broadcom", "Salesforce", "Sony"],
    "future_year": ["fiscal 2026", "2027", "fiscal 2028", "2030", "fiscal year 2026", "FY2027", "the year 2029"],
    "undisclosed": ["the CEO's home address", "the number of employees in Munich",
                    "the salary of each engineer", "next quarter's exact stock price",
                    "the names of all its customers", "the internal sales targets for next year",
                    "the profit margin of each individual iPhone model", "the password policy of its servers",
                    "the revenue from each single App Store developer", "the cost of the CEO's car"],
}
# second company / year / metric for comparisons. They must differ in MEANING, not only in
# wording (spot check round 1 found "NVDA's and NVIDIA's" and "between FY24 and 2024"), so each
# value is mapped to what it stands for before comparing.
PAIR_SLOTS = {"company2": "company", "year2": "year", "metric2": "metric"}
COMPANY_OF = {"Apple": "AAPL", "Apple Inc.": "AAPL", "AAPL": "AAPL",
              "Microsoft": "MSFT", "Microsoft Corporation": "MSFT", "MSFT": "MSFT",
              "NVIDIA": "NVDA", "Nvidia": "NVDA", "NVIDIA Corporation": "NVDA", "NVDA": "NVDA"}
SAME_METRIC = [{"revenue", "total revenue", "net sales", "total net sales"},
               {"diluted EPS", "diluted earnings per share"},
               {"research and development expenses", "R&D spending"},
               {"gross profit", "gross margin"}]


def meaning(slot: str, value: str) -> str:
    """What a slot value stands for: AAPL for 'Apple Inc.', 2024 for 'FY24', 'revenue' for 'net sales'."""
    if slot == "company":
        return COMPANY_OF[value]
    if slot == "year":
        digits = re.search(r"\d+", value).group(0)
        return str(2000 + int(digits)) if len(digits) == 2 else digits
    if slot == "metric":
        return next((min(group) for group in SAME_METRIC if value in group), value)
    return value

# ------------------------------------------------------------------ templates per label
TEMPLATES = {
    "exact": [
        "What was {company}'s {metric} in {year}?",
        "How much {metric} did {company} report for {year}?",
        "{company} {metric} {year}",
        "Give me the {metric} of {company} for {year}.",
        "What is the reported {metric} for {company} in {year}?",
        "Find the exact figure for {company}'s {metric}.",
        "Show {company}'s {metric} as stated in the {year} 10-K.",
        "What amount of {metric} did {company} disclose in {year}?",
        "Look up {metric} for {company}, {year}.",
        "What number does {company} give for {metric} in {year}?",
        "{metric} of {company} in {year}?",
        "Tell me the value of \"{metric}\" for {company} in {year}.",
    ],
    "semantic": [
        "Why did {company}'s {metric} change?",
        "What risks does {company} see related to {topic}?",
        "How does {topic} affect {company}'s business?",
        "Explain {company}'s strategy on {topic}.",
        "What does {company} say about {topic}?",
        "How is {company} exposed to {topic}?",
        "Describe the main drivers behind {company}'s {metric}.",
        "What concerns does {company} raise about {topic}?",
        "How does {company} describe its approach to {topic}?",
        "What factors influenced {company}'s {metric}?",
        "Summarise what {company} writes about {topic}.",
        "In what way could {topic} hurt {company}?",
    ],
    "temporal": [
        "What was {company}'s {metric} in {quarter}?",
        "{company} {metric} for the quarter ended {date}",
        "How much {metric} did {company} report for the three months ended {date}?",
        "What was {company}'s {metric} in {relative}?",
        "Show {company}'s {metric} for {calendar}.",
        "When did {company}'s fiscal year {year} end?",
        "How many weeks were in {company}'s {year}?",
        "What period does {company}'s {year} cover?",
        "{metric} of {company} in {quarter}",
        "What did {company} report as {metric} for {relative}?",
        "Give me {company}'s {metric} for the period ending {date}.",
        "Which months make up {company}'s {quarter}?",
    ],
    "relational": [
        "Who is the {role} of {company}?",
        "Who serves as {company}'s {role}?",
        "Which company acquired {relation_target}?",
        "What company did {company} acquire?",
        "What are {company}'s reportable segments?",
        "Who audits {company}'s financial statements?",
        "Who is the {role} of the company that acquired {relation_target}?",
        "Which companies has {company} bought?",
        "What segments does {company} report?",
        "Who signed {company}'s annual report as {role}?",
        "Which firm is {company}'s independent auditor?",
        "What is the relationship between {company} and {relation_target}?",
    ],
    "multi_hop": [
        "Compare {company}'s and {company2}'s {metric} in {year}.",
        "Did {company}'s {metric} grow faster than its {metric2} from {year} to {year2}?",
        "How did {company}'s {metric} change from {year} to {year2}?",
        "Which had higher {metric} in {year}, {company} or {company2}?",
        "By what percentage did {company}'s {metric} grow between {year} and {year2}?",
        "Rank Apple, Microsoft and NVIDIA by {metric} in {year}.",
        "What was the combined {metric} of {company} and {company2} in {year}?",
        "Was {company}'s {metric} in {year} higher than {company2}'s?",
        "What is {company}'s {metric} as a share of its {metric2} in {year}?",
        "Did {company}'s {metric} rise or fall each year from {year} to {year2}?",
        "Whose {metric} increased more from {year} to {year2}, {company}'s or {company2}'s?",
        "How does the trend in {company}'s {metric} compare with its {metric2} over {year} to {year2}?",
    ],
    "unanswerable": [
        "What was {other_company}'s {metric} in {year}?",
        "What will {company}'s {metric} be in {future_year}?",
        "Predict {company}'s stock price for {future_year}.",
        "What is {undisclosed} at {company}?",
        "How much {metric} did {other_company} report?",
        "What does {company} forecast for {metric} in {future_year}?",
        "Who is the {role} of {other_company}?",
        "Tell me {undisclosed} for {company}.",
        "Compare {other_company}'s {metric} with {company}'s in {year}.",
        "What was {company}'s {metric} in {future_year}?",
        "Will {company} acquire {other_company} in {future_year}?",
        "What is {other_company}'s strategy on {topic}?",
    ],
}


def fill(template: str, rng: random.Random) -> str:
    """Fill every {slot}. A paired slot (company2, year2, metric2) gets a value with a different
    meaning from its first slot; year2 is always a LATER fiscal year ("from {year} to {year2}")."""
    names = [n for _, n, _, _ in Formatter().parse(template) if n]
    values = {}
    for name in names:
        if name in PAIR_SLOTS:
            continue
        options = SLOTS[name]
        if name == "year" and "year2" in names:          # leave room for a later year
            options = [v for v in options if meaning("year", v) != "2024"]
        values[name] = rng.choice(options)
    for name in names:
        if name in PAIR_SLOTS:
            base = PAIR_SLOTS[name]
            first = meaning(base, values[base])
            if base == "year":
                options = [v for v in SLOTS[base] if meaning(base, v) > first]
            else:
                options = [v for v in SLOTS[base] if meaning(base, v) != first]
            values[name] = rng.choice(options)
    text = template.format(**values)
    return re.sub(r"s's\b", "s'", text)                  # "Sales's" -> "Sales'"


def vary(text: str, rng: random.Random) -> str:
    """Surface noise like real users: lower case, missing question mark."""
    if rng.random() < N["lowercase_share"]:
        text = text.lower()
    if text.endswith("?") and rng.random() < N["drop_question_mark_share"]:
        text = text[:-1]
    return text


def generate(rng: random.Random) -> pd.DataFrame:
    rows = []
    for label in LABELS:
        for t_index, template in enumerate(TEMPLATES[label]):
            seen, attempts = set(), 0
            while len(seen) < N["samples_per_template"] and attempts < 50 * N["samples_per_template"]:
                attempts += 1
                text = vary(fill(template, rng), rng)
                if text.lower() not in seen:
                    seen.add(text.lower())
                    rows.append({"text": text, "label": label, "template": f"{label}_{t_index:02d}"})
    return pd.DataFrame(rows)


def split(df: pd.DataFrame, rng: random.Random) -> dict[str, pd.DataFrame]:
    """Test = held-out templates (per label); the rest split randomly into train / val."""
    test_templates = set()
    for label in LABELS:
        templates = sorted(df.loc[df.label == label, "template"].unique())
        n_test = max(1, round(len(templates) * N["test_template_share"]))
        test_templates |= set(rng.sample(templates, n_test))
    test = df[df.template.isin(test_templates)]
    rest = df[~df.template.isin(test_templates)].sample(frac=1.0, random_state=cfg["project"]["seed"])
    n_val = round(len(rest) * N["val_share"])
    return {"train": rest.iloc[n_val:], "val": rest.iloc[:n_val], "test": test}


def main() -> None:
    rng = random.Random(cfg["project"]["seed"])
    df = generate(rng)
    df = df.drop_duplicates(subset="text").reset_index(drop=True)
    kept, dropped = drop_overlaps(df)
    splits = split(kept, rng)

    out = PROJECT_ROOT / N["intent_data_dir"]
    out.mkdir(parents=True, exist_ok=True)
    for name, part in splits.items():
        part.to_csv(out / f"intent_{name}.csv", index=False)
    dropped.to_csv(out / "intent_dropped_overlap.csv", index=False)
    # never overwrite a spot check the student has started labelling: write a new file instead
    spot = out / "intent_spot_check.csv"
    if spot.exists() and pd.read_csv(spot)["correct"].notna().any():
        spot = out / "intent_spot_check_new.csv"
        log.warning("intent_spot_check.csv has labels: new sample written to %s", spot.name)
    kept.sample(30, random_state=cfg["project"]["seed"]).assign(correct="", note="").to_csv(spot, index=False)

    report = {"generated": len(df), "dropped_for_overlap": len(dropped),
              "dropped_per_label": dict(Counter(dropped.label)),
              "split_sizes": {n: len(p) for n, p in splits.items()},
              "per_label": {n: dict(Counter(p.label)) for n, p in splits.items()},
              "test_templates": sorted(splits["test"].template.unique()),
              "overlap_threshold": N["overlap_threshold"], "config_hash": cfg.hash}
    (cfg.path("results_dir") / "intent_data_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    log.info("Intent data: %s", json.dumps({k: report[k] for k in ("generated", "dropped_for_overlap",
                                                                    "dropped_per_label", "split_sizes")}))


if __name__ == "__main__":
    main()
