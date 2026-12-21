"""Boot / briefing screen."""

from __future__ import annotations

from typing import TYPE_CHECKING, cast

from rich.markup import escape
from textual.app import ComposeResult
from textual.binding import Binding
from textual.screen import Screen
from textual.widgets import Static

if TYPE_CHECKING:
    from ..app import KairosApp

LOGO = r"""
  ╦╔═╔═╗╦╦═╗╔═╗╔═╗╔═╗  95
  ╠╩╗╠═╣║╠╦╝║ ║╚═╗║ ║
  ╩ ╩╩ ╩╩╩╚═╚═╝╚═╝╚═╝
"""

BRIEF = """[bold]DIRECTORATE // PROJECT KAIROS[/]

An anonymous unit has been flagging suspicious profiles and luring them to a
fake rewards / KYC support line. You run the desk. Kairos — the undercover
support agent — handles the chats. Your job is to read the room, steer the
conversation, and decide when a dossier is ready.

[dim]Nobody on the other end knows Kairos is an agent. Keep it that way.[/]
"""


class BootScreen(Screen):
    BINDINGS = [
        Binding("enter", "begin", "Begin"),
        Binding("q", "quit", "Quit"),
    ]

    def compose(self) -> ComposeResult:
        yield Static(LOGO, id="boot-logo")
        yield Static(self._brief(), id="boot-brief")
        yield Static("[dim]Enter[/] open the inbox      [dim]q[/] quit", id="boot-help")

    def _brief(self) -> str:
        app = cast("KairosApp", self.app)
        state = app.repo.get_game_state()
        contacts = app.repo.list_contacts()
        profile = app.cfg.llm.active
        backend_profile = app.engine.backend.profile
        model = backend_profile.dialogue_model
        return (
            f"[bold]DAY {state.day} · WAVE {state.wave}[/]    "
            f"profile [cyan]{escape(profile)}[/] "
            f"[dim]({escape(backend_profile.provider)} · {escape(model)})[/]\n"
            f"[dim]contacts: {len(contacts)} · db: {escape(app.cfg.game.db_path)}[/]\n\n"
            f"{BRIEF}"
        )

    def action_begin(self) -> None:
        from .inbox import InboxScreen

        self.app.push_screen(InboxScreen())

    def action_quit(self) -> None:
        self.app.exit()
