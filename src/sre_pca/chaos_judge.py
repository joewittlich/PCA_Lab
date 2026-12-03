"""Compare a morning fit to the chaos sidecar. The score is not given the sidecar.

``corroborate`` is pure. The CLI refetches Prometheus. Tests never take that path.
"""

from __future__ import annotations

import json
from datetime import timezone
from pathlib import Path

import pandas as pd

from sre_pca.entropy import HIST_EDGES, OWNERS, STREAMS, width

SLOW_CELLS = (6, 7, 8, 9, 10)
FLOORS = {
    "user_5xx_ratio": 0.01,
    "user_404_ratio": 0.01,
    "user_429_ratio": 0.01,
    "user_401_ratio": 0.01,
    "sync_error_ratio": 0.01,
    "user_lat_p95": 0.05,
    "sync_lat_p95": 0.05,
    "catalog_cpu": 0.05,
    "checkout_cpu": 0.05,
    "queue_depth": 10,
    "dlq_rate": 0.01,
    "store_lock_wait": 0.01,
    "store_pool_wait": 0.01,
    "store_disk_used_frac": 0.05,
    "auth_refresh_failures": 0.01,
}
EMPTY_CLAIM = {
    "user_req_rate",
    "user_inflight",
    "catalog_cpu",
    "checkout_cpu",
    "batch_cpu",
    "sync_lat_p95",
}
USER_CODES = ("200", "401", "404", "429", "500", "502", "503")


def _stamp(value) -> pd.Timestamp:
    stamp = pd.Timestamp(value)
    if stamp.tzinfo is None:
        stamp = stamp.tz_localize("UTC")
    return stamp.tz_convert("UTC")


def _count(obj: dict | None, key: str) -> int:
    if not obj:
        return 0
    return int(obj.get(key, 0) or 0)


def _status_sum(blob: dict, predicate) -> int:
    total = 0
    for side in ("catalog", "checkout"):
        for key, value in (blob.get(side) or {}).items():
            if predicate(str(key)):
                total += int(value or 0)
    return total


def symptoms(blob: dict) -> dict[str, bool]:
    status = blob.get("user_status") or {}
    n = _count(blob.get("user_n"), "catalog") + _count(blob.get("user_n"), "checkout")
    hist = blob.get("user_hist") or {}
    slow = 0
    for side in ("catalog", "checkout"):
        cells = hist.get(side) or []
        slow += sum(int(cells[i]) for i in SLOW_CELLS if i < len(cells))
    latency = n >= 20 and n > 0 and (slow / n) >= 0.05
    return {
        "status_5xx": _status_sum(status, lambda key: key.isdigit() and int(key) >= 500) >= 1,
        "status_401": _status_sum(status, lambda key: key == "401") >= 1,
        "status_404": _status_sum(status, lambda key: key == "404") >= 1,
        "status_429": _status_sum(status, lambda key: key == "429") >= 1,
        "latency": latency,
    }


def tags(blob: dict, sym: dict[str, bool]) -> dict[str, bool]:
    read = blob.get("store_read_status") or {}
    files = blob.get("checkout_files_final") or {}
    pool_wait = float(blob.get("pool_wait_s_max") or 0)
    disk = float(blob.get("disk_read_s_max") or 0)
    return {
        "auth": sym["status_401"],
        "deadlock": _count(read, "500") >= 1,
        "pool": _count(read, "503") >= 1 or (sym["latency"] and pool_wait >= 0.25),
        "files": (
            _count(files, "429") >= 1
            or _count(files, "502") >= 1
            or _count(files, "404") >= 1
            or (sym["latency"] and _count(files, "absorbed") >= 1)
        ),
        "disk": sym["latency"] and disk >= 0.10,
        "cursor_ahead": int(blob.get("latest_404") or 0) >= 1,
    }


def _explainers(blob: dict, sym: dict[str, bool], marked: dict[str, bool]) -> dict[str, list[str]]:
    read = blob.get("store_read_status") or {}
    files = blob.get("checkout_files_final") or {}
    pool_wait = float(blob.get("pool_wait_s_max") or 0)
    disk = float(blob.get("disk_read_s_max") or 0)
    five = []
    if marked["deadlock"]:
        five.append("deadlock")
    if _count(read, "503") >= 1:
        five.append("pool")
    if _count(files, "502") >= 1:
        five.append("files")
    four = []
    if marked["cursor_ahead"]:
        four.append("cursor_ahead")
    if _count(files, "404") >= 1:
        four.append("files")
    slow = []
    if marked["deadlock"]:
        slow.append("deadlock")
    if _count(read, "503") >= 1 or pool_wait >= 0.25:
        slow.append("pool")
    if _count(files, "absorbed") >= 1:
        slow.append("files")
    if disk >= 0.10:
        slow.append("disk")
    return {
        "status_5xx": five,
        "status_404": four,
        "status_429": ["files"] if _count(files, "429") >= 1 else [],
        "status_401": ["auth"] if marked["auth"] else [],
        "latency": slow if sym["latency"] else [],
    }


