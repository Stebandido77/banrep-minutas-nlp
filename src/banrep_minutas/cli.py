"""Command line entry point: `banrep-minutas <command>`."""

from __future__ import annotations

from pathlib import Path

import typer

from banrep_minutas.config import DEFAULT_CONFIG_PATH, load_config

app = typer.Typer(help="NLP analysis of Banco de la República board minutes.", no_args_is_help=True)

ConfigOption = typer.Option(DEFAULT_CONFIG_PATH, "--config", "-c", help="Path to config.yaml")
RefreshIndexOption = typer.Option(
    False, "--refresh-index", help="Rebuild the index with the CDX API (one query per prefix)"
)
OnlyOption = typer.Option(
    None,
    "--only",
    help="Process only the minute URL with this slug, e.g. minutas-banrep-julio-2025",
)
FolderArgument = typer.Argument(..., help="Folder with HTML/PDF/ZIP minutes saved by hand")


@app.command()
def acquire(config: Path = ConfigOption) -> None:
    """Acquire documents from configured permitted sources."""
    from banrep_minutas.acquisition import acquire as run_acquisition

    result = run_acquisition(load_config(config))
    typer.echo(f"Manifest: {result.manifest}")
    typer.echo(
        f"Downloaded {result.downloaded}, cached {result.cached}, "
        f"duplicates {result.duplicates}, failures {len(result.failures)}"
    )
    for source, status in result.sources.items():
        typer.echo(f"  {source}: {status}")


@app.command()
def coverage(config: Path = ConfigOption) -> None:
    """Show observed yearly coverage; unknown years are explicit."""
    from banrep_minutas.acquisition import coverage as get_coverage

    for year, row in get_coverage(load_config(config)).items():
        typer.echo(
            f"{year}: known={row['known']} acquired={row['acquired']} "
            f"missing={row['missing']} unknown={row['unknown']}"
        )


@app.command()
def scrape(config: Path = ConfigOption) -> None:
    """Phase 1: download raw minutes."""
    from banrep_minutas import scrape as mod

    cfg = load_config(config)
    manifest = cfg.path("raw") / mod.MANIFEST_NAME
    try:
        path = mod.scrape_all(cfg)
    except mod.BlockedError as exc:
        typer.echo(f"Stopped: {exc}", err=True)
        typer.echo(
            f"Partial manifest kept at {manifest}. The site's bot manager is blocking "
            "automated requests; see docs/decisiones.md (D10). Re-run later to resume.",
            err=True,
        )
        raise typer.Exit(code=2) from exc
    _print_manifest_summary(path)


def _print_manifest_summary(path: Path) -> None:
    from collections import Counter

    from banrep_minutas.scrape import read_manifest

    records = read_manifest(path).values()
    statuses = Counter(r["status"] for r in records)
    by_slug = {r["slug"]: (r.get("listed_date") or "????")[:4] for r in records}
    years = Counter(by_slug.values())
    typer.echo(f"Manifest: {path}")
    typer.echo("Status: " + ", ".join(f"{k}={v}" for k, v in sorted(statuses.items())))
    typer.echo(
        "Minutes per listed year: " + ", ".join(f"{k}:{v}" for k, v in sorted(years.items()))
    )


@app.command()
def ingest(
    folder: Path = FolderArgument,
    config: Path = ConfigOption,
) -> None:
    """Register hand-saved HTML/PDF/ZIP minutes without network access."""
    from banrep_minutas import ingest as mod

    try:
        result = mod.ingest_folder(load_config(config), folder)
    except NotADirectoryError as exc:
        typer.echo(str(exc), err=True)
        raise typer.Exit(code=1) from exc
    typer.echo(
        f"Added {result.added}, duplicates {result.duplicates}, "
        f"conflicts {len(result.conflicts)}, rejected {len(result.rejected)}"
    )
    for src, reason in result.conflicts:
        typer.echo(f"  conflict: {src.name}: {reason}", err=True)
    for src, reason in result.rejected:
        typer.echo(f"  rejected: {src.name}: {reason}", err=True)
    _print_manifest_summary(result.manifest)


