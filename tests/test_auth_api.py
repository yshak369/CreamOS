"""Authentication through the real API (needs TEST_DB_NAME, see conftest.py)."""

DEMO = {"email": "demo@creamos.io", "password": "Demo@1234"}


def test_protected_endpoints_reject_anonymous_requests(raw_client):
    for path in ("/customers", "/orders", "/analytics/summary", "/auth/me"):
        response = raw_client.get(path)
        assert response.status_code == 401, path


def test_public_endpoints_need_no_token(raw_client):
    assert raw_client.get("/").status_code == 200
    assert raw_client.get("/health").json() == {
        "status": "ok",
        "service": "creamos-api",
    }


def test_demo_user_can_log_in_and_use_the_token(raw_client):
    response = raw_client.post("/auth/login", json=DEMO)
    assert response.status_code == 200
    body = response.json()
    assert body["token_type"] == "bearer"
    assert body["user"]["email"] == DEMO["email"]

    headers = {"Authorization": f"Bearer {body['access_token']}"}
    assert raw_client.get("/auth/me", headers=headers).status_code == 200
    assert raw_client.get("/analytics/summary", headers=headers).status_code == 200


def test_wrong_password_is_rejected(raw_client):
    response = raw_client.post(
        "/auth/login", json={**DEMO, "password": "wrong-password"}
    )
    assert response.status_code == 401


def test_register_then_login_and_reject_duplicates(raw_client):
    new_user = {
        "name": "Analyst One",
        "email": "Analyst@Example.com",
        "password": "Analyst@123",
    }
    created = raw_client.post("/auth/register", json=new_user)
    assert created.status_code == 201
    assert created.json()["user"]["email"] == "analyst@example.com"

    login = raw_client.post(
        "/auth/login",
        json={"email": "analyst@example.com", "password": new_user["password"]},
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


def test_analyst_has_read_only_access_via_rbac(raw_client):
    reg = raw_client.post(
        "/auth/register",
        json={
            "name": "Read Only Analyst",
            "email": "readonly@example.com",
            "password": "Password123",
        },
    )
    assert reg.status_code == 201
    assert reg.json()["user"]["role"] == "analyst"

    headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}
    assert raw_client.get("/analytics/summary", headers=headers).status_code == 200
    assert raw_client.get("/orders", headers=headers).status_code == 200
    assert (
        raw_client.post(
            "/products",
            headers=headers,
            json={"name": "Blocked", "selling_price": 100, "cost_price": 50},
        ).status_code
        == 403
    )
