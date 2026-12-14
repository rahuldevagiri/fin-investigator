"""Streamlit app: Investigate (Phase 7), Ask, Compare retrievers, Upload, Corpus.

Run:  streamlit run app/app.py

- Investigate: multi-step answer + contradiction checks, shown as the five-section report
  (supported facts, conflicting evidence, inferences, missing information, uncertainty).

- Ask: router-based retrieval + extractive answer (exact XBRL numbers + best evidence
  sentences with citations). No LLM yet: nothing is generated, everything shown is quoted.
- Compare: the same query with every retrieval strategy side by side, with the router's reasons.
- Upload: add HTML/TXT/PDF/JSON files; they go through the same incremental pipeline as the
  dataset (exact duplicates are skipped, near-duplicate chunks are flagged).
- Corpus: what is indexed.
"""
from __future__ import annotations

import html
import sys
from pathlib import Path

# `streamlit run app/app.py` puts app/ on the import path, not the project root
PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import pandas as pd                                     # noqa: E402  (imports after the path fix)
import streamlit as st                                  # noqa: E402

from scripts.build_index import index_files            # noqa: E402
from src.reasoning.extractive import answer as extractive_answer   # noqa: E402
from src.llm.providers import get_provider                # noqa: E402
from src.nlu.nli import NLI                              # noqa: E402
from src.reasoning.report import investigate             # noqa: E402
from src.verification.verifier import answer_verified    # noqa: E402
from src.retrieval.search import STRATEGIES, Retriever  # noqa: E402
from src.utils.config import load_config                # noqa: E402

cfg = load_config()
ALLOWED_TYPES = ["htm", "html", "txt", "pdf", "json"]
# demo questions for the Investigate tab: 2 multi-hop, 2 contradiction cases (master prompt, Phase 7)
DEMO_QUESTIONS = [
    "Did Apple's R&D spending grow faster than its revenue from fiscal 2022 to fiscal 2023?",
    "Compare the gross margin percentage of Apple and NVIDIA in fiscal 2024.",
    "What was NVIDIA's diluted earnings per share for fiscal 2024?",
    "Was Microsoft's revenue $105.4 billion in fiscal 2024?",
]


# example questions for the verified answer (Phase 8): accepted, partial after retries, abstained
VERIFY_EXAMPLES = [
    "What was Microsoft's net income in fiscal 2023?",
    "How did NVIDIA's total operating expenses change from fiscal 2022 to fiscal 2024?",
    "What was AMD's revenue in 2023?",
]
STATUS_LABEL = {"supported": "supported", "supported_uncited": "supported (citation added by the verifier)",
                "unsupported": "REMOVED: unsupported", "contradicted": "REMOVED: contradicted"}
DECISION_TEXT = {"accept": ("success", "Accepted: every claim is supported by the evidence."),
                 "partial": ("warning", "Partly verified: unsupported claims were removed; see the checks below."),
                 "abstain": ("error", "Abstained: the answer could not be verified against the sources.")}


@st.cache_resource(show_spinner="Loading the NLI model ...")
def get_nli() -> NLI:
    return NLI()


def show_verified(final) -> None:
    """The verified answer, its decision, and every claim check of every attempt."""
    kind, message = DECISION_TEXT[final.decision]
    getattr(st, kind)(f"{message} ({final.retries} retr{'y' if final.retries == 1 else 'ies'})")
    show_literal([final.text])
    v = final.chosen
    if v and v.answer.llm:
        st.caption(f"{v.answer.llm.model}: {v.answer.llm.seconds:.1f} s, {v.answer.llm.prompt_tokens} prompt + "
                   f"{v.answer.llm.completion_tokens} answer tokens ({v.answer.llm.tokens_per_second:.0f} tok/s)")
    for i, att in enumerate(final.attempts, start=1):
        chosen = " (shown)" if att is final.chosen else ""
        with st.expander(f"Attempt {i}{chosen}: {len(att.claims)} claims, supported {att.supported_share:.0%}, "
                         f"coverage {att.coverage:.0%}" + (" - model said INSUFFICIENT EVIDENCE"
                                                           if att.abstained_by_model else "")):
            st.markdown("**Generated answer (before verification)**")
            st.text(att.answer.text)
            if att.claims:
                st.dataframe(pd.DataFrame([{"claim": c.text, "status": STATUS_LABEL[c.status],
                                            "cites": ", ".join(map(str, c.cited)) or "-",
                                            "entailment": round(c.entailment, 2),
                                            "why": "; ".join(c.reasons)} for c in att.claims]),
                             hide_index=True, width="stretch")
            if att.not_covered:
                st.markdown("**Not covered:** " + html.escape(", ".join(att.not_covered)))
            st.markdown("**Numbered evidence given to the model**")
            show_literal([e.prompt_line()[:400] for e in att.answer.evidence])


