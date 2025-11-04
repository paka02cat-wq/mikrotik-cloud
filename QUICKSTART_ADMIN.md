# Quick Start: Admin Dashboards

This guide will get you up and running with the Super Admin and ISP dashboards in 10 minutes.

## Prerequisites

- Python 3.10+
- PostgreSQL running (via Docker or locally)
- Redis running (optional, for rate limiting)

## Step 1: Install Dependencies

```bash
cd backend
pip install -r requirements.txt
```

New dependencies added:
- `PyJWT` - JWT token generation and validation
- `bcrypt` - Password hashing

## Step 2: Update Environment Variables

Add to your `.env` file:

```env
# JWT Secret Key (REQUIRED - change this!)
SECRET_KEY=your-very-secret-key-change-in-production-12345

# Database
DATABASE_URL=postgresql://app:app@localhost:5432/app

# Daraja API (Super Admin credentials)
DARAJA_CONSUMER_KEY=your_consumer_key
DARAJA_CONSUMER_SECRET=your_consumer_secret
DARAJA_PASSKEY=your_passkey

# Public Base URL (for M-Pesa callbacks)
PUBLIC_BASE_URL=https://yourdomain.com
```

## Step 3: Initialize Database

The database tables will be created automatically on first run. Just start the backend:

```bash
cd backend
python start.py
```

Backend will start at `http://localhost:8000`

## Step 4: Create Super Admin User

Open a new terminal and run:

```bash
cd backend
python scripts/create_superadmin.py
```

You'll be prompted to enter:
- Username (default: `superadmin`)
- Email (default: `admin@example.com`)
- Password (minimum 8 characters)
- Confirm password

Example output:
```
============================================================
Create Super Admin User
============================================================
Username (default: superadmin): 
Email (default: admin@example.com): 
Password (min 8 chars): ********
Confirm password: ********

📝 Creating super admin user...

✅ Super Admin created successfully!
   User ID: 1
   Username: superadmin
   Email: admin@example.com
   Role: super_admin

🌐 Login at: http://localhost:8000/admin-login.html
```

## Step 5: Access Super Admin Dashboard

1. Open browser: `http://localhost:8000/admin-login.html`
2. Login with your super admin credentials
3. You'll be redirected to the Super Admin Dashboard

### What You'll See:

**Global KPIs:**
- Total Revenue: Ksh 0 (no transactions yet)
- Active Subscribers: 0
- Active ISPs: 0
- Failed Txns (24h): 0

**ISP Management:**
- Empty table (no ISPs onboarded yet)
- "Onboard New ISP" button

## Step 6: Onboard Your First ISP

1. Click "**+ Onboard New ISP**" button
2. Fill in the form:

```
ISP Business Name: Test ISP
M-Pesa ShortCode: 600999
Contact Email: test@isp.com
Contact Phone: +254712345678
MikroTik Router IP: 192.168.1.1
MikroTik API Username: admin
MikroTik API Password: password123
Access Model: Hotspot
```

3. Click "**Onboard ISP**"
4. Success! The ISP will appear in the table

## Step 7: Register M-Pesa ShortCode

After onboarding, click the "**Register M-Pesa**" button for the ISP. This will:
- Call Safaricom's Daraja API
- Register the shortcode
- Set callback URLs to point to your platform

**Note:** You need valid Daraja credentials in `.env` for this to work.

## Step 8: Create ISP Admin User

Run this Python script to create an admin for the ISP:

```python
# backend/scripts/create_isp_admin.py
from app.db import create_admin_user
from app.routers.auth import hash_password

user_id = create_admin_user(
    username="testisp_admin",
    email="admin@testisp.com",
    password_hash=hash_password("ISP@12345"),
    role="isp_admin",
    tenant_id=1  # The ID of the ISP you just created
)
print(f"✅ ISP Admin created with ID: {user_id}")
```

Or create the file and run:
```bash
python backend/scripts/create_isp_admin.py
```

## Step 9: Test ISP Dashboard

1. Logout from super admin (click Logout button)
2. Login again with ISP admin credentials:
   - Username: `testisp_admin`
   - Password: `ISP@12345`
3. You'll be redirected to the ISP Dashboard

### What You'll See:

**Local KPIs:**
- Monthly Revenue: Ksh 0
- Active Customers: 0
- Total Customers: 0
- Success Rate: 0%

**Tabs:**
- **Customers**: List of customers (empty initially)
- **Packages**: Link to package manager
- **Transactions**: Payment history (empty initially)

