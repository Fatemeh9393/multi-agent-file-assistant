# Multi-Agent File Assistant

A Python file-search and summarization assistant that separates coordination, document retrieval, evidence extraction, and file operations. The goal is to help a user locate relevant information across a bounded workspace and produce a source-linked answer or report.

The project began as a Langroid coursework prototype. This AI-assisted portfolio extension restores two missing file-tool modules, adds a runnable local mode, an optional Langroid integration, input validation, logging, a benchmark corpus, and repeatable evaluation.

## Architecture

```mermaid
flowchart TD
    U[User question] --> C[Coordinator]
    C --> S[Search specialist]
    S --> F[Validated workspace tools]
    F --> S
    S --> C
    C --> E[Evidence summarizer]
    E --> F
    F --> E
    E --> C
    C --> A[Answer with source paths]
    C --> R[Optional new report<br>explicit caller choice]
    C --> L[Structured application logs]
```

| Component | Responsibility |
|---|---|
| `multi_agent_assistant.py` | Coordinate search then evidence extraction; return status, source paths, error codes, and elapsed time |
| `file_search_agent.py`, `search_tool.py` | Rank documents by lexical overlap plus an explicit, limited topic vocabulary, and delegate retrieval |
| `file_summarizer_agent.py`, `summarizer_tool.py` | Extract exact source excerpts and identify the source |
| `workspace.py`, `file_tools.py` | Confine file operations to a selected root and enforce file/size limits |
| `langroid_integration.py` | Optional LLM-driven orchestrator with separate search and summary agents |

**Two execution modes**

- **Local (tested):** deterministic multi-component orchestration, lexical search with limited domain-vocabulary expansion, extractive summaries. Python standard library only; no API key, network or language model needed.
- **Langroid (experimental):** a read-only Langroid coordinator delegates to separate ChatAgent/Task specialists that use the same bounded retrieval and evidence tools. Requires the optional dependencies and a configured provider/model. This mode has **not been live-tested** and is not included in the reported benchmark.

## Quick start

Use Python 3.10 or later. Run commands from the repository root.

```bash
python multi_agent_assistant.py --query "When is the quarterly budget deadline?" --limit 1
python multi_agent_assistant.py --summarize project_budget.md
python multi_agent_assistant.py --query "budget deadline" --report budget_summary.md
python evaluate.py
python -m unittest discover -s tests -v
```

The default workspace is `demo_documents/`, containing small **fictional** examples. You can choose an authorized local directory with `--workspace`. Reports are local-only, created at a relative path explicitly provided by the caller, and never overwrite existing files. Do not use confidential data in external-provider mode.

Example (from the actual local run; request ID and timings omitted):

```json
{
  "status": "ok",
  "answer": "[project_budget.md]\n- # Quarterly budget\n- The quarterly budget deadline is March 18.\n- Submit expense requests to the finance coordinator before the deadline.",
  "sources": ["project_budget.md"],
  "error_code": null
}
```

See [example_response.json](outputs/example_response.json) for the full output.

## Reliability and error handling

- Limit access to a caller-selected directory; reject absolute paths, parent traversal, hidden paths and symbolic links.
- Read only bounded-size, UTF-8 text-like files (.txt, .md, .csv, .json); skip unsupported extensions and surface invalid encoding, access errors, missing files and file-count limits.
- Return explicit statuses (`ok`, `partial`, `no_match`, `error`) and stable error codes.
- No arbitrary file writes by an LLM: report creation requires the local caller to select a new path. Existing files are never overwritten.
- Use fresh per-request LLM agents, bounded task turns, and controlled tool access in the optional adapter.
- Application logging includes request IDs, stage completions, counts, durations and error codes. It omits raw queries, document contents, absolute paths and keys. Provider/third-party logging is separate and not governed by this application logger.

Example log events:

```text
INFO request=<id> event=start mode=local
INFO stage=search event=complete examined=9 matches=1 skipped=0
INFO stage=summarize event=complete excerpts=3
INFO request=<id> event=end status=ok sources=1 elapsed_ms=<duration>
```

[Actual evaluation log](outputs/sample_evaluation_log.txt) · [Unit test results](outputs/test_results.txt)

## Evaluation

The checked-in test set contains 22 hand-written question cases over nine small synthetic documents (eight subject-matter files plus the corpus README). Expected source paths and answer terms are declared in [evaluation/cases.json](evaluation/cases.json). The evaluation checks whether the correct source appears within the top three and whether the corresponding evidence block contains the expected terms. For unanswerable cases, success requires explicit abstention. This is a small **in-repository regression benchmark**, not an independently collected test set or LLM-grade answer correctness evaluation.

