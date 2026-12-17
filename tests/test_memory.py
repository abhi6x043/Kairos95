from kairos.core.memory import (
    dossier_digest,
    format_transcript,
    to_openai_messages,
)
from kairos.db.models import Contact, Dossier, Memory, Message


def _msg(role: str, content: str) -> Message:
    return Message(role=role, content=content)


def test_to_openai_messages_kairos_perspective() -> None:
    history = [
        _msg("suspect", "hi"),
        _msg("kairos", "hello"),
        _msg("kairos", "how can I help"),
        _msg("suspect", "the reward"),
    ]
    mapped = to_openai_messages("system", history, perspective="kairos")
    assert mapped[0] == {"role": "system", "content": "system"}
    assert mapped[1] == {"role": "user", "content": "hi"}
    assert mapped[2]["role"] == "assistant"
    assert "hello" in mapped[2]["content"] and "how can I help" in mapped[2]["content"]
    assert mapped[3] == {"role": "user", "content": "the reward"}


def test_to_openai_messages_suspect_perspective() -> None:
    history = [_msg("kairos", "hi"), _msg("suspect", "hello")]
    mapped = to_openai_messages("system", history, perspective="suspect")
    assert mapped[1] == {"role": "user", "content": "hi"}
    assert mapped[2] == {"role": "assistant", "content": "hello"}


def test_dossier_digest_includes_state() -> None:
    contact = Contact(
        codename="MOTH-07",
        display_name="Ravi",
        channel="sms",
        channel_handle="+1",
        label="unsure",
        risk_score=0.6,
        confidence=0.4,
        trust=0.2,
    )
    dossier = Dossier(
        red_flags_json=["vague about dates"],
        hypotheses_json=["invoice fraud"],
        summary="Talks about imports.",
    )
    digest = dossier_digest(contact, dossier)
    assert "Label: unsure" in digest
    assert "vague about dates" in digest
    assert "invoice fraud" in digest
    assert "Talks about imports." in digest


def test_format_transcript_and_memories() -> None:
    transcript = format_transcript([_msg("kairos", "a"), _msg("suspect", "b")])
    assert transcript == "Kairos: a\nSuspect: b"
    memory = Memory(kind="fact", content="has a sister", salience=0.8)
    from kairos.core.memory import format_memories

    rendered = format_memories([memory])
    assert "has a sister" in rendered
