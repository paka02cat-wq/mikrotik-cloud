# Quick Start Guide

Get your MikroTik M-Pesa Hotspot SaaS running in 10 minutes!

## Prerequisites Checklist

- [ ] Python 3.8+ installed
- [ ] PostgreSQL running (or Docker Desktop)
- [ ] MikroTik router accessible
- [ ] M-Pesa Daraja credentials (optional for testing)

## 5-Minute Local Setup

### Step 1: Install Dependencies (2 min)

```powershell
# Create virtual environment
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# Install packages
pip install -r backend/requirements.txt
```

### Step 2: Start Database (1 min)

**Option A: Docker (Recommended)**
```powershell
docker compose -f infra/docker-compose.yml up -d
```

**Option B: Local PostgreSQL**
- Ensure PostgreSQL is running
- Update `DATABASE_URL` in `.env` if needed

### Step 3: Configure Environment (1 min)

The `.env` file is already created. Just update these if needed:
```env
# For testing, you can use these as-is
DATABASE_URL=postgresql://app:app@localhost:5432/app
ADMIN_USERNAME=admin
ADMIN_PASSWORD=admin123
```

### Step 4: Start Backend (1 min)

```powershell
cd backend
python start.py
```

✅ Backend ready at: http://localhost:8000

### Step 5: Test the System (< 1 min)

Open your browser:
- **API Docs**: http://localhost:8000/docs
- **Admin Panel**: http://localhost:8000/admin
- **Health Check**: http://localhost:8000/health

## Quick Demo Workflow

### 1. Create a Test Tenant

