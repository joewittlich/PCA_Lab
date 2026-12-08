import numpy as np
import pandas as pd
import pytest

from sre_pca import core, synthetic


def _fit():
    raw, faults = synthetic.make_synthetic()
    df = core.preprocess(raw)
    base = core.choose_baseline(df, faults)
    model = core.fit_pca(df[base])
    return df, faults, base, model


def test_pipeline_detects_injected_faults():
    df, faults, base, model = _fit()
    scores = core.score(model, df)
    ev = core.evaluate(scores, faults, base).set_index("window")["flagged_frac"]
    for c in ("fault_latency", "fault_cpu", "fault_errors"):
        assert ev[c] > 0.8, (c, ev[c])
    assert ev["normal (held-out)"] < 0.1


def test_pca_rejects_a_single_usable_feature():
    with pytest.raises(ValueError, match="at least two usable features"):
        core.fit_pca(pd.DataFrame({"metric": [1.0, 2.0, 3.0]}))


def test_inverse_roundtrip_in_pc_plane():
    df, faults, base, model = _fit()
    z = np.array([2.0, -1.0][: model.k])
    x = core.inverse_from_pcs(model, z)
    z_back = model.transform(x.to_frame().T).iloc[0].to_numpy()[: len(z)]
    np.testing.assert_allclose(z_back, z, atol=1e-8)


def test_model_roundtrip_preserves_frozen_coefficients():
    df, _, _, model = _fit()
    frozen = core.PCAModel.from_dict(model.to_dict())
    np.testing.assert_allclose(frozen.W, model.W)
    np.testing.assert_allclose(frozen.mu, model.mu)
    np.testing.assert_allclose(frozen.sigma, model.sigma)
    np.testing.assert_allclose(core.score(frozen, df)["recon_error"], core.score(model, df)["recon_error"])
    assert frozen.fingerprint() == model.fingerprint()


def test_freeze_pca_returns_independent_model_and_projection_does_not_mutate_it():
    df, _, _, model = _fit()
    frozen = core.freeze_pca(model)
    before = frozen.fingerprint()
    one_row = df.iloc[[0]].copy()
    core.score(frozen, one_row)
    assert frozen.fingerprint() == before
    frozen.meta["changed"] = True
    assert "changed" not in model.meta


def test_boundary_status_and_model_comparison_are_reported_without_mutation():
    df, _, base, model = _fit()
    frozen = core.freeze_pca(model)
    refit = core.fit_pca(df, threshold_quantile=model.threshold_quantile)
    before = (frozen.fingerprint(), refit.fingerprint())
    comparison, summary = core.compare_pca_models(frozen, refit, df)
    assert set(comparison["frozen_status"]) <= {"inside", "on", "outside"}
    assert set(comparison["refit_status"]) <= {"inside", "on", "outside"}
    assert summary["frozen_fingerprint"] == before[0]
    assert summary["refit_fingerprint"] == before[1]
    assert 0 <= summary["status_changed_fraction"] <= 1


def test_boundary_status_keeps_values_above_threshold_outside():
    scores = pd.DataFrame({"recon_error": [5e-13, 0.0]}, index=pd.Index(["near", "exact"]))
    status = core.boundary_status(scores, threshold=0.0)
    assert status.loc["near"] == "outside"
    assert status.loc["exact"] == "on"


def test_origin_maps_to_baseline_mean():
    _, _, _, model = _fit()
    np.testing.assert_allclose(core.inverse_from_pcs(model, [0.0]).to_numpy(), model.mu.to_numpy())


def test_manifest_baseline_drops_the_last_two_minutes():
    index = pd.date_range("2026-11-27T19:00:00Z", periods=80, freq="15s")
    df = pd.DataFrame({"a": np.arange(len(index)), "b": np.arange(len(index)) / 2}, index=index)
    faults = pd.DataFrame(0, index=index, columns=["fault_latency"])
    faults.iloc[40:52, 0] = 1
    start, end = index[0], index[40]
    mask = core.choose_baseline(df, faults, baseline_start=start, baseline_end=end)
    assert mask.attrs["baseline_rule"] == "manifest"
    assert mask.sum() == 32  # 10 minutes of samples, minus the last 2 minutes
    assert mask.to_numpy()[0]
    assert not mask.to_numpy()[32]
    assert not mask.to_numpy()[40]


