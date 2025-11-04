# M-Pesa Integration Guide

Complete guide for integrating Safaricom M-Pesa payments into your MikroTik Hotspot SaaS.

## Overview

This application supports **two M-Pesa payment methods**:

1. **STK Push (Lipa Na M-Pesa Online)** - Recommended ✅
   - Sends payment prompt to customer's phone
   - Better user experience
   - Immediate feedback

2. **C2B (Customer to Business)** - Legacy support
   - Customer manually sends payment
   - Requires customer to know paybill and account number
   - Used as fallback

## Getting Started

### 1. Get Daraja API Credentials

**Sandbox (Testing)**:
1. Visit https://developer.safaricom.co.ke
2. Sign up for an account
3. Create a new app
4. Note down:
   - Consumer Key
   - Consumer Secret
   - Test credentials (shortcode, passkey)

**Production**:
1. Contact Safaricom business support
2. Apply for M-Pesa API access
3. Get production credentials:
   - Paybill/Till number
   - Consumer Key
   - Consumer Secret
   - Passkey

### 2. Configure Environment Variables

Update `.env` file:

```env
# Daraja API Credentials
MPESA_CONSUMER_KEY=your_consumer_key_here
MPESA_CONSUMER_SECRET=your_consumer_secret_here
MPESA_PASSKEY=your_passkey_here

# Public callback URL (must be HTTPS)
PUBLIC_BASE_URL=https://yourdomain.com

# Or use explicit callback URL
MPESA_CALLBACK_URL=https://yourdomain.com/api/mpesa/stk-callback

# M-Pesa IP Allowlist (production)
MPESA_CALLBACK_ALLOWLIST=196.201.214.0/24,196.201.215.0/24
```

### 3. Setup Callback URL

**For Local Development** (using ngrok):
```powershell
# Start ngrok
ngrok http 8000

# Copy the HTTPS URL
# Example: https://abc123.ngrok.io

# Update .env
PUBLIC_BASE_URL=https://abc123.ngrok.io

# Restart backend
cd backend
python start.py
```

**For Production**:
- Use your actual domain with HTTPS
- Ensure SSL certificate is valid
- Configure firewall to allow Safaricom IPs

## STK Push Flow

### User Journey

1. **Customer selects package** on captive portal
2. **Enters phone number** (254XXXXXXXXX format)
3. **Clicks "Pay with M-Pesa"**
4. **Backend initiates STK Push** → Sends request to Daraja API
5. **Customer receives prompt** on their phone
6. **Customer enters PIN** to complete payment
7. **Daraja sends callback** to your server
8. **Backend provisions access** on MikroTik router
9. **Customer gets success message** and internet access

### API Endpoints

#### Initiate STK Push

```http
POST /api/mpesa/stk-push
Content-Type: application/json

{
  "tenant_id": 1,
  "phone_number": "254712345678",
  "amount": 100,
  "account_reference": "username",
  "transaction_desc": "Daily WiFi Package"
}
```

**Response (Success)**:
```json
{
  "success": true,
  "message": "STK Push sent. Please check your phone to complete payment.",
  "checkout_request_id": "ws_CO_12345678",
  "merchant_request_id": "12345-67890-1",
  "response_code": "0",
  "response_description": "Success. Request accepted for processing",
  "customer_message": "Success. Request accepted for processing"
}
```

**Response (Error)**:
```json
{
  "error": "Failed to initiate payment: Invalid phone number",
  "details": {},
  "type": "HTTPException"
}
```

#### STK Callback (Automated)

```http
POST /api/mpesa/stk-callback
Content-Type: application/json

{
  "Body": {
    "stkCallback": {
      "MerchantRequestID": "12345-67890-1",
      "CheckoutRequestID": "ws_CO_12345678",
      "ResultCode": 0,
      "ResultDesc": "The service request is processed successfully.",
      "CallbackMetadata": {
        "Item": [
          {"Name": "Amount", "Value": 100},
          {"Name": "MpesaReceiptNumber", "Value": "QHK12345"},
          {"Name": "PhoneNumber", "Value": 254712345678}
        ]
      }
    }
  }
}
```

#### Query Payment Status

```http
GET /api/mpesa/stk-status/ws_CO_12345678?tenant_id=1
```

**Response**:
```json
{
  "ResponseCode": "0",
  "ResponseDescription": "The service request has been accepted successfully",
  "MerchantRequestID": "12345-67890-1",
  "CheckoutRequestID": "ws_CO_12345678",
  "ResultCode": "0",
  "ResultDesc": "The service request is processed successfully."
}
```

