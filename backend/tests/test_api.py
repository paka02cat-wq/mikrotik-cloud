import app.routers.tenants as tenants_router
import app.routers.packages as packages_router
import app.routers.customers as customers_router
import app.routers.mpesa as mpesa_router

# ------------------------
# Tenants
# ------------------------

def test_create_tenant(client, monkeypatch):
    calls = {}
    monkeypatch.setattr(tenants_router, "create_tenant", lambda **kw: 123)
    payload = {
        "name": "ISP A",
        "mpesa_shortcode": "600123",
        "mikrotik_ip": "203.0.113.10",
        "mikrotik_api_user": "apiuser",
        "mikrotik_api_pass": "apipass",
        "access_model": "both",
    }
    r = client.post("/api/tenants", json=payload)
    assert r.status_code == 200
    assert r.json() == {"id": 123}


def test_test_connection_ok(client, monkeypatch):
    # Tenant exists
    monkeypatch.setattr(tenants_router, "get_tenant_by_id", lambda tid: {
        "id": tid,
        "mikrotik_ip": "203.0.113.10",
        "mikrotik_api_user": "api",
        "mikrotik_api_pass": "pass",
    })

    class FakeMT:
        def __enter__(self):
            class API:
                def get_resource(self, path):
                    class R:
                        def get(self_inner):
                            return [{"name": "MikroTik-1"}]
                    return R()
            self.api = API()
            return self
        def __exit__(self, *a):
            return False
    monkeypatch.setattr(tenants_router, "MikroTikService", lambda **kw: FakeMT())

    r = client.post("/api/tenants/1/test-connection")
    assert r.status_code == 200
    body = r.json()
    assert body["ok"] is True
    assert body["identity"] == "MikroTik-1"


def test_register_mpesa_uses_public_base_url(client, monkeypatch):
    # Tenant present
    monkeypatch.setattr(tenants_router, "get_tenant_by_id", lambda tid: {
        "id": tid,
        "mpesa_shortcode": "600123"
    })

    class FakeSettings:
        public_base_url = "https://api.example.com"
        daraja_consumer_key = "x"
        daraja_consumer_secret = "y"
        mpesa_callback_url = None
    monkeypatch.setattr(tenants_router, "settings", FakeSettings)

    async def fake_register_c2b(shortcode, validation_url, confirmation_url):
        return {"shortcode": shortcode, "validation_url": validation_url}

    monkeypatch.setattr(tenants_router, "register_c2b", fake_register_c2b)

    r = client.post("/api/tenants/1/register-mpesa")
    assert r.status_code == 200
    body = r.json()
    assert body["ok"] is True
    assert body["result"]["shortcode"] == "600123"
    assert body["result"]["validation_url"].endswith("/api/mpesa/c2b/confirm")

# ------------------------
# Packages
# ------------------------

def test_packages_crud(client, monkeypatch):
    monkeypatch.setattr(packages_router, "get_tenant_by_id", lambda tid: {"id": tid})
    monkeypatch.setattr(packages_router, "list_packages", lambda tid: [
        {"id": 2, "tenant_id": 1, "name": "Home 10Mbps", "price": 500.0, "duration_days": 30, "mikrotik_profile_name": "10M_Profile"}
    ])
    r = client.get("/api/tenants/1/packages")
    assert r.status_code == 200 and isinstance(r.json(), list)

    monkeypatch.setattr(packages_router, "create_package", lambda *a, **k: 7)
    r = client.post("/api/tenants/1/packages", json={
        "name": "Home 20Mbps", "price": 800.0, "duration_days": 30, "mikrotik_profile_name": "20M_Profile"
    })
    assert r.json() == {"id": 7}

    monkeypatch.setattr(packages_router, "update_package", lambda *a, **k: True)
    r = client.put("/api/tenants/1/packages/7", json={
        "name": "Home 20Mbps", "price": 800.0, "duration_days": 30, "mikrotik_profile_name": "20M_Profile"
    })
    assert r.json() == {"ok": True}

    monkeypatch.setattr(packages_router, "delete_package", lambda *a, **k: True)
    r = client.delete("/api/tenants/1/packages/7")
    assert r.json() == {"ok": True}

# ------------------------
# Customers
# ------------------------

def test_customers_duplicate_username(client, monkeypatch):
    monkeypatch.setattr(customers_router, "get_tenant_by_id", lambda tid: {"id": tid})
    monkeypatch.setattr(customers_router, "customer_username_exists", lambda tid, u: True)

    r = client.post("/api/tenants/1/customers", json={
        "name": "Alice", "phone": "254700000001", "username": "alice"
    })
    assert r.status_code == 409


