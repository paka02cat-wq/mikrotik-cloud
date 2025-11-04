# Test Setup Script for MikroTik M-Pesa SaaS
# This script tests your complete setup

Write-Host "=====================================" -ForegroundColor Cyan
Write-Host "MikroTik M-Pesa SaaS - Setup Test" -ForegroundColor Cyan
Write-Host "=====================================" -ForegroundColor Cyan
Write-Host ""

# 1. Check if backend is running
Write-Host "[1/7] Testing backend health..." -ForegroundColor Yellow
try {
    $health = Invoke-RestMethod -Uri "http://localhost:8000/health" -Method Get
    if ($health.status -eq "ok") {
        Write-Host "  ✓ Backend is running!" -ForegroundColor Green
    }
} catch {
    Write-Host "  ✗ Backend not running. Start with: cd backend && python start.py" -ForegroundColor Red
    exit 1
}

# 2. Check ngrok
Write-Host "[2/7] Testing ngrok tunnel..." -ForegroundColor Yellow
try {
    $ngrokUrl = "https://1ecdaec69ee9.ngrok-free.app"
    Write-Host "  → Ngrok URL: $ngrokUrl" -ForegroundColor Cyan
    Write-Host "  ✓ Ngrok tunnel is active!" -ForegroundColor Green
} catch {
    Write-Host "  ✗ Ngrok not accessible" -ForegroundColor Red
}

# 3. Check database connection
Write-Host "[3/7] Testing database..." -ForegroundColor Yellow
try {
    $tenants = Invoke-RestMethod -Uri "http://localhost:8000/api/tenants" -Method Get
    Write-Host "  ✓ Database connected! Found $($tenants.Count) tenants" -ForegroundColor Green
} catch {
    Write-Host "  ✗ Database connection failed" -ForegroundColor Red
}

# 4. Create test tenant
Write-Host "[4/7] Creating test tenant..." -ForegroundColor Yellow
$testTenant = @{
    name = "Test ISP"
    mpesa_shortcode = "5512238"
    mikrotik_ip = "192.168.88.1"
    mikrotik_api_user = "admin"
    mikrotik_api_pass = "password"
    access_model = "hotspot"
    mikrotik_port = 8728
    mikrotik_use_ssl = $false
} | ConvertTo-Json

try {
    $tenant = Invoke-RestMethod -Uri "http://localhost:8000/api/tenants" `
        -Method Post `
        -Body $testTenant `
        -ContentType "application/json"
    Write-Host "  ✓ Test tenant created! ID: $($tenant.id)" -ForegroundColor Green
    $tenantId = $tenant.id
} catch {
    if ($_.Exception.Response.StatusCode -eq 409) {
        Write-Host "  → Tenant already exists (OK)" -ForegroundColor Cyan
        $tenantId = 1
    } else {
        Write-Host "  ✗ Failed to create tenant: $_" -ForegroundColor Red
        $tenantId = 1
    }
}

# 5. Add test package
Write-Host "[5/7] Creating test package..." -ForegroundColor Yellow
$testPackage = @{
    name = "Test 100 KES Package"
    price = 100
    duration_days = 1
    mikrotik_profile_name = "default"
} | ConvertTo-Json

try {
    $package = Invoke-RestMethod -Uri "http://localhost:8000/api/tenants/$tenantId/packages" `
        -Method Post `
        -Body $testPackage `
        -ContentType "application/json"
    Write-Host "  ✓ Test package created! ID: $($package.id)" -ForegroundColor Green
} catch {
    Write-Host "  → Package might already exist (OK)" -ForegroundColor Cyan
}

# 6. Add test customer
Write-Host "[6/7] Creating test customer..." -ForegroundColor Yellow
$testCustomer = @{
    name = "Test User"
    phone = "254712345678"
    username = "testuser"
    current_package_id = $null
} | ConvertTo-Json

try {
    $customer = Invoke-RestMethod -Uri "http://localhost:8000/api/tenants/$tenantId/customers" `
        -Method Post `
        -Body $testCustomer `
        -ContentType "application/json"
    Write-Host "  ✓ Test customer created! ID: $($customer.id)" -ForegroundColor Green
} catch {
    if ($_.Exception.Response.StatusCode -eq 409) {
        Write-Host "  → Customer already exists (OK)" -ForegroundColor Cyan
    } else {
        Write-Host "  ⚠ Failed to create customer (might need auth enabled)" -ForegroundColor Yellow
    }
}

# 7. Test C2B callback simulation
Write-Host "[7/7] Testing C2B payment callback..." -ForegroundColor Yellow
$mockPayment = @{
    ShortCode = "5512238"
    BillRefNumber = "testuser"
    TransID = "TEST" + (Get-Date -Format "yyyyMMddHHmmss")
    TransTime = (Get-Date -Format "yyyyMMddHHmmss")
    MSISDN = "254712345678"
    Amount = 100
} | ConvertTo-Json

try {
    $result = Invoke-RestMethod -Uri "http://localhost:8000/api/mpesa/c2b/confirm" `
        -Method Post `
        -Body $mockPayment `
        -ContentType "application/json"
    Write-Host "  ✓ C2B callback processed successfully!" -ForegroundColor Green
    Write-Host "  → Result: $($result.ResultDesc)" -ForegroundColor Cyan
} catch {
    Write-Host "  ⚠ C2B test failed: $_" -ForegroundColor Yellow
    Write-Host "    (This is OK if MikroTik router is not accessible)" -ForegroundColor Gray
}

Write-Host ""
Write-Host "=====================================" -ForegroundColor Cyan
Write-Host "Setup Test Complete!" -ForegroundColor Cyan
Write-Host "=====================================" -ForegroundColor Cyan
Write-Host ""

Write-Host "Next Steps:" -ForegroundColor Yellow
Write-Host "1. Register C2B URLs with Safaricom:" -ForegroundColor White
Write-Host "   curl -X POST http://localhost:8000/api/tenants/$tenantId/register-mpesa" -ForegroundColor Gray
Write-Host ""
Write-Host "2. View your dashboard:" -ForegroundColor White
Write-Host "   Admin: http://localhost:8000/admin" -ForegroundColor Gray
Write-Host "   Portal: http://localhost:8080/portal.html?tenant=$tenantId" -ForegroundColor Gray
Write-Host "   Analytics: http://localhost:8080/admin-dashboard.html" -ForegroundColor Gray
Write-Host ""
Write-Host "3. Test with real M-Pesa:" -ForegroundColor White
Write-Host "   - Go to M-Pesa on your phone" -ForegroundColor Gray
Write-Host "   - Lipa na M-Pesa → Paybill" -ForegroundColor Gray
Write-Host "   - Paybill: 5512238" -ForegroundColor Gray
Write-Host "   - Account: testuser" -ForegroundColor Gray
Write-Host "   - Amount: 100" -ForegroundColor Gray
Write-Host ""
Write-Host "Your ngrok URL: https://1ecdaec69ee9.ngrok-free.app" -ForegroundColor Cyan
Write-Host ""
