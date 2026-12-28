"""平台中间件：访问日志（文件 + 标准输出）与接口限流（内存滑动窗口）。"""
from __future__ import annotations

import json
import logging
import threading
import time
from collections import defaultdict, deque
from pathlib import Path

from starlette.types import ASGIApp, Message, Receive, Scope, Send

from .config import DATA_DIR

LOG_DIR = DATA_DIR / "logs"
LOG_DIR.mkdir(parents=True, exist_ok=True)
ACCESS_LOG_FILE = LOG_DIR / "access.log"

_access_logger = logging.getLogger("education.access")
if not _access_logger.handlers:
    _access_logger.setLevel(logging.INFO)
    _handler = logging.FileHandler(ACCESS_LOG_FILE, encoding="utf-8")
    _handler.setFormatter(logging.Formatter("%(message)s"))
    _access_logger.addHandler(_handler)
    _access_logger.propagate = False


class AccessLogMiddleware:
    """纯 ASGI 中间件：不缓冲响应体，兼容 SSE 流式输出；同时按 IP 做接口限流。"""

    def __init__(self, app: ASGIApp, limit: int = 600, login_limit: int = 30, window_sec: int = 60):
        self.app = app
        self.limit = max(1, int(limit))
        self.login_limit = max(1, int(login_limit))
        self.window = max(1, int(window_sec))
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def _allow(self, key: str, limit: int) -> bool:
        now = time.monotonic()
        with self._lock:
            q = self._hits[key]
            cutoff = now - self.window
            while q and q[0] < cutoff:
                q.popleft()
            if len(q) >= limit:
                return False
            q.append(now)
            # 防止字典无限增长
            if len(self._hits) > 5000:
                for k in list(self._hits.keys()):
                    dq = self._hits[k]
                    if not dq or dq[-1] < cutoff:
                        self._hits.pop(k, None)
            return True

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope.get("type") != "http":
            await self.app(scope, receive, send)
            return

        path: str = scope.get("path") or "/"
        method: str = scope.get("method") or "GET"
        client = scope.get("client") or ("unknown", 0)
        ip = str(client[0]) if client else "unknown"

        if path.startswith("/api/"):
            is_login = path == "/api/auth/login"
            key = f"{ip}:{'login' if is_login else 'api'}"
            limit = self.login_limit if is_login else self.limit
            if not self._allow(key, limit):
                body = json.dumps({"message": "请求过于频繁，请稍后再试", "code": 429}, ensure_ascii=False).encode("utf-8")
                await send(
                    {
                        "type": "http.response.start",
                        "status": 429,
                        "headers": [
                            (b"content-type", b"application/json; charset=utf-8"),
                            (b"content-length", str(len(body)).encode()),
                            (b"retry-after", str(self.window).encode()),
                        ],
                    }
                )
                await send({"type": "http.response.body", "body": body})
                _access_logger.info(
                    "%s | %s %s | 429 | 0ms | %s | rate-limited",
                    time.strftime("%Y-%m-%d %H:%M:%S"),
                    method,
                    path,
                    ip,
                )
                return

        started = time.perf_counter()
        status_holder = {"status": 500}

        async def send_wrapper(message: Message) -> None:
            if message.get("type") == "http.response.start":
                status_holder["status"] = int(message.get("status") or 0)
            await send(message)

        try:
            await self.app(scope, receive, send_wrapper)
        finally:
            elapsed_ms = int((time.perf_counter() - started) * 1000)
            if path.startswith("/api/") or path in ("/health", "/docs", "/openapi.json"):
                _access_logger.info(
                    "%s | %s %s | %s | %dms | %s",
                    time.strftime("%Y-%m-%d %H:%M:%S"),
                    method,
                    path,
                    status_holder["status"],
                    elapsed_ms,
                    ip,
                )
