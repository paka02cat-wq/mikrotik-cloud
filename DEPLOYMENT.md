# MikroTik M-Pesa Hotspot SaaS - Deployment Guide

## Overview
This guide covers deploying and configuring the complete system including backend API, frontend captive portal, and analytics dashboard.

## Architecture

```
┌──────────────────┐     ┌──────────────────┐     ┌──────────────────┐
│  Captive Portal  │────▶│   Backend API    │────▶│   PostgreSQL     │
│  (Frontend)      │     │   (FastAPI)      │     │   (Database)     │
└──────────────────┘     └──────────────────┘     └──────────────────┘
                                │                           │
                                ▼                           ▼
                         ┌──────────────┐          ┌──────────────┐
                         │   Daraja API │          │    Redis     │
                         │   (M-Pesa)   │          │   (Cache)    │
                         └──────────────┘          └──────────────┘
                                │
                                ▼
                         ┌──────────────┐
                         │   MikroTik   │
                         │   Router     │
                         └──────────────┘
```

## Prerequisites

### Required Services
- **Python 3.8+** - Backend runtime
- **PostgreSQL 13+** - Database
- **Redis 6+** - Caching (optional but recommended)
- **MikroTik Router** - With API enabled
- **Safaricom Daraja Account** - For M-Pesa integration

### Development Tools
- Docker Desktop (for local services)
- ngrok (for local M-Pesa callback testing)
- Git

## Quick Start (Development)

### 1. Clone and Setup Environment

```powershell
# Clone repository
git clone <your-repo-url>
cd mikrotik-mpesa-hotspot-saas

# Create Python virtual environment
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# Install dependencies
pip install -r backend/requirements.txt
```

### 2. Configure Environment Variables

Copy `.env.example` to `.env` and configure:

```env
# Daraja API (Get from https://developer.safaricom.co.ke)
MPESA_CONSUMER_KEY=your_consumer_key
MPESA_CONSUMER_SECRET=your_consumer_secret
MPESA_PASSKEY=your_passkey

# Public URL for M-Pesa callbacks (use ngrok for local dev)
PUBLIC_BASE_URL=https://your-ngrok-url.ngrok.io

# Database
DATABASE_URL=postgresql://app:app@localhost:5432/app

# Admin credentials
ADMIN_USERNAME=admin
ADMIN_PASSWORD=changeme123
```

### 3. Start Infrastructure Services

```powershell
# Start PostgreSQL and Redis
docker compose -f infra/docker-compose.yml up -d

# Verify services are running
docker ps
```

### 4. Initialize Database

```powershell
# Database tables are created automatically on startup
# Or manually run:
python backend/scripts/init_db.py
```

### 5. Start Backend Server

```powershell
cd backend
python start.py

# Or with uvicorn directly:
uvicorn app.main:app --reload --port 8000
```

Backend will be available at: http://localhost:8000
- API Docs: http://localhost:8000/docs
- Admin Panel: http://localhost:8000/admin

### 6. Setup ngrok (for M-Pesa callbacks)

```powershell
# Install ngrok: https://ngrok.com/download
# Start tunnel
ngrok http 8000

# Copy the HTTPS URL (e.g., https://abc123.ngrok.io)
# Update PUBLIC_BASE_URL in .env
# Restart backend
```

### 7. Serve Frontend

```powershell
# From project root
cd frontend
python serve.py

# Or use Python's built-in server
python -m http.server 8080
```

Frontend will be available at:
- Captive Portal: http://localhost:8080/portal.html
- Analytics Dashboard: http://localhost:8080/admin-dashboard.html

## Configuration

### Setting Up Your First Tenant

1. Open admin panel: http://localhost:8000/admin
2. Click "Add New Tenant"
3. Fill in details:
   - **Name**: Your business name
   - **M-Pesa Shortcode**: Your Till/Paybill number
   - **MikroTik IP**: Router IP address
   - **MikroTik API User/Pass**: API credentials
   - **Access Model**: Choose `hotspot`, `pppoe`, or `both`

4. Test MikroTik connection
5. Register M-Pesa C2B callback

### Creating Packages

1. Navigate to tenant packages
2. Add packages with:
   - **Name**: Package display name
   - **Price**: Amount in KES (must match M-Pesa payment)
   - **Duration**: Days of access
   - **MikroTik Profile**: Name of profile in MikroTik

### Adding Customers

1. Navigate to tenant customers
2. Add customer:
   - **Name**: Customer full name
   - **Phone**: M-Pesa number (254...)
   - **Username**: Must match BillRefNumber in M-Pesa payment

## Integration Guide

### Frontend Integration

