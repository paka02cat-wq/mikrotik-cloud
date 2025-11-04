# Centralized C2B Implementation Guide

## Overview

Your platform uses a **centralized C2B (Customer-to-Business)** model, which is perfect for a multi-ISP SaaS platform.

### Key Benefits

✅ **One Set of API Keys** - Use your central Daraja credentials  
✅ **ISP Only Needs Paybill/Till** - No technical setup for ISPs  
✅ **Automatic Payment Routing** - ShortCode identifies the ISP  
✅ **Central Control** - Manage all ISPs from one dashboard  
✅ **Easy Onboarding** - Just Paybill + MikroTik details  

## Your Credentials

```env
Consumer Key: A9QGd46yfsnrgM027yIGE0UDiUroPZdHr8CiTRs8NGTFaXH8
Consumer Secret: IFZQQkXptDOUkGx6wZGEeiLADggUy39NUJzEPzhU1EytUBg5JmA3oR3OGvRC6wsb
Passkey: 22d216ef018698320b41daf10b735852007d872e539b1bddd061528b922b8c4f
Test Shortcode: 5512238
```

These are **your central credentials** - you'll use them to register all your ISP tenants' Paybill/Till numbers.

## How It Works

### Payment Flow

```
1. Customer wants internet at "ABC ISP"
   ↓
2. Customer goes to M-Pesa → Lipa na M-Pesa → Paybill
   ↓
3. Enters ABC ISP's Paybill: 600123
   ↓
4. Account Number: their_username
   ↓
5. Amount: 500 (matches package price)
   ↓
6. Safaricom sends callback to YOUR central server
   ↓
7. Your server:
   - Identifies ISP via ShortCode (600123)
   - Identifies customer via BillRefNumber (their_username)
   - Identifies package via Amount (500)
   - Connects to ABC ISP's MikroTik
   - Activates the user
```

### What Each Party Provides

| Party | Provides | Example |
|-------|----------|---------|
| **You (Platform)** | Central Daraja credentials | Keys above |
| **You (Platform)** | Central callback URL | https://yourapp.com/api/mpesa/c2b/confirm |
| **ISP Tenant** | Paybill/Till Number | 600123 |
| **ISP Tenant** | MikroTik IP & API credentials | 192.168.88.1, admin, pass |
| **End Customer** | Username (as Account Number) | john_doe |
| **End Customer** | Payment via M-Pesa | 500 KES |

## Implementation

### Current Status

Your system **already supports this perfectly**! The existing C2B endpoints are designed for exactly this use case:

✅ `POST /api/mpesa/c2b/validate` - Pre-validates payment  
✅ `POST /api/mpesa/c2b/confirm` - Processes payment & provisions access  
✅ `POST /api/tenants/{id}/register-mpesa` - Registers ISP's shortcode  

### Database Structure (Already Built)

```sql
-- Your tenants table already has everything needed:
CREATE TABLE tenants (
    id SERIAL PRIMARY KEY,
    name TEXT NOT NULL,
    mpesa_shortcode TEXT UNIQUE NOT NULL,  -- ISP's Paybill/Till
    mikrotik_ip TEXT NOT NULL,
    mikrotik_api_user TEXT NOT NULL,
    mikrotik_api_pass TEXT NOT NULL,
    access_model TEXT NOT NULL DEFAULT 'hotspot'
);

-- Packages per tenant
CREATE TABLE tenant_packages (
    id SERIAL PRIMARY KEY,
    tenant_id INTEGER REFERENCES tenants(id),
    name TEXT NOT NULL,
    price NUMERIC(12,2) NOT NULL,         -- Maps to M-Pesa Amount
    duration_days INTEGER NOT NULL,
    mikrotik_profile_name TEXT NOT NULL
);

-- Customers per tenant
CREATE TABLE customers (
    id SERIAL PRIMARY KEY,
    tenant_id INTEGER REFERENCES tenants(id),
    name TEXT NOT NULL,
    phone TEXT NOT NULL,
    username TEXT NOT NULL,               -- Used as BillRefNumber
    current_package_id INTEGER REFERENCES tenant_packages(id),
    service_expiry_date TIMESTAMP
);
```

### C2B Callback Processing (Already Implemented!)

Your existing code at `backend/app/routers/mpesa.py` already does this:

