"""流式语音识别代理：浏览器 WebSocket ⇄ 火山豆包 Seed-ASR Realtime。

协议：
- 浏览器 → 后端：{"type":"audio","audio":"<base64 PCM s16le 16k>"}、{"type":"stop"}
- 后端 → 浏览器：{"type":"partial","text":"..."}、{"type":"completed","text":"...","audioUrl":"/api/files/audio/..."}、{"type":"error","message":"..."}
- 后端 ⇄ 火山：session.create + input_audio_buffer.append，服务端 VAD 自动分句返回 partial/completed。
"""
from __future__ import annotations

import asyncio
import base64
import json
import struct
import uuid

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from ..config import DATA_DIR, settings
from ..security import decode_token

router = APIRouter(prefix="/api", tags=["语音"])

AUDIO_DIR = DATA_DIR / "uploads" / "audio"
SAMPLE_RATE = 16000
MAX_SESSION_BYTES = 60 * 16000 * 2


def _to_wav(pcm: bytes, rate: int = SAMPLE_RATE) -> bytes:
    header = struct.pack(
        "<4sI4s4sIHHIIHH4sI",
        b"RIFF",
        36 + len(pcm),
        b"WAVE",
        b"fmt ",
        16,
        1,
        1,
        rate,
        rate * 2,
        2,
        16,
        b"data",
        len(pcm),
    )
    return header + pcm


def _save_wav(pcm: bytes) -> str:
    AUDIO_DIR.mkdir(parents=True, exist_ok=True)
    name = f"stream_{uuid.uuid4().hex}.wav"
    (AUDIO_DIR / name).write_bytes(_to_wav(pcm))
    return f"/api/files/audio/{name}"


def _create_event() -> str:
    payload = {
        "type": "session.create",
        "event_id": "create_vad",
        "session": {
            "type": "transcription",
            "audio": {
                "input": {
                    "format": {"type": "pcm", "rate": SAMPLE_RATE},
                    "transcription": {"model": settings.stream_asr_model, "delay": "high"},
                    "turn_detection": {"type": "server_vad", "silence_duration_ms": 2000},
                }
            },
        },
        "extension": {"request": {"mode": "transcribe"}},
    }
    return json.dumps(payload, ensure_ascii=False)


