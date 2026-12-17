"""Conversation screen: autopilot + manual."""

from __future__ import annotations

import asyncio
from typing import Any, cast

from rich.markup import escape
from textual import work
from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal
from textual.screen import Screen
from textual.widgets import Input, Static

from ...core.events import (
    DossierUpdated,
    ErrorEvent,
    LabelChanged,
    MessageAdded,
    StreamDelta,
    TurnComplete,
    Typing,
)
from ..messages import EngineEventMessage
from ..widgets.chat_log import ChatLog
from ..widgets.dossier import DossierPanel

LABEL_COLORS = {"suspected": "red", "clean": "green", "unsure": "yellow"}
FINAL_LABELS = ("suspected", "clean")


class ChatScreen(Screen):
    BINDINGS = [
        Binding("f1", "toggle_pause", "Pause", priority=True),
        Binding("f2", "toggle_mode", "Mode", priority=True),
        Binding("f3", "analyze", "Analyze", priority=True),
        Binding("f4", "set_label", "Label", priority=True),
        Binding("f5", "hint", "Hint", priority=True),
        Binding("escape", "back", "Back"),
        Binding("space", "toggle_pause", "Pause"),
        Binding("a", "analyze", "Analyze"),
        Binding("l", "set_label", "Label"),
        Binding("h", "hint", "Hint"),
    ]

    def __init__(self, contact_id: int, mode: str = "autopilot") -> None:
        super().__init__()
        self.contact_id = contact_id
        self.mode = mode
        self.paused = mode != "autopilot"
        self.conversation_id: int | None = None
        self._wake = asyncio.Event()
        self._stop = False
        self._pending_intents: list[str] = []
        self._turn_lock = asyncio.Lock()

    def compose(self) -> ComposeResult:
        yield Static("", id="chat-top")
        with Horizontal(id="chat-main"):
            yield ChatLog(id="chat-log")
            yield DossierPanel(id="dossier")
        yield Input(placeholder="", id="chat-input")
        yield Static("", id="chat-help")

    async def on_mount(self) -> None:
        app = cast(Any, self.app)
        conversation = await app.engine.open_conversation(self.contact_id, mode=self.mode)
        self.conversation_id = conversation.id
        self.mode = conversation.mode

        log = self.query_one("#chat-log", ChatLog)
        for message in app.repo.list_messages(conversation.id):
            log.add_message(message.role, message.content)

        self._refresh_header()
        self._refresh_dossier()
        self._refresh_input()
        self.query_one("#chat-input", Input).focus()

        self._autopilot_loop()
        if not self.paused:
            self._wake.set()

    def on_unmount(self) -> None:
        self._stop = True
        self._wake.set()

    # ------------------------------------------------------------------ workers
    @work(exclusive=True, group="autopilot")
    async def _autopilot_loop(self) -> None:
        app = cast(Any, self.app)
        while not self._stop:
            await self._wake.wait()
            self._wake.clear()
            while not self._stop and not self.paused and self.conversation_id:
                intent = self._pending_intents.pop(0) if self._pending_intents else None
                async with self._turn_lock:
                    ok = await app.engine.run_autopilot_turn(
                        self.conversation_id, player_intent=intent
                    )
                if not ok:
                    await asyncio.sleep(1.0)
                    break
                contact = app.repo.get_contact(self.contact_id)
                if contact is not None and contact.label in FINAL_LABELS:
                    self.paused = True
                    self.notify(
                        f"Assessment ready: {contact.label}. Press F4 to file the dossier.",
                        severity="information",
                    )
                    break
                await asyncio.sleep(0.7)

    @work(exclusive=True, group="manual")
    async def _manual_send(self, text: str) -> None:
        app = cast(Any, self.app)
        if not self.conversation_id:
            return
        async with self._turn_lock:
            ok = await app.engine.send_manual(self.conversation_id, text)
        if ok:
            contact = app.repo.get_contact(self.contact_id)
            if contact is not None and contact.label in FINAL_LABELS:
                self.notify(
                    f"Assessment ready: {contact.label}. Press F4 to file the dossier.",
                    severity="information",
                )

    @work(exclusive=True, group="analyze")
    async def _analyze_worker(self) -> None:
        app = cast(Any, self.app)
        if self.conversation_id:
            await app.engine.analyze_now(self.conversation_id)

    @work(exclusive=True, group="hint")
    async def _hint_worker(self) -> None:
        app = cast(Any, self.app)
        if not self.conversation_id:
            return
        directive = await app.engine.hint(self.conversation_id)
        self.notify(
            f"Suggested tactic: {directive.tactic} — {directive.objective}",
            severity="information",
        )

    # ------------------------------------------------------------------- events
    def on_engine_event_message(self, message: EngineEventMessage) -> None:
        event = message.event
        log = self.query_one("#chat-log", ChatLog)
        if isinstance(event, StreamDelta):
            log.begin_stream(event.role)
            log.append_stream(event.text)
        elif isinstance(event, MessageAdded):
            log.add_message(event.role, event.content)
        elif isinstance(event, Typing):
            if event.active:
                log.show_typing(event.role)
            else:
                log.hide_typing()
        elif isinstance(event, DossierUpdated):
            self._refresh_dossier()
        elif isinstance(event, LabelChanged):
            self._refresh_dossier()
            self._refresh_header()
            self.notify(f"Label {event.old} → {event.new}: {event.reason}")
        elif isinstance(event, TurnComplete):
            self._refresh_header()
            self._refresh_dossier()
        elif isinstance(event, ErrorEvent):
            self.notify(event.message, severity="error")

    # ------------------------------------------------------------------ actions
    def action_toggle_pause(self) -> None:
        if self.mode != "autopilot":
            self.notify("Pause only applies in autopilot mode.")
            return
        self.paused = not self.paused
        if not self.paused:
            self._wake.set()
        self._refresh_header()
        self.notify("Paused" if self.paused else "Running")

    def action_toggle_mode(self) -> None:
        app = cast(Any, self.app)
        if self.mode == "autopilot":
            self.mode = "manual"
            self.paused = True
        else:
            self.mode = "autopilot"
            self.paused = False
            self._wake.set()
        if self.conversation_id:
            app.repo.update_conversation(self.conversation_id, mode=self.mode)
        self._refresh_input()
        self._refresh_header()
        self.notify(f"Mode: {self.mode}")

    def action_analyze(self) -> None:
        self._analyze_worker()

    def action_hint(self) -> None:
        self._hint_worker()

    def action_set_label(self) -> None:
        if not self.conversation_id:
            return
        self.paused = True
        self._refresh_header()

        def _done(label: str | None) -> None:
            if label in FINAL_LABELS:
                app = cast(Any, self.app)
                if self.conversation_id:
                    app.engine.close_conversation(self.conversation_id)
                from .resolution import ResolutionScreen

                self.app.push_screen(ResolutionScreen(self.contact_id))
            else:
                self._refresh_header()
                self._refresh_dossier()

        from .label import LabelScreen

        self.app.push_screen(LabelScreen(self.contact_id), callback=_done)

    def action_back(self) -> None:
        self._stop = True
        self._wake.set()
        self.app.pop_screen()

    # ------------------------------------------------------------------- inputs
    def on_input_submitted(self, event: Input.Submitted) -> None:
        text = event.value.strip()
        if not text:
            return
        self.query_one("#chat-input", Input).value = ""
        if self.mode == "manual":
            self._manual_send(text)
        else:
            self._pending_intents.append(text)
            if self.paused:
                self.paused = False
            self._wake.set()
            self._refresh_header()

    # ------------------------------------------------------------------ refresh
    def _refresh_header(self) -> None:
        app = cast(Any, self.app)
        contact = app.repo.get_contact(self.contact_id)
        if contact is None:
            return
        conversation = (
            app.repo.get_conversation(self.conversation_id) if self.conversation_id else None
        )
        state = app.repo.get_game_state()
        color = LABEL_COLORS.get(contact.label, "white")
        beat = conversation.story_beat if conversation else "-"
        running = "PAUSED" if self.paused else "RUNNING"
        text = (
            f"[bold]{escape(contact.codename)}[/] · {escape(contact.display_name)}  "
            f"[bold {color}]● {contact.label}[/]   "
            f"[dim]risk {contact.risk_score:.2f} · trust {contact.trust:.2f} · "
            f"conf {contact.confidence:.2f}[/]\n"
            f"[dim]Day {state.day} · Wave {state.wave} · beat {escape(str(beat))} · "
            f"profile {escape(app.cfg.llm.active)} · {self.mode.upper()} · {running}[/]"
        )
        self.query_one("#chat-top", Static).update(text)

    def _refresh_dossier(self) -> None:
        app = cast(Any, self.app)
        conversation = (
            app.repo.get_conversation(self.conversation_id) if self.conversation_id else None
        )
        beat = conversation.story_beat if conversation else None
        self.query_one(DossierPanel).show(self.contact_id, story_beat=beat)

    def _refresh_input(self) -> None:
        input_widget = self.query_one("#chat-input", Input)
        if self.mode == "manual":
            input_widget.placeholder = "Type Kairos's exact message and press Enter"
            help_text = (
                "[dim]Enter send · F2 autopilot · F3 analyze · F4 label · F5 hint · Esc inbox[/]"
            )
        else:
            input_widget.placeholder = (
                "Directive for Kairos (intent, not exact words) and press Enter"
            )
            help_text = (
                "[dim]Enter nudge · F1 pause/resume · F2 manual · F3 analyze · "
                "F4 label · F5 hint · Esc inbox[/]"
            )
        self.query_one("#chat-help", Static).update(help_text)
