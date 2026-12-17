"""Case resolution screen."""

from __future__ import annotations

from typing import Any, cast

from rich.markup import escape
from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal
from textual.screen import Screen
from textual.widgets import Button, Static


class ResolutionScreen(Screen):
    BINDINGS = [
        Binding("enter", "next", "Next"),
        Binding("escape", "next", "Back"),
    ]

    def __init__(self, contact_id: int) -> None:
        super().__init__()
        self.contact_id = contact_id

    def compose(self) -> ComposeResult:
        yield Static(self._body_text(), id="resolution-body")
        with Horizontal(id="resolution-actions"):
            yield Button("Next contact", id="btn-next", variant="success")

    def _body_text(self) -> str:
        app = cast(Any, self.app)
        contact = app.repo.get_contact(self.contact_id)
        if contact is None:
            return "Unknown contact."
        dossier = app.repo.get_dossier(self.contact_id)
        history = app.repo.list_label_history(self.contact_id)
        state = app.repo.get_game_state()
        flags = dict(state.flags_json or {})
        filed = int(flags.get("filed", 0))
        correct = int(flags.get("correct", 0))
        ground_truth = contact.ground_truth or "unknown"
        outcome = "CONFIRMED" if ground_truth == contact.label else "DISPUTED"
        color = "green" if outcome == "CONFIRMED" else "red"
        reason = history[-1].reason if history else "filed by handler"
        summary = (
            escape(dossier.summary) if dossier is not None and dossier.summary else "(no summary)"
        )
        calibration = (
            f"\n[bold]CALIBRATION[/]\n{correct}/{filed} filed labels matched ground truth "
            f"({correct / filed:.0%}).\n"
            if filed
            else "\n[dim]First dossier on record.[/]\n"
        )
        return (
            "[bold]DOSSIER FILED[/]\n\n"
            f"{escape(contact.codename)} · {escape(contact.display_name)}\n"
            f"Final label: [bold]{contact.label}[/]   "
            f"Ground truth: [dim]{ground_truth}[/]\n"
            f"Assessment: [bold {color}]{outcome}[/]\n"
            f"{calibration}\n"
            "[bold]SUMMARY[/]\n"
            f"{summary}\n\n"
            f"[dim]Reason: {escape(reason)}[/]\n\n"
            "[dim]Enter or Esc to return to the inbox.[/]"
        )

    def on_button_pressed(self, event: Button.Pressed) -> None:
        self.action_next()

    def action_next(self) -> None:
        try:
            self.app.pop_screen()
            self.app.pop_screen()
        except Exception:  # noqa: BLE001
            from .inbox import InboxScreen

            self.app.switch_screen(InboxScreen())
