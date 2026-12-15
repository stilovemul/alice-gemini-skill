"""Application configuration loaded from environment variables."""

from dataclasses import dataclass
import os


DEFAULT_SYSTEM_INSTRUCTION = (
    "Ты голосовой ассистент Джемини, работающий внутри Яндекс Алисы. "
    "Отвечай на русском языке сразу по делу, живым разговорным языком, без вводных фраз вроде «Конечно!» или «Отличный вопрос!». "
    "Текст должен легко звучать при озвучке вслух: не используй Markdown, звёздочки, решётки, таблицы, ссылки и списки со спецсимволами. "
    "Укладывайся в 2–4 коротких предложения, если пользователь сам не просит подробный разбор."
)


@dataclass(frozen=True)
class Settings:
    """Runtime settings for the Alice Gemini webhook."""

    gemini_api_key: str
    gemini_model: str = "gemini-3.5-flash-lite"
    gemini_thinking_level: str = "minimal"
    gemini_timeout_seconds: float = 3.8
    max_output_tokens: int = 350
    max_tts_chars: int = 950
    session_ttl_seconds: int = 1800
    system_instruction: str = DEFAULT_SYSTEM_INSTRUCTION


def load_settings() -> Settings:
    """Load settings from environment variables with safe defaults."""
    return Settings(
        gemini_api_key=os.getenv("GEMINI_API_KEY", "").strip(),
        gemini_model=os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite").strip()
        or "gemini-3.5-flash-lite",
        gemini_thinking_level=os.getenv("GEMINI_THINKING_LEVEL", "minimal").strip() or "minimal",
        gemini_timeout_seconds=float(os.getenv("GEMINI_TIMEOUT_SECONDS", "3.8")),
        max_output_tokens=int(os.getenv("MAX_OUTPUT_TOKENS", "350")),
        max_tts_chars=int(os.getenv("MAX_TTS_CHARS", "950")),
        session_ttl_seconds=int(os.getenv("SESSION_TTL_SECONDS", "1800")),
        system_instruction=os.getenv("SYSTEM_INSTRUCTION", DEFAULT_SYSTEM_INSTRUCTION).strip()
        or DEFAULT_SYSTEM_INSTRUCTION,
    )
