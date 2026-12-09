# CreamOS

CreamOS is an end-to-end **E-commerce Business Intelligence Platform** built with **FastAPI**, **PostgreSQL**, **React**, and **Recharts**. It turns raw orders, line items, payments, shipping fees, and advertising expenses into real-time profit, channel, product, and customer retention analytics.

## Key Features

- **JWT Authentication (`PyJWT` + `bcrypt`)**: Secure `/auth/register`, `/auth/login`, and `/auth/me` endpoints with Bearer token protection on all business and analytics routes, plus a one-click seeded Demo Owner login (`demo@creamos.io` / `Demo@1234`) for reviewers.
- **SQL-Backed Profit & Analytics Engine**:
  - Net profit calculation subtracting COGS, shipping, Meta Ads spend, and payment gateway fees (`GET /analytics/summary`, `/analytics/monthly`, `/analytics/daily`).
  - Sales channel performance & profitability (`GET /analytics/channels`, `/analytics/channel-profit`).
  - Product revenue & gross margin breakdown (`GET /analytics/products`).
  - Customer LTV and repeat purchase retention rate (`GET /analytics/customers`, `/analytics/customer-retention`).
- **Interactive React + Recharts Dashboard**:
  - KPI overview cards, P&L cost waterfall, top product margin progress, and customer retention metrics.
  - **Monthly Revenue vs. Net Profit** area chart and **Channel Revenue vs. Profit Before Ads** bar chart powered by Recharts.
- **Structured Request Logging**: Request-ID correlation (`X-Request-ID`), latency timing, and configurable text/JSON log output (`LOG_FORMAT=json` for Cloud Run).
- **Docker Compose & Google Cloud Run Ready**: Multi-container local stack with auto-seeded PostgreSQL plus Cloud Run build and deploy scripts.
- **Postman Collection**: Ready-to-import collection and environment under `postman/` with automatic JWT capture on login.

---

## Tech Stack

- **Backend:** Python 3.11, FastAPI, Psycopg2, PyJWT, bcrypt, Uvicorn
- **Database:** PostgreSQL 16 (`database/schema.sql`, `database/seed.sql`)
- **Frontend:** React 19, Vite, Recharts, Nginx (production container)
- **DevOps & Tooling:** Docker, Docker Compose, Google Cloud Run, Cloud Build, Postman

---

## Quick Start with Docker Compose

1. Copy the example environment file (optional — defaults work out of the box for local Docker):
   ```bash
   cp .env.example .env
   ```
2. Start PostgreSQL (auto-initialized with schema + sample e-commerce data), FastAPI, and the React frontend:
   ```bash
   docker compose up --build
   ```
3. Open the app:
   - **Dashboard:** http://localhost:5173
   - **API Docs (Swagger):** http://127.0.0.1:8000/docs
   - **Demo Login:** `demo@creamos.io` / `Demo@1234`

---

## Local Development (Without Docker)

### 1. Database
Ensure PostgreSQL is running and initialize the schema + sample data:
```bash
psql -U postgres -d creamos -f database/schema.sql
psql -U postgres -d creamos -f database/seed.sql
```

### 2. Backend
```bash
python -m venv .venv
# Windows: .venv\Scripts\activate  |  macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
uvicorn backend.main:app --reload
```

### 3. Frontend
```bash
cd frontend
npm install
npm run dev
```

---

## Deploying to Google Cloud Run

Prerequisites: [Google Cloud CLI (`gcloud`)](https://cloud.google.com/sdk/docs/install) installed and authenticated, plus a hosted PostgreSQL database (such as **Neon**, **Supabase**, or **Cloud SQL**).

1. Initialize your hosted PostgreSQL database with `database/schema.sql` and `database/seed.sql`.
2. Deploy both `creamos-api` and `creamos-web` using the included script:

**PowerShell (Windows):**
```powershell
.\deploy\cloudrun-deploy.ps1 `
  -ProjectId "YOUR_GCP_PROJECT_ID" `
  -DatabaseUrl "postgresql://USER:PASSWORD@HOST:5432/DB_NAME?sslmode=require" `
  -JwtSecretKey "YOUR_LONG_RANDOM_SECRET"
```

**Bash (macOS / Linux):**
```bash
PROJECT_ID="YOUR_GCP_PROJECT_ID" \
DATABASE_URL="postgresql://USER:PASSWORD@HOST:5432/DB_NAME?sslmode=require" \
JWT_SECRET_KEY="YOUR_LONG_RANDOM_SECRET" \
./deploy/cloudrun-deploy.sh
```

The script outputs the live **Frontend URL** and **Backend API URL** and automatically sets `CORS_ORIGINS` on the API service.

---

## Postman Collection

1. Import [CreamOS.postman_collection.json](postman/CreamOS.postman_collection.json) and [CreamOS.postman_environment.json](postman/CreamOS.postman_environment.json) into Postman.
2. Run **Authentication -> Login (Demo Owner - Auto Saves JWT)**; its test script automatically stores `access_token` for all protected endpoints.

---

## Future Roadmap

- External data connectors (Shopify, Meta Ads, Razorpay webhooks)
- Customer segmentation & repeat-purchase ML models (Scikit-learn)
- Natural-language AI Business Analyst (LLM + SQL/RAG)
