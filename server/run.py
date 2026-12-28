"""一键启动完整系统：同一个进程同时提供 /api 接口与前端页面（server/static）。

用法：
    cd server
    python run.py                # 默认 http://127.0.0.1:8000
    PORT=9000 python run.py      # 指定端口

启动后：
    系统首页   http://127.0.0.1:8000/
    接口文档   http://127.0.0.1:8000/docs
"""
from __future__ import annotations

import os

import uvicorn


def main() -> None:
    host = os.getenv("HOST", "127.0.0.1")
    port = int(os.getenv("PORT", "8000"))
    print(f"智能陪练系统已启动：http://{host}:{port}/   （接口文档：http://{host}:{port}/docs）")
    uvicorn.run("app.main:app", host=host, port=port, reload=False)


if __name__ == "__main__":
    main()
