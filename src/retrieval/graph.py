"""Graph retrieval: entities as nodes, extracted relations as edges, evidence chunks as results.

THE GRAPH (built from the SQLite `relations` table, step 2.8)
  node  = a normalised name: "Nuance Communications, Inc." and "Nuance" become the key "nuance"
          (lowercase, punctuation and middle initials removed, organisation suffixes dropped).
  edge  = (subject) -[predicate]-> (object), e.g. microsoft -[acquired]-> activision blizzard,
          colette kress -[holds_role: CFO]-> nvidia. Every edge remembers the chunk it came from.
  SUPPORT of a fact = in how many chunks it was extracted. Extraction errors are usually one-offs,
  true facts repeat across filings, so support is the ranking signal (a simple form of voting).

SEARCH
  1. Find query entities: graph node names and company aliases (AAPL, Apple, ...) in the query.
  2. Find the wanted relations from keywords: "acquire" -> acquired, "segment" -> has_segment,
     "CFO" / "chief executive" / "who leads" -> holds_role (with a role filter).
  3. Traverse up to max_hops: from the query entities follow edges with a wanted predicate; the
     nodes reached become the next frontier for the predicates still missing.
       "Who is the CFO of the company that acquired Activision Blizzard?"
       hop 1: activision blizzard <-[acquired]- microsoft
       hop 2: microsoft <-[holds_role: CFO]- amy hood
  4. Order the facts by hop, then support, and rank their chunks round-robin (first chunk of
     every fact, then the second ones ...), so every step of a path has evidence near the top.
  Fallback (entity mentions): if no edge matched, return chunks whose spaCy entities contain a
  query name (e.g. "Taiwan Semiconductor"), ignoring names too common to identify anything.

INCREMENTAL: the graph is rebuilt from SQLite on load. With ~550 relations this takes
milliseconds, so no separate index file is needed; new documents appear automatically.
"""
from __future__ import annotations

import re
from collections import Counter, defaultdict
from dataclasses import dataclass, field

from src.utils.config import load_config
from src.utils.logging_setup import get_logger

log = get_logger(__name__)
cfg = load_config()
G = cfg["graph"]
SUFFIXES = set(G["org_suffixes"])

# query keywords -> relation predicate
PREDICATE_PATTERNS = {
    "acquired": re.compile(r"\b(acqui\w*|bought|buy|takeover|purchased?)\b", re.IGNORECASE),
    "has_segment": re.compile(r"\bsegments?\b", re.IGNORECASE),
    "holds_role": re.compile(r"\b(ceo|cfo|coo|chief|officers?|executives?|directors?|chair\w*|president|"
                             r"who\s+(?:runs|leads|heads|manages))\b", re.IGNORECASE),
}
# role words in the query -> pattern the role value must match
ROLE_FILTERS = {
    re.compile(r"\bcfo\b|chief financial", re.I): re.compile(r"\bCFO\b|Chief Financial Officer"),
    re.compile(r"\bceo\b|chief executive|who\s+(?:runs|leads|heads)", re.I): re.compile(r"\bCEO\b|Chief Executive Officer"),
    re.compile(r"\bcoo\b|chief operating", re.I): re.compile(r"\bCOO\b|Chief Operating Officer"),
    re.compile(r"chief accounting", re.I): re.compile(r"Chief Accounting Officer"),
    re.compile(r"\bdirectors?\b|\bboard\b", re.I): re.compile(r"Director"),
}


def normalise(name: str) -> str:
    """Node key: lowercase words, no punctuation, no middle initials, no organisation suffixes."""
    words = re.findall(r"[a-z0-9&]+", name.lower())
    words = [w for w in words if len(w) > 1 or w == "&"]           # "amy e. hood" -> "amy hood"
    while len(words) > 1 and words[-1] in SUFFIXES:                 # "nuance communications inc" -> "nuance"
        words.pop()
    return " ".join(words)


@dataclass
class Fact:
    subject: str
    predicate: str
    object: str
    values: Counter = field(default_factory=Counter)     # e.g. role titles, counted
    chunk_ids: set = field(default_factory=set)

    @property
    def support(self) -> int:
        return len(self.chunk_ids)


@dataclass
class GraphResult:
    chunks: list[tuple[int, float]]                      # (chunk_id, score), best first
    paths: list[tuple[int, Fact]]                        # (hop, fact) that produced the chunks
    query_entities: list[str]
    predicates: list[str]
    note: str = ""


