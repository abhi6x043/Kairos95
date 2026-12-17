"""Cheap token estimation and context trimming."""

from __future__ import annotations

from collections.abc import Iterable

Message = dict[str, str]


def estimate_tokens(text: str) -> int:
    """Rough estimate: ~4 characters per token, minimum 1."""
    return max(1, len(text) // 4)


def message_tokens(message: Message) -> int:
    return estimate_tokens(message.get("content", "")) + 4


def count_tokens(messages: Iterable[Message]) -> int:
    return sum(message_tokens(m) for m in messages)


def trim_messages(messages: list[Message], max_tokens: int) -> list[Message]:
    """Drop the oldest non-system turns until the budget fits.

    System prompts and the most recent turns are preserved.
    """
    if count_tokens(messages) <= max_tokens:
        return list(messages)

    system = [m for m in messages if m.get("role") == "system"]
    convo = [m for m in messages if m.get("role") != "system"]

    total = count_tokens(system) + count_tokens(convo)
    while convo and total > max_tokens:
        removed = convo.pop(0)
        total -= message_tokens(removed)

    return system + convo
