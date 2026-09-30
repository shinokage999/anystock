# ANYSTOCK

An agentic stock analysis assistant. Ask about any ticker in plain language and the agent decides which data tools to call, then returns a neutral, factual summary in a streaming chat UI.

ANYSTOCK retrieves and analyzes data. It does **not** give investment advice, trading strategies, price targets, or predictions.

## Features

- **ReAct-style tool-calling agent** built with LangChain / LangGraph. It picks tools per query instead of following a fixed pipeline.
- **8 data tools** backed by `yfinance`: current price, historical prices, balance sheet, financials, company info, news, analyst recommendations, and a computed stock analysis.
- **6-factor scoring model** exposed as an agent tool (see below).
- **Per-thread conversation memory** via a LangGraph checkpointer, so follow-up questions keep context.
- **Streaming responses** from FastAPI to the frontend.
- **Guardrails** in the system prompt: factual output only, no invented numbers, no exposed tool names or internal errors, and a graceful fallback with ticker suggestions when data isn't found.

## Architecture

```
React + Vite (Thesys C1Chat UI)  :3000
        │  POST /api/chat  (proxied)
        ▼
FastAPI  :8888
        │
LangChain agent (+ InMemorySaver checkpointer)
        │
8 tools ──► yfinance
```

## How the analysis works

`get_analyze_stock` scores a ticker on six metrics. Each one contributes +1, 0, or −1 depending on thresholds:

| Metric | +1 | −1 |
| --- | --- | --- |
| P/E ratio | < 15 | > 35 |
| P/B ratio | < 3 | > 8 |
| Market cap | > $10B | < $2B |
| Revenue growth (YoY) | > 10% | < 3% |
| EPS trend (vs. 90 days ago) | > +5% | < −5% |
| Growth vs. industry (+1y estimate) | > +5 pts | < −5 pts |

The total maps to a signal: **4 or more = BUY**, **1–3 = HOLD**, **0 or below = AVOID**. Missing metrics are skipped. For investment-style questions, the agent also fetches the analyst recommendation summary and presents both, kept separate.

The thresholds are simple heuristics chosen for illustration. They are not a validated investment model.

## Tech stack

- **Backend:** Python 3.13, FastAPI, Uvicorn, LangChain, LangGraph, yfinance, Pydantic
- **Frontend:** React 19, TypeScript, Vite, Thesys GenUI SDK (`@thesysai/genui-sdk`, `@crayonai/react-ui`)
- **Package management:** `uv` (backend), `npm` (frontend)

## Getting started

### Prerequisites

- Python 3.13+ and [uv](https://docs.astral.sh/uv/)
- Node.js 18+ and npm
- A [Thesys](https://www.thesys.dev/) API key

### 1. Backend

```bash
cd backend
uv sync
```

Create `backend/.env`:

```env
OPENAI_API_KEY=your_thesys_api_key
```

`ChatOpenAI` reads `OPENAI_API_KEY` by default; the request is sent to the Thesys endpoint set in `main.py`.

Run the server:

```bash
uv run main.py
```

It listens on `http://127.0.0.1:8888`.

### 2. Frontend

```bash
cd frontend
npm install
npm run dev
```

Open `http://localhost:3000`. Vite proxies `/api` to the backend on port 8888.

## Usage

Start a chat and enter a ticker or a question:

- `AAPL`
- `What's Tesla's current price?`
- `Show me Microsoft's balance sheet`
- `Latest news on NVDA`
- `Is Infosys a good investment?` (returns the computed metrics, signal, and analyst summary, not advice)

## Project structure

```
anystock/
├── backend/
│   ├── main.py          # agent, tools, scoring logic, /api/chat endpoint
│   ├── pyproject.toml
│   └── uv.lock
└── frontend/
    ├── src/
    │   ├── App.tsx      # C1Chat UI
    │   └── main.tsx
    └── vite.config.ts   # dev server + /api proxy
```

## Limitations

- Data comes from `yfinance` (unofficial Yahoo Finance access), so it can be delayed, incomplete, or rate-limited.
- Conversation memory is in-process (`InMemorySaver`) and is lost when the server restarts.
- The scoring thresholds are fixed and not tuned per sector.
- No automated tests yet.

## Disclaimer

For educational and informational purposes only. Nothing here is financial advice.
