"""Check that the single project environment is complete (`make doctor`).

One environment runs everything: tests, lint, `make audit`, the figures, the notebook and
`banrep-minutas nlp-tables` (PyTorch, spaCy, BERTopic). It must be Python 3.12, because
PyTorch has no stable wheels for newer versions yet (docs/decisiones.md D37, D41).

Standard library only, so it runs before anything is installed. Exit code 1 if a
required check fails. `--skip-nlp` leaves out the language-model extra (used in CI,
where the figure tables are read but not rebuilt).
"""

from __future__ import annotations

import argparse
import importlib
import importlib.metadata as md
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PYTHON = (3, 12)

GROUPS: dict[str, list[str]] = {
    "base": [
        "requests",
        "bs4",
        "lxml",
        "pandas",
        "pyarrow",
        "numpy",
        "scipy",
        "statsmodels",
        "sklearn",
        "matplotlib",
        "yaml",
        "typer",
        "tqdm",
    ],
    "dev": ["pytest", "ruff"],
    "notebook": ["nbconvert", "ipykernel", "IPython"],
    "nlp": ["torch", "spacy", "sentence_transformers", "bertopic", "umap", "hdbscan"],
}
SPACY_MODEL = "es_core_news_md"


def check(label: str, ok: bool, detail: str = "") -> bool:
    mark = "ok   " if ok else "FALLA"
    print(f"[{mark}] {label}{f': {detail}' if detail else ''}")
    return ok


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")  # Spanish messages on a Windows console
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--skip-nlp", action="store_true", help="leave out the nlp extra")
    args = parser.parse_args(argv)

    results = []
    v = sys.version_info
    results.append(
        check(
            f"Python {PYTHON[0]}.{PYTHON[1]}",
            (v.major, v.minor) == PYTHON,
            f"esta es {v.major}.{v.minor}.{v.micro}",
        )
    )

    try:
        pkg = importlib.import_module("banrep_minutas")
        where = Path(pkg.__file__).resolve()
        here = ROOT in where.parents
        results.append(
            check(
                "banrep_minutas instalado desde este repo (pip install -e)",
                here,
                "" if here else "apunta a otra copia",
            )
        )
        results.append(check("versión del paquete", True, md.version("banrep-minutas-nlp")))
    except ImportError as exc:
        results.append(check("banrep_minutas importable", False, str(exc)))

    script = shutil.which("banrep-minutas")
    scripts_dir = Path(sys.executable).parent
    same_env = script is not None and Path(script).resolve().parent in {
        scripts_dir.resolve(),
        (scripts_dir / "Scripts").resolve(),
        (scripts_dir / "bin").resolve(),
    }
    results.append(
        check(
            "comando banrep-minutas del mismo entorno",
            same_env,
            "" if same_env else "no está en PATH o es de otro entorno: activa el entorno",
        )
    )

    groups = [g for g in GROUPS if not (args.skip_nlp and g == "nlp")]
    for group in groups:
        missing = []
        for mod in GROUPS[group]:
            try:
                importlib.import_module(mod)
            except Exception:  # noqa: BLE001 (a broken DLL is as bad as a missing module)
                missing.append(mod)
        results.append(
            check(f"extra {group}", not missing, f"faltan {', '.join(missing)}" if missing else "")
        )

    if not args.skip_nlp:
        try:
            import spacy

            spacy.load(SPACY_MODEL)
            results.append(check(f"modelo de spaCy {SPACY_MODEL}", True))
        except Exception as exc:  # noqa: BLE001
            results.append(
                check(
                    f"modelo de spaCy {SPACY_MODEL}",
                    False,
                    f"{type(exc).__name__}; corre: python -m spacy download {SPACY_MODEL}",
                )
            )

    failed = results.count(False)
    print(
        "\nEntorno completo." if not failed else f"\n{failed} comprobaciones fallaron (ver README)."
    )
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
