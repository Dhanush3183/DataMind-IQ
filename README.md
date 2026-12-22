# DataMind IQ

**AI-Powered Business Intelligence & Predictive Analytics Platform**

> *"Your AI Data Scientist. Understand Your Data. Predict What's Next."*

---

## Project Overview

**DataMind IQ** is a lightweight, stateless, session-based business intelligence, predictive analytics, multi-agent AI, and PDF reporting platform. Users upload CSV or Excel business datasets without creating an account; the platform automatically profiles data quality, calculates verified KPIs and statistical findings, evaluates multiple forecasting models with chronological backtesting, answers natural-language questions through a **LangGraph + Gemini** team of specialized agents, and generates executive-ready **ReportLab PDF** reports strictly in memory.

### Complete Product Status (Phases 1–7 Implemented)

| Phase | Capability | Status |
| --- | --- | --- |
| **Phase 1** | React + Vite + TypeScript + FastAPI shell, live `/health`, CORS, in-memory session state | Completed |
| **Phase 2** | CSV/XLSX ingestion, ZIP/macro guards, sheet selection, profiling, data quality & paginated preview | Completed |
| **Phase 3** | EDA, adaptive generic & sales KPIs, trends, categories, correlations, IQR/MAD anomalies & Plotly charts | Completed |
| **Phase 4** | **PredictIQ** forecasting (6 models, expanding-window backtesting, empirical bands, explainability, What-if & Inventory) | Completed |
| **Phase 5** | Google Gemini (`google-genai`) AI Copilot, 14 allowlisted Python tools, PII redaction & rate limiting | Completed |
| **Phase 6** | **LangGraph** Supervisor–Specialist multi-agent orchestration (zero persistence, conflict validation, recommendations) | Completed |
| **Phase 7** | **ReportLab** in-memory PDF Report Studio (3 formats, 3 themes, vector charts), `/ready`, Vercel/Render/CI configs | Completed |

---

## System Architecture

```mermaid
flowchart LR
    USER([User Browser]) --> FE["React + Vite + TypeScript<br/>(Vercel Static Site)<br/>In-Memory File & Session State<br/>Lazy Plotly.js Charts"]
    FE -->|"multipart/form-data<br/>HTTPS + Strict CORS"| API["FastAPI Backend<br/>(Render Web Service / Docker)<br/>Zero DB · Zero Disk Uploads"]

    subgraph Engines["Stateless In-Memory Processing"]
        P2["Phase 2: Ingestion & Profiling<br/>Pandas · OpenPyXL"]
        P3["Phase 3: BI & Analytics<br/>KPIs · Trends · Corr · IQR/MAD"]
        P4["Phase 4: PredictIQ Engine<br/>Statsmodels · Scikit-learn"]
        P6["Phase 6: LangGraph Multi-Agent<br/>checkpointer=None · store=None<br/>14 Allowlisted Tools"]
        P7["Phase 7: ReportLab PDF Engine<br/>Native Vector Charts · BytesIO"]
    end

    API --> P2
    P2 --> P3
    P2 --> P4
    P2 --> P6
    P3 --> P7
    P4 --> P7
    P6 --> P7
    P6 <-->|"Compact metadata &<br/>verified results only"| GEMINI["Google Gemini API<br/>(gemini-4-hydrogen)"]
    P7 -->|"application/pdf stream<br/>(Blob download)"| FE
```

---

## Core Features

