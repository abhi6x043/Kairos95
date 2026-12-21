"""Typed configuration with model profiles.

The default profile is ``ollama`` using ``llama3.2`` so the game runs locally
against Ollama. Profiles can target llama.cpp or any OpenAI-compatible cloud
endpoint and can be switched in config (``llm.active``), per-run
(``--profile``) or at runtime in code via ``engine.set_model_profile(name)``.
"""

from __future__ import annotations

import os
import tomllib
from pathlib import Path
from typing import Any, Literal

from dotenv import dotenv_values
from pydantic import BaseModel, Field, model_validator

Provider = Literal["ollama", "llamacpp", "openai"]

DEFAULT_BASE_URLS: dict[str, str] = {
    "ollama": "http://127.0.0.1:11434/v1",
    "llamacpp": "http://127.0.0.1:8080/v1",
    "openai": "https://api.openai.com/v1",
}

DEFAULT_API_KEY_ENVS: dict[str, str] = {
    "ollama": "OLLAMA_API_KEY",
    "openai": "OPENAI_API_KEY",
}


class LLMProfile(BaseModel):
    """One OpenAI-compatible LLM target. Dialogue and analyst may share a model."""

    provider: Provider = "ollama"
    base_url: str = DEFAULT_BASE_URLS["ollama"]
    analyst_base_url: str | None = None
    api_key: str | None = None
    api_key_env: str | None = None
    dialogue_model: str = "llama3.2"
    analyst_model: str = ""
    ctx_tokens: int = 4096
    dialogue_temperature: float = 0.85
    analyst_temperature: float = 0.2
    dialogue_max_tokens: int = 160
    analyst_max_tokens: int = 500
    timeout_s: int = 90

    @model_validator(mode="before")
    @classmethod
    def _apply_provider_defaults(cls, data: Any) -> Any:
        if not isinstance(data, dict):
            return data
        data = dict(data)
        provider = data.get("provider", "ollama")
        if not data.get("base_url"):
            base_url = DEFAULT_BASE_URLS.get(provider)
            if base_url:
                data["base_url"] = base_url
        return data

    @model_validator(mode="after")
    def _fill_analyst_model(self) -> LLMProfile:
        if not self.analyst_model:
            self.analyst_model = self.dialogue_model
        return self

    def resolve_api_key(self) -> str | None:
        """Resolve the API key from env or config; local providers need none."""
        env_name = self.api_key_env or DEFAULT_API_KEY_ENVS.get(self.provider)
        if env_name:
            value = os.getenv(env_name) or self._dotenv_value(env_name)
            if value:
                return value
        if self.api_key:
            return self.api_key
        if self.provider in ("ollama", "llamacpp"):
            return self.provider
        return None

    @staticmethod
    def _dotenv_value(name: str) -> str | None:
        candidate = Path(".env")
        if not candidate.is_file():
            return None
        value = dotenv_values(candidate).get(name)
        return value if value else None


DEFAULT_PROFILES: dict[str, LLMProfile] = {
    "ollama": LLMProfile(),
    "cpu_small": LLMProfile(
        provider="llamacpp",
        base_url="http://127.0.0.1:8080/v1",
        dialogue_model="qwen2.5-1.5b-instruct",
        analyst_model="qwen2.5-1.5b-instruct",
    ),
    "cpu_tiny": LLMProfile(
        provider="llamacpp",
        base_url="http://127.0.0.1:8080/v1",
        dialogue_model="qwen2.5-0.5b-instruct",
        analyst_model="qwen2.5-0.5b-instruct",
        ctx_tokens=2048,
        dialogue_max_tokens=120,
        analyst_max_tokens=400,
    ),
    "gpu_quality": LLMProfile(
        provider="llamacpp",
        base_url="http://127.0.0.1:8080/v1",
        analyst_base_url="http://127.0.0.1:8081/v1",
        dialogue_model="qwen2.5-7b-instruct",
        analyst_model="qwen2.5-14b-instruct",
        ctx_tokens=8192,
        dialogue_temperature=0.8,
        dialogue_max_tokens=220,
        analyst_max_tokens=700,
        timeout_s=120,
    ),
    "openai_cloud": LLMProfile(
        provider="openai",
        base_url="https://api.openai.com/v1",
        api_key_env="OPENAI_API_KEY",
        dialogue_model="gpt-4o-mini",
        analyst_model="gpt-4o-mini",
        ctx_tokens=8192,
        dialogue_max_tokens=220,
        analyst_max_tokens=700,
        timeout_s=120,
    ),
}


class LLMConfig(BaseModel):
    active: str = "ollama"
    profiles: dict[str, LLMProfile] = Field(default_factory=lambda: dict(DEFAULT_PROFILES))

    def get_profile(self, name: str | None = None) -> LLMProfile:
        key = name or self.active
        if key not in self.profiles:
            available = ", ".join(sorted(self.profiles))
            raise KeyError(f"Unknown model profile {key!r}. Available: {available}")
        return self.profiles[key]


class ContextConfig(BaseModel):
    recent_messages: int = 16


class GameConfig(BaseModel):
    db_path: str = "kairos.db"
    min_turns_for_label: int = 6
    suspected_risk: float = 0.70
    suspected_conf: float = 0.60
    suspected_hard_flags: int = 2
    clean_risk: float = 0.30
    clean_conf: float = 0.60
    clean_min_turns: int = 6
    hard_flag_strength: float = 0.70
    seed_on_first_run: bool = True


class AppConfig(BaseModel):
    llm: LLMConfig = Field(default_factory=LLMConfig)
    context: ContextConfig = Field(default_factory=ContextConfig)
    game: GameConfig = Field(default_factory=GameConfig)

    @classmethod
    def load(
        cls,
        path: str | Path | None = None,
        *,
        active_profile: str | None = None,
        db_path: str | None = None,
    ) -> AppConfig:
        """Load config from TOML if present, then apply env/CLI overrides."""
        data: dict = {}
        candidate = Path(path) if path else Path("config.toml")
        if candidate.is_file():
            with candidate.open("rb") as fh:
                data = tomllib.load(fh)

        cfg = cls.model_validate(data) if data else cls()

        dotenv: dict[str, str] = {}
        candidates = [Path(".env")]
        if path:
            candidates.insert(0, Path(path).parent / ".env")
        for candidate in dict.fromkeys(candidates):
            if candidate.is_file():
                dotenv.update(
                    {
                        key: value
                        for key, value in dotenv_values(candidate).items()
                        if value is not None
                    }
                )

        env_profile = os.getenv("KAIROS_LLM__ACTIVE") or dotenv.get("KAIROS_LLM__ACTIVE")
        env_db = os.getenv("KAIROS_DB_PATH") or dotenv.get("KAIROS_DB_PATH")
        chosen_profile = active_profile or env_profile or cfg.llm.active
        chosen_db = db_path or env_db or cfg.game.db_path

        cfg = cfg.model_copy(deep=True)
        cfg.llm.active = chosen_profile
        cfg.game.db_path = chosen_db
        return cfg
