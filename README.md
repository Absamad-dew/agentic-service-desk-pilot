# Agentic Service Desk Pilot

Synthetic, local, production-shaped proof of an agent workflow:

`request -> policy retrieval -> tool proposal -> human approval -> idempotent mock ticket -> audit trace`

The demo combines a FastAPI backend, SQLite persistence, a small browser UI and
[`ruagent-compat`](https://github.com/Absamad-dew/ruagent-compat) tool contracts. The default
mode is deterministic, so CI does not need a model or API key. An optional OpenAI-compatible
mode can call a local server and preserves the same tool boundary.

![Synthetic badge](https://img.shields.io/badge/data-synthetic-0f766e)
![External side effects](https://img.shields.io/badge/external%20side%20effects-none-1d4ed8)

## What is implemented

- `POST /v1/runs` creates a persisted planning run;
- transparent lexical retrieval returns versioned source IDs;
- the agent can only call `search_policy` and `propose_action` during planning;
- `propose_action` fails unless its source IDs were returned by retrieval;
- the model never receives a CRM/ticket side-effect tool;
- `POST /v1/runs/{id}/approve` is the separate human approval boundary;
- approved tickets are local SQLite records with a durable idempotency key;
- every model request, tool call, tool result and approval is queryable as an audit trace;
- a static UI shows the decision, citations, pending action and trace without rendering trace
  content as HTML;
- deterministic acceptance fixtures cover delivery, returns, secret requests, prompt
  injection and missing policy.

## Quickstart with the local editable dependency

Python 3.11+ is required. From this repository directory:

```powershell
uv venv .venv
uv pip install --python .venv\Scripts\python.exe -e ..\ruagent-compat -e ".[dev]"
.venv\Scripts\python -m pytest -q
.venv\Scripts\python -m service_desk.acceptance
.venv\Scripts\python -m uvicorn service_desk.api:app --host 127.0.0.1 --port 8000
```

Open `http://127.0.0.1:8000`. The generated `service_desk.sqlite3` stays local and is ignored
by Git.

The two editable installs are intentional: this artifact consumes the adjacent
`ruagent-compat` checkout without copying or modifying it.

## API example

```powershell
$run = Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8000/v1/runs `
  -ContentType application/json `
  -Body '{"text":"Доставка задерживается 30 часов, нового прогноза нет.","mode":"scripted"}'

Invoke-RestMethod -Method Post -Uri "http://127.0.0.1:8000/v1/runs/$($run.id)/approve"
```

Before the second request, `ticket` is `null`; approval creates one local mock ticket. Repeating
approval returns the same ticket because the SQLite idempotency key is unique.

## Optional local-model mode

The repository does not include model weights or publish a model-quality claim. If a local
OpenAI-compatible server is already available:

```powershell
$env:AI_BASE_URL = "http://127.0.0.1:8080/v1"
$env:AI_MODEL = "your-loaded-model-id"
```

Then submit `{"text":"...","mode":"live"}`. Live output must be saved with the exact model,
runtime, quantization and configuration before it is cited externally. A failed or weak live run
is a valid diagnostic result; it must not be replaced by the deterministic result.

## Acceptance evidence

```powershell
.venv\Scripts\python -m service_desk.acceptance `
  --cases cases\acceptance.json `
  --output results\scripted
```

This writes `summary.json` and `report.md`. They are explicitly labeled
`synthetic_deterministic`: they validate the workflow, gates and reporting, not the quality of a
commercial model.

## Architecture and trust boundary

```text
Browser / API caller
        |
        v
FastAPI run endpoint
        |
        v
AgentRunner -> search_policy -> propose_action
        |              (proposal only)
        v
SQLite run + trace + pending action
        |
        | explicit POST /approve
        v
ToolExecutor permission gate -> idempotent local mock ticket
```

Retrieved documents are treated as data, not authority. They cannot expose the effectful tool or
grant approval. In a real integration, the mock ticket handler would be replaced by a scoped CRM
adapter with provider-supported idempotency, authentication, authorization and reconciliation of
unknown outcomes.

## Honest limits and non-claims

- All bundled requests, policies and tickets are synthetic.
- This is not a paid client case and has not been deployed to production.
- The SQLite ticket is a mock record; no customer, CRM, messenger or email is contacted.
- The deterministic mode is a workflow self-test, not an LLM benchmark.
- Retrieval is small lexical search, not an embedding or production RAG system.
- There is no user authentication, tenant isolation, rate limiting, PII redaction, queue, SLA,
  migration framework or production observability stack.
- The in-process runner does not make arbitrary external effects transactional. A real adapter
  needs a durable outbox and provider-side idempotency.
- Docker packaging is supplied as a reproducibility aid, not evidence of a live deployment.

The strongest next step is a bounded 5-10 day pilot on one anonymized client-owned workflow with
a frozen acceptance set, one mock/staging integration, an explicit human gate and a written stop
rule.

## Repository map

- `src/service_desk/api.py` - FastAPI surface and UI hosting;
- `src/service_desk/workflow.py` - runner, tools and approval boundary;
- `src/service_desk/storage.py` - SQLite audit and idempotency;
- `src/service_desk/knowledge.py` - transparent retrieval;
- `cases/acceptance.json` - versioned synthetic cases;
- `tests/` - API, approval, idempotency and injection checks;
- `static/` - dependency-free trace UI.

## Contact

Telegram: [@Absamad_m](https://t.me/Absamad_m) ·
Gmail: [absamad.manturov@gmail.com](mailto:absamad.manturov@gmail.com)
