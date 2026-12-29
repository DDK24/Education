"""语音转文字服务：复用火山方舟 API Key，调用方舟音频理解模型转写。

- 输入：前端 MediaRecorder 录制的音频（webm / ogg / m4a / mp3 / wav 等）；
- 通过 ffmpeg 统一转成 16k 单声道 wav 后按 Base64 传给方舟 Chat API；
- 未配置 LLM_API_KEY 或模型不可用时抛出 ApiError，由前端提示并保留文字输入兜底。
"""
from __future__ import annotations

import asyncio
import base64
import subprocess
import tempfile
from pathlib import Path

import httpx

from ..config import settings
from ..errors import ApiError

MAX_AUDIO_BYTES = 20 * 1024 * 1024
MAX_TEXT_CHARS = 1000


def _convert_to_wav(data: bytes, suffix: str) -> bytes:
    """用 ffmpeg 把任意浏览器录音格式转成 16k 单声道 wav。"""
    with tempfile.TemporaryDirectory(prefix="asr_") as tmp:
        src = Path(tmp) / f"input{suffix}"
        dst = Path(tmp) / "output.wav"
        src.write_bytes(data)
        try:
            proc = subprocess.run(
                [
                    "ffmpeg",
                    "-hide_banner",
                    "-loglevel",
                    "error",
                    "-y",
                    "-i",
                    str(src),
                    "-vn",
                    "-ac",
                    "1",
                    "-ar",
                    "16000",
                    "-f",
                    "wav",
                    str(dst),
                ],
                capture_output=True,
                timeout=30,
                check=False,
            )
        except FileNotFoundError as exc:
            raise ApiError("服务器未安装 ffmpeg，无法转换录音格式", 503) from exc
        except subprocess.TimeoutExpired as exc:
            raise ApiError("音频转换超时，请缩短录音后重试", 400) from exc
        if proc.returncode != 0 or not dst.exists() or dst.stat().st_size <= 44:
            raise ApiError("音频格式无法识别，请重新录音", 400)
        return dst.read_bytes()


def _extract_text(payload: dict) -> str:
    choices = payload.get("choices") or []
    if not choices:
        return ""
    message = choices[0].get("message") or {}
    content = message.get("content")
    if isinstance(content, list):
        content = "".join(str(part.get("text", "")) for part in content if isinstance(part, dict))
    text = str(content or "").strip()
    # 去掉模型偶尔包裹的引号，并限制长度
    if len(text) >= 2 and text[0] in "“\"'「" and text[-1] in "”\"'」":
        text = text[1:-1].strip()
    return text[:MAX_TEXT_CHARS]


async def transcribe(data: bytes, suffix: str = ".webm") -> str:
    """把录音字节转写成中文文本。"""
    if not settings.llm_api_key:
        raise ApiError("未配置语音转文字模型（请在 server/.env 填写 LLM_API_KEY）", 503)
    if not data:
        raise ApiError("录音内容为空，请重新录音", 400)
    if len(data) > MAX_AUDIO_BYTES:
        raise ApiError("录音文件过大，请缩短单次录音时长", 400)

    wav = await asyncio.to_thread(_convert_to_wav, data, suffix)
    if len(wav) > MAX_AUDIO_BYTES * 2:
        raise ApiError("录音时长过长，请缩短单次录音后重试", 400)
    audio_b64 = base64.b64encode(wav).decode("ascii")

    body = {
        "model": settings.asr_model,
        "messages": [
            {
                "role": "user",
                "content": [
                    {"type": "input_audio", "input_audio": {"data": audio_b64, "format": "wav"}},
                    {
                        "type": "text",
                        "text": "请准确转写这段音频中的口语内容，只输出转写后的文本，不要输出解释、引号或任何额外说明。",
                    },
                ],
            }
        ],
        "temperature": 0,
        "max_tokens": 512,
    }
    url = f"{settings.llm_base_url.rstrip('/')}/chat/completions"
    try:
        async with httpx.AsyncClient(timeout=settings.asr_timeout) as client:
            resp = await client.post(
                url,
                headers={"Authorization": f"Bearer {settings.llm_api_key}", "Content-Type": "application/json"},
                json=body,
            )
    except httpx.TimeoutException as exc:
        raise ApiError("语音识别超时，请重试", 504) from exc
    except httpx.HTTPError as exc:
        raise ApiError("语音识别服务连接失败，请稍后重试", 502) from exc

    if resp.status_code != 200:
        detail = ""
        try:
            err = resp.json().get("error") or {}
            detail = str(err.get("message") or "")
        except Exception:  # noqa: BLE001
            detail = resp.text[:200]
        if resp.status_code in (401, 403, 404):
            raise ApiError(f"语音识别模型不可用，请确认方舟已开通 {settings.asr_model}（{detail or resp.status_code}）", 503)
        raise ApiError(f"语音识别失败，请稍后重试（{detail or resp.status_code}）", 502)

    try:
        text = _extract_text(resp.json())
    except Exception as exc:  # noqa: BLE001
        raise ApiError("语音识别返回格式异常，请重试", 502) from exc
    if not text:
        raise ApiError("没有识别到语音内容，请靠近麦克风重试", 422)
    return text


__all__ = ["transcribe"]