## Step 10: Test End-to-End Flow

Now test the full user journey:

1. Open captive portal: `http://localhost:8000/index.html`
2. Register a new user
3. Select a package
4. Complete M-Pesa payment (use test credentials if in sandbox)
5. Go back to ISP Dashboard and refresh
6. You should see:
   - Revenue increased
   - New customer in the list
   - Transaction in payment history

---

## API Endpoints Summary

### Authentication
- `POST /api/auth/login` - Login (returns JWT token)
- `GET /api/auth/me` - Get current user info
- `POST /api/auth/register` - Register new admin (super admin only)

### Super Admin
- `GET /api/admin/analytics` - Global analytics
- `GET /api/admin/isps` - List all ISPs with stats
- `POST /api/admin/isps` - Onboard new ISP
- `POST /api/admin/isps/{id}/status` - Suspend/activate ISP
- `POST /api/admin/isps/{id}/register-mpesa` - Register M-Pesa shortcode
- `GET /api/admin/transactions` - All transactions across ISPs

### ISP Dashboard
- `GET /api/isp/analytics` - ISP-specific analytics
- `GET /api/isp/info` - ISP tenant information
- `GET /api/isp/customers` - List customers (with search)
- `GET /api/isp/transactions` - ISP transaction history

---

## Testing with curl

### Login
```bash
curl -X POST http://localhost:8000/api/auth/login \
  -H "Content-Type: application/json" \
  -d '{"username": "superadmin", "password": "Admin@123"}'
```

Save the `access_token` from response, then:

### Get Global Analytics
```bash
TOKEN="your_token_here"
curl -X GET http://localhost:8000/api/admin/analytics \
  -H "Authorization: Bearer $TOKEN"
```

### Onboard ISP
```bash
curl -X POST http://localhost:8000/api/admin/isps \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "name": "New ISP",
    "mpesa_shortcode": "600789",
    "contact_email": "contact@newisp.com",
    "mikrotik_ip": "203.0.113.20",
    "mikrotik_api_user": "admin",
    "mikrotik_api_pass": "password",
    "access_model": "hotspot"
  }'
```

---

## Troubleshooting

### "Token has expired"
- JWT tokens expire after 24 hours
- Logout and login again to get a new token

### "Database connection error"
- Ensure PostgreSQL is running
- Check `DATABASE_URL` in `.env`
- Run: `docker-compose up -d postgres` if using Docker

### "Invalid token"
- Check that `SECRET_KEY` is set in `.env`
- Clear browser localStorage and login again

### "Permission denied"
- Verify user role in database
- Super admin: `tenant_id` should be `NULL`
- ISP admin: `tenant_id` must match an existing tenant

### "Username already exists"
- Use a different username
- Or delete existing user from database:
  ```sql
  DELETE FROM admin_users WHERE username = 'username';
  ```

---

## Next Steps

1. ✅ Set up production Daraja credentials
2. ✅ Configure real MikroTik routers
3. ✅ Test M-Pesa payment flow
4. ✅ Add more ISPs
5. ✅ Monitor analytics and transactions
6. 📊 Add revenue charts and graphs
7. 📧 Implement email notifications
8. 🔐 Set up password reset functionality
9. 🚀 Deploy to production

---

## Production Deployment

Before going live:

1. **Change SECRET_KEY**
   ```env
   SECRET_KEY=$(python -c "import secrets; print(secrets.token_urlsafe(32))")
   ```

2. **Configure CORS**
   Edit `backend/app/main.py`:
   ```python
   app.add_middleware(
       CORSMiddleware,
       allow_origins=["https://yourdomain.com"],  # Your domain only
       allow_credentials=True,
       allow_methods=["*"],
       allow_headers=["*"],
   )
   ```

3. **Use HTTPS**
   - Set up SSL/TLS certificates
   - Update `PUBLIC_BASE_URL` to use `https://`

4. **Enable Rate Limiting**
   - Configure rate limits in `.env`
   - Monitor for abuse

5. **Set up Monitoring**
   - Use Sentry for error tracking
   - Set up CloudWatch/Datadog for metrics
   - Enable database query logging

---

## Support

For detailed documentation, see:
- `ADMIN_DASHBOARDS_GUIDE.md` - Complete API and architecture reference
- `MPESA_INTEGRATION.md` - M-Pesa payment flow
- `README.md` - General project overview

**Happy building! 🚀**