| Metric | Result |
|---|---:|
| Answerable questions: top-1 source accuracy | 16 / 17 (94.1%) |
| Answerable questions: expected source in top three | 16 / 17 (94.1%) |
| Answerable questions: expected evidence terms present | 15 / 17 (88.2%) |
| Unanswerable questions: correct abstention | 4 / 5 (80.0%) |
| Overall case pass rate | **19 / 22 (86.4%)** |
| Unit tests | **21 / 21 passed** |

**What worked:** the assistant linked direct fact-based questions to appropriate documents and returned source excerpts. It also handled all 21 automated unit tests, including directory traversal, symlink escape, invalid encoding, missing files, report overwrite prevention and logging checks.

**What did not work:** the benchmark deliberately retains three failures.

| Case | Failure | Next improvement |
|---|---|---|
| Q19 | Paraphrased budget question had no matching lexical terms | Semantic or hybrid retrieval |
| Q20 | Found the music document but excerpt selection omitted the capacity answer | Better sentence ranking and wider evidence windows |
| Q21 | Question referenced an existing release but asked for a missing phone number; retrieval returned related text instead of abstaining | Evidence-entailment/answerability verification |

This is why retrieved relevance must not be conflated with answer correctness. All reported metrics are **only for the deterministic local mode**, not live Langroid agents. Latency is a local measurement on a tiny fixture corpus; it is not a cloud-service benchmark.

[Full results (CSV)](outputs/evaluation_results.csv) · [Detailed case responses (JSON)](outputs/evaluation_results.json) · [Evaluation summary](outputs/evaluation_summary.json)

### Original-course regression checks

The original course files, provided separately, revealed that generic queries about music found only two of the three relevant files and generic finance queries missed all three finance files. An explicit, narrowly scoped topic vocabulary (music and finance) was added to lexical search. After this adaptation, all **3/3** original-workflow regression scenarios passed in local mode:

- Beethoven single-file extractive summary.
- Music retrieval: all three expected source documents.
- Finance retrieval: all three expected source documents and creation of a Markdown report with source headings.

This was an adapted development regression, not an independent or untouched evaluation. The raw course reading materials are not included. The summary records only filenames and boolean outcomes. Reproduce with the original documents you are authorized to use:

```bash
python course_regression.py --documents path/to/myfiles
```

[Original-course regression summary](outputs/course_regression_summary.json)

## Optional Langroid mode

Install the optional package requirements:

```bash
python -m pip install -r requirements-langroid.txt
```

Copy `.env.example` to `.env` locally and set your configured provider's model identifier and credentials. See the [Langroid documentation](https://langroid.github.io/langroid/quick-start/chat-agent/) for supported provider configuration. Never commit a key. Use only the fictional demo workspace, or data specifically authorized for transmission to the selected provider.

```bash
python multi_agent_assistant.py --mode langroid --query "Summarize the quarterly budget deadline" --allow-remote
```

The supplied original course lockfile used Langroid 0.59.19; this optional adapter targets the newer documented API (requirements-langroid.txt), and the original lockfile is deliberately not reused. Compatibility and live service behavior remain unverified.

The opt-in flag acknowledges that permitted tool results and prompts may be sent to the configured provider. This adapter follows the documented ChatAgent, Task and ToolMessage patterns but still requires a live integration test with a chosen model and its credentials. Generated answers are marked unverified; tool-sourced file names are recorded separately from LLM claims. It does not assert that a model finished via DoneTool or that all generated claims are grounded.

## Limitations / next steps

- The lexical local search uses only a small explicit topic vocabulary and cannot reliably resolve other paraphrases or determine whether a relevant document contains an answer; it does not perform abstractive LLM summarization.
- The benchmark is small, synthetic and authored alongside the implementation. Test on a separate corpus and compare semantic retrieval before claiming real-world accuracy.
- Limits are intentionally conservative (100 files, 64 KiB per file, 1–10 results). Large files, PDF, images and databases are unsupported.
- Path checks are defense in depth, not a hardened OS sandbox; the local workspace assumes non-adversarial filesystem changes during a request. Use OS isolation, review permissions and keep sensitive files outside the workspace.
- Prompt injection defenses are limited to read-only scoped tools and instructions not to follow document content; they are not a guarantee against malicious LLM output or disclosure to its provider.
- Live LLM/API failure, token usage, costs and LLM answer quality have not been evaluated.

## Acknowledgments

Based on the original Langroid file-agent coursework prototype. The new local mode, tool refactor, sample corpus, evaluation and documentation were developed with AI assistance. All bundled demonstration documents and benchmark questions are fictional. Original course documents are not redistributed; their adapted regression results are reported separately. No private files or API credentials are included.