## Frontend Integration

### Example: Captive Portal Payment

```javascript
// Initiate STK Push
async function initiatePayment(userData, selectedPackage, tenantId) {
    try {
        // Call STK Push API
        const response = await fetch('http://yourserver/api/mpesa/stk-push', {
            method: 'POST',
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({
                tenant_id: tenantId,
                phone_number: userData.phone,
                amount: selectedPackage.price,
                account_reference: userData.username,
                transaction_desc: selectedPackage.name
            })
        });
        
        const result = await response.json();
        
        if (!result.success) {
            throw new Error(result.message);
        }
        
        alert('Payment prompt sent! Check your phone.');
        
        // Poll for completion
        pollPaymentStatus(userData.username, tenantId);
        
    } catch (error) {
        alert('Payment failed: ' + error.message);
    }
}

// Poll transaction status
async function pollPaymentStatus(username, tenantId) {
    const maxAttempts = 30;
    let attempts = 0;
    
    const interval = setInterval(async () => {
        attempts++;
        
        try {
            const response = await fetch(
                `http://yourserver/api/tenants/${tenantId}/transactions?username=${username}&limit=1`
            );
            const transactions = await response.json();
            
            if (transactions.length > 0) {
                const latest = transactions[0];
                
                if (latest.status === 'processed' || latest.status === 'completed') {
                    clearInterval(interval);
                    alert('Payment successful! You now have internet access.');
                    // Redirect or show success page
                } else if (latest.status === 'failed') {
                    clearInterval(interval);
                    alert('Payment failed. Please try again.');
                }
            }
            
            if (attempts >= maxAttempts) {
                clearInterval(interval);
                alert('Payment verification timed out.');
            }
        } catch (error) {
            console.error('Status check failed:', error);
        }
    }, 2000); // Check every 2 seconds
}
```

## C2B Integration (Legacy/Fallback)

### Register C2B URLs

```http
POST /api/tenants/1/register-mpesa
```

This registers:
- Validation URL: `{PUBLIC_BASE_URL}/api/mpesa/c2b/validate`
- Confirmation URL: `{PUBLIC_BASE_URL}/api/mpesa/c2b/confirm`

### C2B Validation Endpoint

```http
POST /api/mpesa/c2b/validate
Content-Type: application/json

{
  "ShortCode": "600123",
  "BillRefNumber": "username",
  "Amount": 100
}
```

**Response (Accept)**:
```json
{
  "ResultCode": 0,
  "ResultDesc": "Accepted"
}
```

**Response (Reject)**:
```json
{
  "ResultCode": 1,
  "ResultDesc": "Rejected"
}
```

### C2B Confirmation Endpoint

```http
POST /api/mpesa/c2b/confirm
Content-Type: application/json

{
  "ShortCode": "600123",
  "BillRefNumber": "username",
  "TransID": "QHK12345",
  "TransTime": "20250130193000",
  "MSISDN": "254712345678",
  "Amount": 100
}
```

## Testing

### Sandbox Testing

**STK Push Test**:
```bash
curl -X POST http://localhost:8000/api/mpesa/stk-push \
  -H "Content-Type: application/json" \
  -d '{
    "tenant_id": 1,
    "phone_number": "254708374149",
    "amount": 1,
    "account_reference": "testuser",
    "transaction_desc": "Test Payment"
  }'
