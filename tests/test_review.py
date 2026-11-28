from datetime import date

import pytest

from banrep_minutas.review import render_core_review, select_review_sample

REGIMES = {
    "long_2012": (2012, 3),
    "standard_2014": (2015, 3),
    "short_2019": (2019, 1),
    "mixed_2020": (2020, 2),
    "elements_2021": (2022, 0),
}


def meetings():
    rows = []
    for regime, (year, headers) in REGIMES.items():
        for k in range(6):
            rows.append(
                {
                    "minute_id": f"{regime}-{k}",
                    "meeting_date": date(year, 1 + k, 28),
                    "format_regime": regime,
                    "format_regime_text": "x",
                    "n_section_headers": headers,
                    "section_headers": None,
                }
            )
    return rows


def test_sample_has_two_per_regime_and_the_required_cases():
    sample = select_review_sample(meetings(), n=10, per_regime=2, seed=42)
    assert len(sample) == 10
    per_regime = {}
    for r in sample:
        per_regime[r["format_regime"]] = per_regime.get(r["format_regime"], 0) + 1
    assert per_regime == dict.fromkeys(REGIMES, 2)
    assert any(2019 <= r["meeting_date"].year <= 2021 for r in sample)
    assert any(r["n_section_headers"] == 0 for r in sample)
    assert [r["meeting_date"] for r in sample] == sorted(r["meeting_date"] for r in sample)


def test_sample_is_reproducible_and_depends_on_the_seed():
    ids = lambda s: [r["minute_id"] for r in s]  # noqa: E731
    a = select_review_sample(meetings(), n=10, per_regime=2, seed=42)
    b = select_review_sample(list(reversed(meetings())), n=10, per_regime=2, seed=42)
    c = select_review_sample(meetings(), n=10, per_regime=2, seed=7)
    assert ids(a) == ids(b)
    assert ids(a) != ids(c)


def test_sample_fails_when_constraints_cannot_be_met():
    rows = [r for r in meetings() if r["n_section_headers"] > 0 and r["meeting_date"].year < 2019]
    with pytest.raises(ValueError, match="constraints"):
        select_review_sample(rows, n=4, per_regime=2, seed=42)
    with pytest.raises(ValueError, match="too small"):
        select_review_sample(meetings(), n=4, per_regime=2, seed=42)


def test_render_shows_text_next_to_core_with_a_checkbox():
    meta = {
        "minute_id": "m1",
        "meeting_date": date(2016, 7, 29),
        "format_regime": "standard_2014",
        "format_regime_text": "standard",
        "n_section_headers": 2,
        "section_headers": "1. Contexto | 2. Discusión",
    }
    paragraphs = [
        {"paragraph_idx": 0, "block": "context", "in_core": False, "section": "1. Contexto",
         "text": "La inflación <subió>."},
        {"paragraph_idx": 1, "block": "core", "in_core": True, "section": float("nan"),
         "text": "Los directores votaron."},
    ]  # fmt: skip
    text = render_core_review([meta], {"m1": paragraphs}, seed=42, per_regime=2)
    assert "- [ ] **El corte del núcleo es correcto**" in text
    assert "«1. Contexto»; «2. Discusión»" in text
    assert "La inflación &lt;subió&gt;.</td><td>—</td>" in text
    assert "<td>Los directores votaron.</td><td>Los directores votaron.</td>" in text
    assert "Núcleo: 3 de 6 palabras, 1 de 2 párrafos" in text
