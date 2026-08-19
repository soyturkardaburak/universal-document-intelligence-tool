# Universal Document Intelligence Tool

Upload PDFs, Word files, spreadsheets, and plain text. Then summarize, extract entities, ask questions, pull tables, classify the document, emit structured JSON, or compare two files. Other applications can do the same through a versioned HTTP API.

The product is designed to show four things clearly:

- **Document processing** — native parsers for PDF, DOCX, CSV/XLSX, HTML, JSON, Markdown, and TXT, including table extraction.
- **Structured outputs** — every intelligence call returns typed JSON with `operation`, `engine`, `model`, and `result`.
- **AI engineering** — retrieval-augmented Q&A, JSON-mode prompts, and a heuristic fallback so the API still works without an LLM key.
- **API design** — `/v1` resources, API-key auth, capability discovery, and generated OpenAPI docs.

## Architecture

```mermaid
flowchart LR
  Client[Web UI / SDK / curl] --> API[FastAPI /v1]
  API --> Store[(SQLite + files)]
  API --> Parser[Format parsers]
  Parser --> Text[Normalized text + tables]
  Text --> Router{LLM key?}
  Router -->|yes| Model[OpenAI-compatible JSON mode]
  Router -->|no| Heuristic[Extractive + regex engine]
  Model --> JSON[Structured response]
  Heuristic --> JSON
```

Two analysis engines share the same response shape:

| Engine | When it runs | What it is good at |
| --- | --- | --- |
| `llm` | `OPENAI_API_KEY` is set | Abstractive summaries, grounded Q&A, schema-following JSON, clause-level compare |
| `heuristic` | no key, or as a safety net | Extractive summaries, regex entities, keyword classification, lexical compare |

Any OpenAI-compatible server works (`OPENAI_BASE_URL`): OpenAI, Azure OpenAI, Groq, Together, or a local Ollama/vLLM endpoint.

## Quick start

```bash
copy .env.example .env   # Windows
# cp .env.example .env  # macOS / Linux

cd backend
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

In another terminal:

```bash
cd frontend
npm install
npm run dev
```

Open [http://localhost:5173](http://localhost:5173). The default API key is `dev-key-change-me`. Interactive API docs live at [http://localhost:8000/docs](http://localhost:8000/docs).

### Docker

```bash
copy .env.example .env
docker compose up --build
```

UI: [http://localhost:8080](http://localhost:8080) · API: [http://localhost:8000](http://localhost:8000)

## HTTP API

Authenticate every `/v1` request with `X-API-Key`.

### Upload and inspect

```http
POST /v1/documents
GET  /v1/documents
GET  /v1/documents/{id}
GET  /v1/documents/{id}/text
DELETE /v1/documents/{id}
```

### Intelligence operations

```http
POST /v1/documents/{id}/summarize
POST /v1/documents/{id}/extract
POST /v1/documents/{id}/ask
POST /v1/documents/{id}/tables
POST /v1/documents/{id}/classify
POST /v1/documents/{id}/structured
POST /v1/documents/{id}/analyze
POST /v1/compare
```

Discovery:

```http
GET /health
GET /v1/capabilities
```

### curl examples

Upload:

```bash
curl -X POST http://localhost:8000/v1/documents ^
  -H "X-API-Key: dev-key-change-me" ^
  -F "file=@examples/sample_invoice.txt"
```

Ask a question:

```bash
curl -X POST http://localhost:8000/v1/documents/DOCUMENT_ID/ask ^
  -H "X-API-Key: dev-key-change-me" ^
  -H "Content-Type: application/json" ^
  -d "{\"question\": \"What is the amount due?\"}"
```

Compare two documents:

```bash
curl -X POST http://localhost:8000/v1/compare ^
  -H "X-API-Key: dev-key-change-me" ^
  -H "Content-Type: application/json" ^
  -d "{\"left_id\": \"ID_A\", \"right_id\": \"ID_B\"}"
```

Custom JSON schema:

```json
{
  "instruction": "Extract invoice fields",
  "json_schema": {
    "type": "object",
    "properties": {
      "invoice_number": {"type": "string"},
      "due_date": {"type": "string"},
      "amount_due": {"type": "string"},
      "vendor": {"type": "string"}
    },
    "required": ["invoice_number", "amount_due"]
  }
}
```

A Python client is in [`examples/api_client.py`](examples/api_client.py):

```bash
python examples/api_client.py examples/sample_invoice.txt --question "What is due?"
```

## Project layout

```
backend/app/           FastAPI app, parsers, LLM + heuristic engines
backend/tests/         Parser, heuristic, and API tests
frontend/              React + Vite workstation UI
examples/              Sample invoice, contract, spreadsheet, API client
```

## Tests

```bash
cd backend
pytest -q
```

CI runs the same suite on every push to `main`.

## Configuration

| Variable | Purpose |
| --- | --- |
| `API_KEY` | Value expected in `X-API-Key` |
| `OPENAI_API_KEY` | Enables the LLM engine; leave empty for heuristic mode |
| `OPENAI_BASE_URL` | OpenAI-compatible base URL |
| `OPENAI_MODEL` | Model name |
| `DATA_DIR` | SQLite database and uploaded files |
| `MAX_UPLOAD_MB` | Upload size limit |
| `CORS_ORIGINS` | Comma-separated browser origins |

## License

MIT
