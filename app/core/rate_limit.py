import threading
import time
from fastapi import HTTPException, Request, status
from app.core.config import settings

_rate_limit_store: dict[str, tuple[float, int]] = {}
_rate_limit_lock = threading.Lock()


def rate_limit(request: Request) -> None:
    client_ip = request.client.host if request.client else "unknown"
    now = time.monotonic()
    window_seconds = settings.RATE_LIMIT_WINDOW_SECONDS
    max_requests = settings.RATE_LIMIT_REQUESTS

    with _rate_limit_lock:
        # Remove expired entries to prevent unnecessary memory growth.
        expired_ips = [
            ip
            for ip, (window_start, _) in _rate_limit_store.items()
            if now - window_start >= window_seconds
        ]
        for ip in expired_ips:
            del _rate_limit_store[ip]

        window_start, request_count = _rate_limit_store.get(
            client_ip,
            (now, 0),
        )
        if now - window_start >= window_seconds:
            window_start = now
            request_count = 0

        if request_count >= max_requests:
            retry_after = max(
                1,
                int(window_seconds - (now - window_start)),
            )
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Rate limit exceeded. Try again later.",
                headers={"Retry-After": str(retry_after)},
            )

        _rate_limit_store[client_ip] = (
            window_start,
            request_count + 1,
        )


def reset_rate_limit_store() -> None:
    """Clear stored limits. Useful for isolated tests."""
    with _rate_limit_lock:
        _rate_limit_store.clear()
