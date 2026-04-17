# தெளிவு · Thelivu

> *தெளிவு (thelivu)* — Tamil for **clarity**

**20 years of Indian parliamentary Q&A, at your fingertips.**

Ask what Parliament actually said — not what the news reported, not what Wikipedia summarised — but the verbatim question an elected MP asked on the floor of the House, and the verbatim answer a minister gave under oath.

---

## What Thelivu can do

**Ask anything about Indian policy, across 20 years of Parliament:**

---

**"What can you infer from questions Tamil Nadu MPs asked about the Cauvery water dispute over the years?"**

> Based on the retrieved excerpts, it can be inferred that MPs from Tamil Nadu have consistently raised the Cauvery dispute across two decades. Key inferences:
>
> 1. **Persistence** — Questions asked as early as 2000 and as recently as 2018, suggesting the issue remains unresolved
> 2. **Water release concerns** — Recurring questions about Karnataka's adherence to the Cauvery Water Disputes Tribunal interim order
> 3. **Seeking Central intervention** — MPs consistently sought Union Government involvement and a Cauvery Management Board
> 4. **Agricultural impact** — Questions highlight crop losses tied to non-release of water
> 5. **Trust deficit** — The framing of questions reflects a consistent lack of confidence in Karnataka's compliance
>
> *Sources: MANISHANKAR AIYAR (INC, Tamil Nadu) | Water Resources | Apr 2000 | LS13 — VANAROJA R (ADMK, Tamil Nadu) | Water Resources | Mar 2017 | LS16 — and 13 others*

---

**"How did UPA and BJP governments approach coal differently?"**

> During the UPA government (2004–2014), coal sector participation was governed by the Coal Mines (Nationalisation) Act, 1973, with private sector access limited to captive consumption. The Expert Committee on Coal Sector Reforms submitted reports in 2005 and 2007 recommending efficiency improvements.
>
> The BJP government (2014–2019) took a more aggressive reform stance — introducing the Coal Mines (Special Provisions) Act 2015, shifting to an auction-based allocation system, increasing production targets to 795 million tonnes by 2016-17, and explicitly encouraging private sector participation and coal gasification.
>
> The most significant shift: UPA's opaque allocation system vs BJP's transparent auction mechanism — a distinction MPs pressed for repeatedly across LS14, LS15, and LS16.
>
> *Sources: COAL ministry Q&As spanning LS13 (2002) through LS16 (2018) — 20 citations*

---

**"Has the government been transparent about farmer suicides?"**

> Retrieved excerpts show a mixed record. Some questions received substantive data — state-wise figures, NCRB statistics, relief package details. However, several questions between 2004 and 2014 received evasive responses: answers tabled rather than given on the floor, or referred to state government jurisdiction.
>
> The pattern of deflection to state responsibility is itself a finding — Parliament repeatedly asked the Union Government to act, and the Union Government repeatedly said it was a state subject.
>
> *Sources: Agriculture ministry Q&As, LS13–LS16*

---

These are not summaries of news articles. Every claim traces to a specific MP, a specific minister, a specific date, a specific Lok Sabha session — from the official parliamentary record.

---

## Why Thelivu exists

India's Parliament generates thousands of Q&A pairs every session. An MP asks a minister a direct question. The minister answers on the floor of the House — or deflects, or tables a statement, or says "does not arise." All of it is recorded. All of it is public.

But practically none of it is accessible.

To find what Parliament said about air pollution between 2004 and 2014, you would need to:
- Download hundreds of PDFs from eparlib.sansad.in
- Read through parliamentary legalese
- Cross-reference ministry names across government restructuring
- Manually connect an MP's question to a minister's answer
- Repeat across 20 years and all ministries

That is weeks of work. Most citizens never do it. Most journalists never do it. Policy positions go unscrutinised. Evasions go unnoticed.

**Thelivu collapses 20 years of parliamentary history into one question.**

The name means clarity in Tamil — தெளிவு. The goal is civic clarity: knowing what your government actually said, not what it claims to have said.

---

## What makes this different from ChatGPT

| | ChatGPT | Thelivu |
|---|---|---|
| Source | News, Wikipedia, web | Official parliamentary record |
| Citations | Often hallucinated | Real MP, ministry, date, session |
| Evasion detection | Cannot detect | Surfaces "tabled" and "does not arise" |
| Temporal reasoning | Limited | Cross-Lok Sabha comparison built in |
| Scope | Opaque | Explicit: LS13–16, 1999–2019, all ministries |
| Verifiable | Rarely | Every answer traceable to parliamentary source |

