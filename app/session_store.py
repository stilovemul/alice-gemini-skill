"""In-memory TTL session store for Alice dialog state."""

from dataclasses import dataclass
import time
from typing import Dict, Optional


@dataclass
class SessionState:
    """Tracks Gemini interaction chain, last reply, and pending long-response chunks."""

    previous_interaction_id: Optional[str] = None
    pending_continuation: Optional[str] = None
    last_response: Optional[str] = None
    updated_at: float = 0.0


class SessionStore:
    """Simple in-memory session storage with TTL cleanup."""

    def __init__(self, ttl_seconds: int = 1800) -> None:
        self._ttl_seconds = ttl_seconds
        self._sessions: Dict[str, SessionState] = {}

    def _evict_expired(self, now: float) -> None:
        expired = [
            sid
            for sid, state in self._sessions.items()
            if now - state.updated_at > self._ttl_seconds
        ]
        for sid in expired:
            del self._sessions[sid]

    def get(self, session_id: str) -> SessionState:
        """Return existing session state or create a fresh one."""
        now = time.monotonic()
        self._evict_expired(now)
        state = self._sessions.get(session_id)
        if state is None:
            state = SessionState(updated_at=now)
            self._sessions[session_id] = state
        else:
            state.updated_at = now
        return state

    def reset(self, session_id: str) -> SessionState:
        """Clear and return a fresh session state."""
        now = time.monotonic()
        self._evict_expired(now)
        state = SessionState(updated_at=now)
        self._sessions[session_id] = state
        return state

    def delete(self, session_id: str) -> None:
        """Remove a session if present."""
        self._sessions.pop(session_id, None)
