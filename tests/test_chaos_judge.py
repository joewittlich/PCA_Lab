"""Corroboration cases for the chaos sidecar. Synthetic frames only."""

import copy
import json
from pathlib import Path

import pandas as pd
import pytest

from sre_pca.chaos_judge import corroborate, merge_owner_payloads
from sre_pca.entropy import OWNERS

FIXTURE = Path(__file__).resolve().parent / "fixtures" / "chaos_bin_v1.json"
T0 = "2026-12-01T18:00:00+00:00"


def _load() -> dict:
    return json.loads(FIXTURE.read_text(encoding="utf-8"))


def _split(blob: dict) -> dict:
    payloads = {}
    for owner, fields in OWNERS.items():
        payload = {"t": blob["t"]}
        for field in fields:
            if field in ("user_n", "user_status", "user_hist"):
                payload[field] = {owner: blob[field][owner]}
            else:
                payload[field] = blob[field]
        payloads[owner] = payload
    return payloads


def _quiet(blob: dict | None = None) -> dict:
    body = copy.deepcopy(blob or _load())
    body["user_status"]["catalog"]["200"] = 100
    body["user_status"]["catalog"]["500"] = 0
    body["user_status"]["checkout"]["200"] = 40
    body["store_read_status"]["200"] = 140
    body["store_read_status"]["500"] = 0
    body["user_hist"]["catalog"][0] += body["user_hist"]["catalog"][6]
    body["user_hist"]["catalog"][6] = 0
    body["latest_404"] = 0
    body["gap"] = []
    return body


def _judge(blobs, name, value, flagged=True, *, tolerance_s=0.0, armed_at=None, scenario_end=None, raw_extra=None):
    if isinstance(blobs, dict):
        blobs = [blobs]
    index = pd.DatetimeIndex([pd.Timestamp(blob["t"]) for blob in blobs])
    scores = pd.DataFrame(
        {"anomaly": [flagged] * len(blobs), "top_contributor": [name] * len(blobs)},
        index=index,
    )
    raw = pd.DataFrame({name: [value] * len(blobs)}, index=index)
    if raw_extra:
        for column, column_value in raw_extra.items():
            raw[column] = column_value
    return corroborate(
        scores, raw, blobs, tolerance_s=tolerance_s, armed_at=armed_at, scenario_end=scenario_end,
    )


def _one(blob, name, value, flagged=True, **kwargs) -> pd.Series:
    frame = _judge(blob, name, value, flagged, **kwargs)
    assert len(frame) == 1
    return frame.iloc[0]


def test_fixture_merges_and_a_single_5xx_explainer_is_a_hit():
    blob = _load()
    merged = merge_owner_payloads(_split(blob))
    assert merged == blob
    row = _one(blob, "user_5xx_ratio", 0.20)
    assert row["outcome"] == "hit"
    assert bool(row["impact"])
    assert bool(row["smear"]) is False


def test_two_5xx_explainers_are_ambiguous_and_the_lock_still_hits():
    blob = _load()
    blob["user_status"]["checkout"]["200"] = 39
    blob["user_status"]["checkout"]["502"] = 1
    blob["checkout_files_final"]["200"] = 39
    blob["checkout_files_final"]["502"] = 1
    assert _one(blob, "user_5xx_ratio", 0.20)["outcome"] == "fail_ambiguous"
    assert _one(blob, "store_lock_wait", 0.28)["outcome"] == "hit"
    blob["files_upsert"]["gave_up"] = 1
    assert _one(blob, "sync_error_ratio", 0.4)["outcome"] == "hit"


def test_files_read_failure_without_a_bad_upsert_is_fail_wrong():
    blob = _quiet()
    blob["user_status"]["checkout"]["200"] = 39
    blob["user_status"]["checkout"]["502"] = 1
    blob["checkout_files_final"]["200"] = 39
    blob["checkout_files_final"]["502"] = 1
    blob["files_upsert"]["500"] = 0
    blob["files_upsert"]["gave_up"] = 0
    assert _one(blob, "sync_error_ratio", 0.4)["outcome"] == "fail_wrong"


def test_flat_floor_only_applies_to_a_flagged_impact_row():
    impact = _one(_load(), "checkout_cpu", 0.009)
    assert impact["outcome"] == "fail_flat"
    quiet = _one(_quiet(), "checkout_cpu", 0.009)
    assert quiet["outcome"] == "false_positive"
    assert bool(quiet["smear"]) is False


