"""Modal for filing a final label."""

from __future__ import annotations

from typing import Any, cast

from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Vertical
from textual.screen import ModalScreen
from textual.widgets import Button, Static


class LabelScreen(ModalScreen[str | None]):
    BINDINGS = [Binding("escape", "cancel", "Cancel")]

    def __init__(self, contact_id: int) -> None:
        super().__init__()
        self.contact_id = contact_id

    def compose(self) -> ComposeResult:
        app = cast(Any, self.app)
        contact = app.repo.get_contact(self.contact_id)
        if contact is None:
            with Vertical(id="label-dialog"):
                yield Static("Unknown contact.", id="label-title")
                yield Button("Close", id="btn-cancel")
            return
        with Vertical(id="label-dialog"):
            yield Static(
                f"FILE DOSSIER // {contact.codename} · {contact.display_name}",
                id="label-title",
            )
            yield Static(
                f"current: {contact.label} · risk {contact.risk_score:.2f} · "
                f"confidence {contact.confidence:.2f}",
                id="label-info",
            )
            yield Button("Suspected", variant="error", id="btn-suspected")
            yield Button("Clean", variant="success", id="btn-clean")
            yield Button("Unsure", variant="warning", id="btn-unsure")
            yield Button("Cancel", id="btn-cancel")

    def on_button_pressed(self, event: Button.Pressed) -> None:
        button_id = event.button.id or ""
        if button_id == "btn-cancel":
            self.dismiss(None)
            return
        label = button_id.removeprefix("btn-")
        app = cast(Any, self.app)
        app.engine.set_label(
            self.contact_id,
            label,
            reason=f"handler filed as {label}",
            source="player",
        )
        self.dismiss(label)

    def action_cancel(self) -> None:
        self.dismiss(None)
