# BIS Sahayta

BIS Sahayta is a local AI-assisted platform for Bureau of Indian Standards (BIS) information, standards lookup, document analysis, compliance guidance, flashcards, translation, and voice workflows.

> This application provides guidance, not a legal or final certification decision. Confirm current requirements in official BIS sources and Quality Control Orders.

## Features

- RAG chat grounded in an included local FAISS document index
- Live BIS standards catalogue lookup
- PDF and image document upload and text extraction
- QCO/compliance checks
- Certification guidance and task endpoints
- Chat sessions and conversation history
- Flashcard generation
- Multilingual text translation
- Voice WebSocket support
- Mock, Gemini, Ollama, and local OpenAI-compatible model routing

## Technology

- Backend: Python, FastAPI, Pydantic, SQLite
- Retrieval: FAISS, SentenceTransformers
- LLMs: Mock, Google Gemini, Ollama, and local OpenAI-compatible providers
- Frontend: React 19, Vite 8
- OCR: PDF text extraction, PyMuPDF, Pillow, and optional Tesseract
- Cache: Redis with automatic in-memory fallback

## Repository layout

```text
BIS-Sahayta/
├── backend/
│   ├── app/
│   │   ├── core/
│   │   ├── routers/
│   │   ├── services/
│   │   └── workers/
│   ├── storage/vectorstore/
│   ├── tests/
│   ├── requirements.txt
│   └── .env.example
├── frontend/
│   ├── src/
│   ├── package.json
│   └── .env.example
├── pytest.ini
└── scripts/
```

## Requirements

- Windows PowerShell or a compatible shell
- Python 3.10+
- Node.js 18+
- npm
- Optional: Tesseract OCR
- Optional: Redis
- Optional: Ollama or another OpenAI-compatible local model server

## Quick start

### 1. Configure the backend

```powershell
cd backend
python -m venv venv
.\venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Set `API_KEY` in `backend/.env`. The default development key is `demo-key-123`; do not use it for a public deployment.

The default provider is `mock`, so the backend works without an external LLM:

```env
LLM_PROVIDER=mock
API_KEY=demo-key-123
OCR_PROVIDER=mock
```

For Gemini:

```env
LLM_PROVIDER=gemini
GEMINI_API_KEY=your_key_here
GEMINI_MODEL=gemini-2.5-flash
```

For a local model, set the corresponding `QWEN3B_BASE_URL` or `QWEN7B_BASE_URL`. Leaving those values blank keeps the provider unavailable and avoids long fallback timeouts.

### 2. Start the backend

```powershell
cd backend
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

- API: `http://127.0.0.1:8000`
- Swagger: `http://127.0.0.1:8000/docs`
- Health: `http://127.0.0.1:8000/health`
- Readiness: `http://127.0.0.1:8000/ready`

### 3. Configure and start the frontend

```powershell
cd frontend
npm ci
Copy-Item .env.example .env
npm run dev
```

Open `http://127.0.0.1:5173`.

`frontend/.env` must match the backend key:

```env
VITE_API_KEY=demo-key-123
```

## Authentication

Send the API key in the `X-API-Key` header:

```text
X-API-Key: demo-key-123
```

Health, readiness, OpenAPI, and documentation routes are public.

## Key API routes

| Route | Purpose |
|---|---|
| `GET /health` | Liveness |
| `GET /ready` | Dependency and service readiness |
| `POST /api/chat` | RAG chat and session-aware answers |
| `GET /api/sessions` | List sessions |
| `POST /api/sessions` | Create a session |
| `GET /api/sessions/{id}/messages` | Read session history |
| `DELETE /api/sessions/{id}` | Delete a session |
| `POST /api/documents/upload` | Upload and extract a document |
| `POST /compliance/check` | Check demo QCO/compliance data |
| `POST /api/flashcards/generate` | Generate revision cards |
| `POST /api/translate/text` | Translate text |
| `WS /voice/stream` | Voice WebSocket stream |

## Verification

Run all backend tests from the repository root:

```powershell
python -m pytest -q
```

Compile backend sources:

```powershell
cd backend
python -m compileall -q app tests
```

Build the frontend:

```powershell
cd frontend
npm ci
npm run build
```

Live backend smoke checks:

```powershell
Invoke-RestMethod http://127.0.0.1:8000/health
Invoke-RestMethod http://127.0.0.1:8000/ready
```

## Audit and test score

| Check | Result |
|---|---:|
| Backend pytest suite | 149 passed |
| Backend Python compilation | Passed |
| Frontend Vite production build | Passed |
| Live backend health | Passed |
| Live backend readiness | Passed |
| Live API authentication | Passed — missing key returns 401 |
| Live chat request | Passed — HTTP 200 |
| RAG index loaded live | 73 chunks |

**Overall: 149/149 automated backend tests passed.**

Warning counts are not failures. The suite reports deprecation warnings from FastAPI/Starlette, HTTP status constants, and TensorFlow/PyTorch integration. Live startup also reports that FAISS AVX2 was unavailable and correctly fell back to the standard FAISS library.

## Changes made during this audit

- Fixed pytest collection so live acceptance scripts do not execute during the unit/integration suite
- Fixed chat routing so mock mode uses the configured LLM router instead of bypassing model and error handling
- Added an accurate RAG score assertion aligned with the configured retrieval threshold
- Corrected local repository ignore coverage for environment and cache artifacts
- Replaced stale project documentation with verified setup and test instructions

## Security and deployment notes

- Keep API keys and Bhashini/Gemini credentials in `.env`, never in source control
- Replace `demo-key-123` before public or production deployment
- Configure the CORS origin allowlist for the deployed frontend
- Use HTTPS and a real secret manager for production
- Redis and Celery are optional; in-memory/cache fallbacks are enabled for local development
- RAG, mock mode, and the demo QCO registry are not substitutes for official current legal sources

## License

No license is currently declared. Add an appropriate license before distributing or publishing the project.
