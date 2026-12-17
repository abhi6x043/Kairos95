"""Live dossier sidebar."""

from __future__ import annotations

from typing import Any, cast

from rich.markup import escape
from textual.containers import VerticalScroll
from textual.widgets import Static

LABEL_COLORS = {"suspected": "red", "clean": "green", "unsure": "yellow"}


def bar(value: float, width: int = 10) -> str:
    filled = int(round(max(0.0, min(1.0, value)) * width))
    return "#" * filled + "-" * (width - filled)


class DossierPanel(VerticalScroll):
    def __init__(self, **kwargs) -> None:
        super().__init__(**kwargs)
        self._body = Static("No contact selected.", id="dossier-body")

    def compose(self):
        yield self._body

    def show(self, contact_id: int, story_beat: str | None = None) -> None:
        app = cast(Any, self.app)
        contact = app.repo.get_contact(contact_id)
        if contact is None:
            self._body.update("Unknown contact.")
            return
        dossier = app.repo.get_dossier(contact_id)
        evidence = app.repo.list_evidence(contact_id)
        memories = app.repo.list_memories(contact_id, limit=5)

        label_color = LABEL_COLORS.get(contact.label, "white")
        lines: list[str] = [
            f"[bold]{escape(contact.codename)}[/] · {escape(contact.display_name)}",
            f"Label  [bold {label_color}]● {contact.label}[/]",
            f"Risk   [{bar(contact.risk_score)}] {contact.risk_score:.2f}",
            f"Conf   [{bar(contact.confidence)}] {contact.confidence:.2f}",
            f"Trust  [{bar(contact.trust)}] {contact.trust:.2f}",
        ]
        if story_beat:
            lines.append(f"Beat   [cyan]{escape(story_beat)}[/]")
        if dossier is not None:
            cover = float((dossier.traits_json or {}).get("cover_risk", 0.0))
            lines.append(f"Cover  [{bar(cover)}] {cover:.2f}")

        if dossier is not None:
            lines += [
                "",
                "[bold underline]SUMMARY[/]",
                escape(dossier.summary or "(pending analysis)"),
            ]
            if dossier.red_flags_json:
                lines += ["", "[bold red]RED FLAGS[/]"]
                lines += [f"  • {escape(str(item))}" for item in dossier.red_flags_json[-6:]]
            if dossier.exculpatory_json:
                lines += ["", "[bold green]EXCULPATORY[/]"]
                lines += [f"  • {escape(str(item))}" for item in dossier.exculpatory_json[-6:]]
            if dossier.hypotheses_json:
                lines += ["", "[bold]HYPOTHESES[/]"]
                lines += [f"  • {escape(str(item))}" for item in dossier.hypotheses_json[-4:]]
            if dossier.open_questions_json:
                lines += ["", "[bold]OPEN QUESTIONS[/]"]
                lines += [f"  • {escape(str(item))}" for item in dossier.open_questions_json[-4:]]

        if evidence:
            lines += ["", "[bold underline]EVIDENCE[/]"]
            for item in evidence[-8:]:
                color = {"incriminating": "red", "exculpatory": "green"}.get(
                    item.direction, "yellow"
                )
                quote = f' [dim]"{escape(item.quote)}"[/]' if item.quote else ""
                lines.append(
                    f"  [{color}]•[/] [{item.direction}/{escape(item.category)}] "
                    f"{escape(item.description)}{quote}"
                )

        if memories:
            lines += ["", "[bold underline]MEMORY[/]"]
            lines += [f"  • ({escape(m.kind)}) {escape(m.content)}" for m in memories]

        self._body.update("\n".join(lines))
