"""Authentication, multi-workspace isolation, RBAC, and demo sandbox tests."""

DEMO = {"email": "demo@creamos.io", "password": "Demo@1234"}


def _headers(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def test_protected_endpoints_reject_anonymous_requests(raw_client):
    for path in ("/customers", "/orders", "/analytics/summary", "/auth/me"):
        response = raw_client.get(path)
        assert response.status_code == 401, path


def test_public_endpoints_and_readiness_probe(raw_client):
    assert raw_client.get("/").status_code == 200
    assert raw_client.get("/health").json() == {
        "status": "ok",
        "service": "creamos-api",
    }
    assert raw_client.get("/ready").json() == {
        "status": "ready",
        "database": "ok",
    }


def test_public_demo_viewer_is_readonly_on_canonical_showcase(raw_client):
    response = raw_client.post("/auth/login", json=DEMO)
    assert response.status_code == 200
    body = response.json()
    assert body["token_type"] == "bearer"
    assert body["user"]["email"] == DEMO["email"]
    assert body["user"]["role"] == "analyst"
    assert body["user"]["workspace_id"] == 1

    headers = _headers(body["access_token"])
    assert raw_client.get("/auth/me", headers=headers).status_code == 200
    assert raw_client.get("/analytics/summary", headers=headers).status_code == 200
    # Public demo viewer cannot mutate the canonical showcase dataset.
    assert (
        raw_client.post(
            "/products",
            headers=headers,
            json={"name": "Tamper", "selling_price": 100, "cost_price": 10},
        ).status_code
        == 403
    )


def test_wrong_password_is_rejected(raw_client):
    response = raw_client.post(
        "/auth/login", json={**DEMO, "password": "wrong-password"}
    )
    assert response.status_code == 401


def test_register_creates_isolated_workspace_and_rejects_duplicates(raw_client):
    new_user = {
        "name": "Owner One",
        "email": "Owner1@Example.com",
        "password": "Password123",
    }
    created = raw_client.post("/auth/register", json=new_user)
    assert created.status_code == 201
    user = created.json()["user"]
    assert user["email"] == "owner1@example.com"
    assert user["role"] == "owner"
    assert user["workspace_id"] != 1

    login = raw_client.post(
        "/auth/login",
        json={"email": "owner1@example.com", "password": new_user["password"]},
    )
    assert login.status_code == 200

    duplicate = raw_client.post("/auth/register", json=new_user)
    assert duplicate.status_code == 409


def test_short_password_is_rejected(raw_client):
    response = raw_client.post(
        "/auth/register",
        json={"name": "Short", "email": "short@example.com", "password": "123"},
    )
    assert response.status_code == 422


def test_tenant_isolation_between_workspaces_and_member_rbac(raw_client):
    # Register Workspace A and Workspace B owners.
    ws_a = raw_client.post(
        "/auth/register",
        json={
            "name": "Alice",
            "email": "alice@tenant-a.io",
            "password": "Password123",
            "workspace_name": "Tenant A",
        },
    ).json()
    ws_b = raw_client.post(
        "/auth/register",
        json={
            "name": "Bob",
            "email": "bob@tenant-b.io",
            "password": "Password123",
            "workspace_name": "Tenant B",
        },
    ).json()

    headers_a = _headers(ws_a["access_token"])
    headers_b = _headers(ws_b["access_token"])

    # Tenant A creates customer, product, order, and expense.
    cust_a = raw_client.post(
        "/customers",
        headers=headers_a,
        json={"name": "A Cust", "phone": "9001", "address": "Mumbai", "pincode": "400001"},
    ).json()["customer_id"]
    prod_a = raw_client.post(
        "/products",
        headers=headers_a,
        json={"name": "A Cream", "selling_price": 500, "cost_price": 150},
    ).json()["product_id"]
    order_a = raw_client.post(
        "/orders",
        headers=headers_a,
        json={
            "customer_id": cust_a,
            "source": "Shopify",
            "payment_method": "UPI",
            "payment_status": "Paid",
            "order_status": "Confirmed",
            "items": [{"product_id": prod_a, "quantity": 1}],
            "payment": {"amount": 500, "payment_method": "UPI", "payment_status": "Paid"},
        },
    ).json()["order_id"]
    exp_a = raw_client.post(
        "/expenses",
        headers=headers_a,
        json={"category": "Meta Ads", "amount": 100},
    ).json()["expense_id"]

    # Tenant A sees its revenue; Tenant B sees zero and cannot read/mutate Tenant A.
    assert raw_client.get("/analytics/summary", headers=headers_a).json()["revenue"] == 500.0
    assert raw_client.get("/analytics/summary", headers=headers_b).json()["revenue"] == 0.0
    assert raw_client.get("/customers", headers=headers_b).json()["customers"] == []
    assert raw_client.get("/products", headers=headers_b).json()["products"] == []
    assert raw_client.get("/orders", headers=headers_b).json()["orders"] == []
    assert raw_client.get("/expenses", headers=headers_b).json()["expenses"] == []
    assert raw_client.get("/payments", headers=headers_b).json() == []

    # Cross-tenant mutations are blocked with 404/400.
    assert (
        raw_client.patch(
            f"/products/{prod_a}", headers=headers_b, json={"selling_price": 1}
        ).status_code
        == 404
    )
    assert (
        raw_client.patch(
            f"/orders/{order_a}/status",
            headers=headers_b,
            json={"order_status": "Cancelled"},
        ).status_code
        == 404
    )
    assert raw_client.delete(f"/expenses/{exp_a}", headers=headers_b).status_code == 404

    # Tenant A owner adds an analyst inside Tenant A: analyst reads Tenant A, blocked on writes.
    member_resp = raw_client.post(
        "/auth/users",
        headers=headers_a,
        json={
            "name": "Analyst A",
            "email": "analyst@tenant-a.io",
            "password": "Password123",
            "role": "analyst",
        },
    )
    assert member_resp.status_code == 201
    analyst_login = raw_client.post(
        "/auth/login",
        json={"email": "analyst@tenant-a.io", "password": "Password123"},
    ).json()
    analyst_headers = _headers(analyst_login["access_token"])

    assert raw_client.get("/analytics/summary", headers=analyst_headers).json()["revenue"] == 500.0
    assert (
        raw_client.post(
            "/expenses",
            headers=analyst_headers,
            json={"category": "Packaging", "amount": 50},
        ).status_code
        == 403
    )


def test_demo_sandbox_isolates_mutations_from_canonical_showcase(raw_client):
    # Seed 1 product, customer, and paid order directly in canonical Workspace 1.
    from backend.auth import create_access_token

    owner1_token = create_access_token(
        user_id=999,
        email="internal-owner@creamos.io",
        role="owner",
        name="Owner",
        workspace_id=1,
    )
    owner1_headers = _headers(owner1_token)
    c1 = raw_client.post(
        "/customers",
        headers=owner1_headers,
        json={"name": "Show Cust", "phone": "9000", "address": "Kochi", "pincode": "682001"},
    ).json()["customer_id"]
    p1 = raw_client.post(
        "/products",
        headers=owner1_headers,
        json={"name": "Show Cream", "selling_price": 1000, "cost_price": 300},
    ).json()["product_id"]
    raw_client.post(
        "/orders",
        headers=owner1_headers,
        json={
            "customer_id": c1,
            "source": "Shopify",
            "payment_method": "UPI",
            "payment_status": "Paid",
            "order_status": "Delivered",
            "items": [{"product_id": p1, "quantity": 1}],
            "payment": {"amount": 1000, "payment_method": "UPI", "payment_status": "Paid"},
        },
    )

    # Launch isolated demo sandbox via public endpoint.
    sandbox = raw_client.post("/auth/demo-sandbox")
    assert sandbox.status_code == 201
    sb_user = sandbox.json()["user"]
    assert sb_user["is_demo_sandbox"] is True
    assert sb_user["role"] == "owner"
    assert sb_user["workspace_id"] != 1

    sb_headers = _headers(sandbox.json()["access_token"])
    # Sandbox starts with cloned canonical showcase data (₹1,000 revenue).
    assert raw_client.get("/analytics/summary", headers=sb_headers).json()["revenue"] == 1000.0

    # Mutate sandbox: add a huge ₹5,000 expense.
    assert (
        raw_client.post(
            "/expenses",
            headers=sb_headers,
            json={"category": "Meta Ads", "amount": 5000},
        ).status_code
        == 200
    )
    assert raw_client.get("/analytics/summary", headers=sb_headers).json()["ads"] == 5000.0

    # Canonical showcase (demo@creamos.io) remains completely untouched!
    demo_login = raw_client.post("/auth/login", json=DEMO).json()
    demo_headers = _headers(demo_login["access_token"])
    showcase_summary = raw_client.get("/analytics/summary", headers=demo_headers).json()
    assert showcase_summary["revenue"] == 1000.0
    assert showcase_summary["ads"] == 0.0
