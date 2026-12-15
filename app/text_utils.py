"""Text normalization and chunking utilities for Yandex Alice TTS."""

import re
from typing import Optional, Tuple


_MARKDOWN_LINK_RE = re.compile(r"\[([^\]]+)\]\([^)]+\)")
_CODE_BLOCK_RE = re.compile(r"```[\s\S]*?```")
_INLINE_CODE_RE = re.compile(r"`([^`]+)`")
_HEADING_RE = re.compile(r"^\s{0,3}#{1,6}\s+", flags=re.MULTILINE)
_BULLET_RE = re.compile(r"^\s*[-*•]\s+", flags=re.MULTILINE)
_BOLD_ITALIC_RE = re.compile(r"(\*{1,3}|_{1,3}|~~)")
_WHITESPACE_RE = re.compile(r"[ \t]+")
_MULTI_NEWLINE_RE = re.compile(r"\n{2,}")


def clean_markdown_for_tts(text: str) -> str:
    """Strip Markdown formatting so Alice TTS reads the response naturally."""
    if not text:
        return ""

    cleaned = _CODE_BLOCK_RE.sub(" ", text)
    cleaned = _MARKDOWN_LINK_RE.sub(r"\1", cleaned)
    cleaned = _INLINE_CODE_RE.sub(r"\1", cleaned)
    cleaned = _HEADING_RE.sub("", cleaned)
    cleaned = _BULLET_RE.sub("", cleaned)
    cleaned = _BOLD_ITALIC_RE.sub("", cleaned)
    cleaned = cleaned.replace("\r\n", "\n")
    cleaned = _MULTI_NEWLINE_RE.sub(". ", cleaned)
    cleaned = cleaned.replace("\n", " ")
    cleaned = _WHITESPACE_RE.sub(" ", cleaned).strip()
    return cleaned


def split_for_alice(text: str, max_chars: int = 950) -> Tuple[str, Optional[str]]:
    """Split text into a TTS-safe chunk and an optional continuation remainder."""
    normalized = text.strip()
    if len(normalized) <= max_chars:
        return normalized, None

    # Reserve space for the continuation hint.
    suffix = " Сказать дальше?"
    limit = max(100, max_chars - len(suffix))
    candidate = normalized[:limit]

    # Prefer splitting at the end of a sentence.
    split_pos = max(
        candidate.rfind(". "),
        candidate.rfind("! "),
        candidate.rfind("? "),
    )
    if split_pos >= limit // 2:
        cut = split_pos + 1
    else:
        space_pos = candidate.rfind(" ")
        cut = space_pos if space_pos >= limit // 2 else limit

    head = normalized[:cut].rstrip()
    tail = normalized[cut:].lstrip()
    if not tail:
        return head, None
    return f"{head}{suffix}", tail
