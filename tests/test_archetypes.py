import importlib.util
import sys
import types

import numpy as np
import pandas as pd
import pytest

from sre_pca import archetypes


class FakeAA:
    def __init__(self, n_archetypes, delta=0.0, **kwargs):
        self.n_archetypes = n_archetypes
        self.delta = delta
        self.options = kwargs
        self.Z = None
        self.RSS = 0.0

    def fit(self, X):
        index = np.linspace(0, len(X) - 1, self.n_archetypes).astype(int)
        self.Z = X[index]
        residual = X - np.mean(self.Z, axis=0)
        self.RSS = float(np.square(residual).sum())


def test_archetype_model_is_frozen_round_trip():
    index = pd.date_range("2026-12-01T10:00:00Z", periods=30, freq="15s")
    df = pd.DataFrame(
        {
            "a": np.linspace(0, 10, len(index)),
            "b": np.linspace(10, 0, len(index)),
            "c": np.arange(len(index), dtype=float),
        },
        index=index,
    )
    fake = types.ModuleType("partipy")
    fake.AA = FakeAA
    sys.modules["partipy"] = fake
    try:
        model = archetypes.fit_archetypes(df, n_archetypes=3, threshold_quantile=0.99)
        frozen = archetypes.freeze_archetypes(model)
        projected = archetypes.project_archetypes(frozen, df)
    finally:
        sys.modules.pop("partipy", None)

    weight_columns = [f"archetype_{index + 1}_weight" for index in range(3)]
    np.testing.assert_allclose(projected[weight_columns].sum(axis=1), 1.0)
    assert set(projected["boundary_status"]) <= {"inside", "on", "outside"}
    assert frozen.fingerprint() == model.fingerprint()
    assert frozen.to_dict()["fingerprint"] == frozen.fingerprint()


def test_archetype_projection_reports_outside_for_a_new_point():
    columns = ["a", "b"]
    model = archetypes.ArchetypeModel(
        columns=columns,
        mu=pd.Series({"a": 0.0, "b": 0.0}),
        sigma=pd.Series({"a": 1.0, "b": 1.0}),
        archetypes=np.array([[-1.0, -1.0], [1.0, -1.0], [0.0, 1.0]]),
        n_archetypes=3,
        threshold=0.01,
    )
    inside = pd.DataFrame({"a": [0.0], "b": [0.0]})
    outside = pd.DataFrame({"a": [10.0], "b": [10.0]})
    inside_result = archetypes.project_archetypes(model, inside)
    outside_result = archetypes.project_archetypes(model, outside)
    assert inside_result.iloc[0]["boundary_status"] == "inside"
    assert outside_result.iloc[0]["boundary_status"] == "outside"
    assert outside_result.iloc[0]["mixture_residual"] > inside_result.iloc[0]["mixture_residual"]


def test_archetype_fit_is_dependency_gated(monkeypatch):
    df = pd.DataFrame({"a": [1.0, 2.0, 3.0], "b": [2.0, 1.0, 0.0]})
    monkeypatch.delitem(sys.modules, "partipy", raising=False)
    monkeypatch.setattr(archetypes.importlib, "import_module", lambda name: (_ for _ in ()).throw(ImportError(name)))
    with pytest.raises(archetypes.OptionalDependencyError, match="partipy"):
        archetypes.fit_archetypes(df, n_archetypes=2)


@pytest.mark.skipif(importlib.util.find_spec("partipy") is None, reason="partipy is an optional dependency")
def test_real_partipy_fit_and_frozen_projection():
    rng = np.random.default_rng(7)
    index = pd.date_range("2026-12-01T10:00:00Z", periods=60, freq="15s")
    df = pd.DataFrame(rng.normal(size=(60, 3)), index=index, columns=["a", "b", "c"])
    model = archetypes.fit_archetypes(df, n_archetypes=3, threshold_quantile=0.99)
    projected = archetypes.project_archetypes(model, df)
    weight_columns = [f"archetype_{index + 1}_weight" for index in range(3)]
    np.testing.assert_allclose(projected[weight_columns].sum(axis=1), 1.0)
    assert np.isfinite(model.threshold)
    assert model.meta["rss"] >= 0
    robust = archetypes.fit_archetypes(
        df,
        n_archetypes=3,
        threshold_quantile=0.99,
        robust="bisquare",
    )
    assert robust.meta["robust"] == "bisquare"


