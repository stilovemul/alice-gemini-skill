"""Unit and webhook tests for the Alice Gemini skill."""

import asyncio
from typing import List, Optional, Tuple

from fastapi.testclient import TestClient

from app.config import Settings
from app.gemini_client import GeminiReply
from app.main import create_app


class FakeGeminiService:
    """In-memory mock for GeminiService."""

    def __init__(
        self,
        replies: Optional[List[str]] = None,
        *,
        raise_timeout: bool = False,
        raise_error: bool = False,
    ) -> None:
        self.replies = replies or ["Привет! Всё работает."]
        self.raise_timeout = raise_timeout
        self.raise_error = raise_error
        self.calls: List[Tuple[str, Optional[str]]] = []
        self._counter = 0

    async def ask(
        self,
        prompt: str,
        previous_interaction_id: Optional[str] = None,
    ) -> GeminiReply:
        self.calls.append((prompt, previous_interaction_id))
        if self.raise_timeout:
            raise asyncio.TimeoutError()
        if self.raise_error:
            raise RuntimeError("boom")

        idx = min(self._counter, len(self.replies) - 1)
        self._counter += 1
        return GeminiReply(
            text=self.replies[idx],
            interaction_id=f"int-{self._counter}",
        )


def _alice_payload(
    utterance: str,
    *,
    session_id: str = "sess-1",
    is_new: bool = False,
) -> dict:
    return {
        "version": "1.0",
        "session": {
            "session_id": session_id,
            "new": is_new,
        },
        "request": {
            "command": utterance.lower(),
            "original_utterance": utterance,
            "type": "SimpleUtterance",
        },
    }


def test_health_check() -> None:
    app = create_app(Settings(gemini_api_key="test"), FakeGeminiService())
    client = TestClient(app)
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json()["status"] == "ok"


def test_ping_returns_pong() -> None:
    app = create_app(Settings(gemini_api_key="test"), FakeGeminiService())
    client = TestClient(app)
    resp = client.post("/alice", json=_alice_payload("ping", is_new=True))
    assert resp.status_code == 200
    data = resp.json()
    assert data["response"]["text"] == "pong"
    assert data["response"]["end_session"] is True


def test_new_session_greeting() -> None:
    app = create_app(Settings(gemini_api_key="test"), FakeGeminiService())
    client = TestClient(app)
    resp = client.post("/alice", json=_alice_payload("", is_new=True))
    assert resp.status_code == 200
    data = resp.json()
    assert "Джемини" in data["response"]["text"]
    assert data["response"]["end_session"] is False


def test_multi_turn_preserves_interaction_id() -> None:
    fake = FakeGeminiService(replies=["Первый ответ.", "Второй ответ."])
    app = create_app(Settings(gemini_api_key="test"), fake)
    client = TestClient(app)

    r1 = client.post("/alice", json=_alice_payload("Привет", session_id="s1", is_new=True))
    assert r1.status_code == 200
    assert r1.json()["response"]["text"] == "Первый ответ."

    r2 = client.post("/alice", json=_alice_payload("А дальше?", session_id="s1", is_new=False))
    assert r2.status_code == 200
    assert r2.json()["response"]["text"] == "Второй ответ."
    assert fake.calls == [("Привет", None), ("А дальше?", "int-1")]


def test_markdown_cleaned_and_long_reply_split() -> None:
    long_text = (
        "## Заголовок\n"
        "- **Пункт 1**: " + ("Это длинное предложение для проверки озвучки. " * 25)
    )
    fake = FakeGeminiService(replies=[long_text])
    app = create_app(Settings(gemini_api_key="test", max_tts_chars=250), fake)
    client = TestClient(app)

    r1 = client.post("/alice", json=_alice_payload("Расскажи подробно", session_id="s2", is_new=True))
    data1 = r1.json()
    assert "**" not in data1["response"]["text"]
    assert "##" not in data1["response"]["text"]
    assert len(data1["response"]["text"]) <= 250
    assert data1["response"]["buttons"][0]["title"] == "Дальше"

    r2 = client.post("/alice", json=_alice_payload("дальше", session_id="s2", is_new=False))
    data2 = r2.json()
    assert len(data2["response"]["text"]) <= 250
    assert len(fake.calls) == 1  # continuation served from session without extra API call


def test_exit_command_ends_session() -> None:
    app = create_app(Settings(gemini_api_key="test"), FakeGeminiService())
    client = TestClient(app)
    resp = client.post("/alice", json=_alice_payload("хватит", session_id="s3", is_new=False))
    assert resp.status_code == 200
    assert resp.json()["response"]["end_session"] is True


def test_timeout_returns_graceful_fallback() -> None:
    fake = FakeGeminiService(raise_timeout=True)
    app = create_app(Settings(gemini_api_key="test"), fake)
    client = TestClient(app)
    resp = client.post("/alice", json=_alice_payload("Сложный вопрос", is_new=True))
    assert resp.status_code == 200
    assert "не успел ответить" in resp.json()["response"]["text"]
    assert resp.json()["response"]["end_session"] is False


def test_repeat_and_reset_context_commands() -> None:
    fake = FakeGeminiService(replies=["Первый ответ.", "Свежий ответ."])
    app = create_app(Settings(gemini_api_key="test"), fake)
    client = TestClient(app)

    r1 = client.post("/alice", json=_alice_payload("Вопрос 1", session_id="s-cmd", is_new=True))
    assert r1.json()["response"]["text"] == "Первый ответ."

    r_rep = client.post("/alice", json=_alice_payload("повтори", session_id="s-cmd", is_new=False))
    assert r_rep.json()["response"]["text"] == "Первый ответ."
    assert len(fake.calls) == 1

    r_rst = client.post("/alice", json=_alice_payload("новый диалог", session_id="s-cmd", is_new=False))
    assert "сброшен" in r_rst.json()["response"]["text"].lower()

    r2 = client.post("/alice", json=_alice_payload("Вопрос 2", session_id="s-cmd", is_new=False))
    assert r2.json()["response"]["text"] == "Свежий ответ."
    assert fake.calls[-1] == ("Вопрос 2", None)