def _present_symptoms(sym: dict[str, bool]) -> list[str]:
    return [name for name, on in sym.items() if on]


def _claim(name: str, blob: dict, sym: dict[str, bool], marked: dict[str, bool], explained: dict[str, list[str]]) -> str:
    if name in EMPTY_CLAIM:
        return "fail_wrong"
    files = blob.get("checkout_files_final") or {}
    upsert = blob.get("files_upsert") or {}
    worker = blob.get("worker") or {}
    if name == "user_5xx_ratio":
        return _one(explained["status_5xx"])
    if name == "user_404_ratio":
        return _one(explained["status_404"])
    if name == "user_429_ratio":
        return "hit" if explained["status_429"] else "fail_wrong"
    if name == "user_401_ratio":
        return "hit" if explained["status_401"] else "fail_wrong"
    if name == "user_lat_p95":
        return _one(explained["latency"])
    if name == "store_lock_wait":
        if marked["deadlock"] and (sym["status_5xx"] or sym["latency"]):
            return "hit"
        return "fail_wrong"
    if name == "store_pool_wait":
        pool_explains = "pool" in explained["status_5xx"] or "pool" in explained["latency"]
        return "hit" if pool_explains and (sym["status_5xx"] or sym["latency"]) else "fail_wrong"
    if name == "store_disk_used_frac":
        return "hit" if "disk" in explained["latency"] and sym["latency"] else "fail_wrong"
    if name == "auth_refresh_failures":
        return "hit" if marked["auth"] and sym["status_401"] else "fail_wrong"
    if name == "dlq_rate":
        if marked["cursor_ahead"] and int(blob.get("dlq") or 0) >= 1:
            return "hit"
        return "fail_wrong"
    if name == "queue_depth":
        backed = int(worker.get("skips") or 0) >= 1 or int(blob.get("queue_depth_end") or 0) >= 10
        deadlock_explains = marked["deadlock"] and (sym["status_5xx"] or sym["latency"])
        if marked["cursor_ahead"] and backed and deadlock_explains:
            return "fail_ambiguous"
        if marked["cursor_ahead"] and backed:
            return "hit"
        return "fail_wrong"
    if name == "sync_error_ratio":
        files_explains = _files_explains_present(sym, explained, files)
        upsert_bad = _count(upsert, "500") >= 1 or _count(upsert, "gave_up") >= 1
        return "hit" if files_explains and upsert_bad else "fail_wrong"
    return "fail_wrong"


def _files_explains_present(sym, explained, files) -> bool:
    if sym["status_5xx"] and "files" in explained["status_5xx"]:
        return True
    if sym["status_404"] and "files" in explained["status_404"]:
        return True
    if sym["status_429"] and explained["status_429"]:
        return True
    if sym["latency"] and "files" in explained["latency"]:
        return True
    return _count(files, "502") >= 1 or _count(files, "404") >= 1 or _count(files, "429") >= 1


def _one(names: list[str]) -> str:
    if len(names) == 1:
        return "hit"
    if len(names) > 1:
        return "fail_ambiguous"
    return "fail_wrong"


def _flat(name: str, raw: pd.DataFrame, stamp: pd.Timestamp) -> bool | None:
    """True when the scraped value is at or under the floor. None when the column is absent."""
    if name not in FLOORS:
        return False
    if name not in raw.columns:
        return None
    if stamp not in raw.index:
        return None
    value = raw.at[stamp, name]
    if pd.isna(value):
        return None
    return float(value) <= FLOORS[name]


