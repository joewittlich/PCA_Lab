"""Optional archetypal-analysis boundary support.

The package is imported only when a fit is requested. Existing PCA runs continue to work
when ``partipy`` is not installed.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib
import json
import re
from dataclasses import dataclass, field
from datetime import timedelta
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import lsq_linear, minimize


class OptionalDependencyError(RuntimeError):
    pass


@dataclass
class ArchetypeModel:
    columns: list[str]
    mu: pd.Series
    sigma: pd.Series
    archetypes: np.ndarray
    n_archetypes: int
    threshold: float = np.nan
    threshold_quantile: float = 0.99
    meta: dict = field(default_factory=dict)

    def standardize(self, df: pd.DataFrame) -> np.ndarray:
        missing = [name for name in self.columns if name not in df.columns]
        if missing:
            raise ValueError(f"missing descriptors for archetype projection: {missing}")
        return ((df[self.columns] - self.mu) / self.sigma).to_numpy(dtype=float)

    def inverse_archetype(self, index: int) -> pd.Series:
        if index < 0 or index >= self.n_archetypes:
            raise ValueError(f"archetype index {index} is outside 0..{self.n_archetypes - 1}")
        values = self.mu.to_numpy(dtype=float) + self.sigma.to_numpy(dtype=float) * self.archetypes[index]
        return pd.Series(values, index=self.columns)

    def _content_dict(self) -> dict:
        return {
            "columns": list(self.columns),
            "mu": self.mu.to_dict(),
            "sigma": self.sigma.to_dict(),
            "archetypes": self.archetypes.tolist(),
            "n_archetypes": int(self.n_archetypes),
            "threshold": float(self.threshold),
            "threshold_quantile": float(self.threshold_quantile),
            "meta": dict(self.meta),
        }

    def to_dict(self) -> dict:
        payload = self._content_dict()
        payload["fingerprint"] = self._fingerprint_payload(payload)
        return payload

    @classmethod
    def from_dict(cls, payload: dict) -> "ArchetypeModel":
        columns = [str(name) for name in payload["columns"]]
        archetypes = np.asarray(payload["archetypes"], dtype=float)
        if archetypes.shape != (int(payload["n_archetypes"]), len(columns)):
            raise ValueError("serialized archetypes do not match columns and archetype count")
        return cls(
            columns=columns,
            mu=pd.Series(payload["mu"], index=columns, dtype=float),
            sigma=pd.Series(payload["sigma"], index=columns, dtype=float),
            archetypes=archetypes,
            n_archetypes=int(payload["n_archetypes"]),
            threshold=float(payload["threshold"]),
            threshold_quantile=float(payload["threshold_quantile"]),
            meta=dict(payload.get("meta") or {}),
        )

    def fingerprint(self) -> str:
        return self._fingerprint_payload(self._content_dict())

    @staticmethod
    def _fingerprint_payload(payload: dict) -> str:
        canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str)
        return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def freeze_archetypes(model: ArchetypeModel) -> ArchetypeModel:
    return ArchetypeModel.from_dict(model.to_dict())


def fit_archetypes(
    df_baseline: pd.DataFrame,
    n_archetypes: int = 3,
    *,
    threshold_quantile: float = 0.99,
    delta: float = 0.0,
    robust: str | None = None,
    rel_std_floor: float = 0.02,
    abs_std_floor: float = 1e-3,
) -> ArchetypeModel:
    """Fit an optional ParTIpy archetype model on historical rows."""
    if n_archetypes < 2:
        raise ValueError("n_archetypes must be at least 2")
    if n_archetypes > len(df_baseline):
        raise ValueError("n_archetypes cannot exceed baseline row count")
    if n_archetypes > len(df_baseline.columns):
        raise ValueError("n_archetypes cannot exceed baseline descriptor count")
    try:
        partipy = importlib.import_module("partipy")
    except ImportError as exc:
        raise OptionalDependencyError(
            "Archetypal analysis requires the optional 'partipy' dependency. "
            "Install it with: uv add --optional archetypes partipy"
        ) from exc

    mu = df_baseline.mean()
    sd = df_baseline.std(ddof=0)
    sigma = np.maximum(sd, np.maximum(rel_std_floor * mu.abs(), abs_std_floor))
    X = ((df_baseline - mu) / sigma).to_numpy(dtype=float)

    kwargs = {"n_archetypes": n_archetypes, "delta": delta}
    if robust is not None:
        kwargs.update(weight=robust, early_stopping=False)
    try:
        aa = partipy.AA(**kwargs)
    except TypeError:
        kwargs.pop("early_stopping", None)
        aa = partipy.AA(**kwargs)
        if robust is not None and hasattr(aa, "weight"):
            aa.weight = robust
        if robust is not None and hasattr(aa, "early_stopping"):
            aa.early_stopping = False
    aa.fit(X)
    archetypes = np.asarray(aa.Z, dtype=float)
    if archetypes.shape != (n_archetypes, len(df_baseline.columns)):
        raise ValueError(
            f"partipy returned archetypes with shape {archetypes.shape}; "
            f"expected ({n_archetypes}, {len(df_baseline.columns)})"
        )

    model = ArchetypeModel(
        columns=list(df_baseline.columns),
        mu=mu,
        sigma=pd.Series(sigma, index=df_baseline.columns),
        archetypes=archetypes,
        n_archetypes=n_archetypes,
        threshold_quantile=threshold_quantile,
        meta={
            "n_baseline": len(df_baseline),
            "rss": float(getattr(aa, "RSS", np.nan)),
            "delta": float(delta),
            "robust": robust,
        },
    )
    baseline = project_archetypes(model, df_baseline)
    model.threshold = float(baseline["mixture_residual"].quantile(threshold_quantile))
    return model


def _mixture_weights(point: np.ndarray, archetypes: np.ndarray) -> np.ndarray:
    n_archetypes = archetypes.shape[0]
    anchor = archetypes[-1]
    basis = archetypes[:-1] - anchor
    initial = np.full(n_archetypes - 1, 1.0 / n_archetypes)

    def objective(free_weights: np.ndarray) -> float:
        residual = point - (anchor + free_weights @ basis)
        return float(residual @ residual)

    def gradient(free_weights: np.ndarray) -> np.ndarray:
        residual = point - (anchor + free_weights @ basis)
        return -2.0 * (basis @ residual)

    result = minimize(
        objective,
        initial,
        method="SLSQP",
        jac=gradient,
        bounds=[(0.0, 1.0)] * (n_archetypes - 1),
        constraints={"type": "ineq", "fun": lambda free_weights: 1.0 - float(free_weights.sum())},
        options={"ftol": 1e-10, "maxiter": 500},
    )
    if not result.success:
        augmented = np.vstack([
            archetypes.T,
            np.full((1, n_archetypes), 100.0),
        ])
        target = np.append(point, 100.0)
        fallback = lsq_linear(
            augmented,
            target,
            bounds=(0.0, 1.0),
            tol=1e-12,
            max_iter=500,
        )
        weights = np.asarray(fallback.x, dtype=float)
    else:
        weights = np.zeros(n_archetypes, dtype=float)
        weights[:-1] = np.asarray(result.x, dtype=float)
        weights[-1] = 1.0 - float(weights[:-1].sum())
    weights = np.maximum(weights, 0.0)
    weight_sum = float(weights.sum())
    if weight_sum <= 0.0:
        weights[:] = 1.0 / n_archetypes
    else:
        weights /= weight_sum
    return weights


def project_archetypes(model: ArchetypeModel, df: pd.DataFrame) -> pd.DataFrame:
    """Project rows through frozen archetypes and return mixture weights and residual."""
    X = model.standardize(df)
    weight_columns = [f"archetype_{index + 1}_weight" for index in range(model.n_archetypes)]
    weight_values = np.zeros((len(df), model.n_archetypes), dtype=float)
    residual = np.zeros(len(df), dtype=float)
    reconstructed = np.zeros_like(X)

    for row_index, point in enumerate(X):
        weights = _mixture_weights(point, model.archetypes)
        weight_values[row_index] = weights
        reconstructed[row_index] = weights @ model.archetypes
        residual[row_index] = float(np.linalg.norm(point - reconstructed[row_index]))

    out = pd.DataFrame(weight_values, index=df.index, columns=weight_columns)
    out["mixture_residual"] = residual
    out["top_archetype"] = out[weight_columns].idxmax(axis=1)
    if np.isfinite(model.threshold):
        tolerance = max(float(model.threshold) * 1e-9, 1e-12)
        status = pd.Series("inside", index=df.index)
        outside = residual > model.threshold
        on = (residual <= model.threshold) & np.isclose(
            residual,
            model.threshold,
            rtol=1e-9,
            atol=tolerance,
        )
        status[outside] = "outside"
        status[on] = "on"
    else:
        status = pd.Series("no-score", index=df.index)
    out["boundary_status"] = status
    return out


def main(argv: list[str] | None = None) -> int:
    """CLI for frozen and bulk-refit archetypal boundaries."""
    parser = argparse.ArgumentParser(
        prog="sre-archetypes",
        description="Fit a historical archetype boundary and optionally compare a bulk refit.",
    )
    parser.add_argument("--source", choices=["auto", "prometheus", "synthetic"], default="auto")
    parser.add_argument("--prom-url", default=None)
    parser.add_argument("--run-label", default=None)
    parser.add_argument("--run", default=None)
    parser.add_argument("--runs-dir", default=None)
    parser.add_argument("--start", default=None)
    parser.add_argument("--end", default=None)
    parser.add_argument("--minutes", type=float, default=60)
    parser.add_argument("--step", default="15s")
    parser.add_argument("--pad-minutes", type=float, default=2.0)
    parser.add_argument("--baseline-minutes", type=float, default=None)
    parser.add_argument("--train-chapters", default=None)
    parser.add_argument("--compare-refit", action="store_true")
    parser.add_argument("--refit-train-chapters", default=None)
    parser.add_argument("--n-archetypes", type=int, default=3)
    parser.add_argument("--threshold-quantile", type=float, default=0.99)
    parser.add_argument("--features", choices=("app", "dependencies", "morning-user", "morning"), default="app")
    parser.add_argument("--reports-dir", default="reports/archetypes")
    args = parser.parse_args(argv)

    from . import core, prom, runs

    manifest = runs.resolve_run(args.run, Path(args.runs_dir or runs.RUNS_DIR)) if args.run else None
    explicit_window = bool(args.start or args.end)
    if manifest is not None and not explicit_window:
        query_start, query_end = runs.query_window(
            manifest,
            pad=timedelta(minutes=args.pad_minutes),
        )
        bounds = runs.baseline_bounds(manifest)
    else:
        query_end = runs.parse_time(args.end) if args.end else runs.utcnow()
        query_start = (
            runs.parse_time(args.start)
            if args.start
            else query_end - timedelta(minutes=args.minutes)
        )
        bounds = runs.baseline_bounds(manifest) if manifest is not None else None

    raw, faults, used = core.load_metrics(
        args.source,
        args.minutes,
        args.step,
        prom_url=args.prom_url,
        start=query_start,
        end=query_end,
        queries=prom.FEATURE_SETS[args.features],
        run_label=args.run_label,
    )
    if manifest is not None and used != "prometheus":
        print(
            "[sre-archetypes] --run selects a Prometheus window; this analysis used synthetic data, "
            "so the manifest baseline and chapters were not applied"
        )
        bounds = None
    df = core.preprocess(raw)
    train_names = [name for name in re.split(r"[\s,]+", args.train_chapters or "") if name]
    if manifest is not None and used != "prometheus":
        train_names = []
    chapter_mask = None
    if train_names:
        if manifest is None:
            raise SystemExit("--train-chapters requires --run")
        chapter_mask = core.mask_from_chapters(
            df.index,
            manifest.get("chapters") or [],
            train_names,
        )
    baseline_start = baseline_end = None
    if bounds is not None and args.baseline_minutes is None and chapter_mask is None:
        baseline_start, baseline_end = bounds
    try:
        base = core.choose_baseline(
            df,
            faults,
            args.baseline_minutes,
            baseline_start=baseline_start,
            baseline_end=baseline_end,
            chapter_mask=chapter_mask,
        )
    except ValueError as exc:
        raise SystemExit(str(exc)) from exc

    frozen = fit_archetypes(
        df[base],
        n_archetypes=args.n_archetypes,
        threshold_quantile=args.threshold_quantile,
    )
    frozen = freeze_archetypes(frozen)
    frozen_projection = project_archetypes(frozen, df)

    summary = {
        "method": "archetypal-analysis",
        "source": used,
        "run_id": manifest["run_id"] if manifest else None,
        "features": args.features,
        "n_archetypes": args.n_archetypes,
        "baseline_rule": base.attrs.get("baseline_rule", "first_fraction"),
        "train_chapters": train_names or None,
        "frozen_fingerprint": frozen.fingerprint(),
        "threshold": frozen.threshold,
        "threshold_quantile": frozen.threshold_quantile,
        "rss": frozen.meta.get("rss"),
    }

    out = Path(args.reports_dir)
    out.mkdir(parents=True, exist_ok=True)
    scores = frozen_projection.copy()
    if args.compare_refit:
        refit_names = [name for name in re.split(r"[\s,]+", args.refit_train_chapters or "") if name]
        if used != "prometheus":
            refit_names = []
        if refit_names:
            if manifest is None or used != "prometheus":
                raise SystemExit("--refit-train-chapters requires --run")
            refit_mask = core.mask_from_chapters(
                df.index,
                manifest.get("chapters") or [],
                refit_names,
            )
            refit_frame = df[refit_mask]
            refit_rule = "chapters"
        else:
            refit_frame = df
            refit_rule = "all_rows"
        refit = fit_archetypes(
            refit_frame,
            n_archetypes=args.n_archetypes,
            threshold_quantile=args.threshold_quantile,
        )
        refit_projection = project_archetypes(refit, df)
        scores = scores.join(refit_projection.add_prefix("refit_"))
        scores["boundary_status_changed"] = (
            scores["boundary_status"] != scores["refit_boundary_status"]
        )
        summary["refit_rule"] = refit_rule
        summary["refit_chapters"] = refit_names or None
        summary["refit_fingerprint"] = refit.fingerprint()
        summary["refit_threshold"] = refit.threshold
        (out / "refit_archetypes.json").write_text(
            json.dumps(refit.to_dict(), indent=2, default=str) + "\n",
            encoding="utf-8",
        )

    scores.to_csv(out / "archetype_scores.csv")
    (out / "frozen_archetypes.json").write_text(
        json.dumps(frozen.to_dict(), indent=2, default=str) + "\n",
        encoding="utf-8",
    )
    (out / "summary.json").write_text(json.dumps(summary, indent=2, default=str) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=2))
    print(f"Wrote {out / 'archetype_scores.csv'}, {out / 'summary.json'}, and archetype model JSON")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
