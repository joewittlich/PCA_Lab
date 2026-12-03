"""`sre-pca` - run the full analysis end to end without Jupyter.

  uv run sre-pca --run latest                  # window recorded by the scenario manifest
  uv run sre-pca --source synthetic
  uv run sre-pca --source prometheus --minutes 45 --deseason stl --period 20
  uv run sre-pca --start 2026-11-27T19:00:00Z --end 2026-11-27T19:45:00Z
"""

from __future__ import annotations

import argparse
import json
import re
from datetime import timedelta
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from . import core, plots, prom, runs  # noqa: E402


def split_names(text: str | None) -> list[str]:
    """Split a name list on commas or whitespace.

    PowerShell 5.1 turns an unquoted comma into a space before lab.ps1 sees the argument,
    so ``batch-1,batch-2`` arrives as ``batch-1 batch-2``.
    """
    return [name for name in re.split(r"[\s,]+", text or "") if name]


def _window(args, manifest: dict | None) -> tuple[pd.Timestamp, pd.Timestamp, tuple | None]:
    """Return (query_start, query_end, baseline_bounds or None)."""
    explicit = bool(args.start or args.end)
    if manifest is not None and not explicit:
        start, end = runs.query_window(manifest, pad=timedelta(minutes=args.pad_minutes))
    else:
        end = runs.parse_time(args.end) if args.end else runs.utcnow()
        start = runs.parse_time(args.start) if args.start else end - timedelta(minutes=args.minutes)
    bounds = runs.baseline_bounds(manifest) if manifest is not None else None
    return pd.Timestamp(start), pd.Timestamp(end), bounds


def _bound_text(index: pd.DatetimeIndex, mask: pd.Series) -> tuple[str | None, str | None]:
    if not bool(mask.any()):
        return None, None
    chosen = index[mask.to_numpy()]
    return runs.iso(chosen[0].to_pydatetime()), runs.iso(chosen[-1].to_pydatetime())


def format_contributors(contributors: list[dict]) -> str:
    """Largest flagged-sample count first. The report keeps first-seen order."""
    ranked = sorted(contributors, key=lambda item: (-int(item["flagged_samples"]), str(item["name"])))
    if not ranked:
        return "-"
    return " -> ".join(f"{item['name']} {item['flagged_samples']}" for item in ranked)


