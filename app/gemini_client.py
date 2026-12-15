"""Gemini API client wrapper using the official google-genai Interactions API."""

import asyncio
from dataclasses import dataclass
from typing import Optional

from google import genai

from app.config import Settings


@dataclass(frozen=True)
class GeminiReply:
    """Result returned from a Gemini interaction turn."""

    text: str
    interaction_id: Optional[str]


class GeminiService:
    """Thread-safe async wrapper around google-genai Interactions API."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._client: Optional[genai.Client] = None

    def _get_client(self) -> genai.Client:
        if not self._settings.gemini_api_key:
            raise RuntimeError("GEMINI_API_KEY is not configured")
        if self._client is None:
            self._client = genai.Client(api_key=self._settings.gemini_api_key)
        return self._client

    def warmup(self) -> None:
        """Pre-initialize the SDK client at startup if API key is present."""
        if self._settings.gemini_api_key:
            self._get_client()

    def _create_interaction_sync(
        self,
        prompt: str,
        previous_interaction_id: Optional[str],
    ) -> GeminiReply:
        client = self._get_client()
        kwargs = {
            "model": self._settings.gemini_model,
            "input": prompt,
            "system_instruction": self._settings.system_instruction,
            "generation_config": {
                "thinking_level": self._settings.gemini_thinking_level,
                "max_output_tokens": self._settings.max_output_tokens,
            },
            "timeout": self._settings.gemini_timeout_seconds,
        }
        if previous_interaction_id:
            kwargs["previous_interaction_id"] = previous_interaction_id

        try:
            interaction = client.interactions.create(**kwargs)
        except Exception:
            if not previous_interaction_id:
                raise
            # Fallback to a fresh interaction if the previous_interaction_id expired/failed.
            kwargs.pop("previous_interaction_id", None)
            interaction = client.interactions.create(**kwargs)

        text = (interaction.output_text or "").strip()
        return GeminiReply(text=text, interaction_id=getattr(interaction, "id", None))

    async def ask(
        self,
        prompt: str,
        previous_interaction_id: Optional[str] = None,
    ) -> GeminiReply:
        """Send a user utterance to Gemini with a strict timeout for Alice."""
        return await asyncio.wait_for(
            asyncio.to_thread(self._create_interaction_sync, prompt, previous_interaction_id),
            timeout=self._settings.gemini_timeout_seconds,
        )
