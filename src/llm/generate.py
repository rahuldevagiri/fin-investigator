"""Generate an answer with citations from numbered evidence.

1. Collect the evidence for a question (multi-step result from Phase 7):
     - exact XBRL numbers                    kind "xbrl"
     - calculations done in Python           kind "calculation"
     - retrieved passages                    kind "passage"
   Every item gets a number [1], [2], ... that the answer must cite.
2. With an LLM: a prompt with the rules (only use the evidence, cite every sentence, copy numbers
   exactly, never compute) and the numbered evidence.
   Without an LLM (provider "none", or Ollama not running): an extractive answer built from the
   same evidence, with the same citation format.
3. The answer goes to the verifier (src/verification/, step 8.2), which checks every sentence
   against the items it cites. The LLM is never asked whether it is right.
"""
from __future__ import annotations

from contextlib import nullcontext
from dataclasses import dataclass, field

from src.llm.providers import LLMProvider, LLMResult, get_provider
from src.reasoning.decompose import Plan
from src.reasoning.facts import FactAnswer
from src.reasoning.multistep import MultiStepResult, _label, answer as multistep_answer
from src.retrieval.search import Hit, Retriever
from src.utils.config import load_config

cfg = load_config()
L = cfg["llm"]

SYSTEM_PROMPT = """You answer questions about SEC filings of Apple, Microsoft and NVIDIA.
Rules:
1. Use ONLY the numbered evidence below. Do not use your own knowledge.
2. End every sentence with the number of the evidence that supports it, e.g. [2] or [1][3].
3. Copy every number exactly as it is written in the evidence. Do not compute new numbers:
   growth rates, ratios and sums are given in the CALCULATION items; use those.
4. If the evidence does not answer the question, reply exactly: INSUFFICIENT EVIDENCE.
5. Answer in at most 4 short sentences."""

INSUFFICIENT = "INSUFFICIENT EVIDENCE"


@dataclass
class Evidence:
    id: int                         # the number the answer cites
    kind: str                       # "xbrl" | "calculation" | "passage"
    text: str                       # what the LLM sees
    source: str                     # citation shown to the user
    chunk_id: int | None = None     # passages: the chunk, so the verifier can read it again
    fact: FactAnswer | None = None  # xbrl: the exact number

    def prompt_line(self) -> str:
        return f"[{self.id}] ({self.kind.upper()}, {self.source}) {self.text}"


@dataclass
class GeneratedAnswer:
    query: str
    text: str
    mode: str                                   # "llm" or "extractive"
    evidence: list[Evidence]
    result: MultiStepResult
    llm: LLMResult | None = None
    prompt: str = ""
    notes: list[str] = field(default_factory=list)


# ----------------------------------------------------------------------------- evidence

def _passage(hit: Hit) -> tuple[str, str]:
    text = " ".join(hit.text.split())
    if len(text) > L["passage_chars"]:
        text = text[:L["passage_chars"]] + " ..."
    return text, f"chunk {hit.chunk_id}: {hit.ticker} {hit.form} {hit.fiscal_period}"


def collect_evidence(result: MultiStepResult, query_hits: list[Hit], n_passages: int) -> list[Evidence]:
    """XBRL facts, calculations and passages (without duplicates). llm.evidence_order decides
    whether the numbers come first or last (last = nearest to the question in the prompt)."""
    numbers: list[Evidence] = []
    passages: list[Evidence] = []

    def add(kind, text, source, chunk_id=None, fact=None):
        (passages if kind == "passage" else numbers).append(Evidence(0, kind, text, source, chunk_id, fact))

    for f in result.findings:
        if f.fact:
            note = " (restated in a later filing; latest value)" if f.restated else ""
            add("xbrl", f"{_label(f.sub.ticker, f.sub.metric)} {f.sub.period.label()} = {f.fact.value}{note}",
                f"{f.fact.form} filed {f.fact.filed}, accession {f.fact.accession}", fact=f.fact)
    for step in result.steps:
        if "restated in a later filing" not in step:
            add("calculation", step, "computed by the system from the XBRL items")
    if result.steps and result.answer:                  # the conclusion of the calculations
        add("calculation", f"Result: {result.answer}", "computed by the system from the XBRL items")

    # passages: the question's own search, plus the best ones of every sub-question
    hits = list(query_hits[:n_passages])
    if result.plan.is_multi_step:
        for f in result.findings:
            hits += f.hits[:L["passages_per_sub_question"]]
    seen: set[int] = set()
    for h in hits:
        if h.chunk_id in seen:
            continue
        seen.add(h.chunk_id)
        text, source = _passage(h)
        add("passage", text, source, chunk_id=h.chunk_id)
    items = numbers + passages if L["evidence_order"] == "numbers_first" else passages + numbers
    for i, e in enumerate(items, start=1):
        e.id = i
    return items


