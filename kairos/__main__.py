"""CLI entrypoint."""

from __future__ import annotations

import asyncio
import contextlib
import logging
import os
import shutil
import time
from pathlib import Path

import typer

from .config import AppConfig
from .core.export import export_all
from .core.scenarios import seed
from .db.engine import Database
from .db.repositories import Repository
from .llm.registry import LLMRegistry


def _setup_logging(db_path: Path) -> None:
    if str(db_path) == ":memory:":
        return
    level_name = os.getenv("KAIROS_LOG_LEVEL", "INFO").upper()
    level = getattr(logging, level_name, logging.INFO)
    try:
        logging.basicConfig(
            filename=db_path.with_suffix(".log"),
            level=level,
            format="%(asctime)s %(levelname)s %(name)s: %(message)s",
            force=True,
        )
    except OSError:
        logging.basicConfig(level=level)


def _backup_db(path: Path) -> None:
    if not path.exists():
        return
    stamp = time.strftime("%Y%m%d-%H%M%S")
    backup = path.with_name(f"{path.name}.bak.{stamp}")
    shutil.copy2(path, backup)
    for suffix in ("", "-wal", "-shm"):
        sidecar = path.with_name(f"{path.name}{suffix}")
        with contextlib.suppress(FileNotFoundError):
            sidecar.unlink()
    typer.echo(f"Backed up existing case file to {backup}")


def run(
    db: str | None = typer.Option(None, "--db", help="Path to the SQLite case file."),
    config: str | None = typer.Option(None, "--config", help="Path to config.toml."),
    profile: str | None = typer.Option(
        None,
        "--profile",
        help="Model profile (ollama, cpu_small, cpu_tiny, gpu_quality, openai_cloud, ...).",
    ),
    new_game: bool = typer.Option(
        False, "--new-game", is_flag=True, help="Back up and start a fresh case file."
    ),
    check: bool = typer.Option(
        False, "--check", is_flag=True, help="Check the configured LLM endpoint and exit."
    ),
    export: str | None = typer.Option(
        None,
        "--export",
        help="Export every dossier to DIR as Markdown + JSON, then exit.",
    ),
) -> None:
    """Kairos95 — The Art of Knowing What Isn't Said."""
    cfg = AppConfig.load(config, active_profile=profile, db_path=db)
    db_path = Path(cfg.game.db_path)
    _setup_logging(db_path)
    if new_game and str(db_path) != ":memory:":
        _backup_db(db_path)

    database = Database(db_path)
    database.create_all()
    repo = Repository(database)
    if cfg.game.seed_on_first_run and repo.is_empty():
        created = seed(repo)
        if created:
            typer.echo(f"Seeded {created} case file(s) for Wave 1.")

    if export:
        paths = export_all(repo, Path(export))
        typer.echo(f"Exported {len(paths)} dossier file(s) to {export}.")
        database.close()
        raise typer.Exit(code=0)

    registry = LLMRegistry(cfg)
    if check:

        async def _check() -> bool:
            try:
                backend = registry.get()
            except Exception as exc:  # noqa: BLE001 - surface config errors as offline
                typer.echo(f"error: {exc}", err=True)
                await registry.aclose()
                return False
            ok = await backend.ping()
            await registry.aclose()
            return ok

        ok = asyncio.run(_check())
        status = "online" if ok else "offline"
        typer.echo(
            f"profile={cfg.llm.active} "
            f"dialogue={cfg.llm.get_profile().dialogue_model} "
            f"status={status}"
        )
        database.close()
        raise typer.Exit(code=0 if ok else 1)

    from .tui.app import KairosApp

    try:
        KairosApp(cfg, repo, registry).run()
    finally:
        with contextlib.suppress(Exception):
            asyncio.run(registry.aclose())
        database.close()


def main() -> None:
    typer.run(run)


if __name__ == "__main__":
    main()
