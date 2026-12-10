from collections import defaultdict, deque
import os
import threading
import time

from fastapi import HTTPException, Request, status

RATE_LIMIT_MAX_REQUESTS = int(os.getenv("AUTH_RATE_LIMIT", "20"))
RATE_LIMIT_WINDOW_SECONDS = int(os.getenv("AUTH_RATE_WINDOW_SEC", "60"))

_buckets: dict[str, deque[float]] = defaultdict(deque)
_lock = threading.Lock()


def reset_rate_limits() -> None:
    """Clear tracked request timestamps (used by tests)."""
    with _lock:
        _buckets.clear()


def _client_ip(request: Request) -> str:
    forwarded = request.headers.get("X-Forwarded-For")
    if forwarded:
        return forwarded.split(",")[0].strip()
    if request.client and request.client.host:
        return request.client.host
    return "unknown"


def auth_rate_limit(request: Request) -> None:
    """Sliding-window rate limiter for public authentication endpoints."""
    if os.getenv("RATE_LIMIT_ENABLED", "true").lower() == "false":
        return

    now = time.monotonic()
    cutoff = now - RATE_LIMIT_WINDOW_SECONDS
    key = f"{_client_ip(request)}:{request.url.path}"

    with _lock:
        bucket = _buckets[key]
        while bucket and bucket[0] <= cutoff:
            bucket.popleft()

        if len(bucket) >= RATE_LIMIT_MAX_REQUESTS:
            retry_after = max(1, int(RATE_LIMIT_WINDOW_SECONDS - (now - bucket[0])))
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Too many authentication attempts. Please try again shortly.",
                headers={"Retry-After": str(retry_after)},
            )

        bucket.append(now)