def test_short_manifest_baseline_falls_back():
    index = pd.date_range("2026-11-27T19:00:00Z", periods=80, freq="15s")
    df = pd.DataFrame({"a": np.arange(len(index), dtype=float)}, index=index)
    faults = pd.DataFrame(0, index=index, columns=["fault_latency"])
    mask = core.choose_baseline(df, faults, baseline_start=index[0], baseline_end=index[4])
    assert mask.attrs["baseline_rule"] == "first_fraction"
    assert mask.sum() >= 20


def test_train_chapters_keep_named_rows_and_drop_faults():
    index = pd.date_range("2026-11-27T19:00:00Z", periods=80, freq="15s")
    df = pd.DataFrame({"a": np.arange(len(index), dtype=float)}, index=index)
    faults = pd.DataFrame(0, index=index, columns=["fault_errors"])
    faults.iloc[40, 0] = 1
    end = (index[-1] + pd.Timedelta(seconds=15)).isoformat()
    chapters = [
        {"name": "batch-1", "start": index[0].isoformat(), "end": index[40].isoformat()},
        {"name": "batch-2", "start": index[40].isoformat(), "end": end},
        {"name": "tail", "start": None, "end": None},
    ]
    mask = core.mask_from_chapters(index, chapters, ["batch-1", "batch-2"])
    assert int(mask.sum()) == 80
    chosen = core.choose_baseline(df, faults, baseline_minutes=5, chapter_mask=mask)
    assert chosen.attrs["baseline_rule"] == "chapters"
    assert int(chosen.sum()) == 79
    assert not bool(chosen.iloc[40])
    short = pd.Series(False, index=index)
    short.iloc[:10] = True
    with pytest.raises(ValueError, match="need at least 20"):
        core.choose_baseline(df, None, chapter_mask=short)
    with pytest.raises(ValueError, match="unknown chapter 'missing'"):
        core.mask_from_chapters(index, chapters, ["missing"])
    with pytest.raises(ValueError, match="not closed"):
        core.mask_from_chapters(index, [{"name": "batch-1", "start": index[0].isoformat(), "end": None}], ["batch-1"])


def test_train_chapters_leave_the_gap_out():
    index = pd.date_range("2026-11-27T19:00:00Z", periods=80, freq="15s")
    end = (index[-1] + pd.Timedelta(seconds=15)).isoformat()
    chapters = [
        {"name": "batch-1", "start": index[0].isoformat(), "end": index[20].isoformat()},
        {"name": "between-1", "start": index[20].isoformat(), "end": index[40].isoformat()},
        {"name": "batch-2", "start": index[40].isoformat(), "end": end},
    ]
    mask = core.mask_from_chapters(index, chapters, ["batch-1", "batch-2"])
    assert int(mask.sum()) == 60
    assert not bool(mask.iloc[20:40].any())


def test_fault_intervals_and_after_run():
    index = pd.date_range("2026-11-27T19:00:00Z", periods=20, freq="1min")
    faults = pd.DataFrame(0, index=index, columns=["fault_latency", "fault_cpu"])
    faults.iloc[8:11, 0] = 1
    scores = pd.DataFrame({"anomaly": False, "recon_error": 0.0}, index=index)
    scores.loc[index[8:11], "anomaly"] = True
    baseline = pd.Series(False, index=index)
    baseline.iloc[:6] = True
    ev = core.evaluate(scores, faults, baseline, run_end=index[14]).set_index("window")
    assert ev.loc["fault_latency", "samples"] == 3
    assert ev.loc["after_run", "samples"] == 5
    assert ev.loc["normal (held-out)", "samples"] == 2  # the two samples between the baseline and the dilated fault
    intervals = core.fault_intervals(faults)
    assert intervals == [{
        "type": "latency",
        "start": "2026-11-27T19:08:00+00:00",
        "end": "2026-11-27T19:10:00+00:00",
    }]
