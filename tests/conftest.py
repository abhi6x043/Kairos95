from __future__ import annotations

from collections.abc import AsyncIterator

import pytest

from kairos.config import AppConfig, LLMProfile
from kairos.core.scenarios import seed
from kairos.db.engine import Database
from kairos.db.repositories import Repository
from kairos.llm.schemas import Analysis, Directive


class FakeBackend:
    def __init__(
        self,
        *,
        analysis: Analysis | None = None,
        directive: Directive | None = None,
        replies: list[str] | None = None,
        profile: LLMProfile | None = None,
    ) -> None:
        self.profile = profile or LLMProfile()
        self.analysis = analysis or Analysis(
            risk_delta=0.05,
            confidence=0.5,
            trust_delta=0.1,
            summary_update="They asked about the reward.",
            label_recommendation="unsure",
            label_reason="still early",
        )
        self.directive = directive or Directive(
            tactic="rapport", objective="make them comfortable", tone="casual"
        )
        self.replies = replies or ["Hey, happy to help!", "oh ok, thanks"]
        self._index = 0

    async def stream(
        self,
        messages,
        *,
        role: str = "dialogue",
        temperature: float | None = None,
        max_tokens: int | None = None,
    ) -> AsyncIterator[str]:
        text = self.replies[self._index % len(self.replies)]
        self._index += 1
        yield text

    async def complete(self, messages, *, role: str = "dialogue", **kwargs) -> str:
        return self.replies[0]

    async def structured(self, messages, schema, *, role: str = "analyst"):
        if schema is Directive:
            return self.directive
        if schema is Analysis:
            return self.analysis
        return schema()

    async def ping(self) -> bool:
        return True

    async def aclose(self) -> None:
        return None


@pytest.fixture
def cfg(tmp_path) -> AppConfig:
    return AppConfig.load(None, db_path=str(tmp_path / "test.db"))


@pytest.fixture
def repo(cfg: AppConfig):
    db = Database(cfg.game.db_path)
    db.create_all()
    repository = Repository(db)
    seed(repository)
    yield repository
    db.close()
