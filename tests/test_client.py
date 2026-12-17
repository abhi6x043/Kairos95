from __future__ import annotations

from types import SimpleNamespace
from typing import Any

import pytest

from kairos.config import LLMProfile
from kairos.llm.client import LlamaCppBackend, LLMError
from kairos.llm.schemas import Analysis


class _FakeCompletions:
    def __init__(self, results: list[Any]) -> None:
        self.results = list(results)
        self.calls: list[dict[str, Any]] = []

    async def create(self, **kwargs: Any) -> Any:
        self.calls.append(kwargs)
        result = self.results.pop(0)
        if isinstance(result, Exception):
            raise result
        return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=result))])


class _FakeClient:
    def __init__(self, results: list[Any]) -> None:
        self.completions = _FakeCompletions(results)
        self.chat = SimpleNamespace(completions=self.completions)


def _backend_with(results: list[Any]) -> tuple[LlamaCppBackend, _FakeClient]:
    backend = LlamaCppBackend(LLMProfile())
    fake = _FakeClient(results)
    backend._client_for = lambda role: fake  # type: ignore[method-assign]
    return backend, fake


async def test_structured_falls_back_to_json_object_and_repairs() -> None:
    backend, fake = _backend_with(
        [
            RuntimeError("json_schema unsupported"),
            "sorry, I cannot do that",
            "{'risk_delta': 0.2, 'label_recommendation': 'suspected',}",
        ]
    )
    try:
        analysis = await backend.structured([{"role": "user", "content": "analyze"}], Analysis)
    finally:
        await backend.aclose()

    assert analysis.risk_delta == pytest.approx(0.2)
    assert analysis.label_recommendation == "suspected"
    assert len(fake.completions.calls) == 3
    assert fake.completions.calls[0]["response_format"]["type"] == "json_schema"
    assert fake.completions.calls[1]["response_format"]["type"] == "json_object"
    assert "response_format" not in fake.completions.calls[2]


async def test_structured_raises_after_all_attempts_fail() -> None:
    backend, fake = _backend_with([RuntimeError("a"), RuntimeError("b"), RuntimeError("c")])
    try:
        with pytest.raises(LLMError):
            await backend.structured([{"role": "user", "content": "x"}], Analysis)
    finally:
        await backend.aclose()

    assert len(fake.completions.calls) == 3
