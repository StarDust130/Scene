from threading import Lock
from time import monotonic

from fastapi import HTTPException, Request


class AuthenticationLimits:
    """Bound expensive password operations per process and client."""

    def __init__(self) -> None:
        self.window = -1
        self.counts: dict[tuple[str, str], int] = {}
        self.total = 0
        self.lock = Lock()

    def check(self, request: Request) -> None:
        host = request.client.host if request.client else "unknown"
        key = (request.url.path, host)
        with self.lock:
            now = int(monotonic())
            window = now // 60
            if window != self.window:
                self.window = window
                self.counts.clear()
                self.total = 0
            count = self.counts.get(key, 0)
            if self.total >= 120 or count >= 10:
                raise HTTPException(
                    429,
                    "Too many attempts. Try again shortly.",
                    headers={"Retry-After": str(60 - now % 60)},
                )
            self.counts[key] = count + 1
            self.total += 1


def limit_authentication(request: Request) -> None:
    request.app.state.authentication_limits.check(request)
