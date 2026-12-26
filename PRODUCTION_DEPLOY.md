# AnalytIQ Production Deployment Guide

No paid/third-party API keys (OpenAI, Gemini, etc.) are required. All analytics, ETL pipelines, and ML models (`Ridge`, `XGBoost`, `IsolationForest`) run directly inside your FastAPI backend against PostgreSQL 16.

## Recommended Stack
- **Database:** PostgreSQL 16 (Render PostgreSQL, Neon, Supabase, or Railway)
- **Backend API:** Render Web Service (`backend/Dockerfile` via [render.yaml](render.yaml))
- **Frontend UI:** Vercel (`frontend/` via [frontend/vercel.json](frontend/vercel.json))

## Step 1 — Push Repository to GitHub
```bash
git init
git add .
git commit -m "AnalytIQ production release"
git remote add origin https://github.com/<your-username>/analytiq.git
git push -u origin main
```
*(Double-check `.env` is ignored by `.gitignore`.)*

## Step 2 — Deploy Database + Backend (Render)
1. Go to https://dashboard.render.com → **New** → **Blueprint**.
2. Connect your GitHub repo (`render.yaml` is detected automatically).
3. Set `CORS_ORIGINS` temporarily to `http://localhost:5173` (you'll update it to your Vercel URL in Step 4).
4. Click **Apply**. Render provisions PostgreSQL 16, generates a random `SECRET_KEY`, builds `backend/Dockerfile`, runs `alembic upgrade head`, and starts FastAPI.
5. Note your backend URL: `https://analytiq-api.onrender.com` and verify `https://analytiq-api.onrender.com/health`.

## Step 3 — Deploy Frontend (Vercel)
1. Go to https://vercel.com/new and import your GitHub repo.
2. Configure:
   - **Root Directory:** `frontend`
   - **Framework Preset:** `Vite`
   - **Build Command:** `npm run build`
   - **Output Directory:** `dist`
3. Add Environment Variable:
   - `VITE_API_BASE_URL` = `https://analytiq-api.onrender.com/api/v1`
4. Click **Deploy** and note your frontend URL (e.g., `https://analytiq.vercel.app`).

## Step 4 — Lock CORS to Your Live Frontend
In Render → `analytiq-api` → **Environment**:
- Set `CORS_ORIGINS` = `https://analytiq.vercel.app` (no trailing slash).
- Render redeploys automatically.

## Security Hardening Included
- Public `/api/v1/auth/register` always assigns role `analyst` (cannot self-register as `admin`).
- Strict multi-tenant isolation via `ensure_dataset_access`: users only see/query their own uploaded datasets plus shared `is_demo=true` datasets (`admin` sees all).
- No hardcoded dev credentials displayed in the frontend UI.
- Production `backend/Dockerfile` runs `alembic upgrade head` then `uvicorn` without `--reload`.

## Note on Ephemeral Disk (Free Tier)
On Render's free tier, files saved under `/app/data/uploads` and `/app/data/reports` reset on container restart (PostgreSQL data itself persists!). Before heavy public usage, attach a Render Persistent Disk at `/app/data` or swap file storage to S3 / Cloudflare R2.
