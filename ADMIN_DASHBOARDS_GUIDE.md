# Admin Dashboards & ISP Onboarding Guide

## Overview

This system provides a complete multi-tenant SaaS platform with role-based admin dashboards:

- **Super Admin Dashboard**: Global oversight of all ISPs, onboarding, analytics, and transaction audit
- **ISP Dashboard**: Local ISP operations including customer management, analytics, and billing

## Architecture

### Roles

1. **`super_admin`**
   - Platform owner/operator
   - Can onboard new ISPs
   - View global analytics across all tenants
   - Suspend/activate ISPs
   - Register M-Pesa shortcodes with Daraja API
   - Access all transaction logs

2. **`isp_admin`**
   - ISP/Reseller manager
   - Associated with a specific tenant (ISP)
   - Manage their own customers and packages
   - View local analytics and transaction history
   - Cannot modify other ISPs' data

---

## Backend API Endpoints

### Authentication (`/api/auth`)

#### `POST /api/auth/login`
Login for admin users. Returns JWT token.

**Request:**
```json
{
  "username": "admin",
  "password": "password123"
}
```

**Response:**
```json
{
  "access_token": "eyJ...",
  "token_type": "bearer",
  "user": {
    "id": 1,
    "username": "admin",
    "email": "admin@example.com",
    "role": "super_admin",
    "tenant_id": null
  }
}
```

#### `GET /api/auth/me`
Get current authenticated user profile (requires Bearer token).

#### `POST /api/auth/register` (Super Admin only)
Register new admin users.

**Request:**
```json
{
  "username": "isp1_admin",
  "email": "admin@isp1.com",
  "password": "securepass",
  "role": "isp_admin",
  "tenant_id": 1
}
```

---

### Super Admin Endpoints (`/api/admin`)

All endpoints require `super_admin` role.

#### `GET /api/admin/analytics`
Global analytics across all ISPs.

**Response:**
```json
{
  "total_revenue": 150000.00,
  "active_subscribers": 345,
  "active_isps": 5,
  "failed_txns_24h": 3
}
```

#### `GET /api/admin/isps`
List all ISPs with statistics.

**Response:**
```json
[
  {
    "id": 1,
    "name": "Demo ISP",
    "mpesa_shortcode": "600123",
    "status": "active",
    "contact_email": "admin@demoisp.com",
    "created_at": "2025-10-30T10:00:00Z",
    "monthly_revenue": 45000.00,
    "total_customers": 120,
    "active_customers": 95
  }
]
```

#### `POST /api/admin/isps`
Onboard a new ISP.

**Request:**
```json
{
  "name": "New ISP Ltd",
  "mpesa_shortcode": "600456",
  "contact_email": "contact@newisp.com",
  "contact_phone": "+254712345678",
  "mikrotik_ip": "203.0.113.50",
  "mikrotik_api_user": "admin",
  "mikrotik_api_pass": "password",
  "access_model": "hotspot"
}
```

**Required Fields:**
- `name`: ISP business name
- `mpesa_shortcode`: Paybill/Till number (unique)
- `mikrotik_ip`: Public IP of MikroTik router
- `mikrotik_api_user`: API username
- `mikrotik_api_pass`: API password
- `contact_email`: Primary contact email

**Optional Fields:**
- `contact_phone`: Phone number
- `access_model`: `"hotspot"` | `"pppoe"` | `"both"` (default: `"hotspot"`)
- `mikrotik_port`: API port (default: `8728`)
- `mikrotik_use_ssl`: Boolean (default: `false`)

#### `POST /api/admin/isps/{tenant_id}/status`
Suspend or activate an ISP.

**Request:**
```json
{
  "status": "suspended"
}
```

#### `POST /api/admin/isps/{tenant_id}/register-mpesa`
Register ISP's M-Pesa shortcode with Daraja API. Uses Super Admin's Daraja credentials to set callback URLs pointing to this platform.

#### `GET /api/admin/transactions?limit=100&offset=0`
Audit log of all transactions across all ISPs.

---

### ISP Dashboard Endpoints (`/api/isp`)

All endpoints require `isp_admin` role and are automatically scoped to the user's tenant.

#### `GET /api/isp/analytics`
Local analytics for this ISP.

**Response:**
```json
{
  "monthly_revenue": 25000.00,
  "active_customers": 45,
  "total_customers": 60,
  "payment_success_rate": 94.5
}
```

#### `GET /api/isp/info`
Get ISP tenant information.