```

**Sandbox Test Credentials** (Safaricom):
- Phone: 254708374149
- Amount: 1 (use 1 KES for testing)
- Shortcode: 174379 (sandbox paybill)
- Passkey: (provided by Safaricom)

### Simulate C2B Payment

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

## Transaction Flow & Database

### Transaction States

1. **pending** - STK Push sent, waiting for user to enter PIN
2. **completed** - User entered PIN, payment successful (from STK callback)
3. **processed** - Payment confirmed and MikroTik access provisioned
4. **failed** - User cancelled or payment failed
5. **customer_not_found** - Username doesn't exist
6. **package_not_found** - No package matches payment amount

### Database Schema

```sql
CREATE TABLE mpesa_transactions (
    id SERIAL PRIMARY KEY,
    tenant_id INTEGER REFERENCES tenants(id),
    customer_id INTEGER REFERENCES customers(id),
    trans_id TEXT NOT NULL,           -- M-Pesa receipt or CheckoutRequestID
    trans_time TEXT NOT NULL,
    amount NUMERIC(12,2) NOT NULL,
    msisdn TEXT NOT NULL,
    status TEXT NOT NULL,
    mikrotik_update_status TEXT,
    raw_payload JSONB NOT NULL,
    created_at TIMESTAMPTZ DEFAULT NOW()
);
```

## Error Handling

### Common Errors

**Invalid Phone Number**:
```json
{
  "error": "Validation failed",
  "details": [
    {
      "field": "phone_number",
      "message": "String should match pattern '^254[0-9]{9}$'",
      "type": "string_pattern_mismatch"
    }
  ]
}
```

**Customer Not Found**:
```json
{
  "error": "Customer not found: testuser",
  "details": {"username": "testuser"},
  "type": "CustomerNotFoundError"
}
```

**Package Not Found**:
```json
{
  "error": "No package found for amount: KES 100",
  "details": {},
  "type": "HTTPException"
}
```

**Daraja API Error**:
```json
{
  "error": "Daraja API error during STK Push: Invalid access token",
  "details": {"operation": "STK Push", "error": "..."},
  "type": "DarajaAPIError"
}
```

## Production Checklist

- [ ] **Get production Daraja credentials**
- [ ] **Update MPESA_* environment variables**
- [ ] **Change DARAJA_BASE_URL** to `https://api.safaricom.co.ke` in `backend/app/services/daraja.py`
- [ ] **Setup HTTPS domain** with valid SSL certificate
- [ ] **Configure PUBLIC_BASE_URL** to your production domain
- [ ] **Add M-Pesa IP allowlist** in `MPESA_CALLBACK_ALLOWLIST`
- [ ] **Test STK Push** with real phone numbers
- [ ] **Register C2B URLs** via API
- [ ] **Monitor logs** for payment callbacks
- [ ] **Setup alerting** for failed transactions
- [ ] **Implement reconciliation** to match M-Pesa statements

## Monitoring & Logs

### Key Logs to Monitor

```bash
# STK Push initiated
INFO: STK Push initiated: CheckoutRequestID=ws_CO_123, phone=254..., amount=100

# STK Callback received
INFO: STK Callback received: {...}

# Payment successful
INFO: Payment successful: QHK12345, Amount: 100

# MikroTik provisioning
INFO: Transaction processed: QHK12345, MikroTik status: ok

# Failures
ERROR: STK Push failed: Invalid credentials
WARNING: Payment failed: User cancelled request
ERROR: MikroTik provisioning failed: Connection timeout
```

### Analytics Dashboard

View transaction statistics:
- Total revenue
- Success rate
- Failed payments
- Pending payments
- Average transaction value

Access: `http://yourserver/admin-dashboard.html`

## Security Best Practices

1. **Always use HTTPS** for callbacks
2. **Validate callback IPs** - Only accept from Safaricom IPs
3. **Check transaction IDs** - Prevent duplicate processing
4. **Timeout old pending transactions** - Auto-fail after 5 minutes
5. **Log everything** - Keep audit trail of all transactions
6. **Never log PINs** - STK Push doesn't expose PINs anyway
7. **Rate limit endpoints** - Prevent abuse
8. **Encrypt sensitive data** - Use environment variables for secrets

## Troubleshooting

### STK Push Not Received

**Possible causes**:
1. Phone number format incorrect (must be 254XXXXXXXXX)
2. Network issues on customer's device
3. M-Pesa service downtime
4. Invalid Daraja credentials

**Solution**: Use status query endpoint to check payment state

### Callback Not Received

**Possible causes**:
1. Callback URL not HTTPS
2. SSL certificate invalid
3. Firewall blocking Safaricom IPs
4. Callback URL not registered

**Solution**: 
- Check logs for incoming requests
- Verify PUBLIC_BASE_URL is correct
- Test callback URL manually

### MikroTik Provisioning Failed

**Possible causes**:
1. Router offline
2. Invalid API credentials
3. Profile doesn't exist in MikroTik

**Solution**: Check `mikrotik_update_status` in transaction record

## Support Resources

- **Daraja API Docs**: https://developer.safaricom.co.ke/docs
- **M-Pesa Business**: 0722 000 000
- **Test Credentials**: https://developer.safaricom.co.ke/test_credentials
- **API Status**: https://developer.safaricom.co.ke/api-status

## Next Steps

1. Test STK Push in sandbox environment
2. Integrate into your captive portal
3. Test with real MikroTik router
4. Apply for production credentials
5. Deploy to production with HTTPS
6. Monitor transactions and optimize flow
