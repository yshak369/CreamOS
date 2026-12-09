import json
import logging
import unittest

from fastapi import HTTPException

from backend.auth import (
    create_access_token,
    decode_access_token,
    get_current_user,
    hash_password,
    verify_password,
)
from backend.logging_config import JsonFormatter, request_id_ctx
from backend.main import app


class AuthAndLoggingTests(unittest.TestCase):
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

    def test_openapi_contains_auth_and_analytics_routes(self):
        schema = app.openapi()
        paths = set(schema["paths"].keys())
        for expected in (
            "/health",
            "/auth/register",
            "/auth/login",
            "/auth/me",
            "/analytics/summary",
            "/analytics/monthly",
            "/analytics/channel-profit",
            "/analytics/products",
            "/analytics/customer-retention",
        ):
            self.assertIn(expected, paths)


if __name__ == "__main__":
    unittest.main()