def test_smear_marks_a_quiet_flag_near_an_impact_bin():
    impact = _load()
    quiet = _quiet()
    quiet["t"] = "2026-12-01T18:00:30+00:00"
    index = pd.DatetimeIndex([pd.Timestamp(impact["t"]), pd.Timestamp(quiet["t"])])
    scores = pd.DataFrame(
        {"anomaly": [False, True], "top_contributor": ["user_5xx_ratio", "checkout_cpu"]},
        index=index,
    )
    raw = pd.DataFrame({"user_5xx_ratio": [0.2, 0.0], "checkout_cpu": [0.2, 0.009]}, index=index)
    frame = corroborate(scores, raw, [impact, quiet], tolerance_s=0.0)
    flagged = frame.loc[frame["t"] == pd.Timestamp(quiet["t"])].iloc[0]
    assert flagged["outcome"] == "false_positive"
    assert bool(flagged["smear"]) is True


def test_a_missing_score_row_is_lost_and_a_gap_is_not_zero_filled():
    blob = _load()
    index = pd.DatetimeIndex([pd.Timestamp("2026-12-01T19:00:00+00:00")])
    scores = pd.DataFrame({"anomaly": [True], "top_contributor": ["user_5xx_ratio"]}, index=index)
    raw = pd.DataFrame({"user_5xx_ratio": [0.2]}, index=index)
    lost = corroborate(scores, raw, [blob], tolerance_s=0.0)
    assert lost.iloc[0]["outcome"] == "lost_impact"
    quiet = _quiet()
    quiet_lost = corroborate(scores, raw, [quiet], tolerance_s=0.0)
    assert quiet_lost.iloc[0]["outcome"] == "lost_quiet"
    gapped = _load()
    gapped["gap"] = ["catalog"]
    assert _one(gapped, "user_5xx_ratio", 0.20)["outcome"] == "lost_gap"


def test_quiet_rows_stay_quiet_when_the_user_was_not_hurt():
    quiet = _quiet()
    assert _one(quiet, "user_req_rate", 20, flagged=True)["outcome"] == "false_positive"
    assert _one(quiet, "user_req_rate", 20, flagged=False)["outcome"] == "true_negative"
    throttled = _quiet()
    throttled["publish"]["throttle"] = 12
    throttled["publish"]["absorbed"] = 12
    throttled["publish"]["ok"] = 8
    assert _one(throttled, "user_5xx_ratio", 0.0, flagged=False)["outcome"] == "true_negative"
    poisoned = _quiet()
    poisoned["worker"]["poison_nack"] = 9
    poisoned["worker"]["ack"] = 11
    assert poisoned["latest_404"] == 0
    assert _one(poisoned, "user_404_ratio", 0.0, flagged=False)["outcome"] == "true_negative"


def test_cursor_names_need_the_sidecar_they_claim():
    blob = _quiet()
    blob["latest_404"] = 3
    blob["user_status"]["catalog"]["200"] = 97
    blob["user_status"]["catalog"]["404"] = 3
    blob["dlq"] = 0
    blob["worker"]["skips"] = 0
    blob["queue_depth_end"] = 0
    assert _one(blob, "dlq_rate", 0.5)["outcome"] == "fail_wrong"
    both = copy.deepcopy(blob)
    both["user_status"]["checkout"]["200"] = 39
    both["user_status"]["checkout"]["404"] = 1
    both["checkout_files_final"]["200"] = 39
    both["checkout_files_final"]["404"] = 1
    assert _one(both, "user_404_ratio", 0.2)["outcome"] == "fail_ambiguous"
    depth = copy.deepcopy(blob)
    depth["worker"]["skips"] = 5
    depth["queue_depth_end"] = 40
    depth["store_read_status"]["500"] = 2
    depth["store_read_status"]["200"] = 138
    depth["user_status"]["catalog"]["500"] = 2
    depth["user_status"]["catalog"]["200"] = 95
    assert _one(depth, "queue_depth", 40)["outcome"] == "fail_ambiguous"


def test_auth_hold_counts_without_a_same_bin_mint_failure():
    mint = _quiet()
    mint["user_status"]["catalog"]["200"] = 50
    mint["user_status"]["catalog"]["401"] = 50
    mint["auth"]["refresh_fail"] = 1
    assert _one(mint, "user_401_ratio", 0.5)["outcome"] == "hit"
    assert _one(mint, "auth_refresh_failures", 0.02)["outcome"] == "hit"
    assert _one(mint, "auth_refresh_failures", 0.005)["outcome"] == "fail_flat"
    held = copy.deepcopy(mint)
    held["t"] = "2026-12-01T18:00:15+00:00"
    held["auth"]["refresh_fail"] = 0
    held["auth"]["issue_fail"] = 0
    assert _one(held, "user_401_ratio", 0.5)["outcome"] == "hit"
    assert _one(held, "auth_refresh_failures", 0.02)["outcome"] == "hit"


