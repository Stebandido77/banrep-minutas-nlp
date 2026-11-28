r"""Publication hygiene: no local absolute paths in versioned files, clean notebooks.

`local_path_hits` is what `tests/test_no_local_paths.py` and `make audit` run. It
flags Windows user folders (C:\Users\<name>), Unix homes (/home/<name>, /Users/<name>/)
and the current user's name and home folder. It reads only the files that git
tracks, so ignored data never counts.

`clean_notebook` drops per-cell execution metadata (timestamps) and rewrites any
absolute path of the project root in the outputs as a relative one.
"""

from __future__ import annotations

import getpass
import json
import os
import re
import subprocess
from pathlib import Path

PATTERNS = (
    re.compile(r"[A-Za-z]:[\\/]+Users[\\/]+[A-Za-z0-9._-]+"),
    re.compile(r"/home/[a-z_][A-Za-z0-9._-]*"),
    re.compile(r"/Users/[A-Za-z0-9._-]+/"),
)
BINARY_SUFFIXES = {".png", ".jpg", ".jpeg", ".gif", ".pdf", ".xlsx", ".parquet", ".pyc"}


def user_patterns() -> list[re.Pattern[str]]:
    """The current user's name (as a whole word) and home folder, in both separators."""
    out = []
    names = {os.environ.get("USERNAME", ""), os.environ.get("USER", "")}
    try:
        names.add(getpass.getuser())
    except Exception:  # noqa: BLE001 - no user name available
        pass
    for name in sorted(n for n in names if len(n) >= 4):
        out.append(re.compile(rf"(?<![A-Za-z0-9]){re.escape(name)}(?![A-Za-z0-9])"))
    home = str(Path.home())
    for h in {home, home.replace("\\", "/"), home.replace("\\", "\\\\")}:
        out.append(re.compile(re.escape(h), re.IGNORECASE))
    return out


def tracked_files(root: Path) -> list[Path]:
    out = subprocess.run(
        ["git", "ls-files", "-z"],
        cwd=root,
        capture_output=True,
        check=True,
        stdin=subprocess.DEVNULL,
    )
    return [root / p for p in out.stdout.decode("utf-8").split("\0") if p]


def local_path_hits(root: Path) -> list[str]:
    """`path:line: match` for every local path found in a tracked text file."""
    patterns = [*PATTERNS, *user_patterns()]
    hits = []
    for path in tracked_files(root):
        if path.suffix.lower() in BINARY_SUFFIXES or not path.is_file():
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        for i, line in enumerate(text.splitlines(), start=1):
            for p in patterns:
                m = p.search(line)
                if m:
                    hits.append(f"{path.relative_to(root).as_posix()}:{i}: {m.group(0)}")
                    break
    return hits


def clean_notebook(path: Path, root: Path) -> bool:
    """Drop execution metadata and absolute root paths from a notebook. True if changed."""
    raw = path.read_text(encoding="utf-8")
    nb = json.loads(raw)
    for cell in nb.get("cells", []):
        cell.get("metadata", {}).pop("execution", None)
    text = json.dumps(nb, ensure_ascii=False, indent=1) + "\n"
    for r in {str(root), str(root).replace("\\", "/")}:
        escaped = json.dumps(r)[1:-1]  # the path as it appears inside a JSON string
        for variant in {r, escaped}:
            text = text.replace(variant + "\\\\", "").replace(variant + "/", "")
            text = text.replace(variant, ".")
    if text != raw:
        path.write_text(text, encoding="utf-8", newline="\n")
        return True
    return False