class EntityGraph:
    def __init__(self, conn):
        self.names: dict[str, Counter] = defaultdict(Counter)      # key -> surface forms seen
        facts: dict[tuple, Fact] = {}
        for r in conn.execute("""SELECT subject, predicate, object, value, chunk_id FROM relations
                                 WHERE predicate IN ('acquired', 'has_segment', 'holds_role')"""):
            s, o = normalise(r["subject"]), normalise(r["object"])
            if not s or not o:
                continue
            self.names[s][r["subject"].strip("-. ")] += 1
            self.names[o][r["object"].strip("-. ")] += 1
            fact = facts.setdefault((s, r["predicate"], o), Fact(s, r["predicate"], o))
            if r["value"]:
                fact.values[r["value"]] += 1
            fact.chunk_ids.add(r["chunk_id"])
        self.facts = list(facts.values())
        self.edges: dict[str, list[Fact]] = defaultdict(list)       # node -> facts touching it
        for f in self.facts:
            self.edges[f.subject].append(f)
            self.edges[f.object].append(f)
        # company aliases: ticker and short name point to the company's node
        self.aliases: dict[str, str] = {}
        for c in cfg["companies"]:
            key = normalise(c["name"])
            for alias in (c["ticker"], c["name"].split()[0], key):
                self.aliases[alias.lower()] = key
        for key in self.edges:
            if len(key) >= 4 and key not in SUFFIXES:
                self.aliases.setdefault(key, key)
        # entity-mention fallback: entity text -> chunks
        self.mentions: dict[str, set] = defaultdict(set)
        for r in conn.execute("SELECT DISTINCT LOWER(text) AS t, chunk_id FROM entities "
                              "WHERE label IN ('ORG', 'PERSON', 'PRODUCT', 'GPE')"):
            self.mentions[r["t"]].add(r["chunk_id"])
        log.info("Graph: %d nodes, %d facts, %d entity names", len(self.edges), len(self.facts), len(self.mentions))

    def display(self, key: str) -> str:
        """Most frequent surface form of a node, for showing it to the user."""
        return self.names[key].most_common(1)[0][0] if self.names.get(key) else key

    def find_entities(self, query: str) -> list[str]:
        """Node keys named in the query (longest aliases first, whole words)."""
        text = " " + " ".join(re.findall(r"[a-z0-9&]+", query.lower())) + " "
        found = []
        for alias in sorted(self.aliases, key=len, reverse=True):
            if f" {alias} " in text:
                found.append(self.aliases[alias])
                text = text.replace(f" {alias} ", " | ")              # do not match inside it again
        return list(dict.fromkeys(found))

    def search(self, query: str, k: int = cfg["retrieval"]["top_k"]) -> GraphResult:
        entities = self.find_entities(query)
        predicates = [p for p, pattern in PREDICATE_PATTERNS.items() if pattern.search(query)]
        role_filter = next((value_re for q_re, value_re in ROLE_FILTERS.items() if q_re.search(query)), None)

        paths: list[tuple[int, Fact]] = []
        frontier, remaining, visited = set(entities), set(predicates), set(entities)
        for hop in range(1, G["max_hops"] + 1):
            if not frontier or (hop > 1 and not remaining):
                break
            reached, used = set(), set()
            for node in frontier:
                for fact in self.edges.get(node, []):
                    if remaining and fact.predicate not in remaining:
                        continue
                    if fact.predicate == "holds_role" and role_filter and \
                            not any(role_filter.search(v) for v in fact.values):
                        continue
                    paths.append((hop, fact))
                    used.add(fact.predicate)
                    reached.update({fact.subject, fact.object} - visited)
            remaining -= used
            visited |= reached
            frontier = reached
            if not predicates:                     # no relation asked for: direct neighbours only
                break

        # Rank chunks ROUND-ROBIN over the facts (facts ordered by hop, then support): first the
        # best chunk of every fact, then the second ones, ... A 2-hop answer needs evidence for
        # BOTH hops ("Microsoft acquired Activision" AND "Amy Hood is Microsoft's CFO"), and
        # "which companies did Microsoft acquire" should show every acquisition, not five chunks
        # about the most frequent one.
        paths.sort(key=lambda hp: (hp[0], -hp[1].support))
        scores: dict[int, float] = {}
        per_fact = [sorted(f.chunk_ids) for _, f in paths]
        position = 0
        for round_index in range(max((len(c) for c in per_fact), default=0)):
            for chunks in per_fact:
                if round_index < len(chunks) and chunks[round_index] not in scores:
                    position += 1
                    scores[chunks[round_index]] = 1.0 / position
        note = ""
        if not scores:                             # fallback: chunks that mention a query entity
            scores = defaultdict(float)
            for name in self._mentioned_names(query):
                for chunk_id in self.mentions[name]:
                    scores[chunk_id] += 1.0
            note = "no relation matched; entity-mention fallback" if scores else "no query entity found"
        ranked = sorted(scores.items(), key=lambda item: item[1], reverse=True)[:k]
        return GraphResult(ranked, paths, entities, predicates, note)

    def _mentioned_names(self, query: str) -> list[str]:
        """Entity names (1-4 words) from the query that identify few chunks."""
        words = re.findall(r"[\w&.-]+", query.lower())
        names = []
        for n in range(4, 0, -1):
            for i in range(len(words) - n + 1):
                name = " ".join(words[i:i + n])
                if name in self.mentions and len(self.mentions[name]) <= G["max_mention_chunks"]:
                    names.append(name)
        return names

    def explain(self, result: GraphResult, max_paths: int = 8) -> list[str]:
        """Readable lines for the UI: which facts were followed and how often they were found."""
        lines = []
        for hop, f in result.paths[:max_paths]:
            value = f" ({f.values.most_common(1)[0][0]})" if f.values else ""
            lines.append(f"hop {hop}: {self.display(f.subject)} -[{f.predicate}{value}]-> "
                         f"{self.display(f.object)}  [found in {f.support} chunks]")
        return lines


if __name__ == "__main__":
    import sys

    from src.storage.db import connect
    conn = connect()
    try:
        graph = EntityGraph(conn)
        queries = sys.argv[1:] or ["Which companies did Microsoft acquire?",
                                   "What are Apple's reportable segments?",
                                   "Who is NVIDIA's CFO?",
                                   "Who is the CFO of the company that acquired Activision Blizzard?",
                                   "Which company bought Mellanox?",
                                   "What do the filings say about Taiwan Semiconductor?"]
        for q in queries:
            res = graph.search(q)
            print(f"\n=== {q}\n  entities {res.query_entities}  predicates {res.predicates}  {res.note}")
            for line in graph.explain(res, max_paths=5):
                print("  " + line)
            print("  top chunks:", [(c, round(s, 1)) for c, s in res.chunks[:5]])
    finally:
        conn.close()
