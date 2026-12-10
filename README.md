# CreamOS

[![CI](https://github.com/yshak369/CreamOS/actions/workflows/ci.yml/badge.svg)](https://github.com/yshak369/CreamOS/actions/workflows/ci.yml)

CreamOS is an end-to-end **E-commerce Business Intelligence & Operations Platform** built for a real-world e-commerce business (CreamXEmirates). It turns raw orders, line items, payments, shipping, advertising, RTO returns, and operating expenses into real-time profit, channel, product, and customer-retention analytics — with full interactive CRUD workflows behind JWT authentication and Role-Based Access Control (RBAC).

Built with **FastAPI**, **PostgreSQL (Neon)**, **React + Recharts**, **Docker**, and deployed live on **Vercel + Render** (with Google Cloud Run scripts included).

## Live Demo

- **Dashboard:** https://cream-os.vercel.app/
- **API Docs (Swagger):** https://creamos-api.onrender.com/docs
- **Demo Owner Login:** Click **Sign in as Demo Owner** (or use `demo@creamos.io` / `Demo@1234`)

> [!NOTE]
> The backend runs on Render's free tier, so the very first login after 15 minutes of inactivity may take ~30 seconds while the container wakes up.

## Architecture

```mermaid
flowchart LR
    U[Browser / Recruiter] -->|HTTPS| V[React 19 + Recharts\nVercel CDN]
    V -->|REST + Bearer JWT| R[FastAPI API Container\nRender Docker]
    R -->|Connection Pool + SQL CTEs| N[(PostgreSQL 16\nNeon Serverless)]
    GH[GitHub Actions CI] -->|pytest + Postgres + ESLint| R
```

## Key Features

- **JWT authentication + RBAC (`PyJWT` + `bcrypt`) + Rate Limiting:** `/auth/register`, `/auth/login`, `/auth/me` with sliding-window rate limiting. All endpoints require a valid Bearer JWT; write/mutation routes enforce `owner` role (`403` for read-only `analyst` accounts). One-click seeded **Demo Owner** login (`demo@creamos.io` / `Demo@1234`).
- **Interactive Multi-Tab Operations & BI Workspace:**
  - **Overview:** Date-range filtering (`All time`, `30D`, `90D`, `6M`, custom range), KPI cards, **Monthly Revenue vs. Net Profit** area chart, **Channel Performance** bar chart (with RTO return rates), full P&L waterfall, top product, and retention.
  - **Orders:** Create orders, record COD payments (`Mark Paid`), and update fulfillment / RTO status inline (`PATCH /orders/{id}/status`).
  - **Products:** Full SKU catalog with margins, units sold, add product, inline price/COGS editing (`PATCH /products/{id}`), and guarded delete (`409` if referenced).
  - **Expenses:** Ad spend vs. operating overhead breakdown, log expense, and delete expense.
  - **Customers:** Customer directory with lifetime revenue, paid order count, AOV, segment badges, and add customer.
- **SQL profit and analytics engine:** net profit after product cost, shipping, payment fees, ads, other expenses and return (RTO) shipping losses; daily/monthly P&L; channel profitability; product margins; customer value and repeat-purchase rate.
- **Structured logging:** per-request `X-Request-ID`, latency timing, text logs locally and JSON logs in production (`LOG_FORMAT=json`).
- **Docker Compose, CI/CD & Tooling:** Multi-container local stack, GitHub Actions CI (running unit + PostgreSQL integration tests + frontend lint/build), Google Cloud Run deploy scripts, and a Postman collection.

## Technology Stack

- **Database:** PostgreSQL 16
- **Backend:** Python 3.11, FastAPI, psycopg2, Pydantic, PyJWT, bcrypt
- **Frontend:** React 19, Vite, Recharts, Nginx (production container)
- **DevOps:** Docker, Docker Compose, Google Cloud Run, Cloud Build, Postman
- **Testing:** pytest
- **Planned:** Pandas, Scikit-learn, LLMs, RAG, Shopify API, Meta Ads API, Razorpay API

## Project Structure

```
backend/
  main.py           App setup, CORS, logging middleware, error handling, router wiring
  auth.py           Password hashing and JWT helpers, get_current_user dependency
  database.py       Connection pool, transaction helper, auth schema bootstrap
  logging_config.py Text/JSON logging with request ids
  schemas.py        Request models and allowed status values
  queries.py        Shared analytics SQL ("valid orders", profit and loss)
  routers/          auth, customers, products, orders, payments, expenses, analytics
  tests/            Auth and logging unit tests (no database needed)
database/
  schema.sql        Full schema for a new database
  seed.sql          Sample e-commerce data and demo user
  migrations/       Upgrades for an existing database
frontend/           React dashboard (login, KPIs, Recharts)
tests/              API tests (run against a throwaway database)
deploy/             Cloud Build configs and Cloud Run deploy scripts
postman/            Postman collection and environment
docker-compose.yml  Local full-stack environment
```

## Quick Start with Docker Compose

```bash
docker compose up --build
```

This starts PostgreSQL (initialised with `schema.sql` and `seed.sql`), the API and the frontend.

- **Dashboard:** http://localhost:5173
- **API docs (Swagger):** http://127.0.0.1:8000/docs
- **Demo login:** `demo@creamos.io` / `Demo@1234`

Copying `.env.example` to `.env` is optional; the defaults work for local Docker. Useful commands: `docker compose up -d`, `docker compose logs -f backend`, `docker compose down` (add `-v` to wipe the database).

## Local Development (Without Docker)

### 1. Database

New database:

```bash
createdb creamos
psql -d creamos -f database/schema.sql
psql -d creamos -f database/seed.sql      # optional sample data and demo user
```

Existing database created from an older `schema.sql`: run the migrations instead (safe to run more than once):

```bash
psql -d creamos -f database/migrations/001_sync_schema_with_backend.sql
```

The API creates the `users` table and the demo owner automatically on startup if they are missing.

### 2. Backend

```bash
python -m venv .venv
.venv\Scripts\activate          # Windows  (macOS/Linux: source .venv/bin/activate)
pip install -r requirements.txt
copy .env.example .env          # macOS/Linux: cp .env.example .env, then edit it
uvicorn backend.main:app --reload
```

Run `uvicorn` from the project root (not from inside `backend/`). The API runs at http://127.0.0.1:8000 and interactive docs are at http://127.0.0.1:8000/docs.

### 3. Frontend

```bash
cd frontend
npm install
npm run dev
```

The dashboard runs at http://localhost:5173. Set `VITE_API_BASE_URL` if the API is not on `http://127.0.0.1:8000`.

### 4. Tests

```bash
pip install -r requirements-dev.txt
pytest backend/tests                      # auth and logging unit tests, no database needed
```

The API tests in `tests/` wipe their database, so they only run against the one named in `TEST_DB_NAME`:

```bash
createdb creamos_test
set TEST_DB_NAME=creamos_test   # macOS/Linux: export TEST_DB_NAME=creamos_test
pytest tests
```

## How the numbers are calculated

- **Valid (sales) order:** has a payment with status `Paid` and an order status other than `Cancelled`, `Refunded`, `Returned` or `RTO`.
- **Revenue:** quantity × unit price − discount, over valid orders. Shipping is treated as the seller's cost, not charged to the customer.
- **Net profit:** revenue − product cost − shipping − payment gateway fees − ads − other expenses − return shipping loss.
- **Ads:** expenses in the categories `Meta Ads`, `Google Ads` or `Advertising` (any capitalisation). Every other category counts as **other expenses**.
- **Return shipping loss:** the shipping cost of orders marked `Returned` or `RTO`. Record any extra return courier charges as an expense.

Status values are matched case-insensitively and stored in a standard spelling:

- **Order status:** Placed, Confirmed, Processing, Shipped, Delivered, Cancelled, Returned, RTO, Refunded
- **Payment status:** Paid, Pending, Failed, Refunded

When a `Paid` payment is recorded for an order (for example cash collected on a COD order), the order's payment status is updated to `Paid`.

## API Overview

`/`, `/health`, `/test-db` and `/auth/*` are public. Everything else needs an `Authorization: Bearer <token>` header (get one from `POST /auth/login`).

| Method | Endpoint | Purpose |
| --- | --- | --- |
| POST | `/auth/register`, `/auth/login` | Create an account / sign in and receive a JWT |
| GET | `/auth/me` | Current user from the token |
| POST / GET | `/customers` | Add / list customers |
| POST / GET | `/products` | Add / list products |
| POST / GET | `/orders` | Create an order (items + optional payment) / list orders |
| POST / GET | `/payments` | Record / list payments |
| POST / GET | `/expenses` | Record / list expenses |
| GET | `/analytics/summary` | Profit and loss for a period |
| GET | `/analytics/monthly`, `/analytics/daily` | Profit and loss by month / day |
| GET | `/analytics/channels`, `/analytics/channel-profit` | Sales and profit by channel, incl. return rate |
| GET | `/analytics/products` | Product revenue and margin |
| GET | `/analytics/customers`, `/analytics/customer-retention` | Customer value and repeat rate |

Analytics endpoints accept optional `start_date` and `end_date` (YYYY-MM-DD, inclusive). When creating an order, `unit_price` and `unit_cost` may be left out to use the product's current prices.

## Deploying for Free (Render + Vercel + Neon — No Credit Card)

1. **Database (Neon):** Create a free project on [Neon](https://neon.tech) and run `database/schema.sql` and `database/seed.sql`.
2. **Backend API (Render):**
   - On [Render](https://dashboard.render.com), click **New -> Blueprint** and connect your GitHub repo (`render.yaml` configures the Docker service in Singapore automatically).
   - Paste your Neon `DATABASE_URL` when prompted and deploy. Copy the live Render URL (e.g. `https://creamos-api.onrender.com`).
3. **Frontend (Vercel):**
   - On [Vercel](https://vercel.com/new), import the same GitHub repo and set **Root Directory** to `frontend`.
   - Add Environment Variable `VITE_API_BASE_URL` = your Render API URL, and click **Deploy**.

## Deploying to Google Cloud Run

Prerequisites: the [Google Cloud CLI (`gcloud`)](https://cloud.google.com/sdk/docs/install), authenticated, and a hosted PostgreSQL database (Neon, Supabase or Cloud SQL).

1. Run `database/schema.sql` and `database/seed.sql` against the hosted database.
2. Deploy the API and the frontend:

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

The script prints the live **frontend URL** and **API URL** and sets `CORS_ORIGINS` on the API service.

## Postman Collection

1. Import [CreamOS.postman_collection.json](postman/CreamOS.postman_collection.json) and [CreamOS.postman_environment.json](postman/CreamOS.postman_environment.json).
2. Run **Authentication -> Login (Demo Owner - Auto Saves JWT)**; its test script stores `access_token` for all protected endpoints.

## Current Progress

- [x] PostgreSQL database and schema
- [x] Revenue, cost, shipping, fee and full profit calculation
- [x] FastAPI backend and REST APIs
- [x] Analytics layer (summary, daily, monthly, channels, products, customers, retention)
- [x] Business dashboard (React) with Recharts trend and channel charts
- [x] JWT authentication and seeded demo account
- [x] Request logging
- [x] Docker Compose and Cloud Run deploy scripts
- [x] Postman collection
- [x] Automated tests
- [x] Live deployment link (Vercel + Render + Neon)

### Upcoming

- [ ] Shopify integration
- [ ] Meta Ads integration
- [ ] Razorpay integration
- [ ] Customer segmentation
- [ ] Machine learning
- [ ] RAG system
- [ ] AI Business Analyst

## Vision

CreamOS is being developed as a production-oriented portfolio project using real business requirements and real-world e-commerce data structures. The long-term goal is an intelligent system that can understand the business, analyze its performance, identify problems, and recommend actions.
