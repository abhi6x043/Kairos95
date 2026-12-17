"""Archive: browse stored dossiers."""

from __future__ import annotations

from pathlib import Path
from typing import Any, cast

from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal
from textual.screen import Screen
from textual.widgets import DataTable, Static

from ...core.export import export_contact
from ..widgets.dossier import DossierPanel


class ArchiveScreen(Screen):
    BINDINGS = [
        Binding("escape", "back", "Back"),
        Binding("e", "export", "Export"),
    ]

    def __init__(self) -> None:
        super().__init__()
        self._current_id: int | None = None

    def compose(self) -> ComposeResult:
        yield Static("ARCHIVE // contact dossiers", id="archive-title")
        with Horizontal(id="archive-main"):
            yield DataTable(id="archive-table")
            yield DossierPanel(id="archive-detail")
        yield Static("[dim]↑/↓ browse · e export · Esc back[/]", id="archive-help")

    def on_mount(self) -> None:
        app = cast(Any, self.app)
        table = self.query_one("#archive-table", DataTable)
        table.cursor_type = "row"
        table.zebra_stripes = True
        table.add_columns("Codename", "Name", "Label", "Risk", "Conf", "Turns")
        first: int | None = None
        for contact in app.repo.list_contacts():
            if first is None:
                first = contact.id
            table.add_row(
                contact.codename,
                contact.display_name,
                contact.label,
                f"{contact.risk_score:.2f}",
                f"{contact.confidence:.2f}",
                str(contact.cases_opened),
                key=str(contact.id),
            )
        if first is not None:
            self._current_id = first
            self.query_one(DossierPanel).show(first)

    def on_data_table_row_highlighted(self, event: DataTable.RowHighlighted) -> None:
        value = event.row_key.value
        if value is None:
            return
        try:
            contact_id = int(value)
        except (TypeError, ValueError):
            return
        self._current_id = contact_id
        app = cast(Any, self.app)
        contact = app.repo.get_contact(contact_id)
        self.query_one(DossierPanel).show(contact_id)
        if contact is not None:
            self.query_one("#archive-title", Static).update(
                f"ARCHIVE // {contact.codename} · {contact.display_name}"
            )

    def action_export(self) -> None:
        if self._current_id is None:
            self.notify("Select a dossier first.", severity="warning")
            return
        app = cast(Any, self.app)
        destination = Path(app.cfg.game.db_path).expanduser().resolve().parent / "exports"
        try:
            paths = export_contact(app.repo, self._current_id, destination)
        except Exception as exc:  # noqa: BLE001 - surface failures as a toast
            self.notify(f"Export failed: {exc}", severity="error")
            return
        self.notify(f"Exported {len(paths)} file(s) to {destination}", severity="information")

    def action_back(self) -> None:
        self.app.pop_screen()
