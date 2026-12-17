from __future__ import annotations

from kairos.core.engine import Engine
from kairos.core.events import DossierUpdated, MessageAdded
from kairos.llm.registry import LLMRegistry
from kairos.llm.schemas import Analysis, Signal


def _incriminating_analysis() -> Analysis:
    return Analysis(
        risk_delta=0.2,
        confidence=0.95,
        trust_delta=0.0,
        signals=[
            Signal(
                category="contradiction",
                direction="incriminating",
                strength=0.9,
                description="invoice date contradicts earlier story",
                quote="I always pay on the first",
            ),
            Signal(
                category="evasion",
                direction="incriminating",
                strength=0.85,
                description="avoids naming the bank",
                quote="you know, the usual one",
            ),
        ],
        summary_update="Keeps contradicting the invoice timeline.",
        label_recommendation="suspected",
        label_reason="multiple contradictions",
    )


async def test_autopilot_turn_persists_and_updates(repo, cfg) -> None:
    from tests.conftest import FakeBackend

    engine = Engine(repo, FakeBackend(), cfg)
    contact = repo.list_contacts()[0]
    conversation = await engine.open_conversation(contact.id)
    assert repo.count_messages(conversation.id) == 1

    ok = await engine.run_autopilot_turn(conversation.id)
    assert ok

    messages = repo.list_messages(conversation.id)
    assert [m.role for m in messages] == ["suspect", "kairos", "suspect"]

    updated = repo.get_contact(contact.id)
    assert updated.risk_score > 0.5
    assert repo.get_conversation(conversation.id).turn_count == 1


async def test_label_becomes_suspected_after_enough_turns(repo, cfg) -> None:
    from tests.conftest import FakeBackend

    engine = Engine(repo, FakeBackend(analysis=_incriminating_analysis()), cfg)
    contact = repo.list_contacts()[0]
    conversation = await engine.open_conversation(contact.id)

    for _ in range(cfg.game.min_turns_for_label):
        assert await engine.run_autopilot_turn(conversation.id)

    updated = repo.get_contact(contact.id)
    assert updated.label == "suspected"
    assert repo.list_label_history(contact.id)


async def test_manual_send(repo, cfg) -> None:
    from tests.conftest import FakeBackend

    engine = Engine(repo, FakeBackend(), cfg)
    contact = repo.list_contacts()[0]
    conversation = await engine.open_conversation(contact.id, mode="manual")

    ok = await engine.send_manual(conversation.id, "hi there, happy to help")
    assert ok
    assert [m.role for m in repo.list_messages(conversation.id)] == [
        "suspect",
        "kairos",
        "suspect",
    ]


async def test_recontact_reuses_conversation_and_memory(repo, cfg) -> None:
    from tests.conftest import FakeBackend

    engine = Engine(repo, FakeBackend(), cfg)
    contact = repo.list_contacts()[0]
    conversation = await engine.open_conversation(contact.id)
    await engine.run_autopilot_turn(conversation.id)
    count = repo.count_messages(conversation.id)

    again = await engine.open_conversation(contact.id)
    assert again.id == conversation.id
    assert repo.count_messages(again.id) == count
    assert repo.get_contact(contact.id).cases_opened == 1


async def test_events_are_emitted(repo, cfg) -> None:
    from tests.conftest import FakeBackend

    events = []
    engine = Engine(repo, FakeBackend(), cfg, emit=events.append)
    contact = repo.list_contacts()[0]
    conversation = await engine.open_conversation(contact.id)
    await engine.run_autopilot_turn(conversation.id)

    assert any(isinstance(e, MessageAdded) for e in events)
    assert any(isinstance(e, DossierUpdated) for e in events)


def test_filing_correct_label_records_calibration(repo, cfg) -> None:
    from tests.conftest import FakeBackend

    engine = Engine(repo, FakeBackend(), cfg)
    contact = next(c for c in repo.list_contacts() if c.ground_truth == "suspected")

    engine.set_label(contact.id, "suspected", reason="handler filed")
    state = repo.get_game_state()
    assert state.flags_json == {"filed": 1, "correct": 1}
    assert state.reputation == 1.0

    engine.set_label(contact.id, "suspected", reason="handler filed again")
    assert repo.get_game_state().flags_json == {"filed": 1, "correct": 1}


def test_filing_wrong_label_lowers_calibration(repo, cfg) -> None:
    from tests.conftest import FakeBackend

    engine = Engine(repo, FakeBackend(), cfg)
    contact = next(c for c in repo.list_contacts() if c.ground_truth == "suspected")

    engine.set_label(contact.id, "clean", reason="misread the room")
    state = repo.get_game_state()
    assert state.flags_json == {"filed": 1, "correct": 0}
    assert state.reputation == 0.0


async def test_profile_switching(repo, cfg) -> None:
    registry = LLMRegistry(cfg)
    engine = Engine(repo, registry.get(), cfg, registry=registry)
    assert engine.backend.profile.dialogue_model == "qwen2.5-1.5b-instruct"

    engine.set_model_profile("gpu_quality")
    assert engine.cfg.llm.active == "gpu_quality"
    assert engine.backend.profile.dialogue_model == "qwen2.5-7b-instruct"
    await registry.aclose()
