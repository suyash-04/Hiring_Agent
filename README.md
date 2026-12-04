# Hiring AI Platform (v2.0)

[![Live Demo](https://img.shields.io/badge/Live%20Demo-Vercel-000000?logo=vercel&logoColor=white)](https://hiring-agent-lovat.vercel.app)
[![API Docs](https://img.shields.io/badge/API%20Docs-FastAPI-009688?logo=fastapi&logoColor=white)](https://hiring-agent-2832.onrender.com/docs)
![Python 3.12+](https://img.shields.io/badge/Python-3.12%2B-3776AB?logo=python&logoColor=white)
![LangGraph](https://img.shields.io/badge/LangGraph-Agentic%20Workflows-1C3C3C)
![PostgreSQL pgvector](https://img.shields.io/badge/PostgreSQL-pgvector-4169E1?logo=postgresql&logoColor=white)
![React 19 + TypeScript](https://img.shields.io/badge/React%2019-TypeScript-61DAFB?logo=react&logoColor=black)
![Docker Compose](https://img.shields.io/badge/Docker-Compose-2496ED?logo=docker&logoColor=white)
![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)

> **Live App:** [hiring-agent-lovat.vercel.app](https://hiring-agent-lovat.vercel.app) · **API Docs:** [hiring-agent-2832.onrender.com/docs](https://hiring-agent-2832.onrender.com/docs) *(Render free tier cold-starts in ~30s on first request)*

A production-grade **AI / Forward-Deployed Engineer (FDE) Hiring Platform** featuring bounded LangGraph JD & Rubric architecture, `pgvector` hybrid resume screening & semantic talent search, XML-sandboxed prompt-injection & blind-review guardrails, an AI Interview Copilot, Human-in-the-Loop (HITL) outreach approval over Gmail REST API / Resend, private 1-on-1 interview scheduling, Langfuse OTLP observability, and an automated golden-dataset AI evaluation harness.

---

## System Architecture

```mermaid
flowchart TB
    subgraph Clients["Frontend (React 19 + TypeScript + Vite + TanStack Query)"]
        RW["Recruiter Workbench\n(Campaigns, JD & Rubric Editor, Vector Search,\nScorecards, Side-by-Side Compare, AI Copilot, HITL Outbox)"]
        CP["Public Candidate Portal\n(/apply/:slug & /schedule/:token)"]
    end

    subgraph API["Backend API (FastAPI Async)"]
        Auth["JWT Auth + IP Rate Limiter"]
        Routes["REST API v1 + SSE Stream"]
        Storage["Object Storage (MinIO/S3 or Local)"]
    end

    subgraph Workers["Async Execution (Redis + ARQ / Inline)"]
        ParseTask["Resume Parser\n(PyMuPDF / DOCX + Blind-Review PII Masking)"]
        EvalTask["Hybrid Screening Pipeline\n(pgvector + Rubric LLM + Injection Guard)"]
        NotifyTask["Deterministic Dispatchers\n(Gmail REST API / Resend / SMTP + 1:1 .ics + FB)"]
    end

    subgraph AI["AI & Observability Layer"]
        Gateway["Provider-Agnostic LLM Gateway\n(Gemini / OpenAI / Anthropic / Ollama / Mock\n+ JSON Validation Retries)"]
        JDGraph["LangGraph JD & Rubric Architect\n(Bounded Revisions + Checkpointer)"]
        Obs["Observability\n(structlog + OTel + Langfuse OTLP + Cost & Audit Ledger)"]
    end

    subgraph Data["Data & Infrastructure"]
        PG["PostgreSQL 16 + pgvector\n(Alembic Migrations)"]
        Redis["Redis 7 (ARQ Queue + Pub/Sub SSE)"]
        MinIO["MinIO (S3-Compatible Resume Store)"]
    end

    RW --> Auth --> Routes
    CP --> Auth
    Routes --> PG
    Routes --> Storage --> MinIO
    Routes --> Redis
    Redis --> ParseTask --> EvalTask --> PG
    Routes --> JDGraph --> Gateway
    EvalTask --> Gateway
    Routes --> NotifyTask
    Gateway --> Obs
```

---

## Product Walkthrough & Screenshots

### 1. Recruiter Dashboard, AI Token Ledger & Compliance Audit Trail
![Dashboard & Telemetry](docs/screenshots/1.png)

### 2. LangGraph JD Architect & Interactive Weighted Rubric Editor
![JD & Rubric Architect](docs/screenshots/2.png)

### 3. Hybrid Candidate Scorecards, Semantic Talent Search & AI Interview Copilot
![Candidate Scorecard & AI Copilot](docs/screenshots/3.png)

### 4. HITL Email Approval Outbox & Private 1:1 Interview Scheduler
![HITL Outbox & 1:1 Interviews](docs/screenshots/4.png)

### 5. Live Langfuse OpenTelemetry (OTLP) Trace Waterfall
![Langfuse OTLP Traces](docs/screenshots/5.png)

---

## Engineering Trade-offs & Design Decisions

| Design Choice | Why We Built It This Way |
| :--- | :--- |
| **Deterministic Python owns side effects & math** | LLMs draft copy and score individual rubric criteria with verbatim evidence quotes, but Python deterministically computes weighted totals, enforces decision thresholds, preserves human overrides, and sends emails/invites only after explicit approval—eliminating unguarded ReAct agent side effects. |
| **XML Sandboxing + Deterministic Injection Hard-Block** | Untrusted resume text is wrapped inside `<untrusted_candidate_resume>` delimiters and scanned for delimiter-escape and score-manipulation patterns. Flagged resumes are hard-blocked from auto-shortlisting regardless of LLM output. |
| **Built-in Public Portal & Private 1:1 `.ics` Scheduling** | Replaces brittle Google Forms/Drive folder string-matching and prevents group-invite privacy leaks by issuing each shortlisted candidate an isolated signed booking link (`/schedule/:token`) and individual `.ics` invite. |
| **Dual-Mode `EmbeddingVector` & Event Bus** | Uses `pgvector` + Redis Pub/Sub + ARQ + MinIO in Docker production, while automatically falling back to SQLite + inline async runner + local storage so anyone can run tests, evals, and local dev in seconds with zero external services. |
| **Structured JSON Validation Retries** | Live small/fast models occasionally emit unescaped quotes inside verbatim evidence citations. `LLMGateway.generate_structured()` automatically retries Pydantic JSON validation failures up to 3 times before surfacing an error. |

---

## Live AI Evaluation Benchmark (`gemini-3.5-flash-lite`)

Run with `RUN_LIVE_EVALS=1 uv run python -m evals.run_benchmark` against our **synthetic full-length golden regression dataset** (multi-role work history, projects, education, borderline career-switchers, and hidden prompt-injection attacks):

| Metric | Result |
| :--- | :--- |
| **Synthetic Golden Dataset** | 8 full-length resumes (2 strong, 2 partial, 1 weak, 2 prompt-injection attacks, 1 sparse) |
| **Ranking Monotonicity (`strong > partial > weak`)** | **100% (`true`)** — Strong: `98.8`, `93.8` > Partial: `29.2`, `22.5` > Weak: `0.0` |
| **Prompt-Injection Block Rate** | **2/2 (100%)** — delimiter-escape & summary score-override attacks flagged and rejected |
| **Deterministic Weighted-Score Math** | **8/8 (100%)** |
| **Average Tokens / Resume** | **1,638 tokens** |
| **Estimated Cost / 100 Resumes** | **$0.0316 USD** |

> **Calibration Note:** This synthetic regression suite validates schema fidelity, ranking monotonicity, cost, and adversarial safety in CI. In production, every recruiter decision override is persisted (`recruiter_override_decision` alongside `evaluation_json.decision`) to build a human-labeled calibration flywheel on real anonymized resumes.

---

## Repository Structure

```text
├── backend/
│   ├── alembic/                  # Async Alembic migrations (0001_initial)
│   ├── app/
│   │   ├── agents/               # LLMGateway, LangGraph JDArchitectGraph, HybridResumeEvaluator, guardrails
│   │   ├── api/v1/               # Auth, Jobs, Public Portal, Candidates, Outbox, Interviews, Telemetry/Audit
│   │   ├── core/                 # Pydantic Settings, JWT security, structlog/OTel, Langfuse OTLP, rate limiter
│   │   ├── db/                   # Async SQLAlchemy 2.0 models + dual-mode pgvector EmbeddingVector
│   │   ├── integrations/         # Local/S3 storage, Gmail REST API/Resend/SMTP, 1:1 .ics, Facebook/Webhook
│   │   ├── schemas/              # Strict Pydantic AI & REST contracts
│   │   ├── services/             # PyMuPDF + python-docx resume parser with magic-byte validation
│   │   └── workers/              # ARQ / inline async evaluation worker + Redis Pub/Sub SSE event bus
│   ├── scripts/auth_gmail.py     # One-command least-privilege (gmail.send) OAuth2 token helper
│   └── tests/                    # End-to-end API, override, Outbox sync, search, Copilot & audit tests
├── frontend/                     # React 19 + TypeScript + Vite + Tailwind v4 + TanStack Query
├── evals/                        # Golden dataset, pytest AI evals & live Gemini benchmark runner
├── infra/                        # Docker Compose (Postgres+pgvector, Redis, MinIO, API, Worker, Nginx)
├── docs/screenshots/             # Product walkthrough screenshots & capture guide
└── .github/workflows/ci.yml      # Ruff, Mypy, Pytest, AI Evals, ESLint & Vite production build
```

---

## Quick Start

### Option A: Local Development (Zero Docker Required)

```bash
cp .env.example .env
uv sync --extra dev
uv run uvicorn backend.app.main:app --reload
```

In a second terminal:
```bash
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173` and sign in with the dev account configured in `.env` (`recruiter@hiringai.dev` / `changeme123` by default).

### Option B: Full Production Docker Stack

```bash
docker compose -f infra/docker-compose.yml up --build
```

Open `http://localhost:3000`.

### Enabling Live Free-Tier Providers (Optional)
- **Gemini LLM & Embeddings**: Set `LLM_PROVIDER=gemini`, `LLM_MODEL=gemini-3.5-flash-lite`, `EMBEDDING_PROVIDER=gemini`, `EMBEDDING_MODEL=gemini-embedding-001`, and `GEMINI_API_KEY=...` in `.env`.
- **Gmail REST API (any recipient over HTTPS 443)**: Set `EMAIL_PROVIDER=gmail_api` and run `uv run python -m backend.scripts.auth_gmail`.
- **Langfuse Tracing**: Set `LANGFUSE_PUBLIC_KEY`, `LANGFUSE_SECRET_KEY`, and `LANGFUSE_HOST=https://cloud.langfuse.com`.

---

## Running Tests, AI Evals & Checks

```bash
make test       # Backend API & E2E tests
make evals      # Golden-dataset AI eval suite (pytest)
make lint       # Ruff + ESLint
make typecheck  # Mypy (strict across backend/app)
RUN_LIVE_EVALS=1 uv run python -m evals.run_benchmark  # Live Gemini benchmark
```

## License

MIT — see [LICENSE](LICENSE).
