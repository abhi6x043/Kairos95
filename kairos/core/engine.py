"""Conversation engine: autopilot/manual turns, profiling and persistence."""

from __future__ import annotations

import logging
from collections.abc import Callable
from dataclasses import dataclass

from ..config import AppConfig
from ..db.models import Contact, Conversation, Dossier, Message, Scenario, utcnow
from ..db.repositories import Repository
from ..llm.client import LLMBackend, LLMError
from ..llm.prompts import render
from ..llm.registry import LLMRegistry
from ..llm.schemas import Beat, Directive, Persona
from ..llm.token_budget import estimate_tokens
from .director import Director
from .events import (
    DossierUpdated,
    ErrorEvent,
    Event,
    LabelChanged,
    MessageAdded,
    StreamDelta,
    TurnComplete,
    Typing,
)
from .memory import (
    build_dialogue_context,
    dossier_digest,
    format_memories,
)
from .profiler import Profiler
from .scenarios import (
    beat_for_turn,
    beats_for_scenario,
    persona_for_scenario,
    scenario_for_contact,
)

log = logging.getLogger(__name__)

Emit = Callable[[Event], None]


@dataclass
class _State:
    contact: Contact
    conversation: Conversation
    dossier: Dossier
    scenario: Scenario | None
    persona: Persona | None
    beats: list[Beat]
    messages: list[Message]


