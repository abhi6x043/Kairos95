"""Tactical director: chooses the next conversational move."""

from __future__ import annotations

import logging

from ..config import AppConfig
from ..db.models import Contact, Dossier, Message
from ..llm.client import LLMBackend, LLMError
from ..llm.prompts import render
from ..llm.schemas import Beat, Directive
from .memory import dossier_digest, format_transcript

log = logging.getLogger(__name__)


class Director:
    def __init__(self, backend: LLMBackend, cfg: AppConfig) -> None:
        self.backend = backend
        self.cfg = cfg

    async def decide(
        self,
        contact: Contact,
        dossier: Dossier | None,
        messages: list[Message],
        beat: Beat | None,
        *,
        player_intent: str | None = None,
    ) -> Directive:
        if player_intent:
            return Directive(
                tactic="casual",
                objective=player_intent.strip(),
                tone="casual",
                avoid=[],
            )

        system = render(
            "director",
            dossier=dossier_digest(contact, dossier),
            beat_goal=beat.goal if beat else "build rapport naturally",
            trust=f"{contact.trust:.2f}",
            transcript=format_transcript(messages, limit=12),
        )
        payload = [
            {"role": "system", "content": system},
            {"role": "user", "content": "Choose the next move. JSON only."},
        ]
        try:
            directive = await self.backend.structured(payload, Directive, role="analyst")
        except LLMError as exc:
            log.warning("director fallback: %s", exc)
            directive = self._heuristic(contact, beat)

        if not directive.tactic:
            directive.tactic = "casual"
        if not directive.objective:
            directive.objective = beat.goal if beat else "keep the chat natural"
        return directive

    def _heuristic(self, contact: Contact, beat: Beat | None) -> Directive:
        turn = contact.cases_opened
        if contact.trust < 0.30:
            tactic, objective = "clarify", "help them with the original request"
        elif turn < 2:
            tactic, objective = "rapport", "make them comfortable before asking anything"
        else:
            tactics = ["probe_financial", "probe_travel", "probe_identity"]
            tactic = tactics[turn % len(tactics)]
            objective = beat.goal if beat else "gently learn more about their situation"
        return Directive(
            tactic=tactic,
            objective=objective,
            tone="casual",
            avoid=["interrogation", "rapid questions"],
        )
