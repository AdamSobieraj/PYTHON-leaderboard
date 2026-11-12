````markdown
# Implementation plan: chunking method comparison

## Goal
The program loads one markdown file from `data/` and splits it with 3 chunking methods. For each method it builds a BM25 index, runs a shared evaluation question set, computes metrics in 4 groups, and plots comparison charts.

## Project structure
```
chunk_eval/
├── .env                             # all secrets and settings (git-ignored)
├── .env.example                     # committed template, no real values
├── .gitignore                       # includes .env
├── data/
│   ├── contract.md                  # input document
│   └── eval_set.json                # questions + gold spans with char offsets
├── src/
│   ├── settings.py                  # loads .env, exposes typed Settings
│   ├── types.py                     # dataclasses
│   ├── tokenizer.py                 # shared tokenizer
│   ├── relevance.py                 # overlap_chars, is_relevant, graded_relevance
│   ├── chunkers/
│   │   ├── __init__.py              # CHUNKERS registry
│   │   ├── base.py                  # BaseChunker (ABC)
│   │   ├── chunker_a.py
│   │   ├── chunker_b.py
│   │   └── chunker_c.py
│   ├── llm/
│   │   ├── llm_client.py            # LLMClient (ABC)
│   │   └── agent_client.py          # default implementation, configured from Settings
│   ├── retrieval/
│   │   └── bm25_retriever.py
│   ├── metrics/
│   │   ├── ranking/
│   │   │   ├── __init__.py          # RANKING_METRICS registry
│   │   │   ├── ranking_metric.py    # RankingMetric (ABC)
│   │   │   ├── recall_at_k.py
│   │   │   ├── precision_at_k.py
│   │   │   ├── mrr.py
│   │   │   ├── map.py
│   │   │   └── ndcg_at_k.py
│   │   ├── coverage/
│   │   │   ├── __init__.py          # COVERAGE_METRICS registry
│   │   │   ├── coverage_metric.py   # CoverageMetric (ABC)
│   │   │   ├── answer_coverage.py
│   │   │   ├── token_iou.py
│   │   │   ├── token_recall.py
│   │   │   ├── token_precision.py
│   │   │   ├── token_f1.py
│   │   │   └── split_rate.py
│   │   ├── cost/
│   │   │   ├── __init__.py          # COST_METRICS registry
│   │   │   ├── cost_metric.py       # CostMetric (ABC)
│   │   │   ├── chunk_count.py
│   │   │   ├── mean_chunk_tokens.py
│   │   │   ├── median_chunk_tokens.py
│   │   │   └── mean_topk_tokens.py
│   │   └── end_to_end/
│   │       ├── __init__.py          # END_TO_END_METRICS registry
│   │       ├── end_to_end_metric.py # EndToEndMetric (ABC)
│   │       ├── answer_correctness.py
│   │       └── faithfulness.py
│   ├── eval_set.py                  # eval set generation and validation
│   ├── runner.py                    # main loop
│   └── report.py                    # CSV + charts
├── tests/
├── config.yaml                      # non-secret experiment parameters only
└── main.py
```
The three chunkers are your existing methods (e.g. fixed-size with overlap, markdown-header based, recursive/semantic). Rename files and classes accordingly.

**Rule: one class per file, one interface per file, one metric per file.** Each group folder is self-contained: its interface, its metrics, and its registry in `__init__.py`.

## 1. Settings and environment (`settings.py`, `.env`)
- `settings.py` loads `.env` with `python-dotenv` (`load_dotenv()`) once, and exposes a frozen, typed `Settings` dataclass built from `os.environ`, with defaults.
- Variables:
  - `AGENT_API_KEY` (required when end-to-end is enabled)
  - `AGENT_MODEL`
  - `AGENT_BASE_URL` (optional, for custom endpoints or proxies)
  - `AGENT_MAX_TOKENS`, `AGENT_TEMPERATURE`, `AGENT_TIMEOUT_S`, `AGENT_MAX_RETRIES`
  - `END_TO_END_ENABLED` (true/false)
- Validation fails fast with a clear error if a required variable is missing. It is only checked when end-to-end is enabled, so the program runs without an LLM and without a key.
- No other module reads `os.environ` directly. Everything goes through `Settings`.
- `.env.example` (committed) lists every variable with empty or default values:
  AGENT_API_KEY=, AGENT_MODEL=, AGENT_BASE_URL=, AGENT_MAX_TOKENS=1024, AGENT_TEMPERATURE=0.0, AGENT_TIMEOUT_S=60, AGENT_MAX_RETRIES=3, END_TO_END_ENABLED=false
