import json
import shutil
import subprocess
from pathlib import Path

import pytest

from banrep_minutas import hygiene

ROOT = Path(__file__).resolve().parent.parent


def _is_repo() -> bool:
    if shutil.which("git") is None:
        return False
    r = subprocess.run(
        ["git", "rev-parse", "--is-inside-work-tree"],
        cwd=ROOT,
        capture_output=True,
        stdin=subprocess.DEVNULL,
    )
    return r.returncode == 0


@pytest.mark.skipif(not _is_repo(), reason="needs a git checkout")
def test_no_local_absolute_paths_in_versioned_files():
    hits = hygiene.local_path_hits(ROOT)
    assert hits == [], "local paths in versioned files:\n" + "\n".join(hits[:20])


def test_patterns_catch_windows_and_unix_homes():
    sep = "\\"
    line_win = "x = C:" + sep + "Users" + sep + "someone" + sep + "proj"
    line_unix = "path /" + "home/someone/proj"
    assert any(p.search(line_win) for p in hygiene.PATTERNS)
    assert any(p.search(line_unix) for p in hygiene.PATTERNS)
    # A bare mention of the folder, as in the audit document, is not a path.
    assert not any(p.search("Rutas absolutas (`C:" + sep + "Users`)") for p in hygiene.PATTERNS)


def test_clean_notebook_drops_timestamps_and_root(tmp_path):
    root = tmp_path / "repo"
    nb = tmp_path / "n.ipynb"
    content = {
        "cells": [
            {"cell_type": "code", "metadata": {"execution": {"a": 1}},
             "outputs": [{"text": f"saved in {root / 'outputs'}"}], "source": []}
        ],
        "metadata": {}, "nbformat": 4, "nbformat_minor": 5,
    }  # fmt: skip
    nb.write_text(json.dumps(content), encoding="utf-8")
    assert hygiene.clean_notebook(nb, root)
    out = json.loads(nb.read_text(encoding="utf-8"))
    assert "execution" not in out["cells"][0]["metadata"]
    assert out["cells"][0]["outputs"][0]["text"] == "saved in outputs"
