"""语音合成接口：把 AI 回复文本转成音频（MP3 流）。"""
from __future__ import annotations

from fastapi import APIRouter, Depends, Response

from ..deps import get_current_user
from ..schemas import TtsRequest
from ..services import tts_service

router = APIRouter(prefix="/api", tags=["语音"], dependencies=[Depends(get_current_user)])


@router.post("/tts/synthesize")
async def synthesize_speech(payload: TtsRequest) -> Response:
    audio, voice = await tts_service.synthesize(payload.text, payload.gender, payload.voice)
    return Response(
        content=audio,
        media_type="audio/mpeg",
        headers={
            "Cache-Control": "public, max-age=86400",
            "X-TTS-Voice": voice,
        },
    )


@router.get("/tts/voices")
def tts_voices() -> list[dict]:
    return tts_service.list_voices()
