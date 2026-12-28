"""OpenAI 兼容大模型客户端（火山引擎方舟 / 豆包、OpenAI 等通用）。

- 配置了 LLM_API_KEY 时启用，调用 {LLM_BASE_URL}/chat/completions；
- 兼容火山方舟：base_url 形如 https://ark.cn-beijing.volces.com/api/v3，model 可为推理接入点 ID；
- json_mode 时若服务端不支持 response_format（返回 4xx），自动去掉该字段重试一次；
- 超时、网络错误、非 2xx、空内容统一返回 None（原因记录在 last_error），由调用方回落到演示引擎；
- 不抛异常，避免单次模型故障影响演示链路。
"""
from __future__ import annotations

import json
from typing import Any, Iterator

import httpx

from ..config import Settings, settings as default_settings


def extract_json(text: str | None) -> dict[str, Any] | None:
    """从模型输出中提取 JSON 对象（容忍 ```json 代码块与前后说明文字）。"""
    if not text:
        return None
    raw = text.strip()
    if raw.startswith("```"):
        raw = raw.strip("`")
        if raw.lower().startswith("json"):
            raw = raw[4:]
    start, end = raw.find("{"), raw.rfind("}")
    if start < 0 or end <= start:
        return None
    try:
        data = json.loads(raw[start : end + 1])
        return data if isinstance(data, dict) else None
    except json.JSONDecodeError:
        return None


class LLMClient:
    def __init__(self, cfg: Settings | None = None):
        self._cfg = cfg or default_settings
        self.last_error: str = ""

    @property
    def enabled(self) -> bool:
        return bool(self._cfg.llm_api_key)

    @property
    def model(self) -> str:
        return self._cfg.llm_model

    @property
    def timeout(self) -> float:
        return self._cfg.llm_timeout

    def _request(self, payload: dict[str, Any]) -> str | None:
        headers = {
            "Authorization": f"Bearer {self._cfg.llm_api_key}",
            "Content-Type": "application/json",
        }
        try:
            with httpx.Client(timeout=self._cfg.llm_timeout) as client:
                resp = client.post(
                    f"{self._cfg.llm_base_url}/chat/completions",
                    headers=headers,
                    json=payload,
                )
                if resp.status_code >= 400:
                    self.last_error = f"HTTP {resp.status_code}: {resp.text[:160]}"
                    return None
                data = resp.json()
        except Exception as exc:  # noqa: BLE001 - 统一降级，不向上抛
            self.last_error = f"{type(exc).__name__}: {exc}"[:200]
            return None
        choices = data.get("choices") or []
        if not choices:
            self.last_error = "响应缺少 choices"
            return None
        content = (choices[0].get("message") or {}).get("content")
        if isinstance(content, str) and content.strip():
            return content
        self.last_error = "空响应"
        return None

    def chat(
        self,
        messages: list[dict[str, Any]],
        *,
        temperature: float = 0.7,
        max_tokens: int = 800,
        json_mode: bool = False,
    ) -> str | None:
        self.last_error = ""
        if not self.enabled:
            return None
        payload: dict[str, Any] = {
            "model": self._cfg.llm_model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
        if json_mode:
            payload["response_format"] = {"type": "json_object"}
        text = self._request(payload)
        if text is None and json_mode and self.last_error.startswith("HTTP 4"):
            # 部分模型/接入点不支持 response_format，去掉后重试一次
            payload.pop("response_format", None)
            self.last_error = ""
            text = self._request(payload)
        return text

    def stream_chat(
        self,
        messages: list[dict[str, Any]],
        *,
        temperature: float = 0.7,
        max_tokens: int = 800,
    ) -> Iterator[str]:
        """流式对话：逐段产出增量文本（OpenAI 兼容 SSE）。异常时静默结束，由调用方回落。"""
        self.last_error = ""
        if not self.enabled:
            return
        payload: dict[str, Any] = {
            "model": self._cfg.llm_model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
            "stream": True,
        }
        headers = {
            "Authorization": f"Bearer {self._cfg.llm_api_key}",
            "Content-Type": "application/json",
        }
        try:
            timeout = httpx.Timeout(self._cfg.llm_timeout, connect=min(10.0, self._cfg.llm_timeout))
            with httpx.Client(timeout=timeout) as client:
                with client.stream(
                    "POST",
                    f"{self._cfg.llm_base_url}/chat/completions",
                    headers=headers,
                    json=payload,
                ) as resp:
                    if resp.status_code >= 400:
                        body = resp.read().decode("utf-8", errors="ignore")
                        self.last_error = f"HTTP {resp.status_code}: {body[:160]}"
                        return
                    for line in resp.iter_lines():
                        if not line:
                            continue
                        line = line.strip()
                        if not line.startswith("data:"):
                            continue
                        data = line[5:].strip()
                        if data == "[DONE]":
                            break
                        try:
                            obj = json.loads(data)
                        except json.JSONDecodeError:
                            continue
                        choices = obj.get("choices") or []
                        if not choices:
                            continue
                        delta = (choices[0].get("delta") or {}).get("content")
                        if isinstance(delta, str) and delta:
                            yield delta
        except Exception as exc:  # noqa: BLE001 - 统一降级，不向上抛
            self.last_error = f"{type(exc).__name__}: {exc}"[:200]
            return


llm_client = LLMClient()
