"""Events emitted by the conversation engine."""

from __future__ import annotations

from dataclasses import dataclass

from ..db.models import Contact, Conversation, Dossier, Evidence


@dataclass
class Event:
    pass


@dataclass
class StreamDelta(Event):
    role: str
    text: str


@dataclass
class MessageAdded(Event):
    role: str
    content: str
    message_id: int


@dataclass
class Typing(Event):
    role: str
    active: bool


@dataclass
class DossierUpdated(Event):
    contact: Contact
    dossier: Dossier
    evidence: list[Evidence]


@dataclass
class LabelChanged(Event):
    contact: Contact
    old: str
    new: str
    reason: str


@dataclass
class TurnComplete(Event):
    contact: Contact
    conversation: Conversation


@dataclass
class ErrorEvent(Event):
    message: str
