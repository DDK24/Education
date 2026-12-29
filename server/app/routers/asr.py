"""语音转文字接口：上传录音片段，返回识别文本。"""
from __future__ import annotations

import uuid
from pathlib import Path

from fastapi import APIRouter, Depends, File, UploadFile

from ..config import DATA_DIR
from ..deps import get_current_user
from ..errors import ApiError
from ..services import asr_service

router = APIRouter(prefix="/api", tags=["语音"], dependencies=[Depends(get_current_user)])

ALLOWED_EXTS = {".webm", ".ogg", ".wav", ".mp3", ".m4a", ".mp4", ".aac"}


@router.post("/asr/transcribe")
async def transcribe_audio(file: UploadFile = File(...)) -> dict:
    filename = file.filename or "speech.webm"
    ext = Path(filename).suffix.lower()
    if ext not in ALLOWED_EXTS:
        raise ApiError("录音格式仅支持 webm / ogg / wav / mp3 / m4a")
    data = await file.read()
    if not data:
        raise ApiError("录音内容为空")
    if len(data) > 30 * 1024 * 1024:
        raise ApiError("录音不能超过 30MB")
    # 保存原始录音片段，供学员消息发送后在气泡旁回放
    stored = f"voice_{uuid.uuid4().hex}{ext}"
    audio_dir = DATA_DIR / "uploads" / "audio"
    audio_dir.mkdir(parents=True, exist_ok=True)
    (audio_dir / stored).write_bytes(data)
    text = await asr_service.transcribe(data, ext)
    return {"text": text, "audioUrl": f"/api/files/audio/{stored}"}
