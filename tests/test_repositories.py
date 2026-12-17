from kairos.core.scenarios import seed


def test_seed_is_idempotent(repo) -> None:
    before = len(repo.list_contacts())
    created = seed(repo)
    assert created == 0
    assert len(repo.list_contacts()) == before


def test_contact_crud(repo) -> None:
    contact, created = repo.get_or_create_contact(
        codename="TEST-01",
        display_name="Test",
        channel_handle="+1-555-9999",
    )
    assert created
    again, created_again = repo.get_or_create_contact(
        codename="TEST-01",
        display_name="Test",
        channel_handle="+1-555-9999",
    )
    assert not created_again
    assert again.id == contact.id
    assert repo.get_contact_by_handle("sms", "+1-555-9999").id == contact.id

    updated = repo.update_contact(contact.id, trust=0.75)
    assert updated.trust == 0.75


def test_conversation_and_messages(repo) -> None:
    contact = repo.list_contacts()[0]
    conv = repo.create_conversation(contact.id)
    assert repo.latest_open_conversation(contact.id).id == conv.id

    for i in range(5):
        repo.add_message(conv.id, "suspect" if i % 2 == 0 else "kairos", f"m{i}")

    assert repo.count_messages(conv.id) == 5
    recent = repo.list_messages(conv.id, limit=2)
    assert [m.content for m in recent] == ["m3", "m4"]
    assert [m.content for m in repo.list_messages(conv.id)][0] == "m0"

    closed = repo.close_conversation(conv.id)
    assert closed.status == "closed"
    assert repo.latest_open_conversation(contact.id) is None


def test_dossier_evidence_memory(repo) -> None:
    contact = repo.list_contacts()[0]
    dossier = repo.get_or_create_dossier(contact.id)
    assert dossier.version == 1

    updated = repo.update_dossier(contact.id, summary="something")
    assert updated.summary == "something"
    assert updated.version == 2

    evidence = repo.add_evidence(
        contact_id=contact.id,
        category="evasion",
        direction="incriminating",
        strength=0.8,
        description="avoided the date question",
        quote="I don't remember",
    )
    assert evidence.id is not None
    assert len(repo.list_evidence(contact.id)) == 1

    repo.add_memory(contact.id, "says they travel often", salience=0.9)
    repo.add_memory(contact.id, "has a sibling", salience=0.2)
    memories = repo.list_memories(contact.id, limit=1)
    assert memories[0].content == "says they travel often"


def test_set_label_history(repo) -> None:
    contact = repo.list_contacts()[0]
    updated, history = repo.set_label(contact.id, "suspected", reason="test")
    assert updated.label == "suspected"
    assert history is not None and history.old_label == "unsure"

    _, no_change = repo.set_label(contact.id, "suspected", reason="again")
    assert no_change is None
    assert len(repo.list_label_history(contact.id)) == 1
