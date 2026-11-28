import math
from datetime import date

import pandas as pd

from banrep_minutas import features as f
from banrep_minutas import pandemic
from banrep_minutas.config import load_config
from banrep_minutas.metrics import Settings, load_lexicon
from banrep_minutas.viz import descriptive as fd


def test_remove_lexicon_terms_uses_longest_match():
    lex = f.compile_lexicon(["pandemia", "emergencia sanitaria"])
    tokens = "la Pandemia y la emergencia sanitaria frenaron la emergencia".split()
    assert f.remove_lexicon_terms(tokens, lex) == "la y la frenaron la emergencia".split()
    assert f.remove_lexicon_terms(tokens, frozenset()) == tokens


def test_minute_values_share_and_short_text():
    s = Settings(mattr_window=5, mtld_threshold=0.72, mtld_min_tokens=50,
                 excluded_blocks=frozenset())  # fmt: skip
    lex = f.compile_lexicon(["covid"])
    out = pandemic.minute_values("el covid y la inflación subieron".split(), lex, s)
    assert out["n_pandemic_tokens"] == 1 and out["n_tokens_no_pandemic"] == 5
    assert out["pandemic_share"] == 100 / 6
    assert math.isnan(out["mtld_no_pandemic"])  # below mtld_min_tokens
    assert out["mattr_no_pandemic"] == f.mattr("el y la inflación subieron".split(), 5)


def test_pandemic_lexicon_is_valid_and_unreviewed():
    cfg = load_config()
    rows = load_lexicon(pandemic.lexicon_path(cfg))
    assert {"reviewed", "note"} <= set(rows[0])
    terms = {r["term"] for r in rows}
    assert "pandemia" in terms and "reactivación" not in terms and "cierre" not in terms


def test_prepandemic_split_of_focal_minutes():
    cfg = load_config()
    terms = pd.DataFrame(
        {"minute_id": ["a", "b", "c"], "term": ["x", "x", "x"], "count": [1, 1, 1],
         "regime": ["pre", "focal", "focal"], "transition": [False] * 3,
         "meeting_date": pd.to_datetime([date(2017, 1, 1), date(2019, 1, 1), date(2020, 6, 1)])}
    )  # fmt: skip
    out = fd.prepandemic_terms(terms, cfg)
    assert out["regime"].tolist() == ["pre", "focal_pre_pandemic", "focal_pandemic"]