def training_chapter_lines(manifest: dict | None, names: list[str]) -> list[str]:
    """Local clocks of the named chapters. Gaps between them are not training rows."""
    if manifest is None or not names:
        return []
    by_name: dict[str, dict] = {}
    for chapter in manifest.get("chapters") or []:
        by_name.setdefault(chapter.get("name"), chapter)
    lines = []
    for name in names:
        chapter = by_name.get(name) or {}
        if not chapter.get("start") or not chapter.get("end"):
            continue
        start = runs.local_iso(runs.parse_time(chapter["start"]))
        end = runs.local_iso(runs.parse_time(chapter["end"]))
        lines.append(f"  {name}: {start} -> {end}")
    return lines


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="sre-pca", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--source", choices=["auto", "prometheus", "synthetic"], default="auto")
    p.add_argument("--prom-url", default=None, help="default: $PROM_URL or http://localhost:9090")
    p.add_argument("--run-label", default=None, help="filter centrally collected metrics by external run_id label")
    p.add_argument("--minutes", type=float, default=60,
                   help="lookback from --end (default: now) when --run and --start are omitted")
    p.add_argument("--run", default=None, help="run manifest path, run id, or 'latest'")
    p.add_argument("--runs-dir", default=str(runs.RUNS_DIR), help="directory used by --run latest and bare run ids")
    p.add_argument("--start", default=None, help="query window start, local ISO-8601 (overrides --run and --minutes)")
    p.add_argument("--end", default=None, help="query window end, local ISO-8601 (default: now)")
    p.add_argument("--pad-minutes", type=float, default=2.0, help="minutes added on each side of a --run window")
    p.add_argument("--step", default="15s")
    p.add_argument("--baseline-minutes", type=float, default=None,
                   help="fit on the first N minutes of the pulled window (overrides the manifest baseline)")
    p.add_argument("--train-chapters", default=None,
                   help="chapter names to fit on, separated by commas or spaces "
                        "(requires --run; wins over the manifest baseline)")
    p.add_argument("--var-target", type=float, default=0.90, help="keep PCs until this cumulative variance")
    p.add_argument("--k", type=int, default=None, help="force number of PCs kept")
    p.add_argument("--quantile", type=float, default=0.99, help="baseline error quantile used as threshold")
    p.add_argument("--deseason", choices=["none", "stl", "profile"], default="none")
    p.add_argument("--period", type=int, default=20, help="season length in samples (k6 wave 300s / 15s = 20)")
    p.add_argument("--pc-point", default="3,0", help="PC point to back-calculate, e.g. '3,-2'")
    p.add_argument("--drop", default="", help="comma-separated descriptors to leave out, e.g. 'app_rss_mb,node_mem_used_frac'")
    p.add_argument("--features", choices=tuple(prom.FEATURE_SETS), default="app",
                   help="app is the original 11 descriptors; dependencies adds the module 2 series")
    p.add_argument("--compare-refit", action="store_true",
                   help="compare the frozen baseline fit with a separate bulk-refit fit")
    p.add_argument("--refit-train-chapters", default=None,
                   help="chapter names to use for the bulk-refit fit, separated by commas or spaces")
    p.add_argument("--reports-dir", default="reports")
    a = p.parse_args(argv)

    out = Path(a.reports_dir)
    out.mkdir(parents=True, exist_ok=True)

    manifest = runs.resolve_run(a.run, Path(a.runs_dir)) if a.run else None
    query_start, query_end, bounds = _window(a, manifest)

    raw, faults, used = core.load_metrics(
        a.source, a.minutes, a.step, a.prom_url,
        start=query_start.to_pydatetime(), end=query_end.to_pydatetime(),
        queries=prom.FEATURE_SETS[a.features],
        run_label=a.run_label,
    )
    if manifest is not None and used != "prometheus":
        print("[sre_pca] --run selects a Prometheus window; this analysis used synthetic data, so the manifest baseline was not applied")
        bounds = None
    drop = [c for c in a.drop.split(",") if c]
    df = core.preprocess(raw.drop(columns=drop, errors="ignore"))
    faults = faults.reindex(df.index).fillna(0).astype(int)
    if a.deseason != "none":
        df = core.remove_seasonality(df, a.period, a.deseason)
    train_names = split_names(a.train_chapters)
    chapter_mask = None
    if train_names:
        if manifest is None:
            raise SystemExit("--train-chapters requires --run")
        try:
            chapter_mask = core.mask_from_chapters(df.index, manifest.get("chapters") or [], train_names)
        except ValueError as exc:
            raise SystemExit(str(exc)) from exc
    baseline_start = baseline_end = None
    if bounds is not None and a.baseline_minutes is None and chapter_mask is None:
        baseline_start, baseline_end = bounds
    try:
        base = core.choose_baseline(
            df, faults, a.baseline_minutes, baseline_start=baseline_start, baseline_end=baseline_end,
            chapter_mask=chapter_mask,
        )
    except ValueError as exc:
        listed = ", ".join(str(chapter.get("name")) for chapter in (manifest or {}).get("chapters") or [])
        raise SystemExit(f"{exc}. Chapters on this run: {listed}") from exc
    rule = base.attrs.get("baseline_rule", "first_fraction")
    model = core.fit_pca(df[base], var_target=a.var_target, n_components=a.k, threshold_quantile=a.quantile)
    scores = core.score(model, df)
    boundary_comparison = None
    boundary_summary = None
    frozen_model = None
    refit_model = None
    refit_rule = None
    if a.compare_refit:
        refit_names = split_names(a.refit_train_chapters)
        if refit_names:
            if manifest is None:
                raise SystemExit("--refit-train-chapters requires --run")
            if used != "prometheus":
                raise SystemExit(
                    "--refit-train-chapters requires the run's Prometheus data; "
                    "this analysis fell back to synthetic data"
                )
            try:
                refit_mask = core.mask_from_chapters(
                    df.index,
                    manifest.get("chapters") or [],
                    refit_names,
                )
            except ValueError as exc:
                raise SystemExit(str(exc)) from exc
            refit_rows = int(refit_mask.sum())
            if refit_rows < 20:
                raise SystemExit(f"--refit-train-chapters left {refit_rows} rows; need at least 20")
            refit_model = core.fit_pca(
                df[refit_mask],
                var_target=a.var_target,
                n_components=a.k,
                threshold_quantile=a.quantile,
            )
            refit_rule = "chapters"
        else:
            refit_model = core.fit_pca(
                df,
                var_target=a.var_target,
                n_components=a.k,
                threshold_quantile=a.quantile,
            )
            refit_rule = "all_rows"
        frozen_model = core.freeze_pca(model)
        boundary_comparison, boundary_summary = core.compare_pca_models(frozen_model, refit_model, df)
        boundary_summary["refit_rule"] = refit_rule
        boundary_summary["refit_chapters"] = refit_names or None
    run_end = None
    scenario = (manifest or {}).get("scenario") or {}
    if used == "prometheus" and scenario.get("end"):
        run_end = runs.parse_time(scenario["end"])
    ev = core.evaluate(scores, faults, base, run_end=run_end)
    chapters = core.chapter_report(scores, (manifest or {}).get("chapters") or [])

    trained_start, trained_end = _bound_text(df.index, base)
    print(f"\nsource={used} rows={len(df)} descriptors={len(model.columns)} baseline_rows={int(base.sum())}")
    if manifest is not None:
        print(f"run_id={manifest['run_id']}")
    print(f"query: {runs.local_iso(query_start.to_pydatetime())} -> {runs.local_iso(query_end.to_pydatetime())}")
    print(f"span: {runs.local_iso(df.index[0].to_pydatetime())} -> {runs.local_iso(df.index[-1].to_pydatetime())}")
    baseline_text = "n/a"
    if trained_start and trained_end:
        baseline_text = f"{runs.local_iso(runs.parse_time(trained_start))} -> {runs.local_iso(runs.parse_time(trained_end))}"
    if rule == "chapters":
        print(
            f"baseline_rule=chapters chapters={','.join(train_names)} "
            f"baseline_rows={int(base.sum())}"
        )
        print("training rows are the named chapters only:")
        for line in training_chapter_lines(manifest, train_names):
            print(line)
    else:
        print(f"baseline_rule={rule} baseline: {baseline_text}")
    print("explained variance ratio:", np.round(model.explained, 3).tolist())
    print(f"kept k={model.k} PCs (cumulative {model.explained[: model.k].sum():.1%}); "
          f"threshold (q{a.quantile}) = {model.threshold:.3f}")
    print("\nloadings (first PCs):\n", model.loadings().round(2).to_string())
    print("\ndetection summary (fraction of samples flagged as anomalous):\n", ev.to_string(index=False))
    if boundary_summary is not None:
        print(
            "\nboundary comparison:"
            f"\n  frozen k={boundary_summary['frozen_k']} threshold={boundary_summary['frozen_threshold']:.3f}"
            f" fingerprint={boundary_summary['frozen_fingerprint'][:12]}"
            f"\n  refit k={boundary_summary['refit_k']} threshold={boundary_summary['refit_threshold']:.3f}"
            f" fingerprint={boundary_summary['refit_fingerprint'][:12]}"
            f"\n  status changed in {boundary_summary['status_changed_count']} rows"
        )
    if chapters:
        print("\nchapters (flagged fraction, seconds to the first flag, contributors by flagged samples):")
        for chapter in chapters:
            names = format_contributors(chapter["contributors"])
            flagged = chapter["flagged_frac"]
            flagged_text = "n/a" if flagged is None else f"{flagged:.0%}"
            first = chapter["seconds_to_first_flag"]
            first_text = "n/a" if first is None else f"{first:.0f}s"
            print(f"  {chapter['name']}: samples={chapter['samples']} flagged={flagged_text} first={first_text} contributors={names}")
    top = scores[scores["anomaly"]]["top_contributor"].value_counts().head(5)
    if len(top):
        print("\ntop contributors among flagged samples:\n", top.to_string())

    z = [float(v) for v in a.pc_point.split(",")][: model.k]
    back = core.inverse_from_pcs(model, z)
    print(f"\ninverse transform: PC point {z} -> descriptors (original units), vs baseline mean:")
    print(pd.DataFrame({"baseline_mean": model.mu, "back_calculated": back}).round(4).to_string())

    fig, axes = plt.subplots(1, 2, figsize=(14, 5))
    plots.scree(model, axes[0])
    plots.pc_scatter(model, df, base, faults, axes[1], extra_point=z + [0] * (2 - len(z)))
    fig.tight_layout()
    fig.savefig(out / "pca_scree_scatter.png", dpi=110)
    fig, ax = plt.subplots(figsize=(13, 4))
    plots.recon_timeline(scores, model.threshold, faults, ax)
    fig.tight_layout()
    fig.savefig(out / "recon_error.png", dpi=110)
    plots.raw_metrics(df, faults).savefig(out / "raw_metrics.png", dpi=90)
    plt.close("all")
    report_scores = scores.join(faults)
    if boundary_comparison is not None:
        report_scores = report_scores.join(boundary_comparison)
    report_scores.to_csv(out / "scores.csv")
    df.to_csv(out / "raw_metrics.csv")
    summary = {
        "source": used,
        "rows": len(df),
        "k": model.k,
        "threshold": model.threshold,
        "explained_variance_ratio": model.explained.tolist(),
        "detection": ev.to_dict(orient="records"),
        "run_id": manifest["run_id"] if manifest else None,
        "query_start": runs.iso(query_start.to_pydatetime()),
        "query_end": runs.iso(query_end.to_pydatetime()),
        "data_start": runs.iso(df.index[0].to_pydatetime()),
        "data_end": runs.iso(df.index[-1].to_pydatetime()),
        "baseline_start": trained_start,
        "baseline_end": trained_end,
        "baseline_rule": rule,
        "train_chapters": train_names or None,
        "fault_intervals": core.fault_intervals(faults),
        "features": a.features,
    }
    if boundary_comparison is not None and boundary_summary is not None:
        summary["boundary_comparison"] = boundary_summary
        (out / "frozen_model.json").write_text(
            json.dumps(frozen_model.to_dict(), indent=2, default=str) + "\n",
            encoding="utf-8",
        )
        (out / "refit_model.json").write_text(
            json.dumps(refit_model.to_dict(), indent=2, default=str) + "\n",
            encoding="utf-8",
        )
    if chapters:
        summary["chapters"] = chapters
    (out / "summary.json").write_text(json.dumps(summary, indent=2, default=str) + "\n", encoding="utf-8")
    print(f"\nwrote {out}/pca_scree_scatter.png, recon_error.png, raw_metrics.png, raw_metrics.csv, scores.csv, summary.json")
    if boundary_comparison is not None:
        print(f"wrote {out}/frozen_model.json, refit_model.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
