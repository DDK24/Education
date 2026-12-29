"""应用配置：读取环境变量与 server/.env。"""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"


def _load_dotenv(path: Path) -> None:
    """极简 .env 加载器：不覆盖已存在的环境变量。"""
    if not path.exists():
        return
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


_load_dotenv(BASE_DIR / ".env")


def _default_database_url() -> str:
    return f"sqlite:///{(DATA_DIR / 'education.db').as_posix()}"


DEFAULT_LLM_BASE_URL = "https://ark.cn-beijing.volces.com/api/v3"


def normalize_llm_base_url(url: str) -> str:
    """容错：允许误填完整接口地址（如 .../api/v3/responses、.../chat/completions），统一归一为 base。"""
    base = (url or "").strip().rstrip("/")
    for suffix in ("/chat/completions", "/responses", "/embeddings"):
        if base.endswith(suffix):
            base = base[: -len(suffix)]
            break
    return base or DEFAULT_LLM_BASE_URL


DEFAULT_COMPLIANCE_WORDS = (
    "保本",
    "保收益",
    "稳赚不赔",
    "零风险",
    "无风险",
    "保证收益",
    "承诺收益",
    "必赚",
    "包赚",
    "刚性兑付",
    "内幕消息",
)


@dataclass(frozen=True)
class Settings:
    app_name: str
    database_url: str
    cors_origins: tuple[str, ...]
    llm_api_key: str
    llm_base_url: str
    llm_model: str
    llm_timeout: float
    asr_model: str
    asr_timeout: float
    stream_asr_ws_url: str
    stream_asr_app_id: str
    stream_asr_access_token: str
    stream_asr_model: str
    eval_delay_ms: int
    tts_enabled: bool
    tts_voice_female: str
    tts_voice_male: str
    auth_secret: str
    token_ttl_hours: int
    rate_limit_per_min: int
    login_rate_limit_per_min: int
    compliance_words: tuple[str, ...]
    admin_username: str

    @property
    def llm_enabled(self) -> bool:
        return bool(self.llm_api_key)

    @property
    def ai_provider(self) -> str:
        return "llm" if self.llm_enabled else "demo"


def load_settings() -> Settings:
    origins = tuple(o.strip() for o in os.getenv("CORS_ORIGINS", "*").split(",") if o.strip())
    return Settings(
        app_name=os.getenv("APP_NAME", "智能陪练系统 Demo API"),
        database_url=os.getenv("DATABASE_URL", _default_database_url()),
        cors_origins=origins or ("*",),
        llm_api_key=os.getenv("LLM_API_KEY", "").strip(),
        llm_base_url=normalize_llm_base_url(os.getenv("LLM_BASE_URL", DEFAULT_LLM_BASE_URL)),
        llm_model=os.getenv("LLM_MODEL", "gpt-4o-mini"),
        llm_timeout=float(os.getenv("LLM_TIMEOUT", "60")),
        asr_model=os.getenv("ASR_MODEL", "doubao-seed-2-1-lite-260915").strip() or "doubao-seed-2-1-lite-260915",
        asr_timeout=float(os.getenv("ASR_TIMEOUT", "45")),
        stream_asr_ws_url=os.getenv("STREAM_ASR_WS_URL", "").strip(),
        stream_asr_app_id=os.getenv("STREAM_ASR_APP_ID", "").strip(),
        stream_asr_access_token=os.getenv("STREAM_ASR_ACCESS_TOKEN", "").strip(),
        stream_asr_model=os.getenv("STREAM_ASR_MODEL", "seed-asr-realtime-2.5-261225").strip()
        or "seed-asr-realtime-2.5-261225",
        eval_delay_ms=int(os.getenv("EVAL_DELAY_MS", "1100")),
        tts_enabled=os.getenv("TTS_ENABLED", "true").strip().lower() not in ("0", "false", "off", "no"),
        tts_voice_female=os.getenv("TTS_VOICE_FEMALE", "zh-CN-XiaoyiNeural").strip() or "zh-CN-XiaoyiNeural",
        tts_voice_male=os.getenv("TTS_VOICE_MALE", "zh-CN-YunxiNeural").strip() or "zh-CN-YunxiNeural",
        auth_secret=os.getenv("AUTH_SECRET", "smart-trainer-demo-secret-change-me").strip() or "smart-trainer-demo-secret-change-me",
        token_ttl_hours=int(os.getenv("TOKEN_TTL_HOURS", "24")),
        rate_limit_per_min=int(os.getenv("RATE_LIMIT_PER_MIN", "600")),
        login_rate_limit_per_min=int(os.getenv("LOGIN_RATE_LIMIT_PER_MIN", "30")),
        compliance_words=tuple(
            w.strip()
            for w in os.getenv("COMPLIANCE_WORDS", ",".join(DEFAULT_COMPLIANCE_WORDS)).replace("，", ",").split(",")
            if w.strip()
        ) or DEFAULT_COMPLIANCE_WORDS,
        admin_username=os.getenv("ADMIN_USERNAME", "admin").strip() or "admin",
    )


settings = load_settings()
