"""Inbox: inbound support requests (simulated suspects)."""

from __future__ import annotations

from typing import Any, cast

from rich.markup import escape
from textual.app import ComposeResult
from textual.binding import Binding
from textual.screen import Screen
from textual.widgets import DataTable, Static

from ...core.scenarios import persona_for_scenario, scenario_for_contact

LABEL_COLORS = {"suspected": "red", "clean": "green", "unsure": "yellow"}


class InboxScreen(Screen):
    BINDINGS = [
        Binding("a", "archive", "Archive"),
        Binding("r", "refresh", "Refresh"),
        Binding("q", "quit", "Quit"),
    ]

    def compose(self) -> ComposeResult:
        yield Static("INBOX // incoming support requests", id="inbox-title")
        yield DataTable(id="inbox-table")
        yield Static(
            "[dim]↑/↓ select · Enter open · a archive · r refresh · q quit[/]",
            id="inbox-help",
        )

    def on_mount(self) -> None:
        table = self.query_one("#inbox-table", DataTable)
        table.cursor_type = "row"
        table.zebra_stripes = True
        table.add_columns("Codename", "Name", "Label", "Risk", "Trust", "Turns", "Lure")
        self._refresh()

    def on_screen_resume(self) -> None:
        if self.is_mounted:
            self._refresh()

    def _refresh(self) -> None:
        app = cast(Any, self.app)
        table = self.query_one("#inbox-table", DataTable)
        table.clear()
        for contact in app.repo.list_contacts():
            scenario = scenario_for_contact(app.repo, contact)
            persona = persona_for_scenario(scenario)
            lure = persona.opening_hook if persona and persona.opening_hook else "—"
            color = LABEL_COLORS.get(contact.label, "white")
            table.add_row(
                contact.codename,
                contact.display_name,
                f"[{color}]● {contact.label}[/]",
                f"{contact.risk_score:.2f}",
                f"{contact.trust:.2f}",
                str(contact.cases_opened),
                escape(lure[:52]),
                key=str(contact.id),
            )

    def on_data_table_row_selected(self, event: DataTable.RowSelected) -> None:
        value = event.row_key.value
        if value is None:
            return
        try:
            contact_id = int(value)
        except (TypeError, ValueError):
            return
        from .chat import ChatScreen

        self.app.push_screen(ChatScreen(contact_id))

    def action_archive(self) -> None:
        from .archive import ArchiveScreen

        self.app.push_screen(ArchiveScreen())

    def action_refresh(self) -> None:
        self._refresh()

    def action_quit(self) -> None:
        self.app.exit()