class Engine:
    def __init__(
        self,
        repo: Repository,
        backend: LLMBackend,
        cfg: AppConfig,
        *,
        registry: LLMRegistry | None = None,
        emit: Emit | None = None,
    ) -> None:
        self.repo = repo
        self.backend = backend
        self.cfg = cfg
        self.registry = registry
        self.emit = emit
        self.director = Director(backend, cfg)
        self.profiler = Profiler(backend, repo, cfg)

    # ------------------------------------------------------------------ plumbing
    def _emit(self, event: Event) -> None:
        if self.emit is not None:
            try:
                self.emit(event)
            except Exception:  # noqa: BLE001 - a bad UI callback must not kill a turn
                log.exception("event callback failed")

    def set_model_profile(self, name: str) -> None:
        if self.registry is None:
            raise RuntimeError("no LLM registry attached to engine")
        self.backend = self.registry.get(name)
        self.cfg.llm.active = name
        self.director.backend = self.backend
        self.profiler.backend = self.backend

    def available_profiles(self) -> list[str]:
        return self.registry.available() if self.registry else [self.backend.profile.dialogue_model]

    def _budget(self) -> int:
        profile = self.backend.profile
        budget = (
            profile.ctx_tokens - max(profile.dialogue_max_tokens, profile.analyst_max_tokens) - 256
        )
        return max(512, budget)

    def _recent(self, conversation_id: int) -> list[Message]:
        return self.repo.list_messages(conversation_id, limit=self.cfg.context.recent_messages)

    def _load_state(self, conversation_id: int) -> _State:
        conversation = self.repo.get_conversation(conversation_id)
        if conversation is None:
            raise KeyError(f"conversation {conversation_id} not found")
        contact = self.repo.get_contact(conversation.contact_id)
        if contact is None:
            raise KeyError(f"contact {conversation.contact_id} not found")
        scenario = (
            self.repo.get_scenario(conversation.scenario_id)
            if conversation.scenario_id
            else scenario_for_contact(self.repo, contact)
        )
        return _State(
            contact=contact,
            conversation=conversation,
            dossier=self.repo.get_or_create_dossier(contact.id),
            scenario=scenario,
            persona=persona_for_scenario(scenario),
            beats=beats_for_scenario(scenario),
            messages=self._recent(conversation.id),
        )

    # ------------------------------------------------------------------- opening
    async def open_conversation(self, contact_id: int, mode: str = "autopilot") -> Conversation:
        contact = self.repo.get_contact(contact_id)
        if contact is None:
            raise KeyError(f"contact {contact_id} not found")

        conversation = self.repo.latest_open_conversation(contact_id)
        if conversation is not None:
            if conversation.mode != mode:
                conversation = self.repo.update_conversation(conversation.id, mode=mode)
            return conversation

        scenario = scenario_for_contact(self.repo, contact)
        persona = persona_for_scenario(scenario)
        beats = beats_for_scenario(scenario)
        conversation = self.repo.create_conversation(
            contact_id,
            scenario_id=scenario.id if scenario else None,
            mode=mode,
            story_beat=beats[0].id if beats else "hook",
        )
        opening = (
            persona.opening_message.strip()
            if persona and persona.opening_message
            else "Hi, I got a text about a lucky draw? Is this the support desk?"
        )
        self.repo.add_message(conversation.id, "suspect", opening)
        self.repo.get_or_create_dossier(contact_id)
        self.repo.update_contact(
            contact_id,
            cases_opened=(contact.cases_opened or 0) + 1,
            last_contact_at=utcnow(),
        )
        return self.repo.get_conversation(conversation.id) or conversation

    # -------------------------------------------------------------- dialogue turn
    def _kairos_system(self, state: _State, directive: Directive) -> str:
        memories = self.repo.list_memories(state.contact.id, limit=8)
        return render(
            "kairos",
            objective=directive.objective or "keep the chat natural",
            tactic=directive.tactic,
            tone=directive.tone,
            avoid=", ".join(directive.avoid) or "none",
            dossier=dossier_digest(state.contact, state.dossier),
            memories=format_memories(memories),
        )

    def _suspect_system(self, state: _State, beat: Beat | None) -> str:
        persona = state.persona or Persona(
            codename=state.contact.codename,
            display_name=state.contact.display_name,
            channel=state.contact.channel,
            channel_handle=state.contact.channel_handle,
            cover_story="an ordinary customer",
            secret="nothing specific",
            crime="unknown",
            motive="unknown",
            tells=[],
            triggers=[],
        )
        return render(
            "suspect",
            display_name=persona.display_name,
            cover_story=persona.cover_story or "an ordinary customer",
            secret=persona.secret or "nothing specific",
            crime=persona.crime or "unknown",
            motive=persona.motive or "unknown",
            tells=", ".join(persona.tells) or "none",
            triggers=", ".join(persona.triggers) or "none",
            trust=f"{state.contact.trust:.2f}",
            beat_goal=beat.goal if beat else "keep the conversation going naturally",
        )

    async def _stream_reply(
        self,
        conversation_id: int,
        role: str,
        system: str,
        history: list[Message],
        perspective: str,
    ) -> Message:
        messages = build_dialogue_context(
            system,
            history,
            perspective=perspective,
            max_tokens=self._budget(),
        )
        chunks: list[str] = []
        self._emit(Typing(role=role, active=True))
        try:
            async for delta in self.backend.stream(messages, role="dialogue"):
                chunks.append(delta)
                self._emit(StreamDelta(role=role, text=delta))
        finally:
            self._emit(Typing(role=role, active=False))

        text = "".join(chunks).strip() or "(no reply)"
        message = self.repo.add_message(
            conversation_id, role, text, token_count=estimate_tokens(text)
        )
        self._emit(MessageAdded(role=role, content=text, message_id=message.id))
        return message

    async def _kairos_reply(self, state: _State, directive: Directive) -> Message:
        return await self._stream_reply(
            state.conversation.id,
            "kairos",
            self._kairos_system(state, directive),
            state.messages,
            "kairos",
        )

    async def _suspect_reply(self, state: _State, beat: Beat | None) -> Message:
        return await self._stream_reply(
            state.conversation.id,
            "suspect",
            self._suspect_system(state, beat),
            state.messages,
            "suspect",
        )

    async def _analyze(self, state: _State, *, turns: int) -> None:
        last_suspect = next((m for m in reversed(state.messages) if m.role == "suspect"), None)
        result = await self.profiler.analyze(
            state.contact,
            state.conversation,
            state.dossier,
            state.messages,
            turns=turns,
            last_message_id=last_suspect.id if last_suspect else None,
        )
        self._emit(
            DossierUpdated(
                contact=result.contact,
                dossier=result.dossier,
                evidence=result.evidence,
            )
        )
        if result.decision.changed:
            self._emit(
                LabelChanged(
                    contact=result.contact,
                    old=result.old_label,
                    new=result.decision.label,
                    reason=result.decision.reason,
                )
            )

    async def _finish_turn(self, state: _State) -> None:
        new_turn = state.conversation.turn_count + 1
        beat = beat_for_turn(state.beats, new_turn)
        state.messages = self._recent(state.conversation.id)
        await self._analyze(state, turns=new_turn)
        conversation = self.repo.update_conversation(
            state.conversation.id,
            turn_count=new_turn,
            story_beat=beat.id if beat else state.conversation.story_beat,
        )
        self.repo.touch_contact(state.contact.id)
        contact = self.repo.get_contact(state.contact.id) or state.contact
        self._emit(TurnComplete(contact=contact, conversation=conversation))

    # -------------------------------------------------------------------- public
    async def run_autopilot_turn(
        self, conversation_id: int, player_intent: str | None = None
    ) -> bool:
        try:
            state = self._load_state(conversation_id)
            beat = beat_for_turn(state.beats, state.conversation.turn_count)
            directive = await self.director.decide(
                state.contact,
                state.dossier,
                state.messages,
                beat,
                player_intent=player_intent,
            )
            await self._kairos_reply(state, directive)
            state.messages = self._recent(conversation_id)
            await self._suspect_reply(state, beat)
            await self._finish_turn(state)
            return True
        except LLMError as exc:
            log.warning("autopilot turn failed: %s", exc)
            self._emit(ErrorEvent(message=str(exc)))
            return False
        except Exception as exc:  # noqa: BLE001
            log.exception("autopilot turn crashed")
            self._emit(ErrorEvent(message=f"turn failed: {exc}"))
            return False

    async def send_manual(self, conversation_id: int, text: str) -> bool:
        text = text.strip()
        if not text:
            return False
        try:
            state = self._load_state(conversation_id)
            message = self.repo.add_message(
                conversation_id, "kairos", text, token_count=estimate_tokens(text)
            )
            self._emit(MessageAdded(role="kairos", content=text, message_id=message.id))
            state.messages = self._recent(conversation_id)
            beat = beat_for_turn(state.beats, state.conversation.turn_count)
            await self._suspect_reply(state, beat)
            await self._finish_turn(state)
            return True
        except LLMError as exc:
            log.warning("manual turn failed: %s", exc)
            self._emit(ErrorEvent(message=str(exc)))
            return False
        except Exception as exc:  # noqa: BLE001
            log.exception("manual turn crashed")
            self._emit(ErrorEvent(message=f"turn failed: {exc}"))
            return False

    async def hint(self, conversation_id: int) -> Directive:
        state = self._load_state(conversation_id)
        beat = beat_for_turn(state.beats, state.conversation.turn_count)
        return await self.director.decide(state.contact, state.dossier, state.messages, beat)

    async def analyze_now(self, conversation_id: int) -> None:
        try:
            state = self._load_state(conversation_id)
            await self._analyze(state, turns=state.conversation.turn_count)
        except LLMError as exc:
            self._emit(ErrorEvent(message=str(exc)))
        except Exception as exc:  # noqa: BLE001
            self._emit(ErrorEvent(message=f"analysis failed: {exc}"))

    def set_label(
        self,
        contact_id: int,
        label: str,
        reason: str = "",
        *,
        source: str = "player",
    ) -> Contact:
        contact, history = self.repo.set_label(
            contact_id,
            label,
            reason=reason or f"set to {label}",
            confidence=None,
            source=source,
        )
        if history is not None:
            self._emit(
                LabelChanged(
                    contact=contact,
                    old=history.old_label or "unsure",
                    new=history.new_label,
                    reason=history.reason,
                )
            )
        if history is not None and contact.label in ("suspected", "clean") and contact.ground_truth:
            self._record_calibration(contact)
        return contact

    def _record_calibration(self, contact: Contact) -> None:
        state = self.repo.get_game_state()
        flags = dict(state.flags_json or {})
        filed = int(flags.get("filed", 0)) + 1
        correct = int(flags.get("correct", 0)) + int(contact.label == contact.ground_truth)
        flags["filed"] = filed
        flags["correct"] = correct
        self.repo.update_game_state(reputation=correct / filed, flags_json=flags)

    def close_conversation(self, conversation_id: int) -> Conversation:
        return self.repo.close_conversation(conversation_id)

    async def health(self) -> bool:
        return await self.backend.ping()