ChatGPT tells you what journalists wrote about coal policy. Thelivu tells you what the Coal Minister said when an elected MP asked the hard question — with the date, the MP's name, and enough detail to verify it yourself.

---

## Retrieval Evaluation

Evaluated on 25 hand-crafted queries across 5 types using LLM-as-judge
(G-Eval approach). Three configurations tested against the same eval set.

### Results

| Configuration | Recall@10 | MRR | Notes |
|---|---|---|---|
| Dense only (MiniLM baseline) | 0.86 | 0.93 | Baseline |
| + BM25 hybrid | 0.85 | 0.93 | No improvement — evaluated and rejected |
| + Cross-encoder reranking | **0.92** | **0.95** | Deployed |

### By query type (final configuration)

| Query type  | Recall@10 | MRR  | Notes |
|-------------|-----------|------|-------|
| Temporal    | 0.94      | 1.00 | Cross-Lok Sabha retrieval strong |
| Factual     | 0.84      | 1.00 | +0.14 improvement from reranking |
| Comparative | 0.88      | 0.84 | +0.16 improvement from reranking |
| Exploratory | 1.00      | 1.00 | Perfect recall |
| Filtered    | 0.96      | 0.90 | State/party filters working correctly |
| **Overall** | **0.92**  | **0.95** | |

### What each stage added

**Dense retrieval (MiniLM)** — strong baseline. Parliamentary Q&A is verbose
enough that 384-dimensional embeddings capture semantic meaning well. Temporal
and exploratory queries already near-perfect.

**BM25 hybrid** — evaluated to address scheme name acronym recall gaps
(MGNREGA: 0.30). Finding: dense retrieval already finds the right chunks.
Low F002 recall reflects a query-corpus mismatch — the specific job creation
figure requested does not exist cleanly in the 1999-2019 corpus. BM25 added
no improvement. Evaluated and rejected — code kept in `agent/bm25_index.py`
for reference.

**Cross-encoder reranking** — significant improvement on factual (+0.14) and
comparative (+0.16) queries. The cross-encoder reads query and chunk jointly,
correctly identifying which of 20 retrieved candidates most directly answers
the question. Model: `cross-encoder/ms-marco-MiniLM-L-6-v2`, local, free,
Apache 2.0.

### Evaluation methodology

LLM-as-judge (Groq llama-3.3-70b) for relevance judgements. Known limitation:
same model family used for production synthesis and evaluation — potential
self-serving bias. In production this would be supplemented by synthetic query
generation, user click-through signals, and human annotation of failure cases.

Eval script: `eval/evaluate.py` | Results: `eval/results_reranked.json`

---

## Architecture

Thelivu is an end-to-end RAG system — from raw parliamentary data to a streaming conversational interface. Every layer was designed with the constraints of parliamentary text in mind.

```
Raw TSV (TCPD-IPD)
    ↓
load_tcpd.py          — parse, clean, normalise 298k Q&A pairs
    ↓
chunk_structure.py    — sub-question splitting
    ↓
embed_and_index.py    — ChromaDB with MiniLM embeddings
    ↓
[Query]
    ↓
classifier.py         — Groq: query type + metadata filter extraction
    ↓
retriever.py          — ChromaDB: strategy-aware retrieval (20 candidates)
    ↓
reranker.py           — cross-encoder reranking to top 10
    ↓
context_builder.py    — chronological structuring for LLM
    ↓
synthesiser.py        — Groq primary, Gemini fallback
    ↓
formatter.py          — citations block
    ↓
Chainlit UI           — streaming response
```

---

### Data — TCPD-IPD

**Source:** Trivedi Centre for Political Data, Ashoka University
**Dataset:** Indian Parliament Dataset (Question Hour) — peer-reviewed academic dataset
**Coverage:** Lok Sabha 13–16, 1999–2019, all ministries
**Size:** 298,293 Q&A pairs, 15 structured columns per record

Each record includes: question text, answer text, ministry, date, MP name, party, state, constituency, Lok Sabha number, question type (Starred/Unstarred), source URL.

This dataset was chosen over raw scraping for a specific reason: clean structured text with no OCR noise, richer metadata than any scraped source, and peer-reviewed quality assurance from a dedicated academic institution.