The captive portal (`portal.html`) is designed to be customized:

```html
<!-- Configure tenant ID via URL parameter -->
<script>
const TENANT_ID = new URLSearchParams(window.location.search).get('tenant') || '1';
</script>
```

Access portal with: `http://yourserver/portal.html?tenant=1`

### MikroTik Configuration

Enable API on your MikroTik router:

```routeros
/ip service
set api address=0.0.0.0/0 port=8728

/user
add name=apiuser password=apipass group=full
```

Create profiles in MikroTik:

```routeros
# Hotspot profiles
/ip hotspot profile
add name=10M_Profile rate-limit=10M/10M

# PPPoE profiles
/ppp profile
add name=10M_Profile rate-limit=10M/10M
```

### M-Pesa Configuration

1. **Register C2B URLs** (via admin panel or API):
   ```
   POST /api/tenants/{id}/register-mpesa
   ```

2. **Test with Sandbox**: Use Safaricom's sandbox for testing
3. **Go Live**: Switch to production credentials

## Production Deployment

### Using Docker

```powershell
# Build backend image
docker build -t mikrotik-mpesa-backend -f backend/Dockerfile .

# Run with docker-compose
docker-compose up -d
```

### AWS Deployment

See `infra/aws/terraform/` for Infrastructure as Code:

```bash
cd infra/aws/terraform
terraform init
terraform plan
terraform apply
```

This deploys:
- ECS Fargate for backend
- RDS PostgreSQL
- ElastiCache Redis
- ALB with HTTPS
- Route53 + ACM for custom domain

### Environment Variables (Production)

```env
# Production settings
DATABASE_URL=postgresql://user:pass@rds-endpoint:5432/prod
ENABLE_AUTH=true
SECRET_KEY=<generate-secure-key>

# M-Pesa callback allowlist (comma-separated IPs)
MPESA_CALLBACK_ALLOWLIST=196.201.214.0/24,196.201.215.0/24

# Rate limiting
RATE_LIMIT_C2B=100
DARAJA_RATE_LIMIT=50
MIKROTIK_RATE_LIMIT=100
```

## API Documentation

### Key Endpoints

#### Tenants
- `GET /api/tenants` - List all tenants
- `POST /api/tenants` - Create tenant (admin)
- `POST /api/tenants/{id}/test-connection` - Test MikroTik connection
- `POST /api/tenants/{id}/register-mpesa` - Register M-Pesa callbacks

#### Packages
- `GET /api/tenants/{id}/packages` - List packages
- `POST /api/tenants/{id}/packages` - Create package

#### Customers
- `GET /api/tenants/{id}/customers` - List customers
- `POST /api/tenants/{id}/customers` - Create customer

#### Transactions
- `GET /api/tenants/{id}/transactions` - List transactions
  - Query params: `limit`, `offset`, `username`, `status`

#### M-Pesa Callbacks
- `POST /api/mpesa/c2b/validate` - Pre-validation
- `POST /api/mpesa/c2b/confirm` - Payment confirmation

## Monitoring & Logging

### Logs Location
- Application logs: `backend/logs/app.log`
- M-Pesa transactions: Structured JSON logs

### Health Check
```bash
curl http://localhost:8000/health
# Response: {"status": "ok"}
```

### Metrics
Monitor these in production:
- Transaction success rate
- MikroTik API response times
- M-Pesa callback latency
- Database connection pool

## Troubleshooting

### M-Pesa Callbacks Not Working
1. Verify PUBLIC_BASE_URL is HTTPS
2. Check firewall allows Safaricom IPs
3. Verify callback is registered: check logs for "c2b_processed"

### MikroTik Connection Failed
1. Verify API is enabled on router
2. Check firewall rules allow port 8728
3. Test connection via admin panel

### Database Connection Issues
1. Verify PostgreSQL is running: `docker ps`
2. Check DATABASE_URL format
3. Test connection: `psql $DATABASE_URL`

## Security Best Practices

1. **Use HTTPS in production** - Required for M-Pesa callbacks
2. **Rotate secrets regularly** - API keys, database passwords
3. **Enable auth** - Set `ENABLE_AUTH=true` in production
4. **IP allowlist** - Restrict M-Pesa callbacks to Safaricom IPs
5. **Rate limiting** - Configure appropriate limits
6. **Database backups** - Regular automated backups
7. **Monitor logs** - Watch for suspicious activity

## Support & Resources

- **API Documentation**: http://localhost:8000/docs
- **Safaricom Daraja**: https://developer.safaricom.co.ke
- **MikroTik API**: https://help.mikrotik.com/docs/display/ROS/API

## License

See LICENSE file for details.
