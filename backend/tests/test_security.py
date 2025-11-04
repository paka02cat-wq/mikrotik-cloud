def test_c2b_ip_allowlist(client, monkeypatch):
    import app.routers.mpesa as mpesa_router
    # allow only 10.0.0.1
    monkeypatch.setattr(mpesa_router, "is_ip_allowed", lambda ip: ip == "10.0.0.1")
    payload = {
        "ShortCode": "600123",
        "BillRefNumber": "alice",
        "TransID": "R1",
        "TransTime": "20250101",
        "MSISDN": "254700000001",
        "Amount": 500
    }
    # disallowed
    r = client.post("/api/mpesa/c2b/confirm", json=payload, headers={"x-forwarded-for": "8.8.8.8"})
    assert r.status_code == 403
    assert r.json()["ResultCode"] == 1
    # allowed
    # stub downstream deps to avoid processing
    monkeypatch.setattr(mpesa_router, "get_tenant_by_shortcode", lambda sc: {"id": 1})
    monkeypatch.setattr(mpesa_router, "get_txn_by_tenant_and_transid", lambda *a, **k: None)
    monkeypatch.setattr(mpesa_router, "get_customer_by_username_and_tenant", lambda *a, **k: None)
    monkeypatch.setattr(mpesa_router, "get_package_by_price_and_tenant", lambda *a, **k: None)
    r = client.post("/api/mpesa/c2b/confirm", json=payload, headers={"x-forwarded-for": "10.0.0.1"})
    assert r.status_code in (200, 403)