---

### Chunking Strategy

Parliamentary Q&As have a specific structure: questions broken into sub-parts (a)(b)(c) with corresponding ministerial answers. Naive token-based chunking destroys this structure.

**`chunk_structure.py` implements sub-question chunking:**

```
Q: Will the Minister state:
(a) whether pollution monitoring exists
(b) what steps have been taken
(c) the budget allocated

→ Split into 3 independent chunks:
   chunk_a: Q(a) + A(a)  →  "703 monitoring stations exist"
   chunk_b: Q(b) + A(b)  →  "Steps include installation of..."  
   chunk_c: Q(c) + A(c)  →  "Rs 450 crore allocated"
```

A user asking about budget allocation retrieves the (c) chunk directly — not a 2000-token blob where the figure is buried.

**Finding from this analysis:** 83.2% of parliamentary answers bundle all sub-parts together rather than answering each independently — a finding about parliamentary practice, not a limitation of the pipeline. Ministers routinely answer "(a) and (b): the government has taken the following steps..." Only 13.5% of Q&As have independently splittable sub-questions, producing 132,393 precision sub-chunks from 40,257 Q&As.

**Total corpus after chunking:** 390,309 chunks

---

### Embedding and Indexing

**Model:** `all-MiniLM-L6-v2` via ChromaDB's built-in embedding function
**Index:** HNSW with cosine similarity
**Dimensions:** 384

Each chunk is embedded with a metadata prefix to improve retrieval precision:

```
Ministry: ENVIRONMENT AND FORESTS | Date: 2018-08-10 | LS16 | Starred | Part a of 3
Q: Pollution Monitoring Networks
(a) whether pollution monitoring exists
A: Yes, 703 monitoring stations exist across India...
```

The metadata prefix means the embedding model sees ministry name, date, and Lok Sabha term as part of the semantic context — not just as filter fields. A query about "environment ministry 2018" retrieves this chunk more precisely than pure semantic similarity alone.

The original chunk text is preserved separately as `display_text` in metadata — shown to the user without the prefix.

**ChromaDB stores per chunk:**
- `documents` — metadata-prefixed text (what gets embedded)
- `display_text` — original Q&A text (what gets shown)
- `answer_length` — character count of answer portion
- `is_sub_chunk`, `sub_part`, `parent_id` — structural provenance
- All 15 TCPD-IPD metadata fields

---

### Query Classification

Before retrieval, every query is classified by a Groq LLM call:

```python
{
  "query_type": "comparative",         # temporal | factual | comparative | exploratory
  "filters": {
    "ministry": "COAL",                # extracted and normalised to ChromaDB values
    "state": "Tamil Nadu",             # for MP-origin filtering
    "party": "DMK",                    # for party-specific queries
    "lok_sabha_number": null,
    "date_from": null,
    "date_to": null
  },
  "reasoning": "Query compares two government periods on a specific policy domain"
}
```

Classification drives two downstream decisions: retrieval strategy and context structuring.

**Ministry normalisation handles government restructuring:**
```python
"Environment, Forests and Climate Change" → "ENVIRONMENT AND FORESTS"
"Communications and Information Technology" → "COMMUNICATIONS AND INFORMATION TECHNOLOGY"
```

Ministry names changed across governments. Without normalisation, queries about environment policy would miss half the corpus.

---

### Retrieval Strategy

Different query types need different retrieval strategies:

```python
RETRIEVAL_CONFIG = {
    "factual":     {"n_results": 15, "strategy": "similarity"},
    "temporal":    {"n_results": 5,  "strategy": "per_lok_sabha"},
    "comparative": {"n_results": 5,  "strategy": "per_lok_sabha"},
    "exploratory": {"n_results": 20, "strategy": "similarity"},
}
```

**`per_lok_sabha` strategy** — for temporal and comparative queries, runs 4 separate ChromaDB queries (one per Lok Sabha term) and retrieves top 5 from each. This forces chronological coverage — without it, similarity search clusters around the most discussed period and misses the temporal spread needed to answer "how has this changed?"

```python
for ls in ["13", "14", "15", "16"]:
    results = collection.query(
        query_texts=[query],
        n_results=5,
        where={"lok_sabha_number": ls}
    )
```

