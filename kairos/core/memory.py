"""Context assembly and dossier digests."""

from __future__ import annotations

from ..db.models import Contact, Dossier, Memory, Message
from ..llm.token_budget import Message as BudgetMessage
from ..llm.token_budget import trim_messages


def clamp(value: float, low: float = 0.0, high: float = 1.0) -> float:
    return max(low, min(high, value))


def dossier_digest(contact: Contact, dossier: Dossier | None) -> str:
    lines = [
        f"Label: {contact.label}",
        f"Risk: {contact.risk_score:.2f} | Confidence: {contact.confidence:.2f} | "
        f"Trust: {contact.trust:.2f}",
    ]
    if dossier is not None:
        if dossier.summary:
            lines.append(f"Summary: {dossier.summary}")
        if dossier.red_flags_json:
            lines.append("Red flags: " + "; ".join(dossier.red_flags_json[-6:]))
        if dossier.exculpatory_json:
            lines.append("Exculpatory: " + "; ".join(dossier.exculpatory_json[-6:]))
        if dossier.hypotheses_json:
            lines.append("Hypotheses: " + "; ".join(dossier.hypotheses_json[-5:]))
        if dossier.open_questions_json:
            lines.append("Open questions: " + "; ".join(dossier.open_questions_json[-5:]))
    return "\n".join(lines)


def format_memories(memories: list[Memory]) -> str:
    if not memories:
        return "none"
    return "\n".join(f"- ({m.kind}) {m.content}" for m in memories)


def format_evidence(evidence) -> str:  # noqa: ANN001 - duck-typed ORM rows
    if not evidence:
        return "none"
    return "\n".join(
        f"- [{e.direction}/{e.category}] {e.description}" + (f' ("{e.quote}")' if e.quote else "")
        for e in evidence[-10:]
    )


def format_transcript(messages: list[Message], *, limit: int | None = None) -> str:
    rows = messages[-limit:] if limit else messages
    lines = []
    for message in rows:
        if message.role == "kairos":
            who = "Kairos"
        elif message.role == "suspect":
            who = "Suspect"
        else:
            who = message.role.title()
        lines.append(f"{who}: {message.content}")
    return "\n".join(lines)


def to_openai_messages(
    system: str,
    history: list[Message],
    *,
    perspective: str,
) -> list[BudgetMessage]:
    """Map the transcript to chat roles from one participant's perspective."""
    result: list[BudgetMessage] = [{"role": "system", "content": system}]
    for message in history:
        if message.role not in {"kairos", "suspect"}:
            continue
        if perspective == "kairos":
            role = "assistant" if message.role == "kairos" else "user"
        else:
            role = "assistant" if message.role == "suspect" else "user"
        if result[-1]["role"] == role and role != "system":
            result[-1]["content"] += "\n" + message.content
        else:
            result.append({"role": role, "content": message.content})
    return result


def build_dialogue_context(
    system: str,
    history: list[Message],
    *,
    perspective: str,
    max_tokens: int,
) -> list[BudgetMessage]:
    return trim_messages(
        to_openai_messages(system, history, perspective=perspective),
        max_tokens,
    )