```python
# 1. Receive callback from Safaricom
@router.post("/c2b/confirm")
async def c2b_confirm(payload: dict):
    shortcode = payload.get("ShortCode")         # → ISP's Paybill
    bill_ref = payload.get("BillRefNumber")      # → Customer username
    amount = payload.get("Amount")               # → Package price
    
    # 2. Identify ISP
    tenant = get_tenant_by_shortcode(shortcode)
    
    # 3. Identify customer
    customer = get_customer_by_username_and_tenant(bill_ref, tenant["id"])
    
    # 4. Identify package
    package = get_package_by_price_and_tenant(amount, tenant["id"])
    
    # 5. Provision on MikroTik
    with MikroTikService(
        host=tenant["mikrotik_ip"],
        username=tenant["mikrotik_api_user"],
        password=tenant["mikrotik_api_pass"]
    ) as mt:
        mt.set_hotspot_user_profile(customer["username"], package["profile"])
        mt.set_hotspot_user_limit_uptime(customer["username"], package["duration"])
```

## Onboarding New ISPs

### Step 1: ISP Provides Details

When onboarding a new ISP, collect:
1. **M-Pesa Paybill or Till Number** (e.g., 600123)
2. **MikroTik Router IP** (e.g., 192.168.88.1)
3. **MikroTik API Username** (e.g., admin)
4. **MikroTik API Password**
5. **Access Model** (hotspot, pppoe, or both)

### Step 2: Add to Your System

**Via Admin Panel:**
1. Go to http://localhost:8000/admin
2. Click "Add New Tenant"
3. Fill in details:
   - Name: "ABC ISP"
   - M-Pesa Shortcode: `600123`
   - MikroTik IP: `192.168.88.1`
   - MikroTik User: `admin`
   - MikroTik Pass: `password`
   - Access Model: `both`

**Via API:**
```bash
curl -X POST http://localhost:8000/api/tenants \
  -H "Content-Type: application/json" \
  -d '{
    "name": "ABC ISP",
    "mpesa_shortcode": "600123",
    "mikrotik_ip": "192.168.88.1",
    "mikrotik_api_user": "admin",
    "mikrotik_api_pass": "password",
    "access_model": "both"
  }'
```

### Step 3: Register C2B URLs with Safaricom

**Using your central credentials**, register the ISP's Paybill/Till:

```bash
curl -X POST http://localhost:8000/api/tenants/1/register-mpesa
```

This sends a request to Safaricom to register:
- **Validation URL**: `https://yourapp.com/api/mpesa/c2b/validate`
- **Confirmation URL**: `https://yourapp.com/api/mpesa/c2b/confirm`

For the ISP's Paybill number (600123).

**Important:** You need HTTPS (use ngrok for testing):
```powershell
ngrok http 8000
# Update PUBLIC_BASE_URL in .env with the ngrok URL
```

### Step 4: Add Packages

Define the ISP's pricing packages:

```bash
curl -X POST http://localhost:8000/api/tenants/1/packages \
  -H "Content-Type: application/json" \
  -d '{
    "name": "Daily 10Mbps",
    "price": 100,
    "duration_days": 1,
    "mikrotik_profile_name": "10M_Profile"
  }'
```

### Step 5: Add Customers (Pre-registration)

```bash
curl -X POST http://localhost:8000/api/tenants/1/customers \
  -H "Content-Type: application/json" \
  -d '{
    "name": "John Doe",
    "phone": "254712345678",
    "username": "john_doe",
    "current_package_id": null
  }'
```

## Customer Payment Process

### Method 1: Customer Pays via M-Pesa Menu