**Metadata filters** extracted by the classifier (ministry, state, party, Lok Sabha number) are applied as ChromaDB `where` clauses. Multiple filters use ChromaDB's `$and` operator.

---

### Context Building

Retrieved chunks are structured before the LLM sees them. For temporal and comparative queries, chunks are sorted chronologically so the LLM can reason about change over time:

```
[1] 2002-05-06 | COAL | LS13 | Unstarred
Q: Allocation of coal blocks for captive mining
A: Coal blocks are allocated under the Coal Mines Act...

[2] 2008-12-10 | COAL | LS14 | Unstarred  
Q: Corruption in coal block allocation
A: The matter is under examination...

[3] 2015-04-23 | COAL | LS16 | Unstarred
Q: Coal Mines Special Provisions Act implementation
A: The auction-based system has been introduced...
```

The LLM sees a structured timeline, not a random pile of chunks. This is what enables temporal inference — "the language shifted from allocation to auction between LS14 and LS16."

---

### LLM Layer

**Primary:** Groq `llama-3.3-70b` — fast inference, generous free tier
**Fallback:** Gemini `gemini-2.5-flash` — activates on any Groq error

The synthesis prompt frames Thelivu's identity explicitly:

```
You are Thelivu, a civic intelligence assistant that helps Indian citizens
understand what their Parliament has discussed and decided.

Be specific — cite actual data, numbers, dates, scheme names where present.
Be honest — if the government was evasive, say so clearly.
Be temporal — note when things changed if excerpts span multiple years.
Use citation numbers inline e.g. "703 monitoring stations exist [3]"
```

The prompt instructs the LLM to surface evasion explicitly — "if the government was evasive, say so." This is the design decision that makes Thelivu different: the absence of a substantive answer IS information, and the system is designed to surface it.

Streaming is enabled on both providers — responses appear word by word in the UI.

---

### Orchestration — LangGraph

The pipeline is implemented as a LangGraph directed graph — five nodes, linear execution, typed state:

```python
class GraphState(TypedDict):
    query: str
    query_type: str
    filters: dict
    classification_reasoning: str
    classification_llm: str        # "groq-llama-3.3-70b" or "gemini-2.5-flash-lite"
    chunks: list[dict]
    context: str
    chunk_citations: list[dict]
    answer: str
    llm_used: str
    fallback_reason: Optional[str]
    final_answer: str
    citations_block: str
```

Each node receives the full state and returns an updated state. LangGraph handles async execution throughout — classifier, retriever, synthesiser are all `async def` functions.

---

### Query Logging

Every invocation is logged to `logs/queries.jsonl` — one JSON record per query:

```json
{
  "ts": "2025-04-14T10:23:01.412Z",
  "query": "Has coal policy changed between UPA and BJP?",
  "query_type": "comparative",
  "filters": {"ministry": "COAL", "state": null, "party": null, "lok_sabha_number": null},
  "classification_llm": "groq-llama-3.3-70b",
  "n_chunks": 20,
  "ls_sessions": ["13", "14", "15", "16"],
  "llm_used": "groq-llama-3.3-70b",
  "fallback_reason": null,
  "answer_length": 1842,
  "latency_ms": 3201.4
}
```

The logger wraps `graph.ainvoke()` — it records which LLM handled each stage, whether fallback triggered and why, how many chunks were retrieved, which Lok Sabha sessions were represented, and end-to-end latency. JSONL format means each line is independently parseable; append-only so no record is ever lost.

---

### UI — Chainlit

```python
@cl.on_chat_start
async def on_chat_start():
    # Welcome message with Tamil script, example queries, corpus metadata

@cl.on_message
async def on_message(message: cl.Message):
    async with cl.Step(name="Searching 20 years of parliamentary records..."):
        result = await agent_run(message.content)
    
    await cl.Message(
        content=result["final_answer"],
        elements=[cl.Text(name="Sources", content=result["citations_block"], display="side")]
    ).send()
```

Citations appear in a side panel. The LLM used (Groq/Gemini) is shown as a footer on each response.

---

## Stack

| Component | Technology |
|---|---|
| Data | TCPD-IPD (Ashoka University) |
| Chunking | Custom sub-question splitter |
| Embeddings | `all-MiniLM-L6-v2` via ChromaDB |
| Vector DB | ChromaDB (HNSW, cosine) |
| Reranker | `cross-encoder/ms-marco-MiniLM-L-6-v2` (local) |
| Orchestration | LangGraph |
| Classification LLM | Groq `llama-3.3-70b` |
| Synthesis LLM | Groq `llama-3.3-70b` (Gemini fallback) |
| UI | Chainlit |
| Language | Python 3.13 |
| Package manager | uv |