@st.cache_resource(show_spinner="Loading indexes and the embedding model (about 15 s the first time) ...")
def get_retriever() -> Retriever:
    """One Retriever per app process; cleared after an upload so it reloads the new indexes."""
    return Retriever()


def show_literal(lines: list[str], small: list[str] | None = None, numbered: bool = False) -> None:
    """Show filing text exactly as written. st.markdown would read $...$ as maths and 'us-gaap:...'
    as markup and cut sentences short, so the text is HTML-escaped and shown with st.html."""
    tag = "ol" if numbered else "ul"
    items = []
    for i, line in enumerate(lines):
        note = f"<br><small style='opacity:0.7'>{html.escape(small[i])}</small>" if small else ""
        items.append(f"<li style='margin-bottom:0.6em'>{html.escape(line)}{note}</li>")
    st.html(f"<{tag}>{''.join(items)}</{tag}>")


def hits_table(hits) -> pd.DataFrame:
    """Search hits as a small table: where each chunk comes from and its rank in each retriever."""
    return pd.DataFrame([{"chunk": h.chunk_id,
                          "document": f"{h.ticker} {h.form} {h.fiscal_period}" + (" (period boost)" if h.boosted else ""),
                          "section": h.section_title[:40],
                          "ranks": ", ".join(f"{name} {rank}" for name, rank in h.ranks.items()),
                          "text": " ".join(h.text.split())[:160]} for h in hits])


def show_reasons(result) -> None:
    if result.decision:
        st.markdown("**Why this retrieval (router)**")
        show_literal([r.strip() for r in result.decision.reasons])
    if result.graph_lines:
        st.markdown("**Graph path**")
        st.code("\n".join(result.graph_lines), language=None)


# ---------------------------------------------------------------------------------- page
st.set_page_config(page_title="Financial filings investigator", layout="wide")
st.title("Financial filings investigator")
st.caption("Apple, Microsoft and NVIDIA SEC filings, FY2022-FY2024. Extractive mode: answers are quoted "
           "evidence and exact XBRL numbers, not generated text.")

tab_inv, tab_ask, tab_compare, tab_upload, tab_corpus = st.tabs(
    ["Investigate", "Ask", "Compare retrievers", "Upload", "Corpus"])

# ---------------------------------------------------------------------------------- Investigate
with tab_inv:
    demo = st.selectbox("Demo question (or type your own below)", [""] + DEMO_QUESTIONS)
    # a keyed text box keeps its own state, so the demo is not copied into it: typed text wins
    query_i = st.text_input("Question", key="inv_query",
                            placeholder="e.g. Did Apple's R&D spending grow faster than its revenue?") or demo
    if query_i:
        with st.spinner("Decomposing, retrieving per sub-question, checking claims ..."):
            rep = investigate(query_i, get_retriever())
        st.subheader("Answer")
        show_literal([rep.answer])
        for title, lines in rep.sections():
            st.markdown(f"**{title}** ({len(lines)})")
            if lines:
                show_literal([ln.text for ln in lines], small=[ln.source for ln in lines])
            else:
                st.caption("none")
        res = rep.result
        with st.expander(f"Plan: {len(res.plan.sub_questions)} sub-questions, operations "
                         f"{res.plan.operations or ['lookup']}, {res.n_sources} sources"):
            for f in res.findings:
                st.markdown(f"**{html.escape(f.sub.text)}**")
                st.dataframe(hits_table(f.hits), hide_index=True, width="stretch")
            st.markdown("**Sources that contributed**")
            show_literal(res.sources)