def test_latency_explainers_do_not_invent_a_second_tag():
    blob = _load()
    blob["pool_wait_s_max"] = 0.02
    blob["user_hist"]["catalog"] = [20, 20, 20, 20, 12, 0, 8, 0, 0, 0, 0]
    assert _one(blob, "user_lat_p95", 0.40)["outcome"] == "hit"
    assert _one(blob, "store_pool_wait", 0.02)["outcome"] == "fail_wrong"
    pooled = _quiet()
    pooled["store_read_status"]["503"] = 1
    pooled["store_read_status"]["200"] = 139
    pooled["pool_wait_s_max"] = 1.2
    pooled["user_status"]["catalog"]["503"] = 1
    pooled["user_status"]["catalog"]["200"] = 99
    pooled["user_hist"]["catalog"] = [20, 20, 20, 20, 12, 0, 8, 0, 0, 0, 0]
    assert _one(pooled, "user_5xx_ratio", 0.20)["outcome"] == "hit"


def test_scope_keeps_the_bucket_that_overlaps_arm_and_drops_the_one_that_ends_first():
    blob = _load()
    armed = "2026-12-01T18:00:10+00:00"
    assert _one(blob, "user_5xx_ratio", 0.20, armed_at=armed)["outcome"] == "hit"
    later = "2026-12-01T18:00:15+00:00"
    frame = _judge(blob, "user_5xx_ratio", 0.20, armed_at=later)
    assert frame.empty


def test_disk_gauge_above_the_floor_is_fail_wrong_when_the_sidecar_is_small():
    blob = _quiet()
    blob["disk_read_s_max"] = 0.02
    blob["user_hist"]["catalog"] = [20, 20, 20, 20, 20, 6, 14, 0, 0, 0, 0]
    row = _one(blob, "store_disk_used_frac", 0.20)
    assert row["outcome"] == "fail_wrong"
    assert row["impact"]


def test_the_quarter_second_cell_and_a_short_sample_are_not_latency():
    blob = _quiet()
    blob["user_hist"]["catalog"] = [0, 0, 0, 0, 0, 100, 0, 0, 0, 0, 0]
    blob["user_hist"]["checkout"] = [0, 0, 0, 0, 0, 40, 0, 0, 0, 0, 0]
    assert _one(blob, "user_lat_p95", 0.2, flagged=False)["outcome"] == "true_negative"
    short = _quiet()
    short["user_n"]["catalog"] = 10
    short["user_n"]["checkout"] = 0
    short["user_hist"]["catalog"] = [0, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0]
    assert _one(short, "user_lat_p95", 0.5, flagged=False)["outcome"] == "true_negative"


def test_an_earlier_bin_wins_an_equal_distance_tie():
    first = _quiet()
    second = _quiet()
    second["t"] = "2026-12-01T18:00:20+00:00"
    score_t = pd.Timestamp("2026-12-01T18:00:10+00:00")
    index = pd.DatetimeIndex([score_t])
    scores = pd.DataFrame({"anomaly": [True], "top_contributor": ["checkout_cpu"]}, index=index)
    raw = pd.DataFrame({"checkout_cpu": [0.009]}, index=index)
    frame = corroborate(scores, raw, [first, second], tolerance_s=10.0)
    by_t = {row.t.isoformat(): row.outcome for row in frame.itertuples(index=False)}
    assert by_t[pd.Timestamp(first["t"]).isoformat()] == "false_positive"
    assert by_t[pd.Timestamp(second["t"]).isoformat()] == "lost_quiet"


def test_a_repeated_nested_key_or_a_missing_owner_is_rejected():
    payloads = _split(_load())
    payloads["checkout"]["user_n"] = {"catalog": 1, "checkout": 40}
    with pytest.raises(ValueError):
        merge_owner_payloads(payloads)
    payloads = _split(_load())
    payloads["catalog"] = None
    merged = merge_owner_payloads(payloads)
    assert merged["gap"] == ["catalog"]
    assert "catalog" not in merged["user_n"]
