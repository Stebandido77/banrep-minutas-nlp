from datetime import date

from banrep_minutas.config import load_config


def test_load_default_config():
    cfg = load_config()
    assert cfg.focal_member == "Carolina Soto"
    assert cfg.random_seed == 42
    assert cfg.path("raw").name == "raw"


def test_focal_events_are_ordered_entry_then_exit():
    cfg = load_config()
    events = {e.kind: e.date for e in cfg.focal_events()}
    assert events["entry"] == date(2018, 7, 26)
    assert events["exit"] == date(2021, 8, 27)
    assert events["entry"] < events["exit"]


def test_board_events_cover_placebo_changes():
    cfg = load_config()
    events = cfg.board_events
    assert len(events) >= 50
    assert {e.role for e in events} == {"codirector", "gerente", "minhacienda"}
    assert min(e.date for e in events).year == 2007
    # Every codirector who enters after 2007 is matched by some exit around then.
    entries = [e for e in events if e.kind == "entry" and e.role == "codirector"]
    exits = [e for e in events if e.kind == "exit" and e.role == "codirector"]
    assert abs(len(entries) - len(exits)) <= 5  # current members have no exit yet


def test_same_person_can_hold_two_roles():
    cfg = load_config()
    roles = {e.role for e in cfg.board_events if e.member == "Alberto Carrasquilla"}
    assert roles == {"codirector", "minhacienda"}
