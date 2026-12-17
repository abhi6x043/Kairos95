"""Scenario loading, seeding and beat progression."""

from __future__ import annotations

import json
from pathlib import Path

from ..db.models import Contact, Scenario
from ..db.repositories import Repository
from ..llm.schemas import Beat, Persona, ScenarioFile


def default_data_dir() -> Path:
    return Path(__file__).resolve().parent.parent / "data" / "scenarios"


def load_scenario_files(data_dir: str | Path | None = None) -> list[ScenarioFile]:
    directory = Path(data_dir) if data_dir else default_data_dir()
    scenarios: list[ScenarioFile] = []
    for path in sorted(directory.glob("*.json")):
        raw = json.loads(path.read_text(encoding="utf-8"))
        scenarios.append(ScenarioFile.model_validate(raw))
    return scenarios


def seed(
    repo: Repository,
    data_dir: str | Path | None = None,
) -> int:
    """Insert authored scenarios and their contacts if not already present."""
    created = 0
    for scenario in load_scenario_files(data_dir):
        persona = scenario.persona
        repo.get_or_create_contact(
            codename=persona.codename,
            display_name=persona.display_name,
            channel=persona.channel,
            channel_handle=persona.channel_handle,
            ground_truth=persona.ground_truth,
        )
        if repo.get_scenario_by_key(scenario.key) is None:
            repo.add_scenario(
                key=scenario.key,
                title=scenario.title,
                premise=scenario.premise,
                persona=persona.model_dump(),
                beats=[beat.model_dump() for beat in persona.beats],
            )
            created += 1
    repo.get_game_state()
    return created


def persona_for_scenario(scenario: Scenario | None) -> Persona | None:
    if scenario is None:
        return None
    return Persona.model_validate(scenario.persona_json)


def beats_for_scenario(scenario: Scenario | None) -> list[Beat]:
    if scenario is None:
        return []
    return [Beat.model_validate(beat) for beat in (scenario.beats_json or [])]


def beat_for_turn(beats: list[Beat], turn_count: int) -> Beat | None:
    if not beats:
        return None
    current = beats[0]
    for beat in beats:
        if beat.min_turns <= turn_count:
            current = beat
    return current


def scenario_for_contact(repo: Repository, contact: Contact) -> Scenario | None:
    for scenario in repo.list_scenarios():
        if (scenario.persona_json or {}).get("codename") == contact.codename:
            return scenario
    return None
