import json
import logging
import os
import unittest
from contextlib import contextmanager
from unittest.mock import patch

from fastapi import HTTPException
from fastapi.testclient import TestClient

from backend import config, rate_limit
from backend.auth import (
    create_access_token,
    decode_access_token,
    get_current_user,
    hash_password,
    require_owner,
    verify_password,
)
from backend.logging_config import JsonFormatter, RequestContextFilter, request_id_ctx
from backend.main import app
from backend.schemas import OrderStatus
from backend.services.lifecycle import validate_order_transition
from tests.conftest import validate_test_database_target


class AuthAndLoggingTests(unittest.TestCase):
    def setUp(self):
        rate_limit.reset_rate_limits()

    def test_password_hashing_and_verification(self):
        pw_hash = hash_password("Demo@1234")
        self.assertTrue(verify_password("Demo@1234", pw_hash))
        self.assertFalse(verify_password("WrongPassword", pw_hash))

    def test_jwt_round_trip_with_workspace_and_invalid_token(self):
        token = create_access_token(
            user_id=7,
            email="demo@creamos.io",
            role="owner",
            name="Demo Owner",
            workspace_id=42,
            workspace_name="Sandbox",
            is_demo_sandbox=True,
        )
        claims = decode_access_token(token)
        self.assertEqual(claims["sub"], "7")
        self.assertEqual(claims["email"], "demo@creamos.io")
        self.assertEqual(claims["role"], "owner")
        self.assertEqual(claims["wid"], 42)
        self.assertTrue(claims["demo"])

        with self.assertRaises(HTTPException) as ctx:
            decode_access_token("not.a.valid.jwt")
        self.assertEqual(ctx.exception.status_code, 401)

    def test_default_secret_rejected_in_deployed_environments(self):
        with patch.dict(
            os.environ,
            {"APP_ENV": "production", "JWT_SECRET_KEY": config.DEFAULT_DEV_SECRET},
            clear=False,
        ):
            with self.assertRaises(RuntimeError):
                config.validate_security_config()

        with patch.dict(
            os.environ,
            {"RENDER": "true", "JWT_SECRET_KEY": "too-short-secret"},
            clear=False,
        ):
            with self.assertRaises(RuntimeError):
                config.validate_security_config()

        with patch.dict(
            os.environ,
            {"APP_ENV": "production", "JWT_SECRET_KEY": "a" * 40},
            clear=False,
        ):
            config.validate_security_config()

        with patch.dict(
            os.environ,
            {
                "APP_ENV": "development",
                "RENDER": "",
                "K_SERVICE": "",
                "VERCEL": "",
                "JWT_SECRET_KEY": config.DEFAULT_DEV_SECRET,
            },
            clear=False,
        ):
            with self.assertLogs("creamos.config", level="WARNING"):
                config.validate_security_config()

    def test_get_current_user_requires_bearer_token(self):
        with self.assertRaises(HTTPException) as ctx:
            get_current_user(credentials=None)
        self.assertEqual(ctx.exception.status_code, 401)

    def test_require_owner_enforces_rbac(self):
        owner = require_owner({"user_id": 1, "workspace_id": 1, "role": "owner"})
        self.assertEqual(owner["role"], "owner")

        with self.assertRaises(HTTPException) as ctx:
            require_owner({"user_id": 2, "workspace_id": 1, "role": "analyst"})
        self.assertEqual(ctx.exception.status_code, 403)

    def test_request_id_propagates_to_access_log_and_is_sanitized(self):
        captured: list[logging.LogRecord] = []

        class CaptureHandler(logging.Handler):
            def emit(self, record):
                captured.append(record)

        handler = CaptureHandler()
        handler.addFilter(RequestContextFilter())
        api_logger = logging.getLogger("creamos.api")
        api_logger.addHandler(handler)
        prev_level = api_logger.level
        api_logger.setLevel(logging.INFO)
        try:
            client = TestClient(app)
            resp = client.get("/health", headers={"X-Request-ID": "trace-42\r\ninjected"})
            self.assertEqual(resp.status_code, 200)
            self.assertEqual(resp.headers["X-Request-ID"], "trace-42injected")
            self.assertTrue(
                any(getattr(r, "request_id", "-") == "trace-42injected" for r in captured),
                "Expected access log record to retain active request_id before context reset",
            )
        finally:
            api_logger.removeHandler(handler)
            api_logger.setLevel(prev_level)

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

    def test_readiness_endpoint_reports_ready_and_unavailable(self):
        client = TestClient(app)

        @contextmanager
        def fake_ok_cursor():
            class Dummy:
                def execute(self, _sql):
                    return None

            yield Dummy()

        @contextmanager
        def fake_broken_cursor():
            raise RuntimeError("DB offline")
            yield  # pragma: no cover

        with patch("backend.main.get_cursor", fake_ok_cursor):
            ok = client.get("/ready")
            self.assertEqual(ok.status_code, 200)
            self.assertEqual(ok.json()["status"], "ready")

        with patch("backend.main.get_cursor", fake_broken_cursor):
            down = client.get("/ready")
            self.assertEqual(down.status_code, 503)
            self.assertEqual(down.json()["status"], "not_ready")

    def test_openapi_contains_auth_crud_readiness_and_analytics_routes(self):
        schema = app.openapi()
        paths = set(schema["paths"].keys())
        for expected in (
            "/health",
            "/ready",
            "/auth/register",
            "/auth/login",
            "/auth/demo-sandbox",
            "/auth/users",
            "/auth/me",
            "/orders/{order_id}/status",
            "/products/{product_id}",
            "/expenses/{expense_id}",
            "/analytics/summary",
            "/analytics/monthly",
            "/analytics/channel-profit",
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

    def test_rate_limit_ignores_spoofed_xff_when_proxy_untrusted_and_uses_rightmost_when_trusted(self):
        client = TestClient(app)

        # Untrusted proxy mode: rotating X-Forwarded-For must NOT bypass rate limit.
        with patch.dict(os.environ, {"TRUST_PROXY_HEADERS": "false"}, clear=False):
            with patch.object(rate_limit, "RATE_LIMIT_MAX_REQUESTS", 2):
                for spoof in ("1.1.1.1", "2.2.2.2"):
                    r = client.post(
                        "/auth/register",
                        headers={"X-Forwarded-For": spoof},
                        json={"name": "Bad", "email": "invalid", "password": "Password1"},
                    )
                    self.assertEqual(r.status_code, 422)

                blocked = client.post(
                    "/auth/register",
                    headers={"X-Forwarded-For": "3.3.3.3"},
                    json={"name": "Bad", "email": "invalid", "password": "Password1"},
                )
                self.assertEqual(blocked.status_code, 429)

        rate_limit.reset_rate_limits()

        # Trusted single-hop proxy mode: leftmost spoofed IP is ignored; rightmost proxy IP is enforced.
        with patch.dict(
            os.environ,
            {"TRUST_PROXY_HEADERS": "true", "TRUSTED_PROXY_COUNT": "1"},
            clear=False,
        ):
            with patch.object(rate_limit, "RATE_LIMIT_MAX_REQUESTS", 2):
                for spoof in ("10.0.0.1, 203.0.113.9", "10.0.0.2, 203.0.113.9"):
                    r = client.post(
                        "/auth/register",
                        headers={"X-Forwarded-For": spoof},
                        json={"name": "Bad", "email": "invalid", "password": "Password1"},
                    )
                    self.assertEqual(r.status_code, 422)

                blocked = client.post(
                    "/auth/register",
                    headers={"X-Forwarded-For": "10.0.0.3, 203.0.113.9"},
                    json={"name": "Bad", "email": "invalid", "password": "Password1"},
                )
                self.assertEqual(blocked.status_code, 429)
                self.assertIn("Retry-After", blocked.headers)

                # Different real client IP behind the proxy is not blocked.
                other_client = client.post(
                    "/auth/register",
                    headers={"X-Forwarded-For": "198.51.100.44"},
                    json={"name": "Bad", "email": "invalid", "password": "Password1"},
                )
                self.assertEqual(other_client.status_code, 422)

    def test_order_state_machine_enforces_valid_transitions(self):
        validate_order_transition("Placed", OrderStatus.CONFIRMED)
        validate_order_transition("Shipped", OrderStatus.RTO)
        validate_order_transition("Delivered", OrderStatus.RETURNED)
        validate_order_transition("Delivered", OrderStatus.DELIVERED)  # idempotent

        for current, target in (
            ("Cancelled", OrderStatus.SHIPPED),
            ("Delivered", OrderStatus.PLACED),
            ("Refunded", OrderStatus.CONFIRMED),
            ("Placed", OrderStatus.DELIVERED),
        ):
            with self.assertRaises(HTTPException) as ctx:
                validate_order_transition(current, target)
            self.assertEqual(ctx.exception.status_code, 400)

    def test_database_guard_rejects_production_and_remote_targets(self):
        for bad_db in ("creamos", "neondb", "postgres", "prod", "staging"):
            with self.assertRaises(RuntimeError):
                validate_test_database_target(bad_db, db_host="localhost")

        with self.assertRaises(RuntimeError):
            validate_test_database_target(
                "creamos_test", db_host="ep-demo.ap-southeast-1.aws.neon.tech"
            )

        with self.assertRaises(RuntimeError):
            validate_test_database_target(
                "creamos_test", db_host="prod-db.internal.example.com"
            )

        # Safe local throwaway test DB passes.
        validate_test_database_target(
            "creamos_test", original_db_name="creamos", db_host="localhost"
        )

    def test_public_routes_need_no_token(self):
        client = TestClient(app)
        self.assertEqual(client.get("/").status_code, 200)
        self.assertEqual(client.get("/health").status_code, 200)

    def test_valid_token_passes_the_auth_dependency(self):
        token = create_access_token(
            user_id=3,
            email="a@b.co",
            role="analyst",
            name="A B",
            workspace_id=5,
            workspace_name="Team B",
        )
        client = TestClient(app)
        response = client.get(
            "/auth/me", headers={"Authorization": f"Bearer {token}"}
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["user"]["email"], "a@b.co")
        self.assertEqual(response.json()["user"]["workspace_id"], 5)


if __name__ == "__main__":
    unittest.main()