**Response:**
```json
{
  "id": 1,
  "name": "Demo ISP",
  "mpesa_shortcode": "600123",
  "contact_email": "admin@demoisp.com",
  "access_model": "hotspot",
  "status": "active",
  "created_at": "2025-10-30T10:00:00Z"
}
```

#### `GET /api/isp/customers?search=john`
List all customers for this ISP. Optional search filter.

#### `GET /api/isp/transactions?limit=100&offset=0`
Transaction history for this ISP.

---

## Frontend Dashboards

### Admin Login (`/admin-login.html`)

Entry point for all admin users. Authenticates via `/api/auth/login` and redirects based on role:
- `super_admin` → `/super-admin.html`
- `isp_admin` → `/isp-dashboard.html`

**Features:**
- JWT token storage in `localStorage`
- Auto-redirect if already logged in
- Error handling and display

### Super Admin Dashboard (`/super-admin.html`)

**Features:**
1. **Global KPI Cards**
   - Total Revenue (all ISPs)
   - Active Subscribers
   - Active ISPs
   - Failed Transactions (24h)

2. **ISP Management Table**
   - List all registered ISPs
   - Status badges (active/suspended)
   - Monthly revenue per ISP
   - Customer counts
   - Actions:
     - Register M-Pesa shortcode
     - Suspend/Activate ISP

3. **ISP Onboarding Modal**
   - Form with all required fields
   - Client-side validation
   - Success/error feedback

4. **Transaction Audit Log**
   - Recent transactions from all ISPs
   - Filterable and paginated

### ISP Dashboard (`/isp-dashboard.html`)

**Features:**
1. **Local KPI Cards**
   - Monthly Revenue (last 30 days)
   - Active Customers
   - Total Customers
   - Payment Success Rate

2. **Customer Management Tab**
   - Searchable customer table
   - Real-time search filter
   - Status indicators (Active/Expired)

3. **Packages Tab**
   - Link to existing package manager

4. **Transactions Tab**
   - Payment history
   - M-Pesa transaction details
   - MikroTik provisioning status

---

## Database Schema

### `tenants`
```sql
CREATE TABLE tenants (
    id SERIAL PRIMARY KEY,
    name TEXT NOT NULL,
    mpesa_shortcode TEXT UNIQUE NOT NULL,
    mikrotik_ip TEXT NOT NULL,
    mikrotik_api_user TEXT NOT NULL,
    mikrotik_api_pass TEXT NOT NULL,
    contact_email TEXT,
    contact_phone TEXT,
    access_model TEXT NOT NULL DEFAULT 'hotspot',
    mikrotik_port INTEGER NOT NULL DEFAULT 8728,
    mikrotik_use_ssl BOOLEAN NOT NULL DEFAULT FALSE,
    status TEXT NOT NULL DEFAULT 'active',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
```

### `admin_users`
```sql
CREATE TABLE admin_users (
    id SERIAL PRIMARY KEY,
    username TEXT UNIQUE NOT NULL,
    email TEXT UNIQUE NOT NULL,
    password_hash TEXT NOT NULL,
    role TEXT NOT NULL, -- 'super_admin' | 'isp_admin'
    tenant_id INTEGER REFERENCES tenants(id) ON DELETE CASCADE,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    last_login TIMESTAMPTZ
);
```

---

## Authentication Flow

1. **User Login**
   - User submits credentials via `/admin-login.html`
   - Backend validates credentials and returns JWT token
   - Token includes: `user_id`, `username`, `role`, `tenant_id`

2. **Token Storage**
   - Frontend stores token in `localStorage` as `admin_token`
   - Token expires after 24 hours (configurable)

3. **Authenticated Requests**
   - All admin API calls include `Authorization: Bearer <token>` header
   - Backend validates token and extracts user info
   - Role-based access control enforced at router level

4. **Tenant Isolation**
   - ISP admin users can only access their own tenant's data
   - `tenant_id` from JWT token used to filter all queries
   - Super admins have no `tenant_id` → access to all data

---

## Setup & Testing

### 1. Environment Configuration

Add to `.env`:

```env
# JWT Secret (REQUIRED)
SECRET_KEY=your-super-secret-key-change-in-production

# Daraja API (Super Admin credentials)
DARAJA_CONSUMER_KEY=your_consumer_key
DARAJA_CONSUMER_SECRET=your_consumer_secret
DARAJA_PASSKEY=your_passkey

# Public callback URL
PUBLIC_BASE_URL=https://yourdomain.com
```

### 2. Database Migration