@app.command()
def wayback(
    refresh_index: bool = RefreshIndexOption,
    only: str | None = OnlyOption,
    config: Path = ConfigOption,
) -> None:
    """Phase 1 fallback: download minutes from the Internet Archive (only archive.org)."""
    from banrep_minutas import wayback as mod

    cfg = load_config(config)
    try:
        result = mod.run_wayback(cfg, refresh_index=refresh_index, only=only)
    except ValueError as exc:
        typer.echo(f"Error: {exc}", err=True)
        raise typer.Exit(code=1) from exc
    except mod.RateLimitedError as exc:
        typer.echo(f"Stopped: {exc}", err=True)
        typer.echo("Partial manifest and report kept. Re-run later to resume.", err=True)
        raise typer.Exit(code=3) from exc
    s = mod.summarize(result.entries)
    settings = mod.WaybackSettings.from_config(cfg)
    last_year = max([settings.first_year, *s["minutes_per_year"]])
    typer.echo(f"Manifest: {result.manifest}")
    typer.echo(f"Report: {result.report}")
    typer.echo(
        f"Downloaded {result.downloaded}, cached {result.cached}, "
        f"without valid snapshot {s['without_valid_snapshot']}, "
        f"excluded non-minute URLs {len(result.excluded)}"
    )
    typer.echo("Minutes per year (meeting date, else URL):")
    for year in range(settings.first_year, last_year + 1):
        typer.echo(f"  {year}: {s['minutes_per_year'].get(year, 0)}")
    typer.echo(
        f"Snapshot lag in days (snapshot - publication): median {s['lag_days_median']}, "
        f"max {s['lag_days_max']}; reference used: {s['lag_reference_basis']}"
    )
    if s["possible_duplicates"]:
        typer.echo(f"Possible duplicates (same meeting date): {len(s['possible_duplicates'])}")
    if s["url_without_year"]:
        typer.echo(f"Minute URLs without a year: {s['url_without_year']}")


@app.command()
def audit(config: Path = ConfigOption) -> None:
    """Mark Wayback copies archived long after publication (provenance_risk), no network."""
    from banrep_minutas import audit as mod

    cfg = load_config(config)
    path, rows = mod.audit_manifest(cfg)
    risky = [r for r in rows if r.provenance_risk]
    unknown = [r for r in rows if r.lag_days is None]
    typer.echo(f"Manifest: {path}")
    typer.echo(
        f"Wayback records {len(rows)}, provenance_risk {len(risky)} "
        f"(> {cfg.raw['wayback']['provenance_risk_days']} days), lag unknown {len(unknown)}"
    )
    for r in risky:
        typer.echo(
            f"  {r.slug}: snapshot {r.snapshot_date}, reference {r.reference_date} "
            f"({r.reference_basis}), lag {r.lag_days} days"
        )


@app.command()
def parse(config: Path = ConfigOption) -> None:
    """Phase 2: parse raw minutes into paragraphs."""
    from collections import Counter

    import pandas as pd

    from banrep_minutas import parse as mod

    minutes, meta_path = mod.parse_all(load_config(config))
    meta = pd.read_parquet(meta_path)
    ok = meta[meta["parse_error"].isna()]
    unique = ok[ok["duplicate_of"].isna()]
    typer.echo(f"Wrote {minutes} and {meta_path}")
    typer.echo(
        f"Parsed {len(ok)} of {len(meta)} records; {len(unique)} unique meetings, "
        f"{len(ok) - len(unique)} duplicates, {int(meta['parse_error'].notna().sum())} errors"
    )
    years = Counter(d.year for d in unique["meeting_date"] if d is not None)
    typer.echo("Meetings per year: " + ", ".join(f"{y}:{n}" for y, n in sorted(years.items())))
    typer.echo(
        "Meeting date basis: "
        + ", ".join(f"{k}={v}" for k, v in unique["meeting_date_basis"].value_counts().items())
    )
    typer.echo(f"With attendance list: {int(unique['has_attendance'].sum())}")
    for _, row in meta[meta["parse_error"].notna()].iterrows():
        typer.echo(f"  error: {row['minute_id']}: {row['parse_error']}", err=True)


@app.command()
def preprocess(config: Path = ConfigOption) -> None:
    """Phase 3: sentences (spaCy), tokens, syllables and boilerplate flags."""
    import pandas as pd

    from banrep_minutas import preprocess as mod

    path = mod.preprocess_all(load_config(config))
    df = pd.read_parquet(path)
    typer.echo(f"Wrote {path}")
    typer.echo(
        f"{len(df)} sentences in {df['minute_id'].nunique()} minutes; "
        f"{int(df['boilerplate'].sum())} flagged as boilerplate; "
        f"{int(df['in_core'].sum())} in the comparable core"
    )


@app.command("review-core")
def review_core(config: Path = ConfigOption) -> None:
    """Write docs/revision_nucleos.md: seeded sample of minutes, text next to core."""
    from banrep_minutas import review as mod

    path, sample = mod.write_core_review(load_config(config))
    typer.echo(f"Wrote {path}")
    for r in sample:
        typer.echo(f"  {r['meeting_date']} {r['format_regime']:<14} {r['minute_id']}")


