# BizPulse — Business Insight Generator (Phase 1 MVP)

A general-purpose business insight generator built on the principle:
> **Data → Deterministic Analytics (facts) → LLM Narrative → Number Verification Guardrail → Dashboard**

## Architecture

- **Backend (`backend/`)**: Python + FastAPI + pandas + SciPy
  - `app/ingestion/`: CSV & Excel (`.csv`, `.xlsx`) loader + built-in sample dataset
  - `app/processing/`: Auto-profiling (date, metric, dimension detection, nulls, duplicates) and cleaning
  - `app/analytics/`: Deterministic period-over-period comparisons, linear trend detection, robust Z-score anomaly detection, and dimension driver attribution
  - `app/insights/`: OpenAI API narrator (`gpt-4o-mini` by default) with automatic deterministic fallback when `OPENAI_API_KEY` is not set
  - `app/validation/`: Number verification guardrail checking every number in generated insights against source findings
- **Frontend (`frontend/`)**: React + Vite + Recharts

## Quick Start

### 1. Backend
```powershell
cd c:\BizPulse\backend
.\.venv\Scripts\uvicorn app.main:app --reload --port 8000
```
Optional: copy `.env.example` to `.env` and set `OPENAI_API_KEY` to enable live OpenAI narratives. Without it, BizPulse runs in **Deterministic Fallback** mode.

### 2. Frontend
```powershell
cd c:\BizPulse\frontend
npm run dev
```
Open `http://localhost:5173` in your browser and click **Run Sample Dataset** or upload any CSV/Excel file.

### 3. Run Tests
```powershell
cd c:\BizPulse\backend
.\.venv\Scripts\pytest -v
```
