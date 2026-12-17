"""Kairos95 Textual application."""

from __future__ import annotations

import contextlib

from textual.app import App

from ..config import AppConfig
from ..core.engine import Engine
from ..core.events import Event
from ..db.repositories import Repository
from ..llm.registry import LLMRegistry
from .messages import EngineEventMessage


class KairosApp(App):
    CSS_PATH = "theme.tcss"
    TITLE = "KAIROS95"

    def __init__(self, cfg: AppConfig, repo: Repository, registry: LLMRegistry) -> None:
        super().__init__()
        self.cfg = cfg
        self.repo = repo
        self.registry = registry
        self.engine = Engine(repo, registry.get(), cfg, registry=registry, emit=self._emit)

    def _emit(self, event: Event) -> None:
        with contextlib.suppress(Exception):
            self.screen.post_message(EngineEventMessage(event))

    def on_mount(self) -> None:
        from .screens.boot import BootScreen

        self.push_screen(BootScreen())

    async def on_unmount(self) -> None:
        await self.registry.aclose()
