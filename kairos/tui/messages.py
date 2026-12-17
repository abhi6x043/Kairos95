"""Textual message carrying a core engine event."""

from __future__ import annotations

from textual.message import Message

from ..core.events import Event


class EngineEventMessage(Message):
    def __init__(self, event: Event) -> None:
        super().__init__()
        self.event = event
