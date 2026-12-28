"""轻量安全工具：口令哈希（PBKDF2）与签名令牌（HMAC-SHA256，无第三方依赖）。

说明：演示版采用无状态签名 token（载荷含 uid / username / role / exp），
不引入 JWT 依赖；生产环境建议替换为标准 JWT/SSO 并配合 HTTPS。
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import time
from typing import Any

from .config import settings

PBKDF2_ITERATIONS = 60_000
DEFAULT_PASSWORD = "123456"


def hash_password(password: str, salt: str | None = None) -> str:
    salt = salt or os.urandom(12).hex()
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), PBKDF2_ITERATIONS).hex()
    return f"pbkdf2_sha256${PBKDF2_ITERATIONS}${salt}${digest}"


def verify_password(password: str, stored: str | None) -> bool:
    if not stored:
        return False
    try:
        algo, iterations, salt, digest = stored.split("$", 3)
        if algo != "pbkdf2_sha256":
            return False
        calc = hashlib.pbkdf2_hmac(
            "sha256", (password or "").encode("utf-8"), salt.encode("utf-8"), int(iterations)
        ).hex()
        return hmac.compare_digest(calc, digest)
    except (ValueError, TypeError):
        return False


def _b64encode(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")


def _b64decode(text: str) -> bytes:
    pad = "=" * (-len(text) % 4)
    return base64.urlsafe_b64decode(text + pad)


def _sign(data: str) -> str:
    sig = hmac.new(settings.auth_secret.encode("utf-8"), data.encode("utf-8"), hashlib.sha256).digest()
    return _b64encode(sig)


def create_token(user_id: int, username: str, role: str, ttl_hours: int | None = None) -> str:
    exp = int(time.time()) + (ttl_hours or settings.token_ttl_hours) * 3600
    payload = {"uid": int(user_id), "username": username, "role": role, "exp": exp}
    body = _b64encode(json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8"))
    return f"{body}.{_sign(body)}"


def decode_token(token: str | None) -> dict[str, Any] | None:
    if not token or "." not in token:
        return None
    body, sig = token.rsplit(".", 1)
    if not hmac.compare_digest(sig, _sign(body)):
        return None
    try:
        payload = json.loads(_b64decode(body).decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        return None
    if not isinstance(payload, dict) or int(payload.get("exp") or 0) < int(time.time()):
        return None
    return payload
