"""FastAPI webhook for the Yandex Alice private Gemini skill."""

import asyncio
import logging
from typing import Any, Dict, List, Optional

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.config import Settings, load_settings
from app.gemini_client import GeminiService
from app.session_store import SessionStore
from app.text_utils import clean_markdown_for_tts, split_for_alice


logger = logging.getLogger("alice_gemini")
logging.basicConfig(level=logging.INFO)

EXIT_COMMANDS = {"выход", "выйти", "хватит", "стоп", "пока", "закончить", "до свидания"}
CONTINUE_COMMANDS = {"дальше", "продолжи", "продолжить", "еще", "ещё", "далее"}


def _build_alice_response(
    payload: Dict[str, Any],
    text: str,
    *,
    tts: Optional[str] = None,
    end_session: bool = False,
    buttons: Optional[List[Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    response_body: Dict[str, Any] = {
        "text": text,
        "tts": tts or text,
        "end_session": end_session,
    }
    if buttons:
        response_body["buttons"] = buttons

    return {
        "version": payload.get("version", "1.0"),
        "session": payload.get("session", {}),
        "response": response_body,
    }


def create_app(
    settings: Optional[Settings] = None,
    gemini_service: Optional[GeminiService] = None,
) -> FastAPI:
    """Create and configure the FastAPI application."""
    cfg = settings or load_settings()
    service = gemini_service or GeminiService(cfg)
    store = SessionStore(ttl_seconds=cfg.session_ttl_seconds)

    app = FastAPI(title="Alice Gemini Skill", version="1.0.0")

    @app.get("/")
    @app.get("/health")
    async def health() -> Dict[str, str]:
        return {"status": "ok", "model": cfg.gemini_model}

    async def _handle_alice(request: Request) -> JSONResponse:
        payload: Dict[str, Any] = await request.json()
        req = payload.get("request", {}) or {}
        session = payload.get("session", {}) or {}

        session_id = str(session.get("session_id") or "default")
        is_new = bool(session.get("new"))
        raw_utterance = str(req.get("original_utterance") or req.get("command") or "").strip()
        normalized = raw_utterance.lower().strip(" .!?")

        # 1. Yandex Dialogs health-check ping
        if normalized == "ping":
            return JSONResponse(_build_alice_response(payload, "pong", end_session=True))

        # 2. New session without an immediate question
        if is_new:
            state = store.reset(session_id)
            if not raw_utterance:
                return JSONResponse(
                    _build_alice_response(
                        payload,
                        "Привет! Я Джемини. Спроси меня о чём угодно, а чтобы выйти, скажи «хватит».",
                    )
                )
        else:
            state = store.get(session_id)

        # 3. Exit intent
        if normalized in EXIT_COMMANDS:
            store.delete(session_id)
            return JSONResponse(
                _build_alice_response(payload, "До связи! Если что, зови.", end_session=True)
            )

        # 4. Continuation of a long previous reply
        if normalized in CONTINUE_COMMANDS and state.pending_continuation:
            chunk, remainder = split_for_alice(state.pending_continuation, cfg.max_tts_chars)
            state.pending_continuation = remainder
            buttons = [{"title": "Дальше", "hide": True}] if remainder else None
            return JSONResponse(_build_alice_response(payload, chunk, buttons=buttons))

        if not raw_utterance:
            return JSONResponse(
                _build_alice_response(payload, "Я не расслышала вопрос. Повтори, пожалуйста.")
            )

        # 5. Call Gemini API with strict timeout guard
        try:
            reply = await service.ask(
                raw_utterance,
                previous_interaction_id=state.previous_interaction_id,
            )
            if reply.interaction_id:
                state.previous_interaction_id = reply.interaction_id

            cleaned = clean_markdown_for_tts(reply.text)
            if not cleaned:
                cleaned = "Не удалось сформулировать ответ. Попробуй перефразировать вопрос."

            chunk, remainder = split_for_alice(cleaned, cfg.max_tts_chars)
            state.pending_continuation = remainder
            buttons = [{"title": "Дальше", "hide": True}] if remainder else None
            return JSONResponse(_build_alice_response(payload, chunk, buttons=buttons))
        except asyncio.TimeoutError:
            logger.warning("Gemini API timeout after %.2fs", cfg.gemini_timeout_seconds)
            return JSONResponse(
                _build_alice_response(
                    payload,
                    "Извини, я немного задумался и не успел ответить вовремя. Повтори вопрос, пожалуйста.",
                )
            )
        except Exception as exc:
            logger.exception("Gemini API error: %s", exc)
            return JSONResponse(
                _build_alice_response(
                    payload,
                    "Произошла ошибка при обращении к Джемини. Попробуй ещё раз через пару секунд.",
                )
            )

    @app.post("/alice")
    @app.post("/")
    async def alice_webhook(request: Request) -> JSONResponse:
        return await _handle_alice(request)

    return app


app = create_app()