Via Admin Panel (http://localhost:8000/admin):
- Click "Add New Tenant"
- Fill in:
  - Name: `Demo ISP`
  - M-Pesa Shortcode: `600123`
  - MikroTik IP: `192.168.88.1` (use your router IP)
  - MikroTik User: `admin`
  - MikroTik Password: (your router password)
  - Access Model: `both`

Or via API:
```bash
curl -X POST http://localhost:8000/api/tenants \
  -H "Content-Type: application/json" \
  -d '{
    "name": "Demo ISP",
    "mpesa_shortcode": "600123",
    "mikrotik_ip": "192.168.88.1",
    "mikrotik_api_user": "admin",
    "mikrotik_api_pass": "password",
    "access_model": "both"
  }'
```

### 2. Add a Package

Via Admin Panel:
- Click on your tenant → "Packages"
- Add Package:
  - Name: `Daily 10Mbps`
  - Price: `100`
  - Duration: `1` day
  - MikroTik Profile: `10M_Profile`

### 3. Add a Test Customer

Via Admin Panel:
- Click on your tenant → "Customers"
- Add Customer:
  - Name: `Test User`
  - Phone: `254712345678`
  - Username: `testuser`

### 4. Test the Captive Portal

```powershell
# Serve frontend
cd frontend
python -m http.server 8080
```

Open: http://localhost:8080/portal.html?tenant=1

Try the workflow:
1. Enter test user details
2. Select a package
3. Click "Pay with M-Pesa" (simulated for now)
4. See success message

### 5. View Analytics Dashboard

Open: http://localhost:8080/admin-dashboard.html

You should see:
- Your test transaction
- Revenue stats
- Active users count
- Transaction history

## Testing M-Pesa Integration

### Setup ngrok for Callbacks

```powershell
# Install ngrok from https://ngrok.com/download
# Start tunnel
ngrok http 8000

# Copy the HTTPS URL
# Example: https://abc123.ngrok.io
```

Update `.env`:
```env
PUBLIC_BASE_URL=https://abc123.ngrok.io
```

Restart backend, then register M-Pesa callback:
```bash
curl -X POST http://localhost:8000/api/tenants/1/register-mpesa
```

### Simulate M-Pesa Payment

```bash
curl -X POST http://localhost:8000/api/mpesa/c2b/confirm \
  -H "Content-Type: application/json" \
  -d '{
    "ShortCode": "600123",
    "BillRefNumber": "testuser",
    "TransID": "TEST123456",
    "TransTime": "20250130193000",
    "MSISDN": "254712345678",
    "Amount": 100
  }'
```

Check backend logs - you should see transaction processing!

## Common Issues & Solutions

### Database Connection Failed
```
Error: could not connect to server
```
**Solution**: 
```powershell
# Check if PostgreSQL is running
docker ps
# Or start it
docker compose -f infra/docker-compose.yml up -d
```

### MikroTik Connection Failed
```
Error: Failed to connect to MikroTik
```
**Solution**:
1. Verify MikroTik IP is correct
2. Check API is enabled: `/ip service print`
3. Verify firewall allows port 8728
4. Test manually: `telnet <mikrotik-ip> 8728`

### Module Not Found
```
ModuleNotFoundError: No module named 'fastapi'
```
**Solution**:
```powershell
# Activate venv first
.\.venv\Scripts\Activate.ps1
# Then install
pip install -r backend/requirements.txt
```

### Port Already in Use
```
Error: [Errno 10048] Only one usage of each socket address
```
**Solution**:
```powershell
# Find process using port 8000
netstat -ano | findstr :8000
# Kill process (replace PID)
taskkill /PID <pid> /F
```

## Next Steps

### For Development:
1. ✅ Read `FEATURES.md` for complete feature list
2. ✅ Check `DEPLOYMENT.md` for production setup
3. ✅ Explore API docs: http://localhost:8000/docs
4. ✅ Customize frontend in `frontend/portal.html`

### For Production:
1. 🔐 Set `ENABLE_AUTH=true` and generate `SECRET_KEY`
2. 🔐 Update `ADMIN_PASSWORD` to secure value
3. 🔐 Add `MPESA_CALLBACK_ALLOWLIST` with Safaricom IPs
4. 📊 Set up monitoring and logging
5. 🚀 Deploy to AWS/VPS (see DEPLOYMENT.md)

### For Testing M-Pesa:
1. Get Daraja sandbox credentials: https://developer.safaricom.co.ke
2. Update `.env` with your credentials
3. Set up ngrok tunnel
4. Register C2B URLs
5. Use Daraja simulator to test

## Useful Commands

```powershell
# Backend
cd backend
python start.py                          # Start server
python scripts/seed.py                   # Seed test data
python scripts/init_db.py               # Initialize DB

# Frontend
cd frontend
python -m http.server 8080              # Serve frontend
python serve.py                         # Alternative server

# Database
docker compose -f infra/docker-compose.yml up -d      # Start services
docker compose -f infra/docker-compose.yml down -v    # Stop & clean
docker compose -f infra/docker-compose.yml logs -f    # View logs

# Check everything is working
curl http://localhost:8000/health       # Backend health
curl http://localhost:8000/api/tenants  # List tenants
```

## Project Structure

```
mikrotik-mpesa-hotspot-saas/
├── backend/
│   ├── app/
│   │   ├── main.py              # Main FastAPI app
│   │   ├── db.py                # Database functions
│   │   ├── error_handlers.py   # Error handling
│   │   ├── routers/             # API endpoints
│   │   └── services/            # External integrations
│   ├── requirements.txt
│   └── start.py
├── frontend/
│   ├── portal.html              # Captive portal (NEW!)
│   ├── admin-dashboard.html     # Analytics (NEW!)
│   └── styles.css
├── infra/
│   └── docker-compose.yml       # PostgreSQL + Redis
├── .env                         # Configuration (NEW!)
├── QUICKSTART.md               # This file
├── FEATURES.md                 # Feature list (NEW!)
├── DEPLOYMENT.md               # Deployment guide (NEW!)
└── README.md
```

## Getting Help

- **Documentation**: Check FEATURES.md and DEPLOYMENT.md
- **API Reference**: http://localhost:8000/docs
- **Logs**: Check `backend/logs/` directory
- **Issues**: Check backend console output for errors

## What's Working Now?

✅ **Backend**
- FastAPI server with error handling
- Multi-tenant management
- Package & customer CRUD
- M-Pesa callback handling
- MikroTik integration
- Transaction logging

✅ **Frontend**
- Modern captive portal
- Analytics dashboard
- Package selection UI
- Payment simulation

✅ **Integration**
- Database auto-initialization
- M-Pesa C2B validation/confirmation
- MikroTik API calls (Hotspot + PPPoE)

## What Needs Real Credentials?

⚠️ **Requires Setup**:
- **MikroTik Router**: Need actual router for provisioning
- **M-Pesa Daraja**: Need credentials for real payments
- **Production Database**: For production deployment
- **ngrok/Domain**: For M-Pesa callbacks

💡 **Everything else works locally with mock/test data!**

---

**Ready to go? Start with Step 1 above! 🚀**

For detailed production deployment, see `DEPLOYMENT.md`.
For complete feature list, see `FEATURES.md`.
