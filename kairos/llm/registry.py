"""Model profile registry / factory."""

from __future__ import annotations

from ..config import AppConfig
from .client import LlamaCppBackend


class LLMRegistry:
    def __init__(self, cfg: AppConfig) -> None:
        self.cfg = cfg
        self._clients: dict[str, LlamaCppBackend] = {}

    def get(self, name: str | None = None) -> LlamaCppBackend:
        key = name or self.cfg.llm.active
        if key not in self._clients:
            profile = self.cfg.llm.get_profile(key)
            self._clients[key] = LlamaCppBackend(profile)
        return self._clients[key]

    @property
    def active_name(self) -> str:
        return self.cfg.llm.active

    def available(self) -> list[str]:
        return sorted(self.cfg.llm.profiles)

    async def aclose(self) -> None:
        for client in self._clients.values():
            await client.aclose()
        self._clients.clear()
