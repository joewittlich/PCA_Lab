"""Executes the starter notebook headlessly against synthetic data (no Docker needed)."""

import asyncio
import json
import os
import sys
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path

import nbformat
import numpy as np
import pandas as pd
import pytest
from nbclient import NotebookClient

from sre_pca import cli, core, prom

NB = Path(__file__).resolve().parents[1] / "notebooks" / "sre_pca_starter.ipynb"
MODULE5_NB = Path(__file__).resolve().parents[1] / "notebooks" / "module5_explorer.ipynb"


def test_notebook_plan_reopens_a_manifest_for_both_feature_sets(tmp_path):
    run_id = "20261128T210537Z"
    manifest = {
        "run_id": run_id,
        "load": {"start": "2026-11-28T21:05:37+00:00"},
        "scenario": {
            "start": "2026-11-28T21:05:48+00:00",
            "end": "2026-11-28T21:41:49+00:00",
            "baseline_end": "2026-11-28T21:15:48+00:00",
        },
        "chapters": [{"name": "db-scan", "role": "fault", "start": "2026-11-28T21:15:48+00:00", "end": "2026-11-28T21:20:48+00:00"}],
    }
    (tmp_path / f"{run_id}.json").write_text(json.dumps(manifest), encoding="utf-8")

    plan = core.notebook_query_plan(run_id, "both", runs_dir=tmp_path)
    assert [item["features"] for item in plan] == ["app", "dependencies"]
    assert plan[0]["queries"] is prom.FEATURE_SETS["app"]
    assert "db_query_p95" in plan[1]["queries"]
    assert "db_query_p95" not in plan[0]["queries"]
    assert plan[0]["start"] == plan[1]["start"] == datetime(2026, 11, 28, 21, 3, 37, tzinfo=timezone.utc)
    assert plan[0]["end"] == datetime(2026, 11, 28, 21, 43, 49, tzinfo=timezone.utc)
    assert plan[0]["baseline_end"] == datetime(2026, 11, 28, 21, 15, 48, tzinfo=timezone.utc)
    assert plan[0]["chapters"] == manifest["chapters"]

    index = pd.date_range(plan[0]["start"], plan[0]["end"], freq="15s")
    frame = pd.DataFrame({"a": range(len(index))}, index=index)
    faults = pd.DataFrame(0, index=index, columns=["fault_latency"])
    mask = core.choose_baseline(
        frame, faults, baseline_start=plan[0]["baseline_start"], baseline_end=plan[0]["baseline_end"],
    )
    assert mask.attrs["baseline_rule"] == "manifest"

    lookback = core.notebook_query_plan("", "both")
    assert [item["features"] for item in lookback] == ["app"]
    assert lookback[0]["queries"] is None
    assert lookback[0]["manifest"] is None


def test_notebook_plan_rejects_an_unknown_feature_set(tmp_path):
    (tmp_path / "latest").write_text("20261128T210537Z\n", encoding="utf-8")
    (tmp_path / "20261128T210537Z.json").write_text(
        json.dumps({
            "run_id": "20261128T210537Z",
            "load": {"start": "2026-11-28T21:05:37+00:00"},
            "scenario": {"baseline_end": "2026-11-28T21:15:48+00:00", "end": "2026-11-28T21:41:49+00:00"},
        }),
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="FEATURES"):
        core.notebook_query_plan("latest", "everything", runs_dir=tmp_path)


@pytest.mark.filterwarnings("error:Proactor event loop does not implement add_reader:RuntimeWarning")
def test_notebook_runs_on_synthetic(monkeypatch):
    monkeypatch.setenv("SRE_PCA_SOURCE", os.getenv("SRE_PCA_SOURCE", "synthetic"))
    monkeypatch.setenv("MPLBACKEND", "Agg")
    nb = nbformat.read(NB, as_version=4)
    client = NotebookClient(nb, timeout=300, kernel_name="python3", resources={"metadata": {"path": str(NB.parent)}})
    if sys.platform == "win32":
        # ZeroMQ registers socket readers while the client waits for kernel messages.
        with closing(asyncio.SelectorEventLoop()) as loop:
            loop.run_until_complete(client.async_execute())
    else:
        client.execute()


