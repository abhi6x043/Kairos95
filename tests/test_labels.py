from kairos.config import GameConfig
from kairos.core.labels import count_hard_flags, decide_label
from kairos.db.models import Evidence

CFG = GameConfig()


def _evidence(direction: str, strength: float) -> Evidence:
    return Evidence(direction=direction, strength=strength)


def test_unsure_before_min_turns() -> None:
    decision = decide_label(
        current="unsure",
        risk=0.95,
        confidence=0.9,
        hard_flags=3,
        turns=2,
        cfg=CFG,
    )
    assert decision.label == "unsure"
    assert not decision.changed


def test_suspected_thresholds() -> None:
    decision = decide_label(
        current="unsure",
        risk=0.8,
        confidence=0.7,
        hard_flags=2,
        turns=6,
        cfg=CFG,
    )
    assert decision.label == "suspected"
    assert decision.changed


def test_needs_hard_flags() -> None:
    decision = decide_label(
        current="unsure",
        risk=0.8,
        confidence=0.9,
        hard_flags=1,
        turns=8,
        cfg=CFG,
    )
    assert decision.label == "unsure"


def test_clean_thresholds() -> None:
    decision = decide_label(
        current="unsure",
        risk=0.2,
        confidence=0.8,
        hard_flags=0,
        turns=6,
        cfg=CFG,
    )
    assert decision.label == "clean"
    assert decision.changed


def test_hysteresis_keeps_suspected() -> None:
    decision = decide_label(
        current="suspected",
        risk=0.4,
        confidence=0.6,
        hard_flags=1,
        turns=10,
        cfg=CFG,
    )
    assert decision.label == "suspected"


def test_strong_exculpatory_overrides_suspected() -> None:
    decision = decide_label(
        current="suspected",
        risk=0.15,
        confidence=0.85,
        hard_flags=0,
        turns=10,
        cfg=CFG,
    )
    assert decision.label == "clean"


def test_override() -> None:
    decision = decide_label(
        current="unsure",
        risk=0.9,
        confidence=0.9,
        hard_flags=5,
        turns=9,
        cfg=CFG,
        override="clean",
    )
    assert decision.label == "clean"


def test_count_hard_flags() -> None:
    evidence = [
        _evidence("incriminating", 0.9),
        _evidence("incriminating", 0.5),
        _evidence("exculpatory", 0.95),
    ]
    assert count_hard_flags(evidence, 0.7) == 1
