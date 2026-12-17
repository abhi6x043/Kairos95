"""Pydantic schemas for structured LLM output.

Fields are intentionally permissive with defaults: small local models often omit
keys, and the profiler clamps ranges in code rather than rejecting the whole
analysis.
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

Label = Literal["suspected", "clean", "unsure"]


class Signal(BaseModel):
    category: str = "other"
    direction: str = "ambiguous"
    strength: float = 0.5
    description: str = ""
    quote: str | None = None


class MemoryItem(BaseModel):
    kind: str = "fact"
    content: str = ""
    salience: float = 0.5


class Analysis(BaseModel):
    risk_delta: float = 0.0
    confidence: float = 0.3
    trust_delta: float = 0.0
    cover_risk: float = 0.0
    signals: list[Signal] = Field(default_factory=list)
    contradictions: list[str] = Field(default_factory=list)
    hypotheses: list[str] = Field(default_factory=list)
    memories: list[MemoryItem] = Field(default_factory=list)
    summary_update: str = ""
    label_recommendation: Label = "unsure"
    label_reason: str = ""
    recommended_tactic: str = "casual"


class Directive(BaseModel):
    tactic: str = "casual"
    objective: str = ""
    tone: str = "casual"
    avoid: list[str] = Field(default_factory=list)


class Beat(BaseModel):
    id: str
    goal: str = ""
    min_turns: int = 0
    allowed_tactics: list[str] = Field(default_factory=list)


class Persona(BaseModel):
    codename: str
    display_name: str
    channel: str = "sms"
    channel_handle: str
    cover_story: str = ""
    secret: str = ""
    crime: str = ""
    motive: str = ""
    tells: list[str] = Field(default_factory=list)
    triggers: list[str] = Field(default_factory=list)
    ground_truth: Label = "unsure"
    opening_hook: str = ""
    opening_message: str = ""
    beats: list[Beat] = Field(default_factory=list)


class ScenarioFile(BaseModel):
    key: str
    title: str
    premise: str = ""
    persona: Persona
