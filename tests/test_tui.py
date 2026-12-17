from __future__ import annotations

from pathlib import Path

from kairos.llm.registry import LLMRegistry
from kairos.tui.app import KairosApp
from kairos.tui.screens.boot import BootScreen
from kairos.tui.screens.chat import ChatScreen
from kairos.tui.screens.inbox import InboxScreen
from kairos.tui.screens.label import LabelScreen
from kairos.tui.screens.resolution import ResolutionScreen
from tests.conftest import FakeBackend


async def test_full_case_flow(repo, cfg) -> None:
    registry = LLMRegistry(cfg)
    app = KairosApp(cfg, repo, registry)
    fake = FakeBackend()
    app.engine.backend = fake
    app.engine.director.backend = fake
    app.engine.profiler.backend = fake

    try:
        async with app.run_test(size=(140, 45)) as pilot:
            assert isinstance(app.screen, BootScreen)
            await pilot.press("enter")
            await pilot.pause(0.2)
            assert isinstance(app.screen, InboxScreen)

            await pilot.press("enter")
            await pilot.pause(0.3)
            await pilot.press("f2")
            await pilot.pause(0.2)
            assert isinstance(app.screen, ChatScreen)
            chat = app.screen
            assert chat.mode == "manual"

            await pilot.press("f4")
            await pilot.pause(0.2)
            assert isinstance(app.screen, LabelScreen)
            app.screen.query_one("#btn-clean").press()
            await pilot.pause(0.3)
            assert isinstance(app.screen, ResolutionScreen)

            await pilot.press("enter")
            await pilot.pause(0.3)
            assert isinstance(app.screen, InboxScreen)

            contact = repo.get_contact(chat.contact_id)
            assert contact is not None
            assert contact.label == "clean"
            state = repo.get_game_state()
            assert state.flags_json["filed"] == 1

            await pilot.press("a")
            await pilot.pause(0.2)
            await pilot.press("e")
            await pilot.pause(0.2)
            exports = Path(cfg.game.db_path).parent / "exports"
            assert any(exports.glob("*.md"))
            assert any(exports.glob("*.json"))
    finally:
        await registry.aclose()