@app.command()
def features(
    config: Path = ConfigOption,
    figures: bool = typer.Option(True, help="Also write the exploratory figures"),
) -> None:
    """Phase 4: key metrics per minute (core and full minute, with and without boilerplate)."""
    from banrep_minutas import metrics as mod

    cfg = load_config(config)

    def report_short(counts: list[dict]) -> None:
        typer.echo("Short texts before computing (MATTR and MTLD stay NaN, flagged):")
        for r in counts:
            if r["variant"].startswith("core"):
                cols = [k for k in r if k.startswith("below_")]
                below = ", ".join(f"{k}={r[k]}" for k in cols)
                typer.echo(f"  {r['format_regime']:<14} {r['variant']:<11} {below}")

    result = mod.build_metrics_table(cfg, on_short_texts=report_short)
    typer.echo(f"Wrote {result.table} ({len(result.rows)} minutes)")
    typer.echo(f"Wrote {result.correlations}, {result.columns}, {result.sensitivity}")
    typer.echo(f"Wrote {result.report}")
    for name, digest in result.lexicon_hashes.items():
        typer.echo(f"  lexicon {name}: sha256 {digest[:16]}... (freeze before Phase 5)")

    from banrep_minutas import units

    u = units.build_unit_tables(cfg, result.rows)
    typer.echo(
        f"Wrote {u.segments} ({len(u.segment_rows)} segments), "
        f"{u.paragraphs} ({len(u.paragraph_rows)} paragraphs) and {u.contrasts}"
    )
    if figures:
        from banrep_minutas import viz

        paths = viz.plot_exploratory_metrics(cfg, result.table)
        typer.echo(f"Wrote {len(paths)} exploratory figures in {paths[0].parent}")


@app.command()
def analyze(
    config: Path = ConfigOption,
    batch: str = typer.Option(
        "all", help="1 (regimes and ITS), 2 (event study, placebos, robustness) or all"
    ),
) -> None:
    """Phase 5: regimes, segmented regression, event study, placebos and robustness."""
    from banrep_minutas import analysis as mod

    cfg = load_config(config)
    if batch not in ("1", "2", "all"):
        raise typer.BadParameter("--batch must be 1, 2 or all")
    if batch == "2":
        _run_batch2(cfg)
        return
    result = mod.run_all(cfg)
    typer.echo(f"Wrote {result.identification_doc}")
    typer.echo(f"Wrote {result.estimates}, {result.coefficients} and {result.summary}")
    deficient = [f"{f.metric}/{f.spec.name}" for f in result.fits if f.rank_deficient]
    if deficient:
        typer.echo(f"Rank-deficient designs: {', '.join(deficient)}", err=True)
    if batch == "all":
        _run_batch2(cfg)


def _run_batch2(cfg) -> None:
    from banrep_minutas import batch2

    result = batch2.run_batch2(cfg, progress=lambda step: typer.echo(f"  batch 2: {step}..."))
    typer.echo(f"Wrote {len(result.tables)} tables and {result.summary}")


@app.command()
def pandemic(config: Path = ConfigOption) -> None:
    """Pandemic vocabulary per minute and metrics without it (robustness, D32)."""
    from banrep_minutas.pandemic import build_pandemic_tables

    r = build_pandemic_tables(load_config(config))
    typer.echo(f"Wrote {r.minutes} and {r.segments}")
    typer.echo(f"  {r.n_minutes_with_terms} minutes mention pandemic terms in the core")
    typer.echo(f"  lexicon pandemic: sha256 {r.lexicon_sha256[:16]}...")


@app.command()
def terms(config: Path = ConfigOption) -> None:
    """Term counts per minute (core without boilerplate) for the word figures."""
    from banrep_minutas.terms import build_term_counts

    typer.echo(f"Wrote {build_term_counts(load_config(config))}")


@app.command("nlp-tables")
def nlp_tables(config: Path = ConfigOption) -> None:
    """Embeddings, BERTopic and spaCy tables for figures 26-28 (needs the nlp extra, D37)."""
    from banrep_minutas.nlp_tables import build_nlp_tables

    r = build_nlp_tables(load_config(config))
    for p in r.paths:
        typer.echo(f"Wrote {p}")
    typer.echo(f"  {r.n_paragraphs} paragraphs, {r.n_topics} topics, model {r.model}")


NotebookArg = typer.Argument(Path("notebooks/01_analisis_completo.ipynb"))


@app.command("nlp-topics-k")
def nlp_topics_k(config: Path = ConfigOption) -> None:
    """Figure 27 sensitivity: BERTopic with k = 6, 10 and 15 (needs the nlp extra, D37)."""
    from banrep_minutas.nlp_tables import topic_sensitivity

    for p in topic_sensitivity(load_config(config)):
        typer.echo(f"Wrote {p}")


@app.command("clean-notebook")
def clean_notebook_cmd(path: Path = NotebookArg, config: Path = ConfigOption) -> None:
    """Drop execution timestamps and absolute project paths from a notebook."""
    from banrep_minutas.hygiene import clean_notebook

    cfg = load_config(config)
    changed = clean_notebook(cfg.root / path if not path.is_absolute() else path, cfg.root)
    typer.echo(f"{path}: {'cleaned' if changed else 'already clean'}")


