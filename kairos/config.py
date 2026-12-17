"""Typed configuration with model profiles.

The default profile is ``cpu_small`` so the game runs on low-CPU machines.
Profiles can be switched in config (``llm.active``), per-run (``--profile``) or
at runtime in code via ``engine.set_model_profile(name)``.
"""

from __future__ import annotations

import os
import tomllib
from pathlib import Path

from dotenv import dotenv_values
from pydantic import BaseModel, Field


class LLMProfile(BaseModel):
    """One llama-server target. Dialogue and analyst may share a model."""

    base_url: str = "http://127.0.0.1:8080/v1"
    analyst_base_url: str | None = None
    dialogue_model: str = "qwen2.5-1.5b-instruct"
    analyst_model: str = "qwen2.5-1.5b-instruct"
    ctx_tokens: int = 4096
    dialogue_temperature: float = 0.85
    analyst_temperature: float = 0.2
    dialogue_max_tokens: int = 160
    analyst_max_tokens: int = 500
    timeout_s: int = 90


DEFAULT_PROFILES: dict[str, LLMProfile] = {
    "cpu_small": LLMProfile(),
    "cpu_tiny": LLMProfile(
        dialogue_model="qwen2.5-0.5b-instruct",
        analyst_model="qwen2.5-0.5b-instruct",
        ctx_tokens=2048,
        dialogue_max_tokens=120,
        analyst_max_tokens=400,
    ),
    "gpu_quality": LLMProfile(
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
}


class LLMConfig(BaseModel):
    active: str = "cpu_small"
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
