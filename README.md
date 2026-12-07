# PropNexa AI

**AI-Powered Real Estate Sales, Property Intelligence, and Omnichannel CRM Automation Platform**

PropNexa AI is a full-stack multi-tenant real estate sales and property discovery platform built with **React 18 + TypeScript + Tailwind CSS**, **FastAPI + SQLAlchemy 2 + Alembic + SQLite**, **Google Gemini (`gemini-3.5-flash-lite`) tool calling**, **Sentence Transformers + FAISS RAG**, and **Web Speech API voice interaction**.

---

## Platform Architecture (Three Portals)

1. **Public Real Estate Marketplace** (`/`, `/properties`, `/buy`, `/rent`, `/commercial`, `/plots`, `/new-projects`, `/properties/:id`, `/sell`, `/post-property`, `/ai-discovery`)
   - Always accessible without login for browsing properties, viewing detailed listings, submitting owner/seller property listings, and interacting with the public AI property discovery assistant.
2. **Buyer / User Portal** (`/user/*`)
   - Role-locked (`role === 'buyer'`) dashboard for saved properties, enquiries, site-visit bookings, saved searches, property submissions, and personal AI/Voice property assistant.
3. **Agency Admin Workspace** (`/admin/*`)
   - Multi-tenant agency operations console with **Overview Dashboard**, **Properties & Approvals**, **Registered Users**, **Leads CRM**, **Lead Intelligence**, **Lead Details (360°)**, **AI Workspace (Chat + Voice)**, **Conversations**, **Communications**, **Follow-ups**, **Site Visits & Appointments**, **Live Handoff Queue**, **Call Summaries**, **Knowledge Base (FAISS RAG)**, **Analytics**, **Integrations (WhatsApp, Google Calendar, Webhooks)**, **Team**, and **Settings**.

---

## Technology Stack

- **Frontend:** React 18, TypeScript, Vite 6, Tailwind CSS 3, Recharts 2, Lucide React, React Router 7
- **Backend:** Python 3.13, FastAPI (`0.165.0`), Pydantic v2, SQLAlchemy 2, Alembic, Uvicorn
- **AI & Agentic Orchestration:** Google Gemini API (`google-genai`, default `gemini-3.5-flash-lite`) with 25 typed function-calling tools and Pydantic structured outputs
- **RAG Pipeline:** `sentence-transformers` (`all-MiniLM-L6-v2`), `faiss-cpu` (`IndexFlatIP` cosine similarity)
- **Voice Interface:** Modular `SpeechToTextProvider` & `TextToSpeechProvider` adapters (Browser Web Speech API default)
- **Database & Security:** SQLite (`backend/propnexa-ai.db`, PostgreSQL-compatible SQLAlchemy models), JWT authentication (`HS256`), encrypted-at-rest integration credentials

---

## Quick Start

### 1. Environment Configuration

```powershell
Copy-Item .env.example .env
```

Edit `.env` (or `backend/.env`) and set your Google AI Studio key:
```env
GEMINI_API_KEY=your_actual_gemini_api_key
```
> **Note:** If `GEMINI_API_KEY` is missing or left as the placeholder, `POST /api/agent/chat` intentionally returns `HTTP 503` (`GEMINI_API_KEY_MISSING`) rather than fabricating AI responses.

### 2. One-Command Startup (Recommended on Windows)

```powershell
powershell -ExecutionPolicy Bypass -File .\Start-PropNexa-AI.ps1
```
Optional flags: `-OpenBrowser`, `-RestartBackend`.

### 3. Manual Backend Setup & Run

```powershell
.\.venv\Scripts\Activate.ps1
pip install -r backend\requirements.txt

cd backend
..\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```
OpenAPI Swagger UI: `http://127.0.0.1:8000/docs`

### 4. Manual Frontend Setup & Run

```powershell
cd frontend
npm install
npm run dev
```
Web Application: `http://127.0.0.1:5173`

### 5. Run Automated Tests

```powershell
.\.venv\Scripts\python.exe -m pytest -v
```

---

## Documentation

- [Executive Project Report](PROJECT_REPORT.md)
- [System Architecture Diagrams](architecture/SYSTEM_ARCHITECTURE.md)
- [Setup & Environment Guide](docs/SETUP.md)
- [100k Production Architecture & Scalability](docs/ARCHITECTURE_AND_SCALABILITY.md)
- [Security & Commercial Feasibility](docs/SECURITY_AND_COMMERCIAL_FEASIBILITY.md)
- [Interview Guide & Live Demo Script](docs/INTERVIEW_GUIDE.md)

---

## Important Transparency Notes

- **Prototype Scoring Model:** Lead qualification (`0–100`, `HOT/WARM/COLD`) uses an explainable rule-based rubric for MVP demonstration rather than a trained predictive ML model.
- **Text-Based Sentiment:** Sentiment and objection detection analyze conversation transcript text only and do not claim acoustic vocal emotion recognition.
- **Scalability Scope:** The MVP runs on single-node SQLite + local FAISS and has not been load-tested for 100,000 users; see [ARCHITECTURE_AND_SCALABILITY.md](docs/ARCHITECTURE_AND_SCALABILITY.md) for the target production architecture.
