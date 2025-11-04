# Backend (FastAPI)

FastAPI app with health and centralized M-Pesa C2B confirmation endpoint.

## Endpoints
- `GET /health` — liveness
- `POST /api/mpesa/c2b/validate` — pre-validate ShortCode/BillRefNumber/Amount (ResultCode 0/1)
- `POST /api/mpesa/c2b/confirm` — central C2B confirmation for all tenants (ShortCode mapped to tenant)
- `POST /api/tenants` — onboard a new tenant (hotspot/pppoe/both)
- `POST /api/tenants/{id}/test-connection` — verify MikroTik API connectivity
- `POST /api/tenants/{id}/register-mpesa` — register tenant shortcode to central C2B URLs (requires Daraja creds and PUBLIC_BASE_URL or MPESA_CALLBACK_URL)
- `GET /api/tenants/{id}/transactions` — list M-Pesa transactions (optional username filter)

## Data model (shared schema)
- tenants: MikroTik routers with M-Pesa shortcodes
- tenant_packages: Pricing plans per tenant
- customers: End users with MikroTik usernames
- mpesa_transactions: Payment records

Tables auto-created on startup. Per-tenant unique usernames are enforced in `customers(tenant_id, username)`; API returns 409 on duplicates.

## Seeding (dev)
- `python backend/scripts/seed.py`

## Running the Application

### Prerequisites
1. Python 3.8+
2. PostgreSQL database
3. Redis server

### Installation
```bash
# Create a virtual environment
python -m venv venv

# Activate virtual environment
# On Windows:
venv\Scripts\activate
# On macOS/Linux:
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt
```

### Environment Setup
1. Copy `.env.example` to `.env`:
   ```bash
   cp .env.example .env
   ```
2. Edit `.env` and fill in your configuration values

### Database Setup
The application will automatically create tables on startup, but you can also manually initialize:
```bash
python scripts/init_db.py
```

### Running the Application
```bash
# Using the start script
python start.py

# Or directly with uvicorn
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

### Running with Docker
```bash
# From the project root directory
docker-compose up -d
```

## Admin UI (minimal)
- Visit `/admin` for tenant list and actions
- `/admin/tenants/new` to onboard new tenants
- Per-tenant pages for packages/customers management

## Development
```bash
# Install development dependencies
pip install -r requirements-dev.txt

# Run tests
pytest

# Format code
black .
```