def test_customers_create_update_delete(client, monkeypatch):
    monkeypatch.setattr(customers_router, "get_tenant_by_id", lambda tid: {"id": tid})
    monkeypatch.setattr(customers_router, "customer_username_exists", lambda tid, u: False)
    monkeypatch.setattr(customers_router, "create_customer", lambda *a, **k: 10)
    r = client.post("/api/tenants/1/customers", json={
        "name": "Bob", "phone": "254700000002", "username": "bob", "current_package_id": None
    })
    assert r.json() == {"id": 10}

    monkeypatch.setattr(customers_router, "customer_username_exists_excluding", lambda tid, u, cid: False)
    monkeypatch.setattr(customers_router, "update_customer", lambda *a, **k: True)
    r = client.put("/api/tenants/1/customers/10", json={
        "name": "Bob B", "phone": "254700000003", "username": "bob", "current_package_id": None
    })
    assert r.json() == {"ok": True}

    monkeypatch.setattr(customers_router, "delete_customer", lambda *a, **k: True)
    r = client.delete("/api/tenants/1/customers/10")
    assert r.json() == {"ok": True}

# ------------------------
# M-Pesa C2B
# ------------------------

def test_c2b_confirm_happy_path(client, monkeypatch):
    # tenant, customer, package present
    monkeypatch.setattr(mpesa_router, "get_tenant_by_shortcode", lambda sc: {
        "id": 1, "mikrotik_ip": "203.0.113.10", "mikrotik_api_user": "api", "mikrotik_api_pass": "pass", "access_model": "hotspot"
    })
    monkeypatch.setattr(mpesa_router, "get_customer_by_username_and_tenant", lambda u, tid: {
        "id": 5, "username": u
    })
    monkeypatch.setattr(mpesa_router, "get_package_by_price_and_tenant", lambda amt, tid: {
        "id": 9, "duration_days": 30, "mikrotik_profile_name": "10M_Profile"
    })

    class FakeMT:
        def __enter__(self):
            return self
        def __exit__(self, *a):
            return False
        def set_hotspot_user_profile(self, username, profile):
            self.called = (username, profile)
    monkeypatch.setattr(mpesa_router, "MikroTikService", lambda **kw: FakeMT())

    called = {}
    def fake_extend(cid, pid, days):
        called["extend"] = (cid, pid, days)
    monkeypatch.setattr(mpesa_router, "set_customer_package_and_extend", fake_extend)
    monkeypatch.setattr(mpesa_router, "insert_mpesa_txn", lambda **kw: 1)

    payload = {
        "ShortCode": "600123",
        "BillRefNumber": "alice",
        "TransID": "R1",
        "TransTime": "20250101",
        "MSISDN": "254700000001",
        "Amount": 500
    }
    r = client.post("/api/mpesa/c2b/confirm", json=payload)
    assert r.status_code == 200
    assert r.json()["ResultCode"] == 0
    assert called["extend"] == (5, 9, 30)


def test_c2b_confirm_edge_cases(client, monkeypatch):
    # Tenant not found
    monkeypatch.setattr(mpesa_router, "get_tenant_by_shortcode", lambda sc: None)
    log = {}
    def fake_log(**kw):
        log.setdefault("statuses", []).append(kw["status"]) ; return 1
    monkeypatch.setattr(mpesa_router, "insert_mpesa_txn", fake_log)
    r = client.post("/api/mpesa/c2b/confirm", json={
        "ShortCode": "nope", "BillRefNumber": "alice", "TransID": "T", "TransTime": "X", "MSISDN": "Y", "Amount": 1
    })
    assert r.status_code == 200
    assert "tenant_not_found" in log["statuses"]

    # Customer not found
    monkeypatch.setattr(mpesa_router, "get_tenant_by_shortcode", lambda sc: {"id": 1})
    monkeypatch.setattr(mpesa_router, "get_customer_by_username_and_tenant", lambda *a: None)
    monkeypatch.setattr(mpesa_router, "get_package_by_price_and_tenant", lambda *a: {"id": 1, "duration_days": 30, "mikrotik_profile_name": "X"})
    log2 = {}
    monkeypatch.setattr(mpesa_router, "insert_mpesa_txn", lambda **kw: log2.setdefault("status", kw["status"]) or 1)
    r = client.post("/api/mpesa/c2b/confirm", json={
        "ShortCode": "600123", "BillRefNumber": "alice", "TransID": "T", "TransTime": "X", "MSISDN": "Y", "Amount": 500
    })
    assert r.status_code == 200 and log2["status"] == "customer_not_found"

    # Package not found
    monkeypatch.setattr(mpesa_router, "get_customer_by_username_and_tenant", lambda *a: {"id": 1, "username": "alice"})
    monkeypatch.setattr(mpesa_router, "get_package_by_price_and_tenant", lambda *a: None)
    log3 = {}
    monkeypatch.setattr(mpesa_router, "insert_mpesa_txn", lambda **kw: log3.setdefault("status", kw["status"]) or 1)
    r = client.post("/api/mpesa/c2b/confirm", json={
        "ShortCode": "600123", "BillRefNumber": "alice", "TransID": "T", "TransTime": "X", "MSISDN": "Y", "Amount": 500
    })
    assert r.status_code == 200 and log3["status"] == "package_not_found"
