"""Label state machine with hysteresis."""

from __future__ import annotations

from dataclasses import dataclass

from ..config import GameConfig
from ..db.models import Evidence

LABELS = ("suspected", "clean", "unsure")


@dataclass
class LabelDecision:
    label: str
    changed: bool
    reason: str


def count_hard_flags(evidence: list[Evidence], threshold: float) -> int:
    return sum(
        1 for item in evidence if item.direction == "incriminating" and item.strength >= threshold
    )


def decide_label(
    *,
    current: str,
    risk: float,
    confidence: float,
    hard_flags: int,
    turns: int,
    cfg: GameConfig,
    override: str | None = None,
) -> LabelDecision:
    if override is not None:
        if override not in LABELS:
            raise ValueError(f"invalid label {override!r}")
        return LabelDecision(
            label=override,
            changed=override != current,
            reason=f"player override: {override}",
        )

    target = "unsure"
    reason = "not enough evidence yet"

    if turns >= cfg.min_turns_for_label:
        if (
            risk >= cfg.suspected_risk
            and confidence >= cfg.suspected_conf
            and hard_flags >= cfg.suspected_hard_flags
        ):
            target = "suspected"
            reason = (
                f"risk {risk:.2f} >= {cfg.suspected_risk:.2f}, "
                f"confidence {confidence:.2f}, {hard_flags} hard flag(s)"
            )
        elif (
            risk <= cfg.clean_risk and confidence >= cfg.clean_conf and turns >= cfg.clean_min_turns
        ):
            target = "clean"
            reason = (
                f"risk {risk:.2f} <= {cfg.clean_risk:.2f}, "
                f"confidence {confidence:.2f}, {turns} turns"
            )

    # Hysteresis: do not flip established labels on thin evidence.
    if current == "suspected" and target != "suspected":
        if risk <= cfg.clean_risk and confidence >= 0.75:
            target = "clean"
            reason = "strong exculpatory evidence overrides prior suspicion"
        else:
            target = "suspected"
            reason = "retaining suspected (hysteresis)"
    elif current == "clean" and target == "suspected":
        if risk >= 0.80 and confidence >= 0.70 and hard_flags >= cfg.suspected_hard_flags:
            pass
        else:
            target = "clean"
            reason = "retaining clean (hysteresis)"

    return LabelDecision(label=target, changed=target != current, reason=reason)
