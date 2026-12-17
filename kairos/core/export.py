"""Dossier export to Markdown and JSON."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from ..db.models import utcnow
from ..db.repositories import Repository

_FORMATS = ("md", "json")


def _slug(codename: str, contact_id: int) -> str:
    raw = codename or f"contact-{contact_id}"
    return re.sub(r"[^A-Za-z0-9._-]+", "-", raw).strip("-").lower() or f"contact-{contact_id}"


def dossier_payload(repo: Repository, contact_id: int) -> dict[str, Any]:
    contact = repo.get_contact(contact_id)
    if contact is None:
        raise KeyError(f"unknown contact {contact_id}")
    dossier = repo.get_dossier(contact_id)
    evidence = repo.list_evidence(contact_id)
    memories = repo.list_memories(contact_id, limit=50)
    history = repo.list_label_history(contact_id)
    return {
        "exported_at": utcnow(),
        "contact": {
            "codename": contact.codename,
            "display_name": contact.display_name,
            "channel": contact.channel,
            "channel_handle": contact.channel_handle,
            "aliases": list(contact.alias_json or []),
            "label": contact.label,
            "risk_score": round(contact.risk_score, 4),
            "confidence": round(contact.confidence, 4),
            "trust": round(contact.trust, 4),
            "cases_opened": contact.cases_opened,
            "first_seen_at": contact.first_seen_at,
            "last_contact_at": contact.last_contact_at,
            "ground_truth": (
                contact.ground_truth if contact.label in ("suspected", "clean") else None
            ),
        },
        "dossier": (
            {
                "version": dossier.version,
                "summary": dossier.summary,
                "traits": dossier.traits_json or {},
                "hypotheses": list(dossier.hypotheses_json or []),
                "red_flags": list(dossier.red_flags_json or []),
                "exculpatory": list(dossier.exculpatory_json or []),
                "open_questions": list(dossier.open_questions_json or []),
                "updated_at": dossier.updated_at,
            }
            if dossier is not None
            else None
        ),
        "evidence": [
            {
                "category": item.category,
                "direction": item.direction,
                "strength": round(item.strength, 4),
                "description": item.description,
                "quote": item.quote,
                "created_at": item.created_at,
            }
            for item in evidence
        ],
        "memories": [
            {
                "kind": item.kind,
                "content": item.content,
                "salience": round(item.salience, 4),
                "created_at": item.created_at,
            }
            for item in memories
        ],
        "label_history": [
            {
                "old_label": item.old_label,
                "new_label": item.new_label,
                "reason": item.reason,
                "confidence": item.confidence,
                "source": item.source,
                "created_at": item.created_at,
            }
            for item in history
        ],
    }


def _bullets(items: list[Any], empty: str = "(none)") -> str:
    if not items:
        return f"_{empty}_"
    return "\n".join(f"- {item}" for item in items)


def dossier_markdown(payload: dict[str, Any]) -> str:
    contact = payload["contact"]
    dossier = payload.get("dossier") or {}
    traits = dossier.get("traits") or {}
    lines = [
        f"# DOSSIER // {contact['codename']} · {contact['display_name']}",
        "",
        f"_Exported {payload['exported_at']}_",
        "",
        (
            f"**Label:** {contact['label']}  ·  **Risk:** {contact['risk_score']:.2f}  ·  "
            f"**Confidence:** {contact['confidence']:.2f}  ·  "
            f"**Trust:** {contact['trust']:.2f}"
        ),
        (
            f"**Channel:** {contact['channel']} · {contact['channel_handle']}  \n"
            f"**Cases opened:** {contact['cases_opened']}  ·  "
            f"**First seen:** {contact['first_seen_at']}  ·  "
            f"**Last contact:** {contact['last_contact_at'] or 'never'}"
        ),
        "",
        "## Summary",
        "",
        dossier.get("summary") or "_(pending analysis)_",
        "",
        "## Trait estimates",
        "",
        _bullets([f"{key}: {value}" for key, value in traits.items()], "no traits recorded"),
        "",
        "## Red flags",
        "",
        _bullets(list(dossier.get("red_flags") or [])),
        "",
        "## Exculpatory",
        "",
        _bullets(list(dossier.get("exculpatory") or [])),
        "",
        "## Hypotheses",
        "",
        _bullets(list(dossier.get("hypotheses") or [])),
        "",
        "## Open questions",
        "",
        _bullets(list(dossier.get("open_questions") or [])),
        "",
        "## Evidence",
        "",
        _bullets(
            [
                (
                    f"[{item['direction']}/{item['category']}, {item['strength']:.2f}] "
                    f"{item['description']}"
                    + (f' — "{item["quote"]}"' if item.get("quote") else "")
                )
                for item in payload.get("evidence") or []
            ]
        ),
        "",
        "## Memory",
        "",
        _bullets([f"({item['kind']}) {item['content']}" for item in payload.get("memories") or []]),
        "",
        "## Label history",
        "",
        _bullets(
            [
                (
                    f"{item['old_label'] or '—'} → {item['new_label']} "
                    f"({item['source']}): {item['reason']}"
                )
                for item in payload.get("label_history") or []
            ]
        ),
        "",
    ]
    return "\n".join(lines)


def export_contact(
    repo: Repository,
    contact_id: int,
    dest_dir: str | Path,
    *,
    formats: tuple[str, ...] = _FORMATS,
) -> list[Path]:
    payload = dossier_payload(repo, contact_id)
    directory = Path(dest_dir).expanduser()
    directory.mkdir(parents=True, exist_ok=True)
    stem = _slug(payload["contact"]["codename"], contact_id)
    written: list[Path] = []
    if "json" in formats:
        path = directory / f"{stem}.json"
        path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        written.append(path)
    if "md" in formats:
        path = directory / f"{stem}.md"
        path.write_text(dossier_markdown(payload), encoding="utf-8")
        written.append(path)
    return written


def export_all(
    repo: Repository,
    dest_dir: str | Path,
    *,
    formats: tuple[str, ...] = _FORMATS,
) -> list[Path]:
    written: list[Path] = []
    for contact in repo.list_contacts():
        written.extend(export_contact(repo, contact.id, dest_dir, formats=formats))
    return written