# ---------------------------------------------------------------------------------- Ask
with tab_ask:
    query = st.text_input("Question", placeholder="e.g. Apple total net sales FY2023", key="ask_query")
    col1, col2 = st.columns(2)
    strategy = col1.selectbox("Retrieval strategy", STRATEGIES, index=STRATEGIES.index("router"))
    k = col2.slider("Evidence chunks", 3, 20, cfg["retrieval"]["top_k"])

    # Phase 8: generated answer, checked by the verifier (slow on the CPU, so only on request)
    with st.container(border=True):
        st.markdown("**Verified answer** (LLM + verifier; 10-80 s on this laptop)")
        c1, c2 = st.columns([2, 1])
        example = c1.selectbox("Example (or use the question above)", [""] + VERIFY_EXAMPLES, key="verify_example")
        use_llm = c2.radio("Answer by", ["LLM (Ollama)", "No LLM (extractive)"], key="verify_mode") == "LLM (Ollama)"
        verify_query = query or example
        if st.button("Generate and verify", disabled=not verify_query):
            provider = get_provider() if use_llm else None
            if use_llm and provider is None:
                st.warning("Ollama is not running: answering in extractive mode.")
            with st.spinner(f"Generating and verifying: {verify_query}"):
                show_verified(answer_verified(verify_query, get_retriever(), get_nli(), provider))

    if query:
        retriever = get_retriever()
        result = retriever.search(query, strategy, k=k)
        ans = extractive_answer(retriever.conn, query, result.hits, result.decision)

        if ans.facts:
            st.subheader("Exact numbers (XBRL company facts)")
            st.dataframe(pd.DataFrame([{"company": f.ticker, "metric": f.metric, "period": f.period,
                                        "value": f.value, "period dates": f"{f.start} to {f.end}".strip(),
                                        "source": f"{f.form} filed {f.filed} ({f.accession})", "note": f.note}
                                       for f in ans.facts]), hide_index=True, width="stretch")
            if any("RESTATED" in f.note for f in ans.facts):
                st.warning("A later filing reports a different value for the same period (restatement, "
                           "e.g. after a stock split). Both values are shown.")
        elif ans.metrics:
            st.info(f"No XBRL fact found for {', '.join(ans.metrics)} with the companies/periods asked.")

        st.subheader("Most relevant sentences")
        if not ans.sentences:
            st.info("No evidence sentences found.")
        else:
            show_literal([s.text for s in ans.sentences],
                         small=[f"[chunk {s.hit.chunk_id}: {s.hit.ticker} {s.hit.form} {s.hit.fiscal_period}, "
                                f"{s.hit.section_title}]" for s in ans.sentences], numbered=True)

        show_reasons(result)
        with st.expander(f"Evidence chunks ({len(result.hits)}, {result.seconds * 1000:.0f} ms)"):
            for h in result.hits:
                where = f"{h.ticker} {h.form} {h.fiscal_period} | {h.section_title} | ranks {h.ranks}"
                st.html(f"<b>chunk {h.chunk_id}</b>: {html.escape(where)}")
                st.text(h.text)

# ---------------------------------------------------------------------------------- Compare
with tab_compare:
    query_c = st.text_input("Question", placeholder="e.g. how much did Microsoft pay for Activision Blizzard",
                            key="compare_query")
    chosen = st.multiselect("Strategies", STRATEGIES, default=["bm25", "dense", "hybrid", "router"])
    k_c = st.slider("Top k", 3, 10, 5, key="compare_k")
    if query_c and chosen:
        retriever = get_retriever()
        results = {s: retriever.search(query_c, s, k=k_c) for s in chosen}

        # overlap: which chunk is found by which strategy
        all_ids = list(dict.fromkeys(h.chunk_id for r in results.values() for h in r.hits))
        overlap = pd.DataFrame({s: ["x" if cid in {h.chunk_id for h in r.hits} else "" for cid in all_ids]
                                for s, r in results.items()}, index=[f"chunk {c}" for c in all_ids])
        st.markdown("**Which strategy found which chunk**")
        st.dataframe(overlap, width="stretch")

        for s, r in results.items():
            st.markdown(f"### {s} ({r.seconds * 1000:.0f} ms)")
            show_reasons(r)
            st.dataframe(hits_table(r.hits), hide_index=True, width="stretch")

# ---------------------------------------------------------------------------------- Upload
with tab_upload:
    st.markdown("Upload filings (HTML, TXT, PDF, or XBRL company-facts JSON). The company is taken from the "
                "text if one of the three companies is named often enough; the form type is predicted by "
                "the classifier. Exact duplicates (same SHA-256) are skipped.")
    files = st.file_uploader("Files", type=ALLOWED_TYPES, accept_multiple_files=True)
    if files and st.button("Index uploaded files"):
        upload_dir = cfg.path("upload_dir")
        upload_dir.mkdir(parents=True, exist_ok=True)
        paths = []
        for f in files:
            path = upload_dir / Path(f.name).name          # keep only the file name (no folders)
            path.write_bytes(f.getbuffer())
            paths.append(path)
        with st.spinner("Indexing (parse, chunk, classify, dedup, extract, BM25, embeddings) ..."):
            report = index_files(paths)
        get_retriever.clear()                              # reload the indexes on the next query
        st.success(f"{report['files_added']} added, {report['files_skipped']} skipped, "
                   f"{report['total_seconds']} s")
        st.dataframe(pd.DataFrame([{k: d.get(k, "") for k in ("status", "file", "doc_id", "ticker", "company_source",
                                                                "form", "vote_share", "chunks", "near_duplicates",
                                                                "relations", "reason")}
                                   for d in report["documents"]]), hide_index=True, width="stretch")
        st.markdown("**Seconds per stage**")
        st.dataframe(pd.DataFrame([report["seconds_per_stage"]]), hide_index=True)

# ---------------------------------------------------------------------------------- Corpus
with tab_corpus:
    conn = get_retriever().conn
    docs = pd.read_sql_query("SELECT * FROM document_summary", conn)
    c1, c2, c3 = st.columns(3)
    c1.metric("Documents", len(docs))
    c2.metric("Chunks", int(docs["n_chunks"].sum()) if "n_chunks" in docs else 0)
    c3.metric("Near-duplicate chunks", int(docs["n_dup_chunks"].sum()) if "n_dup_chunks" in docs else 0)
    st.dataframe(docs, hide_index=True, width="stretch")
