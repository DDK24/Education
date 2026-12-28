"""语音合成服务：把大模型回复转成自然年轻音色的音频（MP3）。

- 使用 edge-tts（Microsoft Edge 神经网络语音，无需额外 API Key）；
- 默认音色：女声 zh-CN-XiaoyiNeural（晓伊 · 年轻自然）、男声 zh-CN-YunxiNeural（云希 · 年轻自然）；
- 合成结果按「音色 + 文本」哈希缓存到 server/data/tts_cache/，重复播放零延迟；
- 未启用 / 网络失败 / 超时统一抛出 503 ApiError，由前端自动回落到浏览器 Web Speech 语音。
"""
from __future__ import annotations

import asyncio
import hashlib
from typing import Any

try:  # edge-tts 为可选依赖：未安装时语音接口返回 503，前端自动回落浏览器播报
    import edge_tts
except Exception:  # noqa: BLE001
    edge_tts = None  # type: ignore[assignment]

from ..config import DATA_DIR, settings
from ..errors import ApiError

CACHE_DIR = DATA_DIR / "tts_cache"
CACHE_DIR.mkdir(parents=True, exist_ok=True)

MAX_TEXT_LEN = 600
_SYNTH_TIMEOUT = 15.0

# 可选音色（id → 展示名）
VOICE_LABELS: dict[str, str] = {
    "zh-CN-XiaoyiNeural": "晓伊 · 年轻女声",
    "zh-CN-XiaoxiaoNeural": "晓晓 · 温柔女声",
    "zh-CN-XiaomoNeural": "晓墨 · 知性女声",
    "zh-CN-XiaohanNeural": "晓涵 · 清甜女声",
    "zh-CN-YunxiNeural": "云希 · 年轻男声",
    "zh-CN-YunyangNeural": "云阳 · 沉稳男声",
    "zh-CN-YunxiaNeural": "云夏 · 少年音",
}


def resolve_voice(gender: str | None = None, voice: str | None = None) -> str:
    if voice and voice in VOICE_LABELS:
        return voice
    if (gender or "").strip() == "男":
        return settings.tts_voice_male
    return settings.tts_voice_female


def list_voices() -> list[dict[str, str]]:
    out = []
    for vid, label in VOICE_LABELS.items():
        out.append(
            {
                "id": vid,
                "label": label,
                "gender": "女" if vid.startswith("zh-CN-Xiao") else "男",
                "default": vid in (settings.tts_voice_female, settings.tts_voice_male),
            }
        )
    return out


async def _synthesize_edge(text: str, voice: str) -> bytes:
    if edge_tts is None:
        raise ApiError("语音合成组件未安装（edge-tts），请安装依赖后重试", 503)
    communicate = edge_tts.Communicate(text, voice, rate="+4%", pitch="+3Hz")
    chunks: list[bytes] = []
    async for chunk in communicate.stream():
        if chunk.get("type") == "audio" and chunk.get("data"):
            chunks.append(chunk["data"])
    return b"".join(chunks)


async def synthesize(text: str, gender: str | None = None, voice: str | None = None) -> tuple[bytes, str]:
    """合成语音，返回 (mp3 字节, 实际使用的音色 id)。"""
    if not settings.tts_enabled:
        raise ApiError("语音合成未启用", 503)
    cleaned = " ".join((text or "").split())[:MAX_TEXT_LEN].strip()
    if not cleaned:
        raise ApiError("语音文本不能为空")

    resolved = resolve_voice(gender, voice)
    cache_key = hashlib.sha1(f"{resolved}|{cleaned}".encode("utf-8")).hexdigest()
    cache_path = CACHE_DIR / f"{cache_key}.mp3"
    if cache_path.exists() and cache_path.stat().st_size > 0:
        return cache_path.read_bytes(), resolved

    try:
        audio = await asyncio.wait_for(_synthesize_edge(cleaned, resolved), timeout=_SYNTH_TIMEOUT)
    except asyncio.TimeoutError as exc:
        raise ApiError("语音合成超时，请重试或使用浏览器播报", 503) from exc
    except Exception as exc:  # noqa: BLE001 - 任何失败都转成可降级错误
        raise ApiError("语音合成服务暂时不可用，请稍后重试", 503) from exc
    if not audio:
        raise ApiError("语音合成失败：空音频", 503)

    try:
        tmp = cache_path.with_suffix(".tmp")
        tmp.write_bytes(audio)
        tmp.replace(cache_path)
    except OSError:
        pass
    return audio, resolved


__all__ = ["synthesize", "resolve_voice", "list_voices", "VOICE_LABELS"]