---

## Data Pipeline

```
TCPD-IPD TSV (298,293 rows)
    ↓ load_tcpd.py
chunks.jsonl (298,173 chunks, 1 per Q&A)
    ↓ chunk_structure.py
chunks_structured.jsonl (390,309 chunks)
  — 40,257 Q&As split into 132,393 sub-chunks (13.5%)
  — 247,949 kept as single chunks (83.2% have combined answers)
  — 9,967 fallback single chunks (3.3% ambiguous structure)
    ↓ embed_and_index.py
ChromaDB collection: 390,309 vectors × 384 dimensions
  — Mean answer length: 986 chars
  — Median answer length: 595 chars
  — Range: 3 chars ("No, Madam.") to 120,467 chars
```

---

## Project structure

```
thelivu/
  .gitignore
  .python-version
  pyproject.toml
  uv.lock
  chainlit.md             ← Chainlit sidebar content
  README.md
  SETUP.md                ← full setup and ingestion guide
  ingestion/
    load_tcpd.py          ← parse TCPD-IPD TSV
    chunk_structure.py    ← sub-question splitting
    embed_and_index.py    ← ChromaDB ingestion
  agent/
    state.py              ← LangGraph GraphState
    classifier.py         ← query classification
    retriever.py          ← ChromaDB retrieval
    context_builder.py    ← context structuring
    synthesiser.py        ← LLM synthesis with fallback
    formatter.py          ← citation formatting
    graph.py              ← LangGraph assembly
    logger.py             ← JSONL query logger
  app/
    main.py               ← Chainlit entry point
  colab/
    embed_topics.ipynb    ← BERTopic topic modelling (exploratory)
```

---

## Known limitations and roadmap

**Current limitations (measured):**
- Scheme name acronyms hurt factual recall — MGNREGA query recall@10 = 0.30 (query-corpus mismatch, not a retrieval gap)
- Explicit Lok Sabha filter conflicts in comparative queries — C004 recall@10 = 0.20
- Corpus ends at 2019 — Lok Sabha 17/18 not yet available in bulk format
- English only — Hindi Q&As not indexed

**v2 — retrieval quality (shipped):**
- Cross-encoder reranking — implemented. recall@10 0.86→0.92, MRR 0.93→0.95
- Retriever filter conflict fix — C004 Lok Sabha explicit query handling (pending)
- Re-evaluate after each change — same 25-query eval set, comparable numbers

**v3 — intelligence layer:**
- Evasiveness scoring — fine-tuned classifier on parliamentary answer patterns
- Parliamentary NER — domain-specific entity extraction (scheme names, budget figures)
- Topic modelling — BERTopic on subject lines for topic-based browsing
- Temporal stance detection — did government position strengthen or weaken

**v4 — scale and data:**
- Lok Sabha 17 + 18 when bulk data becomes available
- Rajya Sabha corpus — same pipeline, different source
- Hindi Q&A support
- Hosted deployment — ChromaDB HttpClient, Hetzner VPS, ~$10/month
- Synthetic eval query generation from corpus for larger eval set

---

## Running locally

```bash
uv sync                             # install dependencies
uv run chainlit run app/main.py     # start the app
```

The ChromaDB index (`db/`) must be present. For full setup including ingestion
pipeline, API keys, and dataset download — see **[SETUP.md](SETUP.md)**.

---

## Running the evaluation

```bash
# Run baseline evaluation (requires GROQ_API_KEY)
uv run python eval/evaluate.py

# Results saved to eval/results_baseline.json
# Compare against future improvements by running again after changes
```

The eval set is at `eval/eval_set.json` — 25 queries across temporal, factual,
comparative, exploratory, and filtered types. To extend: add entries to eval_set.json
and rerun. The LLM judge is consistent — numbers are comparable across runs.

---

## Data attribution

Parliamentary Q&A data: **TCPD Indian Parliament Dataset (Question Hour) 1.0**
Bhogale, Saloni. Trivedi Centre for Political Data, Ashoka University, 2019.

Original source: Lok Sabha Secretariat, Parliament of India. All parliamentary Q&A is public domain.
