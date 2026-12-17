"""Transactional data access helpers."""

from __future__ import annotations

from typing import Any

from sqlalchemy import func, select

from .engine import Database
from .models import (
    Contact,
    Conversation,
    Dossier,
    Evidence,
    GameState,
    LabelHistory,
    Memory,
    Message,
    Scenario,
    utcnow,
)


class Repository:
    def __init__(self, db: Database) -> None:
        self.db = db

    # ------------------------------------------------------------------ contacts
    def get_contact(self, contact_id: int) -> Contact | None:
        with self.db.session() as s:
            return s.get(Contact, contact_id)

    def get_contact_by_handle(self, channel: str, handle: str) -> Contact | None:
        with self.db.session() as s:
            return s.scalar(
                select(Contact).where(Contact.channel == channel, Contact.channel_handle == handle)
            )

    def list_contacts(self) -> list[Contact]:
        with self.db.session() as s:
            return list(s.scalars(select(Contact).order_by(Contact.first_seen_at)))

    def create_contact(
        self,
        *,
        codename: str,
        display_name: str,
        channel_handle: str,
        channel: str = "sms",
        ground_truth: str | None = None,
        risk_score: float = 0.5,
        trust: float = 0.1,
    ) -> Contact:
        with self.db.session() as s:
            contact = Contact(
                codename=codename,
                display_name=display_name,
                channel=channel,
                channel_handle=channel_handle,
                ground_truth=ground_truth,
                risk_score=risk_score,
                trust=trust,
            )
            s.add(contact)
            s.flush()
            s.refresh(contact)
            return contact

    def get_or_create_contact(
        self,
        *,
        codename: str,
        display_name: str,
        channel_handle: str,
        channel: str = "sms",
        ground_truth: str | None = None,
    ) -> tuple[Contact, bool]:
        with self.db.session() as s:
            existing = s.scalar(
                select(Contact).where(
                    (Contact.codename == codename)
                    | ((Contact.channel == channel) & (Contact.channel_handle == channel_handle))
                )
            )
            if existing is not None:
                return existing, False
            contact = Contact(
                codename=codename,
                display_name=display_name,
                channel=channel,
                channel_handle=channel_handle,
                ground_truth=ground_truth,
            )
            s.add(contact)
            s.flush()
            s.refresh(contact)
            return contact, True

    def update_contact(self, contact_id: int, **fields: Any) -> Contact:
        with self.db.session() as s:
            contact = s.get(Contact, contact_id)
            if contact is None:
                raise KeyError(f"contact {contact_id} not found")
            for key, value in fields.items():
                if hasattr(contact, key):
                    setattr(contact, key, value)
            s.flush()
            s.refresh(contact)
            return contact

    def touch_contact(self, contact_id: int) -> None:
        self.update_contact(contact_id, last_contact_at=utcnow())

    def set_label(
        self,
        contact_id: int,
        label: str,
        reason: str = "",
        confidence: float | None = None,
        source: str = "system",
    ) -> tuple[Contact, LabelHistory | None]:
        with self.db.session() as s:
            contact = s.get(Contact, contact_id)
            if contact is None:
                raise KeyError(f"contact {contact_id} not found")
            old_label = contact.label
            contact.label = label
            history: LabelHistory | None = None
            if old_label != label:
                history = LabelHistory(
                    contact_id=contact_id,
                    old_label=old_label,
                    new_label=label,
                    reason=reason,
                    confidence=confidence,
                    source=source,
                )
                s.add(history)
            s.flush()
            s.refresh(contact)
            if history is not None:
                s.refresh(history)
            return contact, history

    # ------------------------------------------------------------- conversations
    def create_conversation(
        self,
        contact_id: int,
        *,
        scenario_id: int | None = None,
        mode: str = "autopilot",
        story_beat: str | None = None,
    ) -> Conversation:
        with self.db.session() as s:
            conv = Conversation(
                contact_id=contact_id,
                scenario_id=scenario_id,
                mode=mode,
                story_beat=story_beat,
            )
            s.add(conv)
            s.flush()
            s.refresh(conv)
            return conv

    def get_conversation(self, conversation_id: int) -> Conversation | None:
        with self.db.session() as s:
            return s.get(Conversation, conversation_id)

    def latest_open_conversation(self, contact_id: int) -> Conversation | None:
        with self.db.session() as s:
            return s.scalar(
                select(Conversation)
                .where(
                    Conversation.contact_id == contact_id,
                    Conversation.status == "open",
                )
                .order_by(Conversation.id.desc())
            )

    def update_conversation(self, conversation_id: int, **fields: Any) -> Conversation:
        with self.db.session() as s:
            conv = s.get(Conversation, conversation_id)
            if conv is None:
                raise KeyError(f"conversation {conversation_id} not found")
            for key, value in fields.items():
                if hasattr(conv, key):
                    setattr(conv, key, value)
            s.flush()
            s.refresh(conv)
            return conv

    def close_conversation(self, conversation_id: int) -> Conversation:
        return self.update_conversation(conversation_id, status="closed", ended_at=utcnow())

    # ------------------------------------------------------------------ messages
    def add_message(
        self,
        conversation_id: int,
        role: str,
        content: str,
        *,
        meta: dict | None = None,
        token_count: int | None = None,
    ) -> Message:
        with self.db.session() as s:
            message = Message(
                conversation_id=conversation_id,
                role=role,
                content=content,
                meta_json=meta or {},
                token_count=token_count,
            )
            s.add(message)
            s.flush()
            s.refresh(message)
            return message

    def list_messages(self, conversation_id: int, *, limit: int | None = None) -> list[Message]:
        with self.db.session() as s:
            stmt = (
                select(Message)
                .where(Message.conversation_id == conversation_id)
                .order_by(Message.id)
            )
            if limit is not None:
                stmt = (
                    select(Message)
                    .where(Message.conversation_id == conversation_id)
                    .order_by(Message.id.desc())
                    .limit(limit)
                )
                rows = list(s.scalars(stmt))
                rows.reverse()
                return rows
            return list(s.scalars(stmt))

    def count_messages(self, conversation_id: int) -> int:
        with self.db.session() as s:
            return int(
                s.scalar(
                    select(func.count(Message.id)).where(Message.conversation_id == conversation_id)
                )
                or 0
            )

    # ------------------------------------------------------------------ dossiers
    def get_dossier(self, contact_id: int) -> Dossier | None:
        with self.db.session() as s:
            return s.scalar(select(Dossier).where(Dossier.contact_id == contact_id))

    def get_or_create_dossier(self, contact_id: int) -> Dossier:
        with self.db.session() as s:
            dossier = s.scalar(select(Dossier).where(Dossier.contact_id == contact_id))
            if dossier is not None:
                return dossier
            dossier = Dossier(contact_id=contact_id)
            s.add(dossier)
            s.flush()
            s.refresh(dossier)
            return dossier

    def update_dossier(self, contact_id: int, **fields: Any) -> Dossier:
        with self.db.session() as s:
            dossier = s.scalar(select(Dossier).where(Dossier.contact_id == contact_id))
            if dossier is None:
                dossier = Dossier(contact_id=contact_id)
                s.add(dossier)
            for key, value in fields.items():
                if hasattr(dossier, key):
                    setattr(dossier, key, value)
            dossier.version += 1
            dossier.updated_at = utcnow()
            s.flush()
            s.refresh(dossier)
            return dossier

    # ------------------------------------------------------------------ evidence
    def add_evidence(
        self,
        *,
        contact_id: int,
        category: str,
        direction: str,
        strength: float,
        description: str,
        conversation_id: int | None = None,
        message_id: int | None = None,
        quote: str | None = None,
    ) -> Evidence:
        with self.db.session() as s:
            evidence = Evidence(
                contact_id=contact_id,
                conversation_id=conversation_id,
                message_id=message_id,
                category=category,
                direction=direction,
                strength=strength,
                description=description,
                quote=quote,
            )
            s.add(evidence)
            s.flush()
            s.refresh(evidence)
            return evidence

    def list_evidence(self, contact_id: int) -> list[Evidence]:
        with self.db.session() as s:
            return list(
                s.scalars(
                    select(Evidence).where(Evidence.contact_id == contact_id).order_by(Evidence.id)
                )
            )

    # -------------------------------------------------------------- label history
    def list_label_history(self, contact_id: int) -> list[LabelHistory]:
        with self.db.session() as s:
            return list(
                s.scalars(
                    select(LabelHistory)
                    .where(LabelHistory.contact_id == contact_id)
                    .order_by(LabelHistory.id)
                )
            )

    # ------------------------------------------------------------------ memories
    def add_memory(
        self,
        contact_id: int,
        content: str,
        *,
        kind: str = "fact",
        salience: float = 0.5,
        conversation_id: int | None = None,
    ) -> Memory:
        with self.db.session() as s:
            memory = Memory(
                contact_id=contact_id,
                conversation_id=conversation_id,
                kind=kind,
                content=content,
                salience=salience,
            )
            s.add(memory)
            s.flush()
            s.refresh(memory)
            return memory

    def list_memories(self, contact_id: int, *, limit: int = 10) -> list[Memory]:
        with self.db.session() as s:
            return list(
                s.scalars(
                    select(Memory)
                    .where(Memory.contact_id == contact_id)
                    .order_by(Memory.salience.desc(), Memory.id.desc())
                    .limit(limit)
                )
            )

    # ------------------------------------------------------------------ scenarios
    def add_scenario(
        self,
        *,
        key: str,
        title: str,
        premise: str,
        persona: dict,
        beats: list,
    ) -> Scenario:
        with self.db.session() as s:
            scenario = Scenario(
                key=key,
                title=title,
                premise=premise,
                persona_json=persona,
                beats_json=beats,
            )
            s.add(scenario)
            s.flush()
            s.refresh(scenario)
            return scenario

    def get_scenario_by_key(self, key: str) -> Scenario | None:
        with self.db.session() as s:
            return s.scalar(select(Scenario).where(Scenario.key == key))

    def get_scenario(self, scenario_id: int) -> Scenario | None:
        with self.db.session() as s:
            return s.get(Scenario, scenario_id)

    def list_scenarios(self) -> list[Scenario]:
        with self.db.session() as s:
            return list(s.scalars(select(Scenario).order_by(Scenario.id)))

    # ---------------------------------------------------------------- game state
    def get_game_state(self) -> GameState:
        with self.db.session() as s:
            state = s.get(GameState, 1)
            if state is None:
                state = GameState(id=1)
                s.add(state)
                s.flush()
                s.refresh(state)
            return state

    def update_game_state(self, **fields: Any) -> GameState:
        with self.db.session() as s:
            state = s.get(GameState, 1)
            if state is None:
                state = GameState(id=1)
                s.add(state)
            for key, value in fields.items():
                if hasattr(state, key):
                    setattr(state, key, value)
            state.updated_at = utcnow()
            s.flush()
            s.refresh(state)
            return state

    def is_empty(self) -> bool:
        with self.db.session() as s:
            count = s.scalar(select(func.count(Contact.id))) or 0
            return int(count) == 0