@router.websocket("/asr/stream")
async def asr_stream(ws: WebSocket) -> None:
    token = (ws.query_params.get("token") or "").strip()
    if not decode_token(token):
        await ws.close(code=4401)
        return
    if not settings.stream_asr_ws_url or not settings.stream_asr_access_token:
        await ws.accept()
        await ws.send_json({"type": "error", "message": "未配置流式语音识别服务"})
        await ws.close()
        return
    try:
        import websockets
    except Exception:
        await ws.accept()
        await ws.send_json({"type": "error", "message": "服务器未安装 websockets 依赖"})
        await ws.close()
        return

    await ws.accept()
    pcm = bytearray()
    state = {
        "partial": "",
        "segments": [],
        "final_sent": False,
        "seg_start_ms": 0,
        "last_seg_end_byte": 0,
        "partial_sent": "",
    }

    try:
        async with websockets.connect(
            settings.stream_asr_ws_url,
            additional_headers={"Authorization": f"Bearer {settings.stream_asr_access_token}"},
            open_timeout=8,
            max_size=8 * 1024 * 1024,
        ) as upstream:
            await upstream.send(_create_event())

            async def upstream_reader() -> None:
                try:
                    async for raw in upstream:
                        try:
                            data = json.loads(raw)
                        except Exception:
                            continue
                        typ = str(data.get("type") or "")
                        if typ == "input_audio_buffer.speech_started":
                            try:
                                state["seg_start_ms"] = int(data.get("audio_start_ms") or 0)
                            except (TypeError, ValueError):
                                state["seg_start_ms"] = 0
                        elif typ.endswith("transcription.partial"):
                            text = str(data.get("partial_transcript") or "")
                            state["partial"] = text
                            combined = "".join(state["segments"]) + text
                            if not state["final_sent"] and combined != state["partial_sent"]:
                                state["partial_sent"] = combined
                                await ws.send_json({"type": "partial", "text": combined})
                        elif typ.endswith("transcription.completed"):
                            # 一句话结束：截取该句 PCM 保存原声，实时通知前端（电话免提模式自动发送）
                            text = str(data.get("transcript") or state["partial"] or "").strip()
                            state["partial"] = ""
                            end_byte = len(pcm)
                            start_byte = int(state["seg_start_ms"] * 32000 / 1000)
                            if start_byte < state["last_seg_end_byte"] or start_byte > end_byte - 3200:
                                start_byte = state["last_seg_end_byte"]
                            if end_byte - start_byte < 3200:
                                start_byte = max(0, end_byte - 6400)
                            seg_audio = bytes(pcm[start_byte:end_byte]) if end_byte > start_byte else b""
                            state["last_seg_end_byte"] = end_byte
                            state["seg_start_ms"] = 0
                            if text:
                                state["segments"].append(text)
                                seg_url = _save_wav(seg_audio) if seg_audio else ""
                                if not state["final_sent"]:
                                    await ws.send_json(
                                        {"type": "segment", "text": text, "audioUrl": seg_url, "itemId": data.get("item_id") or ""}
                                    )
                                    combined = "".join(state["segments"])
                                    await ws.send_json({"type": "partial", "text": combined})
                                    state["partial_sent"] = combined
                        elif typ == "error":
                            err = data.get("error") or {}
                            msg = str(err.get("message") or "流式语音识别失败")
                            if not state["final_sent"]:
                                await ws.send_json({"type": "error", "message": msg})
                except Exception as exc:
                    if not state["final_sent"]:
                        try:
                            await ws.send_json({"type": "error", "message": f"流式语音识别连接已断开：{type(exc).__name__}"})
                        except Exception:
                            pass

            reader_task = asyncio.create_task(upstream_reader())
            try:
                while True:
                    try:
                        msg = await ws.receive_json()
                    except WebSocketDisconnect:
                        break
                    except Exception:
                        break
                    typ = msg.get("type")
                    if typ == "audio":
                        b64 = str(msg.get("audio") or "")
                        if not b64 or len(pcm) >= MAX_SESSION_BYTES:
                            continue
                        try:
                            chunk = base64.b64decode(b64)
                        except Exception:
                            continue
                        pcm.extend(chunk)
                        await upstream.send(
                            json.dumps({"type": "input_audio_buffer.append", "event_id": "a", "audio": b64})
                        )
                    elif typ == "stop":
                        silence = b"\x00" * (SAMPLE_RATE * 2)
                        for i in range(0, len(silence), 3200):
                            chunk = silence[i : i + 3200]
                            await upstream.send(
                                json.dumps(
                                    {
                                        "type": "input_audio_buffer.append",
                                        "event_id": "s",
                                        "audio": base64.b64encode(chunk).decode(),
                                    }
                                )
                            )
                            await asyncio.sleep(0.03)
                        # 给服务端 VAD 一点时间把最后一句转成 completed
                        await asyncio.sleep(1.2)
                        if not state["final_sent"]:
                            text = ("".join(state["segments"]) + state["partial"]).strip()
                            audio_url = _save_wav(bytes(pcm)) if pcm else ""
                            await ws.send_json({"type": "completed", "text": text, "audioUrl": audio_url})
                            state["final_sent"] = True
                        break
            finally:
                reader_task.cancel()
                try:
                    await ws.close()
                except Exception:
                    pass
    except Exception as exc:
        try:
            await ws.send_json({"type": "error", "message": f"无法连接流式语音识别服务：{type(exc).__name__}"})
            await ws.close()
        except Exception:
            pass