- `.env` is listed in `.gitignore`.

## 2. Data types (`types.py`)
Frozen dataclasses:
- `Chunk(id, text, start, end)`, where `start/end` are character offsets in the original markdown. This is what makes methods comparable.
- `GoldSpan(start, end, text)`
- `Question(id, text, gold_spans: list[GoldSpan], gold_answer: str)`
- `RetrievalResult(question, ranked_chunks: list[Chunk], scores: list[float])`

## 3. Chunkers
**`chunkers/base.py`**
- `BaseChunker(ABC)` with attribute `name: str` and abstract method `chunk(self, text: str) -> list[Chunk]`.

Requirements:
- Every chunker **must** return valid offsets: `text[c.start:c.end] == c.text`. If a chunker normalizes text, it must keep a mapping back to the original.
- Parameters (size, overlap) are passed via the constructor, with values from `config.yaml`.
- One shared test run against all chunkers: offsets valid, no empty chunks, whole document covered.
- Each chunker lives in its own file and is registered in `chunkers/__init__.py`.

## 4. Tokenizer and retrieval
- `tokenizer.py`: a single `tokenize(text) -> list[str]` that lowercases, strips punctuation, and applies stemming or lemmatization for Polish (spaCy `pl_core_news_sm` or Morfeusz). Used **everywhere** (BM25 and token-level metrics).
- `retrieval/bm25_retriever.py`: `BM25Retriever(chunks)` built on `rank_bm25.BM25Okapi`, with `search(query, k) -> RetrievalResult`. BM25 parameters are identical for every method.

## 5. Relevance definition (`relevance.py`)
A chunk is **relevant** to a question if `overlap_chars / min(len(gold), len(chunk)) >= relevance_threshold` (default 0.5, set in config). Graded relevance for nDCG is `overlap_chars / len(gold)`. Functions: `overlap_chars`, `is_relevant`, `graded_relevance`.

## 6. Metric interfaces
Four separate ABCs, each in its own file inside its group folder. Signatures differ because each group needs different inputs.

- `metrics/ranking/ranking_metric.py`
  `RankingMetric(ABC)`: `name: str`; `compute(result: RetrievalResult, question: Question) -> float`
- `metrics/coverage/coverage_metric.py`
  `CoverageMetric(ABC)`: `name: str`; `compute(result: RetrievalResult, question: Question, doc_text: str) -> float`
- `metrics/cost/cost_metric.py`
  `CostMetric(ABC)`: `name: str`; `compute(chunks: list[Chunk], results: list[RetrievalResult]) -> float` (corpus level, not per question)
- `metrics/end_to_end/end_to_end_metric.py`
  `EndToEndMetric(ABC)`: `name: str`; `compute(result: RetrievalResult, question: Question, llm: LLMClient) -> float`

Common rules:
- Per-question metrics (ranking, coverage, end-to-end) return a value for one question; the runner averages them.
- Cost metrics are computed once per chunker over the whole corpus.
- `k` is passed in the constructor (`RecallAtK(k=3)`).
- Each group's `__init__.py` holds its registry (e.g. `RANKING_METRICS = [RecallAtK(1), RecallAtK(3), ...]`). The runner iterates over registries, so adding a metric means one new file and one registry line.

## 7. Metrics to implement

**Ranking (`metrics/ranking/`)**
- `recall_at_k.py` → `RecallAtK` (k = 1, 3, 5): Hit Rate@k, 1 if any of the top-k is relevant
- `precision_at_k.py` → `PrecisionAtK` (k = 3, 5)
- `mrr.py` → `MRR`: 1 / rank of the first relevant chunk
- `map.py` → `MAP`: average precision over all relevant chunks
- `ndcg_at_k.py` → `NDCGAtK` (k = 5): graded relevance based on gold span coverage

**Coverage (`metrics/coverage/`)** (computed on top-k, k from config, default 3)
- `answer_coverage.py` → `AnswerCoverage`: fraction of gold span characters covered by the union of returned chunks
- `token_iou.py` → `TokenIoU`: |retrieved ∩ gold| / |retrieved ∪ gold| on token sets
- `token_recall.py` → `TokenRecall`
- `token_precision.py` → `TokenPrecision`
- `token_f1.py` → `TokenF1`
- `split_rate.py` → `SplitRate`: 1 if the gold span is cut by a chunk boundary and no single chunk contains it entirely, else 0