Run the initialization script to create new tables:

```bash
python backend/app/db.py  # Or run backend to auto-init
```

### 3. Create Super Admin User

Use Python shell to create the first super admin:

```python
from app.db import create_admin_user
from app.routers.auth import hash_password

create_admin_user(
    username="superadmin",
    email="admin@yourplatform.com",
    password_hash=hash_password("changeme123"),
    role="super_admin",
    tenant_id=None
)
```

Or create a seed script:

```python
# backend/scripts/create_superadmin.py
from app.db import create_admin_user
from app.routers.auth import hash_password

user_id = create_admin_user(
    username="superadmin",
    email="admin@example.com",
    password_hash=hash_password("Admin@123"),
    role="super_admin",
    tenant_id=None
)
print(f"✅ Super Admin created with ID: {user_id}")
```

Run:
```bash
python backend/scripts/create_superadmin.py
```

### 4. Start Backend

```bash
cd backend
python start.py
```

Backend will be available at `http://localhost:8000`

### 5. Access Dashboards

1. Open `http://localhost:8000/admin-login.html`
2. Login with super admin credentials
3. You'll be redirected to `/super-admin.html`

### 6. Onboard First ISP

From Super Admin dashboard:
1. Click "Onboard New ISP"
2. Fill in all required fields:
   - ISP Name: "Test ISP"
   - ShortCode: "600999"
   - Contact Email: "test@isp.com"
   - MikroTik IP, User, Pass
3. Submit form
4. Click "Register M-Pesa" to register shortcode with Daraja

### 7. Create ISP Admin User

From Super Admin account, call API or create via script:

```python
from app.db import create_admin_user
from app.routers.auth import hash_password

create_admin_user(
    username="isp1admin",
    email="admin@testisp.com",
    password_hash=hash_password("ISP@123"),
    role="isp_admin",
    tenant_id=1  # ID from step 6
)
```

### 8. Test ISP Dashboard

1. Logout from super admin
2. Login as `isp1admin`
3. You'll be redirected to `/isp-dashboard.html`
4. Verify you can only see data for your ISP

---

## API Testing Examples

### Login as Super Admin
```bash
curl -X POST http://localhost:8000/api/auth/login \
  -H "Content-Type: application/json" \
  -d '{"username": "superadmin", "password": "Admin@123"}'
```

### Get Global Analytics
```bash
curl -X GET http://localhost:8000/api/admin/analytics \
  -H "Authorization: Bearer <token>"
```

### Onboard New ISP
```bash
curl -X POST http://localhost:8000/api/admin/isps \
  -H "Authorization: Bearer <token>" \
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

### ISP: Get Local Analytics
```bash
curl -X GET http://localhost:8000/api/isp/analytics \
  -H "Authorization: Bearer <isp_token>"
```

---

## Security Considerations

1. **JWT Secret**: Must be a strong, random value in production
2. **Password Hashing**: Uses bcrypt with salt
3. **Token Expiration**: Default 24 hours, configurable
4. **CORS**: Configure `allow_origins` in production (currently set to `*`)
5. **HTTPS**: Always use HTTPS in production
6. **Daraja Credentials**: Only Super Admin has access
7. **Tenant Isolation**: ISP admins cannot query other tenants' data
8. **Database Credentials**: Stored encrypted (MikroTik API passwords in plain text - consider encryption in production)

---

## Dependencies

New Python packages required:

```bash
pip install pyjwt bcrypt
```

Update `requirements.txt`:
```
pyjwt
bcrypt
```

---

## Production Checklist

- [ ] Change `SECRET_KEY` to a strong random value
- [ ] Configure CORS to allow only your frontend domain
- [ ] Use HTTPS for all connections
- [ ] Set up database connection pooling
- [ ] Enable rate limiting on auth endpoints
- [ ] Implement password reset functionality
- [ ] Add account lockout after failed login attempts
- [ ] Set up logging and monitoring
- [ ] Encrypt sensitive credentials in database
- [ ] Regular security audits
- [ ] Backup strategy for admin_users table

---

## Next Steps

1. **Enhanced Analytics**
   - Revenue charts (daily/monthly trends)
   - Customer acquisition graphs
   - Package popularity metrics

2. **Advanced Features**
   - ISP admin user management
   - Bulk customer import
   - Custom reporting
   - Email notifications
   - SMS integration

3. **Mobile App**
   - React Native app for ISP admins
   - Push notifications for payments

4. **White-labeling**
   - Custom branding per ISP
   - Customizable captive portal themes
