import hashlib
import socket
from pathlib import Path

import pytest

FIXTURES = Path(__file__).parent / "fixtures"
# Temporary files of the tests: in the repo root, never under data/ (ignored by git).
TEST_TMP = Path(__file__).resolve().parent.parent / ".pytest_tmp"


def pytest_configure(config):
    """Use .pytest_tmp/ as the base temporary folder unless --basetemp is given."""
    if not config.option.basetemp:
        config.option.basetemp = str(TEST_TMP)


REAL_MANIFEST = TEST_TMP.parent / "data" / "raw" / "manifest.jsonl"


def _digest(path: Path) -> str | None:
    return hashlib.sha256(path.read_bytes()).hexdigest() if path.exists() else None


@pytest.fixture(autouse=True, scope="session")
def _real_manifest_untouched():
    """Tests work on tmp_path copies; the real download manifest must not change."""
    before = _digest(REAL_MANIFEST)
    yield
    assert _digest(REAL_MANIFEST) == before, "a test modified data/raw/manifest.jsonl"


@pytest.fixture(autouse=True)
def _no_network(monkeypatch):
    """Fail loudly if any test tries to open a network connection."""

    def guard(*args, **kwargs):
        raise RuntimeError("Network access is not allowed in tests")

    monkeypatch.setattr(socket.socket, "connect", guard)
    monkeypatch.setattr(socket, "create_connection", guard)


@pytest.fixture
def fixture_text():
    def read(name: str) -> str:
        return (FIXTURES / name).read_text(encoding="utf-8")

    return read
