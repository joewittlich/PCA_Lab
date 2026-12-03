"""Mechanism diversity summaries for the morning chaos sidecar."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import pandas as pd

from . import runs
from .chaos_judge import symptoms, tags

MECHANISMS = ("auth", "deadlock", "pool", "files", "disk", "cursor_ahead")


def mechanism_bins(blobs: list[dict]) -> pd.DataFrame:
    """Convert sidecar blobs into independent mechanism and caller-impact columns."""
    rows = []
    for blob in blobs:
        symptom = symptoms(blob)
        marked = tags(blob, symptom)
        gap = list(blob.get("gap") or [])
        row = {
            "t": blob.get("t"),
            "caller_impact": any(symptom.values()),
            "gap": bool(gap),
            "missing_owners": ",".join(str(owner) for owner in gap),
        }
        row.update({name: bool(marked[name]) for name in MECHANISMS})
        row.update({f"symptom_{name}": bool(value) for name, value in symptom.items()})
        rows.append(row)
    return pd.DataFrame(rows)


def diversity_summary(blobs: list[dict]) -> dict:
    """Summarize mechanism coverage independently of PCA or archetype scores."""
    frame = mechanism_bins(blobs)
    bin_count = len(frame)
    valid = frame[~frame["gap"]] if bin_count else frame
    valid_bins = len(valid)
    gap_bins = bin_count - valid_bins
    counts = {name: int(valid[name].sum()) if name in valid else 0 for name in MECHANISMS}
    fractions = {name: (counts[name] / valid_bins if valid_bins else 0.0) for name in MECHANISMS}
    active = [name for name, count in counts.items() if count > 0]
    dominant = max(active, key=counts.get) if active else None
    occurrence_count = sum(counts.values())
    occurrence_shares = [counts[name] / occurrence_count for name in active] if occurrence_count else []
    simpson = 1.0 - sum(share * share for share in occurrence_shares) if occurrence_count else 0.0
    concentrated_share = (
        sum(sorted((counts[name] for name in active), reverse=True)[:2]) / occurrence_count
        if occurrence_count
        else 0.0
    )
    if not active:
        status = "no-observed-mechanism"
    elif len(active) == 1:
        status = "specialized"
    elif concentrated_share >= 0.80:
        status = "mostly-specialized"
    else:
        status = "diverse"

    cooccurrence = {}
    for left_index, left in enumerate(MECHANISMS):
        for right in MECHANISMS[left_index + 1 :]:
            key = f"{left}+{right}"
            cooccurrence[key] = int((valid[left] & valid[right]).sum()) if valid_bins else 0

    return {
        "bins": bin_count,
        "valid_bins": valid_bins,
        "gap_bins": gap_bins,
        "distinct_mechanisms": len(active),
        "active_mechanisms": active,
        "dominant_mechanism": dominant,
        "mechanism_counts": counts,
        "mechanism_fractions": fractions,
        "bins_with_any_mechanism": int(valid[list(MECHANISMS)].any(axis=1).sum()) if valid_bins else 0,
        "caller_impact_bins": int(valid["caller_impact"].sum()) if valid_bins else 0,
        "mechanism_coverage_fraction": (
            float(valid[list(MECHANISMS)].any(axis=1).mean()) if valid_bins else 0.0
        ),
        "simpson_diversity": float(simpson),
        "diversity_status": status,
        "cooccurrence": cooccurrence,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="sre-chaos-diversity",
        description="Summarize chaos sidecar mechanisms independently of PCA or archetype scores.",
    )
    parser.add_argument("--run", default="latest")
    parser.add_argument("--runs-dir", default=str(runs.RUNS_DIR))
    parser.add_argument("--reports-dir", default="reports")
    args = parser.parse_args(argv)

    manifest = runs.resolve_run(args.run, Path(args.runs_dir))
    bins_path = Path((manifest.get("entropy") or {}).get("bins") or "")
    if not bins_path.is_file():
        raise SystemExit(f"entropy sidecar not found: {bins_path}")
    blobs = [
        json.loads(line)
        for line in bins_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    summary = diversity_summary(blobs)
    summary["run_id"] = manifest.get("run_id")
    summary["seed"] = (manifest.get("entropy") or {}).get("seed")

    out = Path(args.reports_dir)
    out.mkdir(parents=True, exist_ok=True)
    (out / "diversity.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=2))
    print(f"Wrote {out / 'diversity.json'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
