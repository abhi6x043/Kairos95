from __future__ import annotations

import pytest

from kairos.config import AppConfig, LLMProfile


def test_default_profile_is_ollama_llama32(tmp_path, monkeypatch) -> None:
    monkeypatch.delenv("KAIROS_LLM__ACTIVE", raising=False)
    monkeypatch.chdir(tmp_path)
    cfg = AppConfig.load("/nonexistent/config.toml")
    assert cfg.llm.active == "ollama"
    profile = cfg.llm.get_profile()
    assert profile.provider == "ollama"
    assert profile.base_url == "http://127.0.0.1:11434/v1"
    assert profile.dialogue_model == "llama3.2"
    assert profile.analyst_model == "llama3.2"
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


def test_provider_base_url_defaults() -> None:
    assert LLMProfile(provider="ollama").base_url == "http://127.0.0.1:11434/v1"
    assert LLMProfile(provider="llamacpp").base_url == "http://127.0.0.1:8080/v1"
    assert LLMProfile(provider="openai").base_url == "https://api.openai.com/v1"


def test_cloud_profile_resolves_api_key(monkeypatch) -> None:
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test")
    cfg = AppConfig.load("/nonexistent/config.toml", active_profile="openai_cloud")
    profile = cfg.llm.get_profile()
    assert profile.provider == "openai"
    assert profile.resolve_api_key() == "sk-test"


def test_cloud_profile_requires_api_key(monkeypatch) -> None:
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    cfg = AppConfig.load("/nonexistent/config.toml", active_profile="openai_cloud")
    assert cfg.llm.get_profile().resolve_api_key() is None


def test_custom_cloud_profile_in_toml(tmp_path) -> None:
    (tmp_path / "config.toml").write_text(
        '[llm]\nactive = "openrouter"\n'
        "[llm.profiles.openrouter]\n"
        'provider = "openai"\n'
        'base_url = "https://openrouter.ai/api/v1"\n'
        'api_key_env = "OPENROUTER_API_KEY"\n'
        'dialogue_model = "openai/gpt-4o-mini"\n',
        encoding="utf-8",
    )
    cfg = AppConfig.load(tmp_path / "config.toml")
    profile = cfg.llm.get_profile()
    assert profile.provider == "openai"
    assert profile.base_url == "https://openrouter.ai/api/v1"
    assert profile.dialogue_model == "openai/gpt-4o-mini"
    assert profile.analyst_model == "openai/gpt-4o-mini"
