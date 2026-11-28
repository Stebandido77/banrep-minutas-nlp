"""External series for the robustness controls (docs/decisiones.md D29).

- Inflation: DANE's IPC annex of monthly variations (public file, see
  data/external/README.md). Annual inflation for month m is the product of the 12
  monthly variations ending in m. It is checked against DANE's own "año corrido"
  value for December, which equals the annual rate.
- Policy rate: Banco de la República's series, downloaded by hand (banrep.gov.co
  blocks automated clients, D10), as a CSV with columns `fecha` and `tasa`.
- Pandemic: an indicator between two dated decrees in `config.yaml`.
- Minister of Finance: who held the office at each meeting, from `board_events`.

Each control is assigned with information available at the meeting: inflation of
the previous month (DANE publishes month m early in month m + 1) and the policy
rate in force the day before the meeting.
"""

from __future__ import annotations

import csv
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any

from banrep_minutas.config import BoardEvent

MONTHS_ES = {
    "enero": 1, "febrero": 2, "marzo": 3, "abril": 4, "mayo": 5, "junio": 6, "julio": 7,
    "agosto": 8, "septiembre": 9, "setiembre": 9, "octubre": 10, "noviembre": 11,
    "diciembre": 12,
}  # fmt: skip


# --------------------------------------------------------------------------
# Inflation (DANE)
# --------------------------------------------------------------------------


@dataclass(frozen=True)
class DaneAnnex:
    monthly: dict[tuple[int, int], float]  # (year, month) -> monthly variation in %
    year_to_date_december: dict[int, float]  # year -> "En año corrido" for December


def parse_dane_monthly_table(rows: Sequence[Sequence[Any]]) -> DaneAnnex:
    """Parse the first sheet of DANE's 'anex-IPC-Variacion' workbook.

    The table has a header row starting with "Mes" followed by years, twelve rows
    named after the months and a row "En año corrido".
    """
    header_idx = next(
        i for i, r in enumerate(rows) if r and isinstance(r[0], str) and r[0].strip() == "Mes"
    )
    years = {j: int(v) for j, v in enumerate(rows[header_idx]) if j > 0 and isinstance(v, int)}
    monthly: dict[tuple[int, int], float] = {}
    ytd: dict[int, float] = {}
    for r in rows[header_idx + 1 : header_idx + 15]:
        if not r or not isinstance(r[0], str):
            continue
        name = r[0].strip().lower()
        if name in MONTHS_ES:
            for j, y in years.items():
                if j < len(r) and isinstance(r[j], (int, float)):
                    monthly[(y, MONTHS_ES[name])] = float(r[j])
        elif name.startswith("en a") and "corrido" in name:
            for j, y in years.items():
                if j < len(r) and isinstance(r[j], (int, float)):
                    ytd[y] = float(r[j])
    if not monthly:
        raise ValueError("No monthly variations found in the DANE annex")
    return DaneAnnex(monthly, ytd)


def read_dane_annex(path: Path) -> DaneAnnex:
    import openpyxl

    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    rows = [tuple(r) for r in wb.worksheets[0].iter_rows(values_only=True)]
    return parse_dane_monthly_table(rows)


def annual_inflation(monthly: dict[tuple[int, int], float]) -> dict[tuple[int, int], float]:
    """Annual inflation in % for every month with the 12 previous monthly variations."""
    out = {}
    for y, m in monthly:
        factor = 1.0
        ok = True
        for k in range(12):
            mm, yy = m - k, y
            while mm <= 0:
                mm += 12
                yy -= 1
            if (yy, mm) not in monthly:
                ok = False
                break
            factor *= 1 + monthly[(yy, mm)] / 100
        if ok:
            out[(y, m)] = 100 * (factor - 1)
    return out


def check_against_year_to_date(annex: DaneAnnex, tolerance: float = 0.06) -> list[str]:
    """Years where the rebuilt December annual rate differs from DANE's own figure.

    Monthly variations are rounded to two decimals, so small gaps are expected.
    """
    annual = annual_inflation(annex.monthly)
    return [
        f"{y}: rebuilt {annual[(y, 12)]:.2f} vs DANE {v:.2f}"
        for y, v in sorted(annex.year_to_date_december.items())
        if (y, 12) in annual and abs(annual[(y, 12)] - v) > tolerance
    ]


def previous_month(d: date) -> tuple[int, int]:
    return (d.year - 1, 12) if d.month == 1 else (d.year, d.month - 1)


# --------------------------------------------------------------------------
# Policy rate (Banco de la República, downloaded by hand)
# --------------------------------------------------------------------------


def read_policy_rate(path: Path) -> list[tuple[date, float]]:
    """CSV with `fecha` (YYYY-MM-DD) and `tasa` (percent; comma or dot decimals).

    The separator is `;` if the header uses it (Excel in Spanish) and `,` otherwise.
    A row with more fields than the header (an unquoted "4,25" in a comma file)
    raises instead of being read as 4.
    """
    out = []
    with open(path, encoding="utf-8-sig", newline="") as fh:
        header = fh.readline()
        fh.seek(0)
        reader = csv.DictReader(fh, delimiter=";" if ";" in header else ",")
        for i, row in enumerate(reader, start=2):
            if None in row:
                raise ValueError(f"{path}, line {i}: more fields than the header")
            out.append(
                (date.fromisoformat(row["fecha"].strip()), float(row["tasa"].replace(",", ".")))
            )
    if not out:
        raise ValueError(f"Empty policy rate file: {path}")
    return sorted(out)


def rate_before(series: Sequence[tuple[date, float]], d: date) -> float | None:
    """Last observation strictly before `d` (the rate in force before the decision)."""
    value = None
    for when, rate in series:
        if when >= d:
            break
        value = rate
    return value


# --------------------------------------------------------------------------
# Pandemic and Minister of Finance
# --------------------------------------------------------------------------


def in_window(d: date, start: date, end: date) -> bool:
    return start <= d <= end


def minister_at(d: date, events: Sequence[BoardEvent]) -> str | None:
    """Minister of Finance in office on `d` (the last entry on or before it)."""
    current = None
    for e in sorted(events, key=lambda e: e.date):
        if e.role != "minhacienda" or e.kind != "entry":
            continue
        if e.date <= d:
            current = e.member
    return current
