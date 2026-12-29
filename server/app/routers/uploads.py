"""图片上传与读取：任务封面、角色头像自定义素材。"""
from __future__ import annotations

import mimetypes
import re
import uuid
from pathlib import Path

from fastapi import APIRouter, Depends, File, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from ..config import DATA_DIR
from ..database import get_db
from ..deps import get_current_user, require_teacher
from ..errors import ApiError
from ..models import PracticeSession, User

router = APIRouter(prefix="/api", tags=["文件上传"])

IMAGE_DIR = DATA_DIR / "uploads" / "images"
IMAGE_DIR.mkdir(parents=True, exist_ok=True)
AUDIO_DIR = DATA_DIR / "uploads" / "audio"
AUDIO_DIR.mkdir(parents=True, exist_ok=True)
ALLOWED_IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".webp", ".gif"}
ALLOWED_AUDIO_EXTS = {".webm", ".ogg", ".wav", ".mp3", ".m4a"}
MAX_IMAGE_SIZE = 5 * 1024 * 1024
MAX_AUDIO_SIZE = 30 * 1024 * 1024
SAFE_NAME = re.compile(r"^[A-Za-z0-9_.-]+$")


@router.post("/uploads/image")
async def upload_image(
    file: UploadFile = File(...), _: User = Depends(require_teacher)
) -> dict:
    filename = file.filename or "image.png"
    ext = Path(filename).suffix.lower()
    if ext not in ALLOWED_IMAGE_EXTS:
        raise ApiError("仅支持 png / jpg / jpeg / webp / gif 图片")
    data = await file.read()
    if not data:
        raise ApiError("图片内容为空")
    if len(data) > MAX_IMAGE_SIZE:
        raise ApiError("图片不能超过 5MB")
    # 简单魔数校验，避免伪造扩展名
    if not _looks_like_image(data):
        raise ApiError("文件内容不是有效的图片")
    stored = f"img_{uuid.uuid4().hex}{ext}"
    IMAGE_DIR.mkdir(parents=True, exist_ok=True)
    (IMAGE_DIR / stored).write_bytes(data)
    return {"url": f"/api/files/{stored}", "key": stored, "size": len(data)}


def _looks_like_image(data: bytes) -> bool:
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return True
    if data.startswith(b"\xff\xd8\xff"):
        return True
    if data[:6] in (b"GIF87a", b"GIF89a"):
        return True
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return True
    return False


@router.post("/uploads/audio")
async def upload_audio_clip(
    file: UploadFile = File(...), _user: User = Depends(get_current_user)
) -> dict:
    """上传语音片段（学员文字消息的 TTS 音频 / 语音转写原始音频），返回可回放地址。"""
    filename = file.filename or "clip.mp3"
    ext = Path(filename).suffix.lower()
    if ext not in ALLOWED_AUDIO_EXTS:
        raise ApiError("音频格式仅支持 webm / ogg / wav / mp3 / m4a")
    data = await file.read()
    if not data:
        raise ApiError("音频内容为空")
    if len(data) > MAX_AUDIO_SIZE:
        raise ApiError("音频不能超过 30MB")
    stored = f"clip_{uuid.uuid4().hex}{ext}"
    AUDIO_DIR.mkdir(parents=True, exist_ok=True)
    (AUDIO_DIR / stored).write_bytes(data)
    return {"url": f"/api/files/audio/{stored}", "key": stored, "size": len(data)}


@router.post("/sessions/{session_id}/recording")
async def upload_recording(
    session_id: str,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict:
    """上传对练录音（P1）：绑定到练习会话，数据中心「对练录音」可回放。"""
    session = db.get(PracticeSession, session_id)
    if not session:
        raise ApiError("练习会话不存在或已过期", 404)
    is_teacher = getattr(user, "role", "student") in ("teacher", "admin")
    if not is_teacher and int(session.user_id or 0) != int(user.id):
        raise ApiError("无权为他人会话上传录音", 403)
    filename = file.filename or "recording.webm"
    ext = Path(filename).suffix.lower()
    if ext not in ALLOWED_AUDIO_EXTS:
        raise ApiError("录音格式仅支持 webm / ogg / wav / mp3 / m4a")
    data = await file.read()
    if not data:
        raise ApiError("录音内容为空")
    if len(data) > MAX_AUDIO_SIZE:
        raise ApiError("录音不能超过 30MB")
    stored = f"rec_{session_id}_{uuid.uuid4().hex[:8]}{ext}"
    AUDIO_DIR.mkdir(parents=True, exist_ok=True)
    (AUDIO_DIR / stored).write_bytes(data)
    ctx = dict(session.context or {})
    ctx["recordingUrl"] = f"/api/files/audio/{stored}"
    session.context = ctx
    db.commit()
    return {"url": ctx["recordingUrl"], "key": stored, "size": len(data)}


@router.get("/files/audio/{name}")
def get_audio(name: str) -> FileResponse:
    """公开读取对练录音（白名单文件名）。"""
    if not SAFE_NAME.match(name or "") or Path(name).suffix.lower() not in ALLOWED_AUDIO_EXTS:
        raise ApiError("文件不存在", 404)
    base = AUDIO_DIR.resolve()
    target = (base / name).resolve()
    if base not in target.parents or not target.is_file():
        raise ApiError("文件不存在", 404)
    media_type = mimetypes.guess_type(name)[0] or "application/octet-stream"
    return FileResponse(target, media_type=media_type, headers={"Cache-Control": "public, max-age=86400"})


@router.get("/files/{name}")
def get_image(name: str) -> FileResponse:
    """公开读取上传的图片（仅限 images 目录内的白名单文件名，供 <img> 直接引用）。"""
    if not SAFE_NAME.match(name or "") or Path(name).suffix.lower() not in ALLOWED_IMAGE_EXTS:
        raise ApiError("文件不存在", 404)
    base = IMAGE_DIR.resolve()
    target = (base / name).resolve()
    if base not in target.parents or not target.is_file():
        raise ApiError("文件不存在", 404)
    media_type = mimetypes.guess_type(name)[0] or "application/octet-stream"
    return FileResponse(target, media_type=media_type, headers={"Cache-Control": "public, max-age=86400"})
