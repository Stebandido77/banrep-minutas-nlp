import math
from datetime import date, timedelta

import numpy as np
import pandas as pd

from banrep_minutas import features as f
from banrep_minutas import function_words as fw
from banrep_minutas import inference
from banrep_minutas.metrics import Settings

S = Settings(mattr_window=5, mtld_threshold=0.72, mtld_min_tokens=4, excluded_blocks=frozenset())


def test_minute_values_without_de_and_content_words():
    tokens = "la tasa de interés de la junta subió".split() * 5
    out = fw.minute_values(tokens, frozenset({"la", "de"}), S)
    assert out["n_de"] == 10 and out["de_per_1000"] == 250
    assert out["n_tokens_without_de"] == 30 and out["n_tokens_content"] == 20
    assert out["function_word_share"] == 50
    without_de = [t for t in tokens if t != "de"]
    content = [t for t in tokens if t not in {"la", "de"}]
    assert out["mtld_without_de"] == f.mtld(without_de, 0.72)
    assert out["mtld_content_words"] == f.mtld(content, 0.72)
    assert not math.isnan(out["mtld_content_words"])


def test_minute_values_short_text_is_nan():
    out = fw.minute_values("de la".split(), frozenset({"la", "de"}), S)
    assert math.isnan(out["mtld_content_words"]) and math.isnan(out["mtld_without_de"])


def test_local_break_with_a_control_absorbs_it():
    rng = np.random.default_rng(0)
    n = 30
    dates = [date(2020, 1, 1) + timedelta(days=30 * i) for i in range(n)]
    after = np.arange(n) >= 15
    z = after * 5.0 + rng.normal(0, 1.0, n)  # the control jumps at the cut
    df = pd.DataFrame(
        {"minute_id": [f"m{i}" for i in range(n)], "meeting_date": dates,
         "format_regime": "x", "n": 500, "z": z, "y": 2.0 * z + rng.normal(0, 0.1, n)}
    )  # fmt: skip
    plain = inference.local_break(inference.Panel(df, df, "y", "n", False), 15, 8, 2)
    ctrl = inference.local_break(inference.Panel(df, df, "y", "n", False, ("z",)), 15, 8, 2)
    assert plain.estimate > 8
    assert abs(ctrl.estimate) < 1
