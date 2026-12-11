# CreamOS

[![CI](https://github.com/yshak369/CreamOS/actions/workflows/ci.yml/badge.svg)](https://github.com/yshak369/CreamOS/actions/workflows/ci.yml)

CreamOS is a full-stack **E-Commerce Business Intelligence & Operations Platform** built with **FastAPI**, **PostgreSQL**, **React 19**, **Recharts**, and **Docker**. It models real e-commerce unit economics — net profit after COGS, shipping, payment gateway fees, ad spend, operational overhead, and COD RTO return losses — behind multi-workspace tenant isolation, JWT authentication, RBAC, and strict payment reconciliation.

## Live Deployment

- **Live App (Vercel):** https://cream-os.vercel.app/
- **Live API & Swagger Docs (Render Docker):** https://creamos-api.onrender.com/docs
- **Database:** Neon Serverless PostgreSQL (`ap-southeast-1`)
- **Two Safe Demo Modes:**
  1. **Launch Interactive Demo Sandbox (Full Owner CRUD):** Calls `POST /auth/demo-sandbox` to clone the canonical dataset into a private, isolated 24-hour workspace so you can create orders, settle payments, transition order statuses, and edit expenses without polluting the showcase.
  2. **View Clean Showcase (Read-Only Analyst):** Uses `demo@creamos.io` / `Demo@1234` (`role=analyst`) to inspect canonical metrics with write endpoints blocked (`403 Forbidden`).

> [!NOTE]
> The API runs on Render's free tier, so the first request after 15 minutes of inactivity may take ~30 seconds while the container wakes up.

## Architecture

```mermaid
flowchart LR
    U[Browser] -->|HTTPS| V[React 19 + Recharts\nVercel CDN]
    V -->|REST + Bearer JWT| R[FastAPI Container\nRender Docker]
    R -->|Connection Pool + SQL CTEs\nWorkspace-Scoped| N[(PostgreSQL 16\nNeon Serverless)]
    GH[GitHub Actions CI] -->|Pytest + Postgres + Vitest + ESLint| R
```

## Implemented Features

- **Multi-Workspace Isolation & RBAC:** Every business table (`users`, `products`, `customers`, `orders`, `expenses`, `audit_events`) is scoped by `workspace_id`. Registering creates a dedicated workspace (`role=owner`); owners can provision read-only `analyst` members via `POST /auth/users` (`403` on writes).
- **Fail-Fast Security & Proxy-Safe Rate Limiting:** Centralized `.env` loading (`backend/config.py`) rejects missing, default, or short (<32 char) `JWT_SECRET_KEY` on startup in deployed environments. Sliding-window rate limiting on `/auth/login`, `/auth/register`, and `/auth/demo-sandbox` reads `X-Forwarded-For` from the trusted right-hand proxy hop only when `TRUST_PROXY_HEADERS=true`.
- **Payment Reconciliation & Order Lifecycle Service (`backend/services/lifecycle.py`):**
  - Partial payments mark an order `Partially Paid` and are **excluded** from settled sales revenue until `SUM(Paid) - SUM(Refunded) >= order_total`.
  - Duplicate or overpayments are rejected (`409` / `400`); refunds cannot exceed net settled amounts and automatically reverse revenue recognition.
  - Order fulfillment transitions follow an explicit state machine (`Placed → Confirmed → Processing → Shipped → Delivered / RTO / Returned → Refunded`) and write immutable rows to `audit_events`.
- **Interactive Multi-Tab React + Recharts Workspace:** Overview with date-range filters (`All time`, `30D`, `90D`, `6M`, custom) and 2 Recharts charts, plus live **Orders**, **Products**, **Expenses**, and **Customers** views.
- **Observability & Bounded Queries:** Sanitized `X-Request-ID` propagation across access logs and error responses, `/health` liveness + `/ready` (`503` on DB failure) probes, JSON logging in production (`LOG_FORMAT=json`), and bounded pagination (`default=100, max=500`) across all list endpoints.
- **Automated Testing & CI:** 17 backend unit tests, 29 PostgreSQL integration tests (guarded against accidental drops on non-test/remote DBs), Vitest + React Testing Library behavioral tests, ESLint, and GitHub Actions CI.

## Deployment & Integration Status

| Capability | Status | Details |
| --- | --- | --- |
| Vercel + Render (Docker) + Neon | **Live & Active** | Production frontend, Dockerized API, and Neon Postgres (`render.yaml`, `frontend/vercel.json`) |
| Docker Compose local stack | **Implemented** | `docker-compose.yml` with auto-seeded Postgres 16, FastAPI, and Nginx/React |
| Google Cloud Run scripts | **Scripts Included (Not Active)** | `deploy/cloudrun-deploy.ps1`, `.sh`, and Cloud Build configs ready when GCP billing is active |
| Shopify / Meta Ads / Razorpay sync | **Planned (Not Implemented)** | Manual entry & REST API ingestion currently supported |
| ML predictions / RAG / AI Analyst | **Planned (Not Implemented)** | Out of scope until core financial and security foundation is complete |

## Project Structure

```text
backend/
  config.py             Central dotenv loader and fail-fast production secret validation
  auth.py               bcrypt hashing, workspace-scoped JWT helpers, RBAC dependencies
  database.py           Threaded connection pool, Neon idle-socket recovery, bootstrap
  rate_limit.py         Proxy-aware sliding-window rate limiter
  logging_config.py     Text/JSON logging with request_id context filter
  schemas.py            Pydantic models and canonical order/payment enums
  queries.py            Workspace-scoped SQL CTEs with settled-payment revenue recognition
  services/lifecycle.py Order state machine, payment reconciliation, audit trail, demo sandbox cloner
  routers/              auth, customers, products, orders, payments, expenses, analytics
  tests/                Unit tests (no database required)
database/
  schema.sql            Full schema (workspaces, users, core tables, audit_events)
  seed.sql              Canonical CreamXEmirates dataset + read-only showcase viewer
  migrations/           Idempotent SQL migrations (001, 002)
frontend/               React 19 + Vite + Recharts workspace + Vitest tests
tests/                  PostgreSQL integration tests (strictly guarded throwaway *_test DB)
deploy/                 Cloud Build & Google Cloud Run deployment scripts
postman/                Postman v2.1 collection & local environment
.github/workflows/      GitHub Actions CI (Postgres + pytest + Vitest + ESLint + Vite build)
```

## Quick Start with Docker Compose

```bash
docker compose up --build
```

- **Dashboard:** http://localhost:5173
- **API docs (Swagger):** http://127.0.0.1:8000/docs
- **Readiness probe:** http://127.0.0.1:8000/ready

## Local Development & Running Tests

### Backend
```bash
python -m venv .venv
.venv\Scripts\activate          # macOS/Linux: source .venv/bin/activate
pip install -r requirements-dev.txt
copy .env.example .env          # macOS/Linux: cp .env.example .env
uvicorn backend.main:app --reload
```

Run tests:
```bash
pytest backend/tests -v         # Unit tests (auth, RBAC, rate limit, state machine, DB guard)
```

Integration tests require a dedicated local `*_test` database (the guard refuses `creamos`, `neondb`, `postgres`, or remote hosts):
```bash
createdb creamos_test
set TEST_DB_NAME=creamos_test   # macOS/Linux: export TEST_DB_NAME=creamos_test
pytest tests -v
```

### Frontend
```bash
cd frontend
npm install
npm test                        # Vitest + React Testing Library behavioral tests
npm run lint
npm run dev
```

## How Profit & Settlement Are Calculated

- **Valid sales order:** belongs to the user's `workspace_id`, has `order_status` outside `Cancelled`/`Refunded`/`Returned`/`RTO`, and has **net settled payments** (`SUM(Paid) - SUM(Refunded)`) `>= order_total`.
- **Net profit:** `revenue − product_cost − shipping − payment_fees − ads − other_expenses − return_shipping_loss`.
- **Order status transitions:** `Placed → Confirmed/Processing/Cancelled`, `Confirmed → Processing/Shipped/Cancelled`, `Processing → Shipped/Cancelled`, `Shipped → Delivered/RTO/Returned`, `Delivered → Returned/Refunded`, `Returned/RTO/Cancelled → Refunded`.

## API Overview

`/`, `/health`, `/ready`, `/test-db`, `/auth/register`, `/auth/login`, and `/auth/demo-sandbox` are public. All other endpoints require `Authorization: Bearer <token>`; write routes require `role=owner`.

| Method | Endpoint | Access | Purpose |
| --- | --- | --- | --- |
| GET | `/health`, `/ready` | Public | Liveness and PostgreSQL readiness (`503` if DB down) |
| POST | `/auth/register`, `/auth/login` | Public (rate-limited) | Create isolated workspace / sign in |
| POST | `/auth/demo-sandbox` | Public (rate-limited) | Clone canonical showcase into isolated 24h owner sandbox |
| POST | `/auth/users` | Owner | Provision an `analyst` or `owner` inside your workspace |
| GET | `/auth/me` | Authenticated | Current user, role, and workspace metadata |
| GET / POST | `/customers` | Auth / Owner | List (paginated) / add workspace customers |
| GET / POST / PATCH / DELETE | `/products`, `/products/{id}` | Auth / Owner | Manage catalog & prices (`409` delete guard) |
| GET / POST / PATCH | `/orders`, `/orders/{id}/status` | Auth / Owner | List, create orders, and enforce state transitions |
| GET / POST | `/payments` | Auth / Owner | List / reconcile payments & refunds |
| GET / POST / DELETE | `/expenses`, `/expenses/{id}` | Auth / Owner | Track ad spend & operating overheads |
| GET | `/analytics/*` | Authenticated | Summary, monthly, daily, channels, channel-profit, orders, products, customers, retention |

## Postman Collection

Import [CreamOS.postman_collection.json](postman/CreamOS.postman_collection.json) and [CreamOS.postman_environment.json](postman/CreamOS.postman_environment.json), then run **Launch Isolated Demo Sandbox** (or **Login**) to auto-save `access_token`.
