def test_validation_endpoint(client, monkeypatch):
    import app.routers.mpesa as mpesa_router
    # allow all
    monkeypatch.setattr(mpesa_router, "is_ip_allowed", lambda ip: True)
    # tenant exists and mappings pass
    monkeypatch.setattr(mpesa_router, "get_tenant_by_shortcode", lambda sc: {"id": 1})
    monkeypatch.setattr(mpesa_router, "get_customer_by_username_and_tenant", lambda u, tid: {"id": 2})
    monkeypatch.setattr(mpesa_router, "get_package_by_price_and_tenant", lambda amt, tid: {"id": 3})

    r = client.post("/api/mpesa/c2b/validate", json={
        "ShortCode": "600123", "BillRefNumber": "alice", "Amount": 500
    })
    assert r.status_code == 200
    assert r.json()["ResultCode"] == 0

    # fail case: missing
    r = client.post("/api/mpesa/c2b/validate", json={})
    assert r.status_code == 200
    assert r.json()["ResultCode"] == 1