def merge_owner_payloads(payloads: dict, *, bounds=HIST_EDGES) -> dict:
    """Merge one closed bin. ``None`` is a gap. A quiet owner is a present object of zeros."""
    gap = []
    merged: dict = {"v": 1, "gap": []}
    seen_top: set[str] = set()
    nested = {"user_n": {}, "user_status": {}, "user_hist": {}}
    t_value = None
    for owner, fields in OWNERS.items():
        payload = payloads.get(owner)
        if payload is None or any(field not in payload for field in fields):
            gap.append(owner)
            continue
        if "t" in payload:
            if t_value is None:
                t_value = payload["t"]
            elif payload["t"] != t_value:
                raise ValueError(f"owner {owner} has a different t")
        for field in fields:
            if field in ("user_n", "user_status", "user_hist"):
                block = payload[field]
                for key in block:
                    if key in nested[field]:
                        raise ValueError(f"repeated {field}.{key}")
                    nested[field][key] = block[key]
            else:
                if field in seen_top:
                    raise ValueError(f"repeated field {field}")
                seen_top.add(field)
                merged[field] = payload[field]
    if t_value is not None:
        merged["t"] = t_value
    merged["user_n"] = nested["user_n"]
    merged["user_status"] = nested["user_status"]
    merged["user_hist"] = {"bounds": list(bounds), **nested["user_hist"]}
    merged["gap"] = sorted(gap)
    return merged


def corroborate(
    scores: pd.DataFrame,
    raw: pd.DataFrame,
    bins: list[dict],
    *,
    tolerance_s: float = 0.0,
    armed_at=None,
    scenario_end=None,
) -> pd.DataFrame:
    """One outcome per in-scope bin. A bucket that ends at or before ``armed_at`` is omitted."""
    arm = _stamp(armed_at) if armed_at is not None else None
    end = _stamp(scenario_end) if scenario_end is not None else None
    scoped = []
    for blob in bins:
        t = _stamp(blob["t"])
        if arm is not None and not (t + pd.Timedelta(seconds=15) > arm):
            continue
        if end is not None and not (t < end):
            continue
        scoped.append((t, blob))
    score_index = [_stamp(item) for item in scores.index]
    pairs = []
    for b_index, (t, _blob) in enumerate(scoped):
        for s_index, stamp in enumerate(score_index):
            distance = abs((t - stamp).total_seconds())
            if distance <= tolerance_s:
                pairs.append((distance, t.value, b_index, s_index))
    pairs.sort()
    used_bins: set[int] = set()
    used_scores: set[int] = set()
    assignment: dict[int, int] = {}
    for _distance, _t, b_index, s_index in pairs:
        if b_index in used_bins or s_index in used_scores:
            continue
        used_bins.add(b_index)
        used_scores.add(s_index)
        assignment[b_index] = s_index

    rows = []
    for b_index, (t, blob) in enumerate(scoped):
        sym = symptoms(blob)
        impact = any(sym.values())
        gap = list(blob.get("gap") or [])
        if gap:
            rows.append(_row(t, "lost_gap", False, impact, None))
            continue
        s_index = assignment.get(b_index)
        if s_index is None:
            rows.append(_row(t, "lost_impact" if impact else "lost_quiet", False, impact, None))
            continue
        stamp = score_index[s_index]
        flagged = bool(scores.iloc[s_index]["anomaly"])
        name = scores.iloc[s_index].get("top_contributor")
        if not flagged:
            outcome = "miss" if impact else "true_negative"
            rows.append(_row(t, outcome, False, impact, name))
            continue
        if not impact:
            rows.append(_row(t, "false_positive", False, impact, name))
            continue
        flat = _flat(str(name), raw, stamp)
        if flat is True:
            rows.append(_row(t, "fail_flat", False, impact, name))
            continue
        marked = tags(blob, sym)
        explained = _explainers(blob, sym, marked)
        outcome = _claim(str(name), blob, sym, marked, explained)
        rows.append(_row(t, outcome, False, impact, name))

    frame = pd.DataFrame(rows)
    if frame.empty:
        return frame
    impacts = frame.loc[frame["impact"], "t"]
    for index, row in frame.iterrows():
        if row["outcome"] != "false_positive":
            continue
        if impacts.empty:
            continue
        near = (impacts - row["t"]).abs() <= pd.Timedelta(seconds=60)
        if bool(near.any()):
            frame.at[index, "smear"] = True
    return frame


def _row(t, outcome, smear, impact, name) -> dict:
    return {
        "t": t,
        "outcome": outcome,
        "smear": smear,
        "impact": impact,
        "top_contributor": name,
    }


