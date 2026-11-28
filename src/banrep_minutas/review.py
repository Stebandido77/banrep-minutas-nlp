"""Manual review of the comparable core (docs/revision_nucleos.md, D23).

`select_review_sample` draws minutes with a fixed seed: at least `per_regime` per
format regime, at least one meeting from 2019-2021 and at least one minute without
section headers. `render_core_review` shows every paragraph next to what the core
kept, with one checkbox per minute.
"""

from __future__ import annotations

import html
import random
from collections.abc import Sequence
from datetime import date
from pathlib import Path
from typing import Any

MAX_ATTEMPTS = 1000


def _meets_constraints(sample: Sequence[dict[str, Any]]) -> bool:
    in_2019_2021 = any(2019 <= r["meeting_date"].year <= 2021 for r in sample)
    without_headers = any(int(r["n_section_headers"]) == 0 for r in sample)
    return in_2019_2021 and without_headers


def select_review_sample(
    meetings: Sequence[dict[str, Any]], n: int, per_regime: int, seed: int
) -> list[dict[str, Any]]:
    """Seeded sample of `n` meetings (rows with minute_id, meeting_date,
    format_regime and n_section_headers), sorted by meeting date.

    Each format regime gets `per_regime` minutes (all of them if it has fewer); the
    rest of `n` is drawn from the remaining minutes. The draw is repeated with the
    same generator until the sample has a 2019-2021 meeting and a minute without
    headers, so the result depends only on the data and the seed.
    """
    by_regime: dict[str, list[dict[str, Any]]] = {}
    for r in sorted(meetings, key=lambda r: r["minute_id"]):
        by_regime.setdefault(r["format_regime"], []).append(r)
    if per_regime * len(by_regime) > n:
        raise ValueError(f"n={n} is too small for {per_regime} per regime x {len(by_regime)}")
    rng = random.Random(seed)
    for _ in range(MAX_ATTEMPTS):
        sample: list[dict[str, Any]] = []
        for regime in sorted(by_regime):
            pool = by_regime[regime]
            sample += rng.sample(pool, min(per_regime, len(pool)))
        chosen = {r["minute_id"] for r in sample}
        rest = [r for regime in sorted(by_regime) for r in by_regime[regime]]
        rest = [r for r in rest if r["minute_id"] not in chosen]
        sample += rng.sample(rest, min(n - len(sample), len(rest)))
        if _meets_constraints(sample):
            return sorted(sample, key=lambda r: r["meeting_date"])
    raise ValueError("No sample meets the constraints; check the data")


def _cell(text: str) -> str:
    return html.escape(text).replace("\n", "<br>")


def render_minute(meta: dict[str, Any], paragraphs: Sequence[dict[str, Any]]) -> list[str]:
    """Markdown for one minute: checkbox, then a two-column HTML table."""
    d: date = meta["meeting_date"]
    n_core = sum(len(p["text"].split()) for p in paragraphs if p["in_core"])
    n_all = sum(len(p["text"].split()) for p in paragraphs)
    raw_headers = meta.get("section_headers")
    # minutes_meta stores the headers joined with " | " (NaN when there are none)
    headers = raw_headers.split(" | ") if isinstance(raw_headers, str) and raw_headers else []
    lines = [
        f'<a id="{meta["minute_id"]}"></a>',
        "",
        f"## {meta['minute_id']} — reunión del {d.isoformat()}",
        "",
        f"- Régimen de formato: `{meta['format_regime']}` "
        f"(clase según el texto: `{meta['format_regime_text']}`)",
        f"- Encabezados de sección: {len(headers)}"
        + (": " + "; ".join(f"«{h}»" for h in headers) if headers else " (minuta sin encabezados)"),
        f"- Núcleo: {n_core} de {n_all} palabras, "
        f"{sum(bool(p['in_core']) for p in paragraphs)} de {len(paragraphs)} párrafos",
        "",
        "- [ ] **El corte del núcleo es correcto**",
        "- Notas: ",
        "",
        "<table>",
        "<tr><th>#</th><th>Bloque</th><th>Texto original</th><th>Núcleo extraído</th></tr>",
    ]
    for p in paragraphs:
        core = _cell(p["text"]) if p["in_core"] else "—"
        name = p.get("section")
        section = f"<br><sub>{_cell(name)}</sub>" if isinstance(name, str) and name else ""
        lines.append(
            f"<tr><td>{p['paragraph_idx']}</td><td><code>{p['block']}</code>{section}</td>"
            f"<td>{_cell(p['text'])}</td><td>{core}</td></tr>"
        )
    lines += ["</table>", ""]
    return lines


def render_core_review(
    sample: Sequence[dict[str, Any]],
    paragraphs_by_minute: dict[str, Sequence[dict[str, Any]]],
    seed: int,
    per_regime: int,
) -> str:
    regimes = sorted({r["format_regime"] for r in sample})
    lines = [
        "# Revisión manual del núcleo comparable",
        "",
        "Generado por `banrep-minutas review-core` (D23). Marca la casilla de cada minuta si "
        "el corte es correcto y anota lo que falle. Si se regenera, las marcas se pierden: "
        "cópialas antes.",
        "",
        f"- Muestra: {len(sample)} minutas, semilla `{seed}`, al menos {per_regime} por "
        f"régimen de formato ({', '.join(f'`{r}`' for r in regimes)}), al menos una reunión "
        "de 2019-2021 y al menos una minuta sin encabezados.",
        "- El núcleo es la discusión y la decisión de política (`block = core`, D21). La "
        "columna derecha muestra el párrafo solo si quedó en el núcleo; «—» quiere decir "
        "que quedó fuera.",
        "- Qué revisar: que no falte deliberación de la Junta en el núcleo y que no entre "
        "contexto macroeconómico, lead ni lista de asistentes.",
        "",
        "| Minuta | Reunión | Régimen de formato | Encabezados | Corte correcto |",
        "|---|---|---|---|---|",
    ]
    for r in sample:
        lines.append(
            f"| [{r['minute_id']}](#{r['minute_id']}) | {r['meeting_date'].isoformat()} | "
            f"`{r['format_regime']}` | {int(r['n_section_headers'])} | ☐ |"
        )
    lines.append("")
    for r in sample:
        lines += render_minute(r, paragraphs_by_minute.get(r["minute_id"], []))
    return "\n".join(lines)


def write_core_review(cfg: Any) -> tuple[Path, list[dict[str, Any]]]:
    """Read data/interim/ and write the review file named in `core_review.output`."""
    import pandas as pd

    from banrep_minutas.metrics import unique_meetings

    settings = cfg.raw["core_review"]
    interim = cfg.path("interim")
    meta = unique_meetings(pd.read_parquet(interim / "minutes_meta.parquet"))
    paragraphs = pd.read_parquet(interim / "minutes.parquet")
    sample = select_review_sample(
        meta.to_dict("records"),
        n=int(settings["n_minutes"]),
        per_regime=int(settings["per_format_regime"]),
        seed=cfg.random_seed,
    )
    ids = {r["minute_id"] for r in sample}
    by_minute = {
        k: g.sort_values("paragraph_idx").to_dict("records")
        for k, g in paragraphs[paragraphs["minute_id"].isin(ids)].groupby("minute_id")
    }
    out = cfg.root / settings["output"]
    per_regime = int(settings["per_format_regime"])
    text = render_core_review(sample, by_minute, cfg.random_seed, per_regime)
    out.write_text(text, encoding="utf-8")
    return out, sample
