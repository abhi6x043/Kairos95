"""Streaming chat log."""

from __future__ import annotations

from rich.markup import escape
from textual.containers import VerticalScroll
from textual.widgets import Static

ROLE_TITLES = {
    "kairos": "KAIROS",
    "suspect": "SUSPECT",
    "system": "SYSTEM",
    "director": "DIRECTOR",
}
ROLE_COLORS = {
    "kairos": "bright_green",
    "suspect": "bright_yellow",
    "system": "grey62",
    "director": "cyan",
}


class MessageBubble(Static):
    def __init__(self, role: str, text: str = "", *, live: bool = False) -> None:
        super().__init__(classes=f"bubble {role}")
        self.role = role
        self.live = live
        self._text = text
        self._refresh_text()

    def _refresh_text(self) -> None:
        title = ROLE_TITLES.get(self.role, self.role.upper())
        color = ROLE_COLORS.get(self.role, "white")
        marker = " [dim](typing)[/]" if self.live and not self._text else ""
        body = escape(self._text) if self._text else "…"
        self.update(f"[bold {color}]{title}[/]{marker}\n{body}")

    def append_text(self, delta: str) -> None:
        self._text += delta
        self._refresh_text()

    def set_text(self, text: str) -> None:
        self._text = text
        self.live = False
        self._refresh_text()


class ChatLog(VerticalScroll):
    def __init__(self, **kwargs) -> None:
        super().__init__(**kwargs)
        self._live: MessageBubble | None = None
        self._typing: Static | None = None

    def add_message(self, role: str, text: str) -> None:
        if self._live is not None:
            if self._live.role == role:
                self._live.set_text(text)
                self._live = None
                self._scroll_end()
                return
            self._live.live = False
            self._live = None
        self.mount(MessageBubble(role, text))
        self._scroll_end()

    def begin_stream(self, role: str) -> None:
        self.hide_typing()
        if self._live is None or self._live.role != role:
            if self._live is not None:
                self._live.live = False
            self._live = MessageBubble(role, "", live=True)
            self.mount(self._live)
            self._scroll_end()

    def append_stream(self, text: str) -> None:
        if self._live is not None:
            self._live.append_text(text)
            self._scroll_end()

    def show_typing(self, role: str) -> None:
        if self._typing is not None:
            return
        title = ROLE_TITLES.get(role, role.upper())
        self._typing = Static(f"[dim italic]{title} is typing...[/]", classes="typing")
        self.mount(self._typing)
        self._scroll_end()

    def hide_typing(self) -> None:
        if self._typing is not None:
            self._typing.remove()
            self._typing = None

    def _scroll_end(self) -> None:
        self.call_after_refresh(self.scroll_end, animate=False)
