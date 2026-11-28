from datetime import date

import pandas as pd

from banrep_minutas import batch2, chronology
from banrep_minutas.config import BoardEvent


def ev(member, kind, d, verified=True, role="codirector"):
    return BoardEvent(member, kind, d, role=role, verified=verified)


EVENTS = [
    ev("A", "entry", date(2015, 1, 1)),
    ev("A", "exit", date(2021, 3, 1), verified=False),
    ev("B", "entry", date(2021, 2, 24)),
    ev("M", "entry", date(2018, 8, 7), role="minhacienda"),
]


def test_holders_at_sets_aside_members_near_an_unverified_date():
    far = chronology.holders_at(date(2021, 1, 15), EVENTS, "codirector", 30)
    assert far.certain == ["A"] and far.uncertain == []
    near = chronology.holders_at(date(2021, 3, 26), EVENTS, "codirector", 30)
    assert near.certain == ["B"]
    assert near.uncertain == ["A (exit 2021-03-01 sin verificar; en el cargo según config: no)"]
    assert chronology.holders_at(date(2021, 3, 26), EVENTS, "minhacienda", 30).certain == ["M"]


def test_window_minutes_takes_last_focal_and_first_post():
    m = pd.DataFrame(
        {"meeting_date": [date(2020, i, 1) for i in range(1, 9)],
         "regime": ["pre", "focal", "focal", "focal", "post", "post", "post", "post"]}
    )  # fmt: skip
    w = chronology.window_minutes(m, 2)
    assert w["regime"].tolist() == ["focal", "focal", "post", "post"]
    assert w["meeting_date"].tolist()[0] == date(2020, 3, 1)


def test_verification_status():
    assert batch2.verification_status([True, True]) == "sí"
    assert batch2.verification_status([False]) == "no"
    assert batch2.verification_status([True, False]) == "parcial"
