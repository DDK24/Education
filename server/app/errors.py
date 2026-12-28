"""统一业务异常：路由层转换为 {message, code} 响应。"""
from __future__ import annotations


class ApiError(Exception):
    def __init__(self, message: str, status: int = 400):
        super().__init__(message)
        self.message = message
        self.status = status