def build_prompt(query: str, evidence: list[Evidence]) -> str:
    lines = "\n".join(e.prompt_line() for e in evidence)
    return f"Evidence:\n{lines}\n\nQuestion: {query}\nAnswer (cite every sentence):"


# ----------------------------------------------------------------------------- answers

def extractive_text(result: MultiStepResult, evidence: list[Evidence]) -> str:
    """No LLM: the numbers and the calculation result, each cited. Passages are not summarised
    (that needs a model); if there are no numbers, the best passage is quoted."""
    sentences = [f"{e.text} [{e.id}]." for e in evidence if e.kind == "xbrl"]
    calcs = [e for e in evidence if e.kind == "calculation"]
    if calcs:
        sentences.append(f"{result.answer} [{']['.join(str(e.id) for e in calcs)}]")
    if not sentences:
        passages = [e for e in evidence if e.kind == "passage"]
        if not passages:
            return INSUFFICIENT
        sentences.append(f'"{passages[0].text}" [{passages[0].id}]')
    return " ".join(sentences)


def no_decomposition(query: str) -> MultiStepResult:
    """An empty plan: no sub-questions, no XBRL lookups, no calculations (ablation, Phase 9)."""
    return MultiStepResult(Plan(query, [], []), [], [], "", [])


def generate(query: str, retriever: Retriever, provider: LLMProvider | None | str = "config",
             k: int | None = None, strategy: str = "router", decompose: bool = True,
             stopwatch=None) -> GeneratedAnswer:
    """Answer `query`. `provider="config"` uses llm.provider from the config; None = extractive.
    `k` and `strategy` let the verifier ask for a second try with more / other evidence.
    `decompose=False` (ablation and baselines): plain RAG, only the retrieved passages as evidence.
    `stopwatch` (src.utils.profiling.Stopwatch, optional) times the stages for the evaluation."""
    def stage(name):
        return stopwatch.stage(name) if stopwatch else nullcontext()

    if provider == "config":
        provider = get_provider()
    with stage("decompose_lookup"):           # plan + XBRL numbers + per-sub-question retrieval
        result = multistep_answer(query, retriever.conn, retriever) if decompose else no_decomposition(query)
    k = k or L["context_passages"]                      # a retry may ask for more passages
    with stage("retrieve"):
        hits = retriever.search(query, strategy, k=k).hits
    evidence = collect_evidence(result, hits, k)
    prompt = build_prompt(query, evidence)
    if provider is None:
        return GeneratedAnswer(query, extractive_text(result, evidence), "extractive", evidence, result,
                               prompt=prompt)
    with stage("llm"):
        out = provider.chat(SYSTEM_PROMPT, prompt)
    return GeneratedAnswer(query, out.text, "llm", evidence, result, out, prompt)


if __name__ == "__main__":
    import sys

    questions = sys.argv[1:] or [
        "What was Apple's total net sales in fiscal 2023?",
        "Did Apple's R&D spending grow faster than its revenue from fiscal 2022 to fiscal 2023?",
        "What risks does Apple describe about its operations in China?",
    ]
    r = Retriever()
    try:
        for q in questions:
            for prov in ("config", None):
                ans = generate(q, r, prov)
                timing = (f", {ans.llm.seconds:.1f} s, {ans.llm.prompt_tokens} prompt + {ans.llm.completion_tokens} answer tokens, "
                          f"{ans.llm.tokens_per_second:.0f} tok/s") if ans.llm else ""
                print(f"\n=== {q}\n--- {ans.mode}{timing}, {len(ans.evidence)} evidence items")
                print(ans.text)
        print("\nEvidence of the last question:")
        for e in ans.evidence:
            print("  " + e.prompt_line()[:160])
    finally:
        r.close()
