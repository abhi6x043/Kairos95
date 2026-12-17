from kairos.llm.token_budget import count_tokens, estimate_tokens, trim_messages


def test_estimate_tokens() -> None:
    assert estimate_tokens("") == 1
    assert estimate_tokens("12345678") == 2


def test_trim_keeps_system_and_latest() -> None:
    messages = [
        {"role": "system", "content": "system"},
        {"role": "user", "content": "a" * 400},
        {"role": "assistant", "content": "b" * 400},
        {"role": "user", "content": "latest"},
    ]
    trimmed = trim_messages(messages, 150)
    assert trimmed[0]["role"] == "system"
    assert trimmed[-1]["content"] == "latest"
    assert len(trimmed) < len(messages)


def test_trim_noop_when_within_budget() -> None:
    messages = [
        {"role": "system", "content": "sys"},
        {"role": "user", "content": "hi"},
    ]
    assert trim_messages(messages, 1000) == messages
    assert count_tokens(messages) > 0
