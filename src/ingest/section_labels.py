"""Weak labels: map an SEC item (form, part, item) to a canonical section label.

"Weak" because the label comes from the heading the chunk sits under, not from a human reading
the chunk. Known noise, kept on purpose and reported honestly:
- NVIDIA's Item 8 says the statements are "set forth" elsewhere; the statements really sit in
  Item 15, which we label "exhibits". So many NVIDIA financial-statement chunks carry the label
  "exhibits" although their content is financial statements.
- A label covers a whole section, but individual chunks may talk about something else
  (e.g. a risk-factor chunk that discusses revenue numbers).
"""
from __future__ import annotations

# 10-K items (SEC Form 10-K structure; part is implied by the item number)
TEN_K = {
    "1": "business", "1A": "risk_factors", "1B": "other", "1C": "cybersecurity",
    "2": "other", "3": "legal_proceedings", "4": "other",
    "5": "equity_market", "6": "other", "7": "mdna", "7A": "market_risk",
    "8": "financial_statements", "9": "other", "9A": "controls", "9B": "other", "9C": "other",
    "10": "governance", "11": "governance", "12": "governance", "13": "governance", "14": "governance",
    "15": "exhibits", "16": "other",
}

# 10-Q items: the SAME number means different things in Part I and Part II
TEN_Q = {
    ("I", "1"): "financial_statements", ("I", "2"): "mdna", ("I", "3"): "market_risk",
    ("I", "4"): "controls",
    ("II", "1"): "legal_proceedings", ("II", "1A"): "risk_factors", ("II", "2"): "equity_market",
    ("II", "3"): "other", ("II", "4"): "other", ("II", "5"): "other", ("II", "6"): "exhibits",
}


def section_label(form: str, part: str, item: str) -> str:
    """Canonical label for a chunk's section; 'cover' for text before the first item."""
    if form == "8-K":
        return "press_release"
    if form == "XBRL-FACTS":
        return "xbrl_facts"
    if not item:
        return "cover"
    if form == "10-K":
        return TEN_K.get(item, "other")
    if form == "10-Q":
        return TEN_Q.get((part, item), "other")
    return "other"