1. **Smart Data Upload & Profiling (`/`):** Drag-and-drop CSV (UTF-8, BOM, CP1252, `;`/`,`) and multi-sheet `.xlsx` ingestion (ZIP/macro protection, `10 MB` / `50,000` rows / `30` cols defaults), schema/type inference, missingness/duplicate/text diagnostics, manual role overrides, and stateless preview pagination (`≤ 100` rows/page).
2. **BI & Exploratory Analytics (`/analysis`):** Adaptive generic & sales KPIs (never confuses row count with order count or assumes INR without evidence), descriptive statistics, product/region/category rankings, period comparisons (partial-period aware), historical trends, Pearson/Spearman correlations, IQR/MAD anomalies, deterministic insights, and lazy-loaded Plotly charts.
3. **PredictIQ Predictive Intelligence (`/forecasting`):** Suitability gating, calendar-aligned preparation, 6 models (`Naive`, `Seasonal Naive`, `Moving Average`, `Holt-Winters Exponential Smoothing`, `Ridge Regression`, `HistGradientBoosting`), strict expanding-window chronological backtesting (`MAE`, `RMSE`, `WAPE`, `sMAPE`), empirical 80%/95% historical residual bands, held-out permutation importance, grouped demand forecasts, non-causal **What-if Simulator**, and stock/lead-time **Inventory Intelligence**.
4. **LangGraph Multi-Agent Gemini Copilot (`/copilot`):** *Gemini interprets. Python calculates.* Supervisor Agent creates validated JSON execution plans, fans out independent specialists (`dataset_intelligence`, `business_analytics`, `forecasting`, `scenario_inventory`) via `Send()`, supports sequential dependencies (top-N → grouped forecast), validates evidence (`E1..En`) and flags numerical conflicts in the Validation/Critic Agent, produces structured **Recommendations**, and synthesizes one Markdown answer (zero HTML injection).
5. **ReportLab PDF Report Studio (`/reports`):** Guided configuration wizard supporting **Executive Business Report**, **Comprehensive Analytics Report**, and **Predictive Intelligence Report**; 3 print-friendly themes (`Corporate Blue`, `Minimal Professional`, `Dark Executive`); `A4`/`Letter`; optional bounded AI executive commentary (with honest deterministic fallback); native ReportLab **vector charts** (trend line, actual-vs-forecast + 80% band, product/region/scenario bars, correlation heatmap, anomaly scatter); running headers/footers with `Page X of Y`; streamed strictly via `io.BytesIO` (never written to disk).

---

## API Endpoints

| Method | Path | Purpose |
| --- | --- | --- |
| `GET` | `/health` | Lightweight liveness check (no AI/ML/DB calls) |
| `GET` | `/ready` | Confirms LangGraph compilation & ReportLab readiness |
| `POST` | `/api/v1/dataset/profile` | CSV/XLSX validation, sheet selection, profiling & quality |
| `POST` | `/api/v1/dataset/preview` | Stateless paginated preview (`limit ≤ 100`) |
| `POST` | `/api/v1/analysis/run` | Phase 3 EDA, KPIs, trends, correlations, anomalies & insights |
| `POST` | `/api/v1/forecast/run` | Phase 4 PredictIQ forecasting & backtesting |
| `POST` | `/api/v1/forecast/simulate` | Phase 4 What-if arithmetic scenario simulation |
| `POST` | `/api/v1/forecast/inventory` | Phase 4 Inventory coverage & reorder points |
| `GET` | `/api/v1/copilot/status` | Non-sensitive Gemini status, tools & agent list |
| `POST` | `/api/v1/copilot/chat` | Stateless LangGraph multi-agent Copilot turn |
| `POST` | `/api/v1/report/preview` | Live section availability & report structure summary |
| `POST` | `/api/v1/report/pdf` | In-memory validated PDF generation & download |

---

## Technology Stack

- **Frontend:** React 19, Vite 6, TypeScript 5.8, Tailwind CSS 4, React Router 7, Lucide Icons, `plotly.js-dist-min` (lazy-loaded).
- **Backend:** FastAPI, Uvicorn, Pydantic v2, Pandas, NumPy, OpenPyXL, Scikit-learn, Statsmodels, Google GenAI SDK (`google-genai`), LangGraph (`langgraph`), ReportLab (`reportlab`).
- **Hosting & CI:** Vercel (`frontend/vercel.json`), Render (`render.yaml` / `backend/Dockerfile`), GitHub Actions (`.github/workflows/ci.yml`).
- **Intentionally Omitted:** Databases (PostgreSQL/MySQL/SQLite/MongoDB/Redis/Supabase), LangGraph checkpointers/stores, LangSmith external tracing, heavy ML frameworks (XGBoost/Prophet/SHAP/TF/PyTorch), headless browsers.

