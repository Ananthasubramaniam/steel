# TBI Steel Portal — B2B Steel Procurement & Customer Portfolio

Digital procurement and customer portfolio platform for **Thirupathy Bright Industries (TBI)**.

## Product experience
- **Customer portal:** TBI steel catalogue, quotation requests, customer-scoped order history, batch allocations and purchase certificate downloads.
- **Admin workspace:** product and specification management, inventory and batch traceability, RFQs, quotations, orders and certificates.
- **Public verification:** QR-linked certificate verification using conventional digital records; no blockchain verification is claimed.
- **TBI catalogue identity:** bright (cold drawn) and black (hot rolled) round, square, hexagon and flat bars, plus custom profiles evaluated against requirement and feasibility.
- **Pricing:** quotation-based. Catalogue prices are not represented as fixed company prices; available stock is sourced from inventory records.

The product categories, published grade references and shape size ranges are based on TBI’s public catalogue. Product availability, finish, specifications and customer purchase values are read from the application’s existing records and APIs.

## Project structure
```
backend/   # FastAPI app, SQLAlchemy models, Alembic migrations, services
frontend/  # Next.js (App Router) web application
```

## Prerequisites
- Python 3.11+
- Node.js 20+

## Backend setup
```bash
cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
copy .env.example .env   # Windows (or: cp .env.example .env)
alembic upgrade head
uvicorn app.main:app --reload --port 8000
```

API: http://localhost:8000  
Docs: http://localhost:8000/docs  
Health: http://localhost:8000/api/v1/health

## Frontend setup
```bash
cd frontend
npm install
copy .env.example .env.local   # Windows (or: cp .env.example .env.local)
npm run dev
```

App: http://localhost:3000

## Engineering notes
- Modular monolith (no microservices).
- Business rules (including inventory validation) live in backend service layers, not routers or the UI.
- All business data comes from the API/database; no hardcoded business data in frontend components.
- Configuration via environment variables.