def test_archetype_cli_writes_frozen_and_refit_reports(tmp_path):
    fake = types.ModuleType("partipy")
    fake.AA = FakeAA
    sys.modules["partipy"] = fake
    try:
        reports = tmp_path / "archetypes"
        code = archetypes.main([
            "--source", "synthetic",
            "--compare-refit",
            "--n-archetypes", "3",
            "--reports-dir", str(reports),
        ])
    finally:
        sys.modules.pop("partipy", None)

    assert code == 0
    summary = __import__("json").loads((reports / "summary.json").read_text(encoding="utf-8"))
    scores = pd.read_csv(reports / "archetype_scores.csv")
    assert summary["method"] == "archetypal-analysis"
    assert summary["n_archetypes"] == 3
    assert "frozen_fingerprint" in summary
    assert "refit_fingerprint" in summary
    assert "boundary_status_changed" in scores


def test_robust_partipy_fit_disables_early_stopping(monkeypatch):
    df = pd.DataFrame({
        "a": np.linspace(0.0, 2.0, 30),
        "b": np.linspace(2.0, 0.0, 30),
        "c": np.linspace(-1.0, 1.0, 30),
    })
    fake = types.ModuleType("partipy")
    seen = {}

    class RecordingAA(FakeAA):
        def __init__(self, **kwargs):
            seen.update(kwargs)
            super().__init__(**kwargs)

    fake.AA = RecordingAA
    monkeypatch.setitem(sys.modules, "partipy", fake)
    archetypes.fit_archetypes(df, n_archetypes=3, robust="bisquare")
    assert seen["weight"] == "bisquare"
    assert seen["early_stopping"] is False


def test_archetype_status_keeps_values_above_threshold_outside():
    model = archetypes.ArchetypeModel(
        columns=["a", "b"],
        mu=pd.Series({"a": 0.0, "b": 0.0}),
        sigma=pd.Series({"a": 1.0, "b": 1.0}),
        archetypes=np.array([[-1.0, 0.0], [1.0, 0.0]]),
        n_archetypes=2,
        threshold=0.0,
    )
    result = archetypes.project_archetypes(
        model,
        pd.DataFrame({"a": [0.0, 0.0], "b": [1e-13, 0.0]}),
    )
    assert result["boundary_status"].tolist() == ["outside", "on"]


def test_archetype_cli_prefers_explicit_window_and_ignores_manifest_on_synthetic_fallback(
    tmp_path, monkeypatch
):
    import sre_pca.archetypes as module
    from sre_pca import core, runs

    manifest = {
        "run_id": "20260101T000000Z",
        "scenario": {
            "start": "2026-01-01T00:00:00+00:00",
            "end": "2026-01-01T01:00:00+00:00",
            "baseline_end": "2026-01-01T00:10:00+00:00",
        },
        "chapters": [],
    }
    monkeypatch.setattr(runs, "resolve_run", lambda *_args, **_kwargs: manifest)
    index = pd.date_range("2026-02-01T00:00:00Z", periods=80, freq="15s")
    frame = pd.DataFrame(
        {
            "a": np.linspace(0, 2, len(index)),
            "b": np.linspace(2, 0, len(index)),
            "c": np.arange(len(index), dtype=float),
        },
        index=index,
    )
    faults = pd.DataFrame(0, index=index, columns=["fault_errors"])
    captured = {}

    def load_metrics(*args, **kwargs):
        captured["start"] = kwargs["start"]
        captured["end"] = kwargs["end"]
        captured["step"] = args[2]
        return frame, faults, "synthetic"

    fake = types.ModuleType("partipy")
    fake.AA = FakeAA
    monkeypatch.setitem(sys.modules, "partipy", fake)
    monkeypatch.setattr(core, "load_metrics", load_metrics)

    start = "2026-02-01T00:05:00+00:00"
    end = "2026-02-01T00:15:00+00:00"
    reports = tmp_path / "explicit"
    assert module.main([
        "--source", "auto",
        "--run", "latest",
        "--start", start,
        "--end", end,
        "--step", "5s",
        "--train-chapters", "missing",
        "--n-archetypes", "3",
        "--reports-dir", str(reports),
    ]) == 0
    assert captured["start"] == runs.parse_time(start)
    assert captured["end"] == runs.parse_time(end)
    assert captured["step"] == "5s"
    summary = __import__("json").loads((reports / "summary.json").read_text(encoding="utf-8"))
    assert summary["baseline_rule"] == "first_fraction"
    assert summary["train_chapters"] is None