@pytest.mark.filterwarnings("error:Proactor event loop does not implement add_reader:RuntimeWarning")
def test_module5_notebook_visualizes_all_report_types(tmp_path, monkeypatch):
    monkeypatch.setenv("MPLBACKEND", "Agg")

    pca_dir = tmp_path / "pca"
    assert cli.main([
        "--source", "synthetic",
        "--compare-refit",
        "--reports-dir", str(pca_dir),
    ]) == 0

    pca_model = json.loads((pca_dir / "frozen_model.json").read_text(encoding="utf-8"))
    pca_refit = json.loads((pca_dir / "refit_model.json").read_text(encoding="utf-8"))
    raw = pd.read_csv(pca_dir / "raw_metrics.csv", index_col=0, parse_dates=True)
    pca_scores = pd.read_csv(pca_dir / "scores.csv", index_col=0, parse_dates=True)
    columns = pca_model["columns"]
    mu = pd.Series(pca_model["mu"]).reindex(columns)
    sigma = pd.Series(pca_model["sigma"]).reindex(columns)
    standardized = ((raw[columns] - mu) / sigma).to_numpy()
    vertices = standardized[[0, len(standardized) // 2, len(standardized) - 1]]

    archetype_dir = tmp_path / "archetypes"
    archetype_dir.mkdir()
    frozen_archetypes = {
        "columns": columns,
        "mu": pca_model["mu"],
        "sigma": pca_model["sigma"],
        "archetypes": vertices.tolist(),
        "n_archetypes": 3,
        "threshold": 1.0,
        "threshold_quantile": 0.99,
        "meta": {"n_baseline": 20},
        "fingerprint": "frozen-fixture",
    }
    refit_archetypes = {
        **frozen_archetypes,
        "mu": pca_refit["mu"],
        "sigma": pca_refit["sigma"],
        "threshold": 2.0,
        "fingerprint": "refit-fixture",
    }
    (archetype_dir / "frozen_archetypes.json").write_text(
        json.dumps(frozen_archetypes),
        encoding="utf-8",
    )
    (archetype_dir / "refit_archetypes.json").write_text(
        json.dumps(refit_archetypes),
        encoding="utf-8",
    )
    residual = pd.Series(np.linspace(0.1, 1.5, len(pca_scores)), index=pca_scores.index)
    refit_residual = residual * 0.5
    archetype_scores = pd.DataFrame(index=pca_scores.index)
    for number, weight in enumerate((0.5, 0.3, 0.2), start=1):
        archetype_scores[f"archetype_{number}_weight"] = weight
        archetype_scores[f"refit_archetype_{number}_weight"] = weight
    archetype_scores["mixture_residual"] = residual
    archetype_scores["refit_mixture_residual"] = refit_residual
    archetype_scores["top_archetype"] = "archetype_1_weight"
    archetype_scores["refit_top_archetype"] = "archetype_1_weight"
    archetype_scores["boundary_status"] = np.where(residual > 1.0, "outside", "inside")
    archetype_scores["refit_boundary_status"] = np.where(refit_residual > 2.0, "outside", "inside")
    archetype_scores["boundary_status_changed"] = (
        archetype_scores["boundary_status"] != archetype_scores["refit_boundary_status"]
    )
    archetype_scores.to_csv(archetype_dir / "archetype_scores.csv")
    (archetype_dir / "summary.json").write_text(
        json.dumps({
            "method": "archetypal-analysis",
            "run_id": None,
            "n_archetypes": 3,
            "threshold": 1.0,
            "refit_threshold": 2.0,
            "frozen_fingerprint": "frozen-fixture",
            "refit_fingerprint": "refit-fixture",
        }),
        encoding="utf-8",
    )

    diversity_dir = tmp_path / "diversity"
    diversity_dir.mkdir()
    (diversity_dir / "diversity.json").write_text(
        json.dumps({
            "run_id": "fixture",
            "seed": "0000000000000001",
            "bins": 10,
            "valid_bins": 9,
            "gap_bins": 1,
            "caller_impact_bins": 8,
            "distinct_mechanisms": 3,
            "active_mechanisms": ["auth", "deadlock", "cursor_ahead"],
            "dominant_mechanism": "deadlock",
            "mechanism_counts": {
                "auth": 3,
                "deadlock": 8,
                "pool": 0,
                "files": 0,
                "disk": 0,
                "cursor_ahead": 7,
            },
            "mechanism_fractions": {
                "auth": 1 / 3,
                "deadlock": 8 / 9,
                "pool": 0.0,
                "files": 0.0,
                "disk": 0.0,
                "cursor_ahead": 7 / 9,
            },
            "simpson_diversity": 0.54,
            "diversity_status": "mostly-specialized",
            "cooccurrence": {
                "auth+deadlock": 2,
                "auth+cursor_ahead": 1,
                "deadlock+cursor_ahead": 6,
            },
        }),
        encoding="utf-8",
    )

    monkeypatch.setenv("SRE_PCA_MODULE5_PCA_DIR", str(pca_dir))
    monkeypatch.setenv("SRE_PCA_MODULE5_ARCHETYPE_DIR", str(archetype_dir))
    monkeypatch.setenv("SRE_PCA_MODULE5_DIVERSITY_DIR", str(diversity_dir))
    nb = nbformat.read(MODULE5_NB, as_version=4)
    client = NotebookClient(
        nb,
        timeout=300,
        kernel_name="python3",
        resources={"metadata": {"path": str(MODULE5_NB.parent)}},
    )
    if sys.platform == "win32":
        with closing(asyncio.SelectorEventLoop()) as loop:
            loop.run_until_complete(client.async_execute())
    else:
        client.execute()