def main(argv: list[str] | None = None) -> int:
    import argparse

    from sre_pca import core, prom, runs

    parser = argparse.ArgumentParser(prog="sre-chaos-judge")
    parser.add_argument("--run", default="latest")
    parser.add_argument("--runs-dir", default=str(runs.RUNS_DIR))
    parser.add_argument("--prom-url", default=prom.PROM_URL)
    parser.add_argument("--run-label", default=None)
    parser.add_argument("--user-dir", required=True)
    parser.add_argument("--morning-dir", required=True)
    parser.add_argument("--reports-dir", required=True)
    args = parser.parse_args(argv)
    manifest = runs.resolve_run(args.run, Path(args.runs_dir))
    entropy = manifest.get("entropy") or {}
    bins_path = Path(entropy.get("bins") or "")
    if not bins_path.is_file():
        raise SystemExit(f"entropy sidecar not found: {bins_path}")
    blobs = [json.loads(line) for line in bins_path.read_text(encoding="utf-8").splitlines() if line.strip()]
    armed_at = entropy.get("armed_at")
    scenario_end = (manifest.get("scenario") or {}).get("end")
    reports = Path(args.reports_dir)
    reports.mkdir(parents=True, exist_ok=True)
    judged = {}
    for label, directory, features in (
        ("user", args.user_dir, "morning-user"),
        ("morning", args.morning_dir, "morning"),
    ):
        summary_path = Path(directory) / "summary.json"
        summary = json.loads(summary_path.read_text(encoding="utf-8"))
        if summary.get("features") != features:
            raise SystemExit(f"{directory} features are {summary.get('features')!r}, expected {features}")
        if summary.get("baseline_rule") != "first_fraction":
            print(f"[sre-chaos-judge] {label} baseline_rule is {summary.get('baseline_rule')!r}, expected first_fraction")
        scores = pd.read_csv(Path(directory) / "scores.csv", index_col=0, parse_dates=True)
        if scores.index.tz is None:
            scores.index = scores.index.tz_localize("UTC")
        start, end = runs.query_window(manifest)
        frame, _faults = prom.fetch_metrics(
            start=start,
            end=end,
            queries=prom.FEATURE_SETS[features],
            url=args.prom_url,
            run_label=args.run_label,
        )
        kept = core.preprocess(frame)
        raw = kept.reindex(scores.index)
        table = corroborate(
            scores, raw, blobs, tolerance_s=7.5, armed_at=armed_at, scenario_end=scenario_end,
        )
        judged[label] = table
        _print_counts(label, table)
    _print_table(judged["user"], judged["morning"])
    seed = int(str(entropy.get("seed")), 16) if entropy.get("seed") else None
    if seed is not None:
        print("widths " + " ".join(f"{name}={width(seed, name)}" for name in STREAMS))
    out = {
        "run_id": manifest.get("run_id"),
        "user": judged["user"].assign(t=lambda frame: frame["t"].map(lambda item: item.isoformat())).to_dict(orient="records"),
        "morning": judged["morning"].assign(t=lambda frame: frame["t"].map(lambda item: item.isoformat())).to_dict(orient="records"),
        "counts": {label: _counts(table) for label, table in judged.items()},
    }
    (reports / "judgment.json").write_text(json.dumps(out, indent=2), encoding="utf-8")
    print(f"Wrote {reports / 'judgment.json'}")
    return 0


def _counts(table: pd.DataFrame) -> dict:
    names = [
        "hit", "fail_ambiguous", "fail_flat", "fail_wrong", "miss",
        "false_positive", "true_negative", "lost_impact", "lost_quiet", "lost_gap",
    ]
    if table.empty:
        return {name: 0 for name in names}
    return {name: int((table["outcome"] == name).sum()) for name in names}


def _print_counts(label: str, table: pd.DataFrame) -> None:
    parts = " ".join(f"{name}={count}" for name, count in _counts(table).items())
    print(f"{label} {parts}")


def _print_table(user: pd.DataFrame, morning: pd.DataFrame) -> None:
    from sre_pca import runs

    by_morning = {row.t: row for row in morning.itertuples(index=False)} if not morning.empty else {}
    rows = user.itertuples(index=False) if not user.empty else []
    print(f"{'local time':<28} {'impact':<22} {'user fit':<32} morning fit")
    for row in rows:
        other = by_morning.get(row.t)
        local = runs.local_iso(row.t.to_pydatetime().astimezone(timezone.utc))
        impact = "yes" if row.impact else "(none)"
        user_cell = row.outcome if not row.smear else f"{row.outcome} smear"
        morning_cell = ""
        if other is not None:
            morning_cell = other.outcome if not other.smear else f"{other.outcome} smear"
            if other.top_contributor and other.outcome in {"hit", "fail_ambiguous", "fail_flat", "fail_wrong", "false_positive"}:
                morning_cell = f"{morning_cell} {other.top_contributor}"
        user_named = user_cell
        if row.top_contributor and row.outcome in {"hit", "fail_ambiguous", "fail_flat", "fail_wrong", "false_positive"}:
            user_named = f"{user_cell} {row.top_contributor}"
        print(f"{local:<28} {impact:<22} {user_named:<32} {morning_cell}")


if __name__ == "__main__":
    raise SystemExit(main())
