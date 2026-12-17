from __future__ import annotations

import pytest

from kairos.config import AppConfig


def test_default_profile_is_cpu_small(tmp_path, monkeypatch) -> None:
    monkeypatch.delenv("KAIROS_LLM__ACTIVE", raising=False)
    monkeypatch.chdir(tmp_path)
    cfg = AppConfig.load("/nonexistent/config.toml")
    assert cfg.llm.active == "cpu_small"
    profile = cfg.llm.get_profile()
    assert profile.dialogue_model == "qwen2.5-1.5b-instruct"
    assert profile.analyst_base_url is None


def test_cli_override_wins_over_env(monkeypatch) -> None:
    monkeypatch.setenv("KAIROS_LLM__ACTIVE", "cpu_tiny")
    monkeypatch.setenv("KAIROS_DB_PATH", "/tmp/from-env.db")
    cfg = AppConfig.load(
        "/nonexistent/config.toml", active_profile="gpu_quality", db_path="/tmp/cli.db"
    )
    assert cfg.llm.active == "gpu_quality"
    assert cfg.game.db_path == "/tmp/cli.db"


def test_env_override_applies_without_cli(monkeypatch) -> None:
    monkeypatch.setenv("KAIROS_LLM__ACTIVE", "cpu_tiny")
    monkeypatch.setenv("KAIROS_DB_PATH", "/tmp/from-env.db")
    cfg = AppConfig.load("/nonexistent/config.toml")
    assert cfg.llm.active == "cpu_tiny"
    assert cfg.game.db_path == "/tmp/from-env.db"


def test_dotenv_is_loaded_when_env_is_missing(tmp_path, monkeypatch) -> None:
    monkeypatch.delenv("KAIROS_LLM__ACTIVE", raising=False)
    monkeypatch.delenv("KAIROS_DB_PATH", raising=False)
    (tmp_path / ".env").write_text(
        "KAIROS_LLM__ACTIVE=cpu_tiny\nKAIROS_DB_PATH=/tmp/from-dotenv.db\n",
        encoding="utf-8",
    )
    monkeypatch.chdir(tmp_path)

    cfg = AppConfig.load("/nonexistent/config.toml")
    assert cfg.llm.active == "cpu_tiny"
    assert cfg.game.db_path == "/tmp/from-dotenv.db"


def test_real_environment_wins_over_dotenv(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("KAIROS_LLM__ACTIVE", "cpu_small")
    (tmp_path / ".env").write_text("KAIROS_LLM__ACTIVE=cpu_tiny\n", encoding="utf-8")
    monkeypatch.chdir(tmp_path)

    cfg = AppConfig.load("/nonexistent/config.toml")
    assert cfg.llm.active == "cpu_small"


def test_gpu_profile_uses_split_endpoints() -> None:
    cfg = AppConfig.load("/nonexistent/config.toml", active_profile="gpu_quality")
    profile = cfg.llm.get_profile()
    assert profile.analyst_base_url == "http://127.0.0.1:8081/v1"
    assert profile.dialogue_model != profile.analyst_model


def test_unknown_profile_raises() -> None:
    cfg = AppConfig.load("/nonexistent/config.toml", active_profile="does_not_exist")
    with pytest.raises(KeyError):
        cfg.llm.get_profile()