---

## Local Setup & Testing

### Prerequisites
- Node.js `20+` (verified on `v22.18.0`)
- Python `3.11+` (verified on `3.11.9`)

### 1. Backend
```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env   # Add GEMINI_API_KEY strictly here (never commit .env)
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

### 2. Frontend
```powershell
cd frontend
npm ci
Copy-Item .env.example .env   # VITE_API_BASE_URL=http://127.0.0.1:8000 on Windows
npm run dev
```

### 3. Tests & Production Build
```powershell
cd backend
.\.venv\Scripts\pytest.exe -v

cd frontend
npm run typecheck
npm run build
```

---

## Deployment Instructions (Vercel + Render)

### Backend — Render Web Service
1. Push repository to GitHub (confirm `backend/.env` is ignored).
2. Connect the repo in Render using the included [render.yaml](render.yaml) Blueprint (or configure manually: Root Directory `backend`, Build `pip install -r requirements.txt`, Start `uvicorn app.main:app --host 0.0.0.0 --port $PORT`, Health Check Path `/health`).
3. Set secret environment variables in Render Dashboard:
   - `GEMINI_API_KEY` (your backend Gemini key)
   - `ALLOWED_ORIGINS` (your exact Vercel HTTPS origin, e.g. `https://datamind-iq.vercel.app`)

### Frontend — Vercel Static Site
1. Import the repo in Vercel with Root Directory `frontend` (Build `npm run build`, Output `dist`, Install `npm ci`).
2. [frontend/vercel.json](frontend/vercel.json) automatically provides SPA fallback rewrites and HTTP security headers (`nosniff`, `DENY`, `no-referrer`, `Permissions-Policy`).
3. Set public env var `VITE_API_BASE_URL=https://<your-render-service>.onrender.com` (**never** put `GEMINI_API_KEY` or any `VITE_GEMINI_*` key in Vercel).
4. Redeploy and update Render's `ALLOWED_ORIGINS` to match the final Vercel URL.

---

## Privacy, Security & Data Handling
- **No database & no permanent storage:** Datasets, chat histories, LangGraph state, and PDF buffers exist solely in request/browser memory. Refreshing or clicking **Clear Session** aborts pending requests and wipes client state.
- **Not fully local:** Uploaded files are processed in memory on the backend hosting provider, and compact metadata/aggregated summaries are transmitted to **Google Gemini** when Copilot or AI PDF insights are invoked (subject to Google's API terms and retention settings — zero retention by external providers is not claimed).
- **Security safeguards:** Explicit CORS allow-list (no wildcards), ZIP/macro `.xlsx` checks, PII column redaction & grouping blocks, untrusted-data framing against prompt injection, strict Pydantic `extra="forbid"` schemas, allowlisted per-agent tools (no arbitrary SQL/Python/shell execution), XML/Unicode escaping & filename sanitization in PDFs, `LANGSMITH_TRACING=false`, and safe operational logs (no raw datasets, prompts, or secrets).

---

## Technical Methodology & Limitations
- **Forecasting:** Empirical 80%/95% bands derive from out-of-sample chronological residual quantiles — they are **not** guaranteed statistical confidence intervals.
- **Causality:** Period comparisons, correlations, anomalies, and What-if scenarios describe patterns or arithmetic assumptions — never proven business causation.
- **Free-tier hosting:** Render free instances spin down when idle (causing cold-start delays on the first request) and are suited for portfolio demos and previews rather than guaranteed commercial production uptime.
- **In-memory rate limits:** Per-IP Copilot sliding-window limiting resets on process restart and does not coordinate across multiple instances.
- **Stateless re-upload:** Preview, analysis, forecasting, Copilot, and report requests re-submit the in-memory `File` object from the browser.
- **Lazy chart bundle:** `plotly.min` is lazy-loaded (~1.49 MB gzipped) so initial page load stays fast.
- **In-memory PDF rendering:** Uses ReportLab native vector graphics (no headless browser); built-in Helvetica font stack normalizes symbols like `₹` → `INR` and `→` → `->` cleanly to prevent broken glyphs.