**Cost (`metrics/cost/`)**
- `chunk_count.py` → `ChunkCount`
- `mean_chunk_tokens.py` → `MeanChunkTokens`
- `median_chunk_tokens.py` → `MedianChunkTokens`
- `mean_topk_tokens.py` → `MeanTopKTokens`: average number of tokens in the top-k across questions

**End-to-end (`metrics/end_to_end/`)**
- `answer_correctness.py` → `AnswerCorrectness`: LLM-as-judge compares the answer generated from top-k context against `gold_answer` (score 0–1)
- `faithfulness.py` → `Faithfulness`: LLM-as-judge checks whether the answer is supported only by the retrieved context
- These metrics receive an `LLMClient` instance and never touch settings or keys.

## 8. LLM client
- `llm/llm_client.py`: `LLMClient(ABC)` with `generate(prompt: str) -> str`.
- `llm/agent_client.py`: `AgentClient(LLMClient)`, receives a `Settings` object in the constructor (dependency injection, no globals).
  - Uses key, model, base URL, max tokens, temperature, timeout, and retries from `Settings`.
  - Retries with backoff on transient errors; raises a clear exception otherwise.
  - Provider-neutral name: it is the only place that knows which SDK is used, so swapping providers touches only this file and `.env`.
- Created only if `END_TO_END_ENABLED=true`.

## 9. Evaluation set (`eval_set.py`)
- An LLM generates questions per document fragment (e.g. per clause), each with an answer that is an exact quote from the text. It uses `AgentClient` and therefore `.env`.
- Offsets are computed with `text.find(gold_text)`. Validation rejects questions where the quote is missing or appears more than once.
- Output goes to `data/eval_set.json` and is reviewed manually. The runner only loads the finished file.
- Target: 30–50 diverse questions (amounts, deadlines, parties, contractual penalties, etc.).

## 10. Runner (`runner.py`)
```
settings = Settings.load()
text = read(data/contract.md); questions = load(eval_set.json)
llm = AgentClient(settings) if settings.end_to_end_enabled else None
for chunker in CHUNKERS:
    chunks = chunker.chunk(text)
    retriever = BM25Retriever(chunks)
    results = [retriever.search(q.text, k_max) for q in questions]
    for group in enabled_groups:
        for metric in group.registry:
            per-question metrics: scores[chunker][metric] = mean(...)
            cost metrics:         scores[chunker][metric] = metric.compute(chunks, results)
```
Output is a `pandas.DataFrame` (rows = chunkers, columns = metrics, plus a group column). Per-question values are kept as well, so standard deviation can be shown as error bars.

## 11. Report (`report.py`)
- Save `outputs/results.csv` and a per-question CSV.
- Four matplotlib charts, one per group: grouped bar charts (X = metrics, bars = chunkers) with values above the bars. The cost chart uses subplots with separate scales for counts and tokens.
- Optional summary scatter: Recall@3 vs MeanTopKTokens (quality/cost trade-off).
- Save PNGs to `outputs/`.

## 12. Configuration (`config.yaml`)
Non-secret experiment parameters only: document path, per-chunker parameters, `k_max`, list of `k` values, `relevance_threshold`, enabled non-LLM metric groups. Secrets, model name, and the end-to-end switch live in `.env`.

## 13. Implementation order
1. `types.py`, `tokenizer.py`, `relevance.py` + tests
2. `chunkers/base.py` + 3 chunkers + offset tests
3. `BM25Retriever`
4. `settings.py`, `.env.example`, `.gitignore`, `LLMClient`, `AgentClient`
5. Eval set generation and validation
6. Metric interfaces (4 files), then implementations: ranking → coverage → cost
7. `runner` + `report` (works end-to-end without an LLM)
8. End-to-end metrics last

## 14. Acceptance criteria
- Adding a chunker or metric requires only a new file and a registry or config entry.
- Each metric group is fully contained in its own folder, with its own interface file.
- All chunkers pass the shared offset test.
- Every metric has unit tests on hand-computed examples (e.g. MRR for a known ranking).
- `python main.py` produces the CSV and 4 charts without an LLM.
- The same tokenizer and BM25 parameters are used for all methods.
- No secrets or model names hardcoded anywhere in `src/`.
- `.env` is git-ignored; `.env.example` lists every variable.
- Program runs without `.env` when end-to-end is disabled.
- Missing required variable with end-to-end enabled gives a clear error before any processing starts.
- Unit test for `Settings`: defaults, type parsing, and missing-key validation (using `monkeypatch` on the environment).
````