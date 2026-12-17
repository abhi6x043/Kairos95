from __future__ import annotations

import json

import pytest

from kairos.core.export import (
    dossier_markdown,
    dossier_payload,
    export_all,
    export_contact,
)


def test_export_contact_writes_markdown_and_json(repo, tmp_path) -> None:
    contact = repo.list_contacts()[0]
    repo.add_memory(contact.id, "Pays rent on the 3rd.", kind="fact", salience=0.9)

    paths = export_contact(repo, contact.id, tmp_path)

    assert {path.suffix for path in paths} == {".md", ".json"}
    json_path = next(path for path in paths if path.suffix == ".json")
    md_path = next(path for path in paths if path.suffix == ".md")
    payload = json.loads(json_path.read_text(encoding="utf-8"))
    assert payload["contact"]["codename"] == contact.codename
    assert payload["contact"]["ground_truth"] is None
    assert payload["memories"][0]["content"] == "Pays rent on the 3rd."
    markdown = md_path.read_text(encoding="utf-8")
    assert contact.codename in markdown
    assert "## Evidence" in markdown
    assert "Pays rent on the 3rd." in markdown


def test_ground_truth_is_exported_only_after_resolution(repo) -> None:
    contact = repo.list_contacts()[0]
    assert dossier_payload(repo, contact.id)["contact"]["ground_truth"] is None

    repo.set_label(contact.id, "suspected", reason="test")
    payload = dossier_payload(repo, contact.id)
    assert payload["contact"]["ground_truth"] == contact.ground_truth


def test_export_all_covers_every_contact(repo, tmp_path) -> None:
    contacts = repo.list_contacts()
    paths = export_all(repo, tmp_path)

    assert len(paths) == 2 * len(contacts)
    stems = {path.stem for path in paths}
    assert {contact.codename.lower() for contact in contacts} == stems


def test_export_unknown_contact_raises(repo, tmp_path) -> None:
    with pytest.raises(KeyError):
        export_contact(repo, 999_999, tmp_path)


def test_markdown_handles_missing_dossier(repo) -> None:
    contact = repo.list_contacts()[0]
    payload = dossier_payload(repo, contact.id)

    assert payload["dossier"] is None
    markdown = dossier_markdown(payload)
    assert "_(pending analysis)_" in markdown
    assert "_no traits recorded_" in markdown