1. **Customer goes to phone**:
   - M-Pesa Menu → Lipa na M-Pesa → Paybill
   - Enter Paybill: `600123` (ISP's number)
   - Account Number: `john_doe` (their username)
   - Amount: `100` (matches package price)
   - Enter PIN

2. **Safaricom sends callback to your server**

3. **Your system automatically**:
   - Validates payment
   - Provisions MikroTik access
   - Customer gets internet

### Method 2: Customer Uses Your Portal (Optional)

You can still offer STK Push for convenience:

1. Customer visits portal
2. Enters username + phone
3. Selects package
4. Clicks "Pay"
5. STK Push prompt on phone
6. Enters PIN

**Note:** For STK Push, you'd use your **central credentials** to initiate the push, but the money still goes to the ISP's Paybill.

## Testing

### Test C2B Callback Locally

```bash
# Simulate Safaricom callback
curl -X POST http://localhost:8000/api/mpesa/c2b/confirm \
  -H "Content-Type: application/json" \
  -d '{
    "ShortCode": "600123",
    "BillRefNumber": "john_doe",
    "TransID": "QHK12345",
    "TransTime": "20250130193000",
    "MSISDN": "254712345678",
    "Amount": 100
  }'
```

**Expected Behavior:**
1. System finds tenant with shortcode 600123
2. Finds customer john_doe under that tenant
3. Finds package with price 100
4. Connects to that tenant's MikroTik
5. Activates user john_doe with the package profile

### Test with Real M-Pesa (Sandbox)

1. **Setup ngrok:**
   ```powershell
   ngrok http 8000
   ```

2. **Update .env:**
   ```env
   PUBLIC_BASE_URL=https://abc123.ngrok.io
   ```

3. **Register C2B URL:**
   ```bash
   curl -X POST http://localhost:8000/api/tenants/1/register-mpesa
   ```

4. **Make payment from Safaricom simulator** or test phone

## Advantages of Your C2B Model

### For You (Platform Owner)
✅ **Single API Integration** - One set of credentials  
✅ **Central Control** - All payments route to you  
✅ **Easy Scaling** - Add ISPs without technical setup  
✅ **Commission-Ready** - You control the payment flow  
✅ **Unified Dashboard** - See all transactions  

### For ISP Tenants
✅ **No Technical Setup** - Just provide Paybill  
✅ **No API Keys Needed** - You handle Daraja integration  
✅ **Instant Onboarding** - 5-minute setup  
✅ **White-Label** - Customers pay their Paybill  
✅ **Automated** - No manual activation needed  

### For End Customers
✅ **Familiar Process** - Standard M-Pesa Paybill payment  
✅ **Instant Activation** - Automatic MikroTik provisioning  
✅ **Reliable** - Central system handles everything  

## Production Deployment

### 1. Change to Production API

In `backend/app/services/daraja.py`, change:
```python
DARAJA_BASE_URL = "https://api.safaricom.co.ke"  # Production
```

### 2. Setup HTTPS Domain

Your callback URL **must be HTTPS** in production:
```env
PUBLIC_BASE_URL=https://billing.yourcompany.com
```

### 3. IP Allowlist (Recommended)

Add Safaricom's IP ranges:
```env
MPESA_CALLBACK_ALLOWLIST=196.201.214.0/24,196.201.215.0/24
```

### 4. Register All ISP Paybills

For each tenant, call:
```bash
POST /api/tenants/{tenant_id}/register-mpesa
```

This registers their Paybill with your central callback URL.

## Monitoring & Reports

### Transaction Dashboard

Access: http://localhost:8080/admin-dashboard.html

View:
- Total revenue across all ISPs
- Per-ISP revenue breakdown
- Transaction success rates
- Failed payment reasons

### Transaction API

```bash
# All transactions for an ISP
GET /api/tenants/1/transactions

# Filter by status
GET /api/tenants/1/transactions?status=processed

# Filter by customer
GET /api/tenants/1/transactions?username=john_doe
```

## Troubleshooting

### Payment Not Processing

**Check:**
1. Is shortcode registered? `POST /api/tenants/{id}/register-mpesa`
2. Does customer exist in database?
3. Does package with that price exist?
4. Is MikroTik accessible?

**View logs:**
```bash
# Backend console shows:
INFO: c2b_processed: tenant_id=1, username=john_doe, amount=100
INFO: MikroTik status: ok
```

### Callback Not Received

**Check:**
1. PUBLIC_BASE_URL is HTTPS
2. ngrok is running (for testing)
3. C2B URLs are registered with Safaricom
4. Backend is running

**Test manually:**
```bash
curl -X POST http://localhost:8000/api/mpesa/c2b/confirm \
  -H "Content-Type: application/json" \
  -d '{"ShortCode":"600123","BillRefNumber":"john_doe","Amount":100,...}'
```

## Next Steps

1. ✅ **Credentials are set** - Your .env is updated
2. **Start services** - Run Docker + Backend
3. **Add test tenant** - Use shortcode 5512238 for testing
4. **Setup ngrok** - Get HTTPS URL for callbacks
5. **Register C2B** - Call register-mpesa endpoint
6. **Test payment** - Use Safaricom test credentials
7. **Deploy production** - Use real domain with HTTPS

## Support

Your system is **already built for centralized C2B**! Everything is ready to use.

For questions:
- **Implementation**: Review `backend/app/routers/mpesa.py`
- **API Docs**: http://localhost:8000/docs
- **Daraja Support**: https://developer.safaricom.co.ke