@app.command("audit-paths")
def audit_paths(config: Path = ConfigOption) -> None:
    """Fail if a versioned file contains a local absolute path or the user's name."""
    from banrep_minutas.hygiene import local_path_hits

    hits = local_path_hits(load_config(config).root)
    for h in hits:
        typer.echo(h)
    if hits:
        raise typer.Exit(1)
    typer.echo("No local paths in versioned files.")


@app.command("rebuild")
def rebuild(config: Path = ConfigOption) -> None:
    """Recompute metrics and results for the principal core and for v1, side by side (D39)."""
    from banrep_minutas.rebuild import rebuild_all

    merged = rebuild_all(load_config(config), say=lambda s: typer.echo(f"  {s}..."))
    typer.echo(f"Merged {len(merged)} result tables with a core_version column")


@app.command("label-tables")
def label_tables_cmd(config: Path = ConfigOption) -> None:
    """Append the period (antes/soto/después) and pandemic columns to published tables (D40)."""
    from banrep_minutas.period_columns import label_tables

    cfg = load_config(config)
    done, skipped = label_tables(cfg)
    for p in done:
        typer.echo(f"Labelled {p.relative_to(cfg.root).as_posix()}")
    for p in skipped:
        typer.echo(
            f"Skipped (no minute, date or period per row) {p.relative_to(cfg.root).as_posix()}"
        )


@app.command("core-v2")
def core_v2(config: Path = ConfigOption) -> None:
    """Core v2 (core + decision and vote sentences) side by side with v1 (D38)."""
    from banrep_minutas import analysis
    from banrep_minutas import core_v2 as cv

    cfg = load_config(config)
    from banrep_minutas.core_version import with_core_version

    for p in cv.build_core_v2(cfg):
        typer.echo(f"Wrote {p}")
    # D38 compares against v1: its minute and segment tables (data/processed/core_v1 once v2
    # is the principal core, D39)
    minutes, segments = analysis.load_analysis_data(with_core_version(cfg, "v1"))
    tables_dir = cfg.root / cfg.raw["analysis"].get("tables_dir", "outputs/tables")
    for p in cv.write_comparison(cfg, minutes, segments, tables_dir):
        typer.echo(f"Wrote {p}")


@app.command()
def votes(config: Path = ConfigOption) -> None:
    """Per minute: does it say how many members voted for each option? (figure 29, D36)."""
    from banrep_minutas.votes import build_vote_table

    typer.echo(f"Wrote {build_vote_table(load_config(config))}")


@app.command("function-words")
def function_words(config: Path = ConfigOption) -> None:
    """MTLD without "de", with content words only, and "de" as a covariate (D35)."""
    from banrep_minutas import analysis
    from banrep_minutas import function_words as fw

    cfg = load_config(config)
    typer.echo(f"Wrote {fw.build_function_word_table(cfg)}")
    minutes, _ = analysis.load_analysis_data(cfg)
    tables_dir = cfg.root / cfg.raw["analysis"].get("tables_dir", "outputs/tables")
    for path in fw.write_results(cfg, minutes, tables_dir).values():
        typer.echo(f"Wrote {path}")


@app.command()
def textstats(config: Path = ConfigOption) -> None:
    """Derived tables of figures 14-25: concentration, growth, n-grams, positions (D34)."""
    from banrep_minutas.textstats import build_text_stats

    r = build_text_stats(load_config(config))
    for p in r.paths:
        typer.echo(f"Wrote {p}")
    typer.echo(f"  MTLD reproduced (max abs diff {r.mtld_max_abs_diff:.1e})")
    typer.echo(f"  lexicon positions: sha256 {r.positions_sha256[:16]}...")


OnlyFigureOption = typer.Option(None, "--only", help="Figure name or stem, repeatable")


@app.command()
def figures(
    config: Path = ConfigOption,
    only: list[str] = OnlyFigureOption,
) -> None:
    """Publication figures: PNG in 16:9 and 4:5, alt texts and an index (docs/figuras.md)."""
    from banrep_minutas.viz.export import FIGURES, export_all

    paths = export_all(load_config(config), only=only or None)
    typer.echo(f"Wrote {len(paths)} files to {paths[-1].parent}")
    for s in FIGURES:
        if not s.ready:
            typer.echo(f"  pending {s.stem}: {s.status.removeprefix('pending: ')}")


@app.command()
def report(config: Path = ConfigOption) -> None:
    """Phase 6: figures and report."""
    from banrep_minutas import viz as mod

    mod.build_report(load_config(config))


if __name__ == "__main__":
    app()
