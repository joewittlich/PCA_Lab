"""Executes the starter notebook headlessly against synthetic data (no Docker needed)."""

import asyncio
import json
import os
import sys
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path

import nbformat
import pandas as pd
import pytest
from nbclient import NotebookClient

from sre_pca import core, prom

NB = Path(__file__).resolve().parents[1] / "notebooks" / "sre_pca_starter.ipynb"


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
