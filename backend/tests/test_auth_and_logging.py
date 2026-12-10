import json
import logging
import unittest
from unittest.mock import patch

from fastapi import HTTPException
from fastapi.testclient import TestClient

from backend import rate_limit
from backend.auth import (
    create_access_token,
    decode_access_token,
    get_current_user,
    hash_password,
    require_owner,
    verify_password,
)
from backend.logging_config import JsonFormatter, request_id_ctx
from backend.main import app


class AuthAndLoggingTests(unittest.TestCase):
    def setUp(self):
        rate_limit.reset_rate_limits()

    def test_password_hashing_and_verification(self):
        pw_hash = hash_password("Demo@1234")
        self.assertTrue(verify_password("Demo@1234", pw_hash))
        self.assertFalse(verify_password("WrongPassword", pw_hash))

    def test_jwt_round_trip_and_invalid_token(self):
        token = create_access_token(
            user_id=7,
            email="demo@creamos.io",
            role="owner",
            name="Demo Owner",
        )
        claims = decode_access_token(token)
        self.assertEqual(claims["sub"], "7")
        self.assertEqual(claims["email"], "demo@creamos.io")
        self.assertEqual(claims["role"], "owner")

        with self.assertRaises(HTTPException) as ctx:
            decode_access_token("not.a.valid.jwt")
        self.assertEqual(ctx.exception.status_code, 401)

    def test_get_current_user_requires_bearer_token(self):
        with self.assertRaises(HTTPException) as ctx:
            get_current_user(credentials=None)
        self.assertEqual(ctx.exception.status_code, 401)

    def test_require_owner_enforces_rbac(self):
        owner = require_owner({"user_id": 1, "role": "owner"})
        self.assertEqual(owner["role"], "owner")

        with self.assertRaises(HTTPException) as ctx:
            require_owner({"user_id": 2, "role": "analyst"})
        self.assertEqual(ctx.exception.status_code, 403)

    def test_json_log_formatter_includes_request_id(self):
        token = request_id_ctx.set("req-abc-999")
        try:
            record = logging.LogRecord(
                "creamos.test",
                logging.INFO,
                __file__,
                1,
                "Analytics fetched",
                (),
                None,
            )
            record.request_id = request_id_ctx.get()
            payload = json.loads(JsonFormatter().format(record))
            self.assertEqual(payload["request_id"], "req-abc-999")
            self.assertEqual(payload["severity"], "INFO")
            self.assertEqual(payload["message"], "Analytics fetched")
        finally:
            request_id_ctx.reset(token)

    def test_openapi_contains_auth_crud_and_analytics_routes(self):
        schema = app.openapi()
        paths = set(schema["paths"].keys())
        for expected in (
            "/health",
            "/auth/register",
            "/auth/login",
            "/auth/me",
            "/orders/{order_id}/status",
            "/products/{product_id}",
            "/expenses/{expense_id}",
            "/analytics/summary",
            "/analytics/monthly",
            "/analytics/channel-profit",
            "/analytics/products",
            "/analytics/customer-retention",
        ):
            self.assertIn(expected, paths)

    def test_protected_routes_return_401_without_token(self):
        client = TestClient(app)
        for path in (
            "/customers",
            "/products",
            "/orders",
            "/payments",
            "/expenses",
            "/analytics/summary",
            "/analytics/monthly",
            "/auth/me",
        ):
            response = client.get(path)
            self.assertEqual(response.status_code, 401, path)
            self.assertIn("X-Request-ID", response.headers)

    def test_analyst_token_blocked_from_write_routes(self):
        analyst_token = create_access_token(
            user_id=9, email="viewer@creamos.io", role="analyst", name="Viewer"
        )
        headers = {"Authorization": f"Bearer {analyst_token}"}
        client = TestClient(app)

        self.assertEqual(
            client.post(
                "/products",
                headers=headers,
                json={"name": "Cream", "selling_price": 500, "cost_price": 200},
            ).status_code,
            403,
        )
        self.assertEqual(
            client.patch(
                "/orders/1/status",
                headers=headers,
                json={"order_status": "Delivered"},
            ).status_code,
            403,
        )
        self.assertEqual(
            client.delete("/expenses/1", headers=headers).status_code,
            403,
        )

    def test_register_rejects_malformed_email(self):
        client = TestClient(app)
        response = client.post(
            "/auth/register",
            json={"name": "Bad Email", "email": "not-an-email", "password": "Password1"},
        )
        self.assertEqual(response.status_code, 422)

    def test_auth_rate_limiter_blocks_excess_requests(self):
        client = TestClient(app)
        with patch.object(rate_limit, "RATE_LIMIT_MAX_REQUESTS", 2):
            for _ in range(2):
                resp = client.post(
                    "/auth/register",
                    json={"name": "Bad", "email": "invalid", "password": "Password1"},
                )
                self.assertEqual(resp.status_code, 422)

            blocked = client.post(
                "/auth/register",
                json={"name": "Bad", "email": "invalid", "password": "Password1"},
            )
            self.assertEqual(blocked.status_code, 429)
            self.assertIn("Retry-After", blocked.headers)

    def test_public_routes_need_no_token(self):
        client = TestClient(app)
        self.assertEqual(client.get("/").status_code, 200)
        self.assertEqual(client.get("/health").status_code, 200)

    def test_valid_token_passes_the_auth_dependency(self):
        token = create_access_token(
            user_id=3, email="a@b.co", role="analyst", name="A B"
        )
        client = TestClient(app)
        response = client.get(
            "/auth/me", headers={"Authorization": f"Bearer {token}"}
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["user"]["email"], "a@b.co")


if __name__ == "__main__":
    unittest.main()
