import pandas as pd
import pytest

from banrep_minutas import core_version, votes
from banrep_minutas.config import load_config
from banrep_minutas.rebuild import merge_tables

CFG = load_config()
PATTERNS = votes.load_patterns(votes.lexicon_path(CFG))


def sentences():
    return pd.DataFrame(
        {"block": ["context", "context", "core", "lead"],
         "in_core": [False, False, True, False],
         "text": ["La inflación bajó.", "Cinco directores votaron por mantener la tasa.",
                  "Los directores destacaron riesgos.", "La Junta decidió por mayoría."]}
    )  # fmt: skip


def test_v2_adds_context_vote_sentences_only():
    v1 = core_version.apply_version(sentences(), "v1", PATTERNS)
    v2 = core_version.apply_version(sentences(), "v2", PATTERNS)
    assert v1["in_core"].tolist() == [False, False, True, False]
    assert v2["in_core"].tolist() == [False, True, True, False]  # the lead stays out
    assert v2["in_core_v1"].tolist() == v1["in_core"].tolist()


def test_with_core_version_sends_robustness_outputs_elsewhere(tmp_path):
    other = core_version.with_core_version(CFG, "v1", tables_dir=tmp_path)
    assert core_version.version(other) == "v1"
    assert other.path("processed").name == "core_v1"
    assert other.raw["analysis"]["tables_dir"] == str(tmp_path)
    same = core_version.with_core_version(CFG, core_version.principal_version(CFG))
    assert same.path("processed") == CFG.path("processed")
    with pytest.raises(ValueError):
        core_version.version(core_version.with_core_version(CFG, "v3"))


def test_merge_tables_adds_core_version_and_demotes_role(tmp_path):
    main, other = tmp_path / "main", tmp_path / "other"
    main.mkdir()
    other.mkdir()
    pd.DataFrame({"x": [1], "role": ["principal"]}).to_csv(main / "t.csv", index=False)
    pd.DataFrame({"x": [2], "role": ["principal"]}).to_csv(other / "t.csv", index=False)
    pd.DataFrame({"x": [3]}).to_csv(other / "only_other.csv", index=False)
    merged = merge_tables(main, other, "v2", "v1")
    out = pd.read_csv(main / "t.csv")
    assert [p.name for p in merged] == ["t.csv"]
    assert out["core_version"].tolist() == ["v2", "v1"]
    assert out["role"].tolist() == ["principal", "robustez"]
    assert merge_tables(main, other, "v2", "v1") == []  # idempotent
    assert not (main / "only_other.csv").exists()
