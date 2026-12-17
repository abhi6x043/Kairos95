"""Async llama-server (OpenAI-compatible) backend."""

from __future__ import annotations

import json
from collections.abc import AsyncIterator
from typing import Any, Protocol, TypeVar

from json_repair import loads as repair_loads
from openai import AsyncOpenAI
from pydantic import BaseModel

from ..config import LLMProfile

TModel = TypeVar("TModel", bound=BaseModel)


class LLMError(RuntimeError):
    """Raised when the local model cannot be reached or returns garbage."""


class LLMBackend(Protocol):
    profile: LLMProfile

    def stream(
        self,
        messages: list[dict[str, str]],
        *,
        role: str = "dialogue",
        temperature: float | None = None,
        max_tokens: int | None = None,
    ) -> AsyncIterator[str]: ...

    async def complete(
        self,
        messages: list[dict[str, str]],
        *,
        role: str = "dialogue",
        temperature: float | None = None,
        max_tokens: int | None = None,
    ) -> str: ...

    async def structured(
        self,
        messages: list[dict[str, str]],
        schema: type[TModel],
        *,
        role: str = "analyst",
    ) -> TModel: ...

    async def ping(self) -> bool: ...

    async def aclose(self) -> None: ...


class LlamaCppBackend:
    """Talks to a llama.cpp server exposing the OpenAI chat API."""

    def __init__(self, profile: LLMProfile) -> None:
        self.profile = profile
        self._dialogue_client = AsyncOpenAI(
            base_url=profile.base_url,
            api_key="local",
            timeout=profile.timeout_s,
            max_retries=1,
        )
        analyst_url = profile.analyst_base_url or profile.base_url
        self._analyst_client = (
            self._dialogue_client
            if analyst_url == profile.base_url
            else AsyncOpenAI(
                base_url=analyst_url,
                api_key="local",
                timeout=profile.timeout_s,
                max_retries=1,
            )
        )

    def _client_for(self, role: str) -> AsyncOpenAI:
        return self._dialogue_client if role == "dialogue" else self._analyst_client

    def _model(self, role: str) -> str:
        return self.profile.dialogue_model if role == "dialogue" else self.profile.analyst_model

    def _temperature(self, role: str, override: float | None) -> float:
        if override is not None:
            return override
        if role == "dialogue":
            return self.profile.dialogue_temperature
        return self.profile.analyst_temperature

    def _max_tokens(self, role: str, override: int | None) -> int:
        if override is not None:
            return override
        if role == "dialogue":
            return self.profile.dialogue_max_tokens
        return self.profile.analyst_max_tokens

    async def stream(
        self,
        messages: list[dict[str, str]],
        *,
        role: str = "dialogue",
        temperature: float | None = None,
        max_tokens: int | None = None,
    ) -> AsyncIterator[str]:
        try:
            stream = await self._client_for(role).chat.completions.create(
                model=self._model(role),
                messages=messages,  # type: ignore[arg-type]
                temperature=self._temperature(role, temperature),
                max_tokens=self._max_tokens(role, max_tokens),
                stream=True,
            )
            async for chunk in stream:  # type: ignore[union-attr]
                if not chunk.choices:
                    continue
                content = chunk.choices[0].delta.content
                if content:
                    yield content
        except Exception as exc:  # noqa: BLE001 - normalize transport errors
            raise LLMError(f"dialogue stream failed: {exc}") from exc

    async def complete(
        self,
        messages: list[dict[str, str]],
        *,
        role: str = "dialogue",
        temperature: float | None = None,
        max_tokens: int | None = None,
    ) -> str:
        try:
            response = await self._client_for(role).chat.completions.create(
                model=self._model(role),
                messages=messages,  # type: ignore[arg-type]
                temperature=self._temperature(role, temperature),
                max_tokens=self._max_tokens(role, max_tokens),
            )
            return response.choices[0].message.content or ""
        except Exception as exc:  # noqa: BLE001
            raise LLMError(f"completion failed: {exc}") from exc

    async def structured(
        self,
        messages: list[dict[str, str]],
        schema: type[TModel],
        *,
        role: str = "analyst",
    ) -> TModel:
        schema_spec: dict[str, Any] = {
            "name": schema.__name__,
            "schema": schema.model_json_schema(),
            "strict": False,
        }
        attempts: list[dict[str, Any] | None] = [
            {"type": "json_schema", "json_schema": schema_spec},
            {"type": "json_object"},
            None,
        ]
        last_error: Exception | None = None
        for response_format in attempts:
            try:
                request: dict[str, Any] = {
                    "model": self._model(role),
                    "messages": messages,
                    "temperature": self.profile.analyst_temperature,
                    "max_tokens": self.profile.analyst_max_tokens,
                }
                if response_format is not None:
                    request["response_format"] = response_format
                response = await self._client_for(role).chat.completions.create(  # type: ignore[call-overload]
                    **request
                )
                text = response.choices[0].message.content or ""
                data = repair_loads(text)
                if isinstance(data, str):
                    data = json.loads(data)
                return schema.model_validate(data)
            except Exception as exc:  # noqa: BLE001
                last_error = exc
                continue
        raise LLMError(f"structured output failed for {schema.__name__}: {last_error}")

    async def ping(self) -> bool:
        try:
            await self._dialogue_client.models.list()
            if self._analyst_client is not self._dialogue_client:
                await self._analyst_client.models.list()
            return True
        except Exception:  # noqa: BLE001
            return False

    async def aclose(self) -> None:
        await self._dialogue_client.close()
        if self._analyst_client is not self._dialogue_client:
            await self._analyst_client.close()
