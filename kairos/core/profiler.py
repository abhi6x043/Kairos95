"""Profiler: turns suspect messages into dossier updates and labels."""

from __future__ import annotations

import logging
from dataclasses import dataclass

from ..config import AppConfig
from ..db.models import Contact, Conversation, Dossier, Evidence, Message
from ..db.repositories import Repository
from ..llm.client import LLMBackend, LLMError
from ..llm.prompts import render
from ..llm.schemas import Analysis
from .labels import LabelDecision, count_hard_flags, decide_label
from .memory import clamp, dossier_digest, format_evidence, format_transcript

log = logging.getLogger(__name__)

_DIRECTIONS = {"incriminating", "exculpatory", "ambiguous"}


@dataclass
class ProfileResult:
    contact: Contact
    dossier: Dossier
    analysis: Analysis
    decision: LabelDecision
    old_label: str
    evidence: list[Evidence]


def _merge(existing: list | None, new: list[str], *, cap: int = 10) -> list[str]:
    merged: list[str] = []
    seen: set[str] = set()
    for item in list(existing or []) + [str(x).strip() for x in new if str(x).strip()]:
        key = item.lower()
        if key not in seen:
            seen.add(key)
            merged.append(item)
    return merged[-cap:]


class Profiler:
    def __init__(self, backend: LLMBackend, repo: Repository, cfg: AppConfig) -> None:
        self.backend = backend
        self.repo = repo
        self.cfg = cfg

    async def analyze(
        self,
        contact: Contact,
        conversation: Conversation,
        dossier: Dossier,
        messages: list[Message],
        *,
        turns: int,
        last_message_id: int | None = None,
    ) -> ProfileResult:
        old_label = contact.label
        existing_evidence = self.repo.list_evidence(contact.id)
        system = render(
            "profiler",
            dossier=dossier_digest(contact, dossier),
            evidence=format_evidence(existing_evidence),
            transcript=format_transcript(messages, limit=16),
        )
        payload = [
            {"role": "system", "content": system},
            {"role": "user", "content": "Analyze the latest suspect message. JSON only."},
        ]
        try:
            analysis = await self.backend.structured(payload, Analysis, role="analyst")
        except LLMError as exc:
            log.warning("profiler fallback: %s", exc)
            analysis = Analysis(
                confidence=0.0,
                label_reason=f"analysis unavailable: {exc}",
            )

        risk = clamp(contact.risk_score + float(analysis.risk_delta))
        trust = clamp(contact.trust + float(analysis.trust_delta))
        confidence = clamp(float(analysis.confidence))

        incriminating: list[str] = []
        exculpatory: list[str] = []
        for signal in analysis.signals[:8]:
            direction = signal.direction if signal.direction in _DIRECTIONS else "ambiguous"
            description = (signal.description or "").strip()
            if not description:
                continue
            self.repo.add_evidence(
                contact_id=contact.id,
                conversation_id=conversation.id,
                message_id=last_message_id,
                category=signal.category or "other",
                direction=direction,
                strength=clamp(float(signal.strength)),
                description=description,
                quote=(signal.quote or None),
            )
            if direction == "incriminating":
                incriminating.append(description)
            elif direction == "exculpatory":
                exculpatory.append(description)

        contradictions = [f"Contradiction: {c}" for c in analysis.contradictions if c.strip()]
        traits = dict(dossier.traits_json or {})
        traits["cover_risk"] = clamp(float(analysis.cover_risk))

        dossier = self.repo.update_dossier(
            contact.id,
            summary=analysis.summary_update.strip() or dossier.summary,
            red_flags_json=_merge(dossier.red_flags_json, incriminating + contradictions),
            exculpatory_json=_merge(dossier.exculpatory_json, exculpatory),
            hypotheses_json=_merge(dossier.hypotheses_json, analysis.hypotheses),
            open_questions_json=dossier.open_questions_json,
            traits_json=traits,
        )

        for item in analysis.memories[:5]:
            content = (item.content or "").strip()
            if content:
                self.repo.add_memory(
                    contact.id,
                    content,
                    kind=item.kind or "fact",
                    salience=clamp(float(item.salience)),
                    conversation_id=conversation.id,
                )

        contact = self.repo.update_contact(
            contact.id,
            risk_score=risk,
            trust=trust,
            confidence=confidence,
        )

        evidence = self.repo.list_evidence(contact.id)
        hard_flags = count_hard_flags(evidence, self.cfg.game.hard_flag_strength)
        decision = decide_label(
            current=contact.label,
            risk=risk,
            confidence=confidence,
            hard_flags=hard_flags,
            turns=turns,
            cfg=self.cfg.game,
        )
        if decision.changed:
            contact, _ = self.repo.set_label(
                contact.id,
                decision.label,
                reason=decision.reason,
                confidence=confidence,
                source="system",
            )

        return ProfileResult(
            contact=contact,
            dossier=dossier,
            analysis=analysis,
            decision=decision,
            old_label=old_label,
            evidence=evidence,
        )
