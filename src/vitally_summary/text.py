from __future__ import annotations

import html
import re
from typing import Any


TAG_RE = re.compile(r"<[^>]+>")
SPACE_RE = re.compile(r"\s+")
SENTENCE_END_RE = re.compile(r"[.!?]+")


def clean_text(value: Any, *, max_len: int = 120) -> str:
    if value is None:
        return ""
    text = str(value)
    text = html.unescape(TAG_RE.sub(" ", text))
    text = SPACE_RE.sub(" ", text).strip()
    text = SENTENCE_END_RE.sub("", text)
    if len(text) <= max_len:
        return text
    return f"{text[: max_len - 3].rstrip()}..."


def quoted(value: Any, *, max_len: int = 80) -> str:
    text = clean_text(value, max_len=max_len)
    if not text:
        return ""
    return f"'{text}'"
