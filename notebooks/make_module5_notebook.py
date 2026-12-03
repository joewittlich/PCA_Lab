"""Regenerate the Module 5 report explorer notebook."""

from pathlib import Path

import nbformat as nbf

md, code = nbf.v4.new_markdown_cell, nbf.v4.new_code_cell

cells = [
    md("""# Module 5 report explorer: frozen boundaries, archetypes, and diversity

Use completed report directories to revisit the same evidence in three views:

1. A frozen PCA convention versus a bulk refit.
2. A frozen archetypal boundary versus a bulk refit.
3. Mechanism diversity from the independent chaos sidecar.

**Learner question:** What changed because later data was projected through a frozen historical convention
instead of being allowed to rebuild the space, and what does each geometry or sidecar result prove?

**Lesson links:** [Module 5 overview](../docs/modules/05-boundaries/index.html),
[Lesson 1](../docs/modules/05-boundaries/lesson-1-frozen-boundary.md), and
[Lesson 2](../docs/modules/05-boundaries/lesson-2-archetypes-diversity.md).

Before running, create the reports described by the lessons. This notebook deliberately reads saved
`summary.json`, CSV, and model JSON artifacts. It does not fetch Prometheus or rerun the detector.

**First pass.** Choose one UTC timestamp and its local timestamp. Record one raw service measurement,
the frozen status, the refit status, and an initial explanation or “I don't know yet.”
Open help only after making that first attempt."""),
    code("""from pathlib import Path
import json
import os

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

pd.set_option("display.width", 160)
%matplotlib inline"""),
    md("""## 1. Select report directories

Set the three environment variables below if the reports live outside `reports/`.
The defaults match the Module 5 commands, then fall back to the recorded validation directories in
this repository checkout."""),
    code("""def find_root(start: Path) -> Path:
    start = start.resolve()
    for candidate in (start, start.parent, start.parent.parent):
        if (candidate / "src" / "sre_pca").is_dir() and (candidate / "reports").is_dir():
            return candidate
    return start


ROOT = find_root(Path.cwd())


def report_dir(variable: str, *candidates: str) -> Path:
    configured = os.getenv(variable)
    paths = [Path(configured)] if configured else [ROOT / name for name in candidates]
    for path in paths:
        if path.is_dir():
            print(f"{variable}={path}")
            return path
    expected = "\\n  ".join(str(path) for path in paths)
    raise FileNotFoundError(
        f"{variable} did not find a report directory. Set {variable} or create one of:\\n  {expected}"
    )


PCA_DIR = report_dir(
    "SRE_PCA_MODULE5_PCA_DIR",
    "reports/module5-synthetic",
    "reports/module5-live-pca-baseline",
    "reports/module5-learner-pca",
)
ARCHETYPE_DIR = report_dir(
    "SRE_PCA_MODULE5_ARCHETYPE_DIR",
    "reports/module5-archetypes",
    "reports/module5-live-archetypes-baseline",
    "reports/module5-learner-archetypes",
)
DIVERSITY_DIR = report_dir(
    "SRE_PCA_MODULE5_DIVERSITY_DIR",
    "reports/module5-diversity",
    "reports/module5-recorded-diversity",
)
LOCAL_ZONE = os.getenv("SRE_PCA_LOCAL_ZONE", "America/Chicago")"""),
    md("""## 2. Load the report contracts

These cells fail explicitly when a required file is missing. That prevents a plot from looking
complete while silently using the wrong run or feature set."""),
    code("""def load_json(path: Path) -> dict:
    if not path.is_file():
        raise FileNotFoundError(f"missing required report file: {path}")
    return json.loads(path.read_text(encoding="utf-8"))


def load_csv(path: Path) -> pd.DataFrame:
    if not path.is_file():
        raise FileNotFoundError(f"missing required report file: {path}")
    return pd.read_csv(path, index_col=0, parse_dates=True)


pca_summary = load_json(PCA_DIR / "summary.json")
pca_scores = load_csv(PCA_DIR / "scores.csv")
raw_metrics = load_csv(PCA_DIR / "raw_metrics.csv")
pca_frozen = load_json(PCA_DIR / "frozen_model.json")
pca_refit = load_json(PCA_DIR / "refit_model.json")

archetype_summary = load_json(ARCHETYPE_DIR / "summary.json")
archetype_scores = load_csv(ARCHETYPE_DIR / "archetype_scores.csv")
archetype_frozen = load_json(ARCHETYPE_DIR / "frozen_archetypes.json")
archetype_refit = load_json(ARCHETYPE_DIR / "refit_archetypes.json")

diversity = load_json(DIVERSITY_DIR / "diversity.json")

if "boundary_comparison" not in pca_summary:
    raise ValueError("PCA report was not created with --compare-refit")
if "refit_fingerprint" not in archetype_summary:
    raise ValueError("archetype report was not created with --compare-refit")

print(
    f"PCA run={pca_summary.get('run_id')} rows={len(pca_scores)} "
    f"features={pca_summary.get('features')} baseline_rule={pca_summary.get('baseline_rule')}"
)
print(
    f"Archetype run={archetype_summary.get('run_id')} rows={len(archetype_scores)} "
    f"n_archetypes={archetype_summary.get('n_archetypes')}"
)
print(
    f"Diversity run={diversity.get('run_id')} bins={diversity.get('bins')} "
    f"valid={diversity.get('valid_bins')} gaps={diversity.get('gap_bins')}"
)"""),
    code("""pd.DataFrame.from_dict(
    {
        "frozen k": [pca_summary["boundary_comparison"]["frozen_k"]],
        "refit k": [pca_summary["boundary_comparison"]["refit_k"]],
        "frozen threshold": [pca_summary["boundary_comparison"]["frozen_threshold"]],
        "refit threshold": [pca_summary["boundary_comparison"]["refit_threshold"]],
        "status changes": [pca_summary["boundary_comparison"]["status_changed_count"]],
        "frozen fingerprint": [pca_summary["boundary_comparison"]["frozen_fingerprint"][:12]],
        "refit fingerprint": [pca_summary["boundary_comparison"]["refit_fingerprint"][:12]],
    },
    orient="columns",
)"""),
    md("""## 3. Frozen PCA versus bulk refit

Reconstruction error is the squared standardized distance from each model's kept PC space.
The frozen and refit thresholds are different rules, so do not compare the raw numbers alone."""),
    code("""comparison = pca_summary["boundary_comparison"]
fig, ax = plt.subplots(figsize=(13, 4.5))
ax.plot(pca_scores.index, pca_scores["frozen_recon_error"], label="frozen error", lw=1)
ax.plot(pca_scores.index, pca_scores["refit_recon_error"], label="refit error", lw=1)
ax.axhline(comparison["frozen_threshold"], color="tab:blue", ls="--", label="frozen threshold")
ax.axhline(comparison["refit_threshold"], color="tab:orange", ls="--", label="refit threshold")
ax.set_yscale("symlog", linthresh=1.0)
ax.set(title="Reconstruction error through two models", xlabel="UTC time", ylabel="error (symlog)")
ax.legend()
ax.grid(alpha=0.25)
plt.xticks(rotation=20)
plt.tight_layout()
plt.show()"""),
    code("""def status_table(frame: pd.DataFrame, frozen: str, refit: str) -> pd.DataFrame:
    table = pd.crosstab(frame[frozen], frame[refit])
    order = ["inside", "on", "outside", "no-score"]
    return table.reindex(index=order, columns=order, fill_value=0)


def draw_status_table(table: pd.DataFrame, title: str) -> None:
    fig, ax = plt.subplots(figsize=(5.2, 4.2))
    image = ax.imshow(table.to_numpy(), cmap="Blues")
    ax.set_xticks(range(len(table.columns)), table.columns, rotation=30)
    ax.set_yticks(range(len(table.index)), table.index)
    ax.set(xlabel="refit status", ylabel="frozen status", title=title)
    for row in range(table.shape[0]):
        for column in range(table.shape[1]):
            ax.text(column, row, int(table.iat[row, column]), ha="center", va="center")
    fig.colorbar(image, ax=ax, label="rows")
    fig.tight_layout()
    plt.show()


pca_status = status_table(pca_scores, "frozen_status", "refit_status")
draw_status_table(pca_status, "PCA boundary status transitions")
pca_status"""),
    md("""### PCA coefficients and PC maps

PC signs and rotations are not causal labels. Read the two loading maps separately, and use the
mean/scale chart to ask which preprocessing values moved before interpreting component rotation."""),
    code("""frozen_columns = pca_frozen["columns"]
refit_columns = pca_refit["columns"]
if frozen_columns != refit_columns:
    raise ValueError("PCA frozen/refit model columns differ")

mean_delta = pd.Series(pca_refit["mu"]) - pd.Series(pca_frozen["mu"])
scale_ratio = pd.Series(pca_refit["sigma"]) / pd.Series(pca_frozen["sigma"])

fig, axes = plt.subplots(1, 2, figsize=(14, 4.5))
mean_delta.sort_values().plot.barh(ax=axes[0], color="tab:orange")
axes[0].set_title("Refit mean - frozen mean")
axes[0].axvline(0, color="black", lw=0.8)
scale_ratio.sort_values().plot.barh(ax=axes[1], color="tab:blue")
axes[1].set_title("Refit scale / frozen scale")
axes[1].axvline(1, color="black", lw=0.8)
plt.tight_layout()
plt.show()

loadings = []
for name, model in (("frozen", pca_frozen), ("refit", pca_refit)):
    matrix = np.asarray(model["components"][: model["k"]], dtype=float).T
    loadings.append(pd.DataFrame(
        matrix, index=model["columns"], columns=[f"PC{i + 1}" for i in range(model["k"])]
    ).rename_axis(f"{name} descriptor"))

fig, axes = plt.subplots(1, 2, figsize=(14, 5.5))
for ax, frame, title in zip(axes, loadings, ("Frozen loadings", "Refit loadings")):
    image = ax.imshow(frame.to_numpy(), cmap="RdBu_r", vmin=-1, vmax=1, aspect="auto")
    ax.set_xticks(range(frame.shape[1]), frame.columns, rotation=35)
    ax.set_yticks(range(frame.shape[0]), frame.index)
    ax.set_title(title)
fig.colorbar(image, ax=axes, shrink=0.8, label="standardized-feature loading")
plt.show()"""),
    code("""STATUS_COLORS = {
    "inside": "tab:blue",
    "on": "tab:orange",
    "outside": "tab:red",
    "no-score": "0.6",
}


def project_pca(model: dict) -> pd.DataFrame:
    columns = model["columns"]
    if any(column not in raw_metrics.columns for column in columns):
        missing = [column for column in columns if column not in raw_metrics.columns]
        raise ValueError(f"raw_metrics.csv is missing PCA columns: {missing}")
    mu = pd.Series(model["mu"]).reindex(columns)
    sigma = pd.Series(model["sigma"]).reindex(columns)
    standardized = (raw_metrics[columns] - mu) / sigma
    components = np.asarray(model["components"][:2], dtype=float).T
    values = standardized.to_numpy() @ components
    return pd.DataFrame(values, index=standardized.index, columns=["PC1", "PC2"])


fig, axes = plt.subplots(1, 2, figsize=(13, 5.5))
for ax, model, status, title in (
    (axes[0], pca_frozen, "frozen_status", "Frozen PC1/PC2 map"),
    (axes[1], pca_refit, "refit_status", "Refit PC1/PC2 map"),
):
    points = project_pca(model).reindex(pca_scores.index)
    labels = pca_scores[status].reindex(points.index)
    ax.scatter(
        points["PC1"], points["PC2"],
        c=labels.map(STATUS_COLORS).fillna("0.6"),
        s=18, alpha=0.7,
    )
    ax.axhline(0, color="0.75", lw=0.7)
    ax.axvline(0, color="0.75", lw=0.7)
    ax.set(title=title, xlabel="PC1", ylabel="PC2")
plt.tight_layout()
plt.show()"""),
    md("""### Trace one raw observation

Choose `FOCUS_TIME` explicitly when you want a different row. Otherwise the notebook selects a
status-changing row inside an injected fault chapter, then falls back to the first changed row."""),
    code("""FOCUS_TIME = os.getenv("SRE_PCA_FOCUS_TIME")
fault_columns = [column for column in pca_scores if column.startswith("fault_")]
changed = pca_scores["boundary_status_changed"].fillna(False).astype(bool)
if FOCUS_TIME:
    focus_time = pd.Timestamp(FOCUS_TIME)
    if focus_time.tzinfo is None:
        focus_time = focus_time.tz_localize("UTC")
else:
    candidates = changed
    if fault_columns:
        in_fault = pca_scores[fault_columns].fillna(0).astype(float).any(axis=1)
        fault_changes = changed & in_fault
        candidates = fault_changes if fault_changes.any() else changed
    focus_time = candidates[candidates].index[0] if candidates.any() else pca_scores["frozen_recon_error"].idxmax()

if focus_time not in pca_scores.index:
    raise KeyError(f"focus time {focus_time} is not present in the PCA report")
focus = pca_scores.loc[focus_time]
metric = str(focus["frozen_top_contributor"])
if metric not in raw_metrics.columns:
    raise ValueError(f"top contributor {metric!r} is not present in raw_metrics.csv")

focus_evidence = pd.DataFrame([{
    "UTC timestamp": focus_time.isoformat(),
    "local timestamp": focus_time.tz_convert(LOCAL_ZONE).isoformat(),
    "metric": metric,
    "raw value": float(raw_metrics.at[focus_time, metric]),
    "frozen error": float(focus["frozen_recon_error"]),
    "frozen status": str(focus["frozen_status"]),
    "refit error": float(focus["refit_recon_error"]),
    "refit status": str(focus["refit_status"]),
}])
focus_evidence"""),
    code("""fig, ax = plt.subplots(figsize=(13, 3.8))
ax.plot(raw_metrics.index, raw_metrics[metric], label=metric, lw=1.1)
ax.axvline(focus_time, color="tab:red", ls="--", label="focus row")
ax.set(title=f"Raw measurement selected from the report: {metric}", xlabel="UTC time", ylabel=metric)
ax.legend()
ax.grid(alpha=0.2)
plt.xticks(rotation=20)
plt.tight_layout()
plt.show()"""),
    md("""## 4. Archetypal boundary versus bulk refit

A mixture residual asks whether a row is close to a convex combination of the frozen archetypes.
It is not PCA reconstruction error, and an outside result does not name a mechanism or root cause."""),
    code("""pd.DataFrame.from_dict({
    "frozen threshold": [archetype_summary["threshold"]],
    "refit threshold": [archetype_summary["refit_threshold"]],
    "n archetypes": [archetype_summary["n_archetypes"]],
    "changed rows": [int(archetype_scores["boundary_status_changed"].sum())],
    "frozen fingerprint": [archetype_summary["frozen_fingerprint"][:12]],
    "refit fingerprint": [archetype_summary["refit_fingerprint"][:12]],
})"""),
    code("""fig, ax = plt.subplots(figsize=(13, 4.5))
ax.plot(
    archetype_scores.index,
    archetype_scores["mixture_residual"],
    label="frozen mixture residual",
)
ax.plot(
    archetype_scores.index,
    archetype_scores["refit_mixture_residual"],
    label="refit mixture residual",
)
ax.axhline(archetype_summary["threshold"], color="tab:blue", ls="--", label="frozen threshold")
ax.axhline(archetype_summary["refit_threshold"], color="tab:orange", ls="--", label="refit threshold")
ax.set_yscale("symlog", linthresh=1.0)
ax.set(title="Distance to frozen and refit archetype mixtures", xlabel="UTC time", ylabel="residual (symlog)")
ax.legend()
ax.grid(alpha=0.25)
plt.xticks(rotation=20)
plt.tight_layout()
plt.show()

draw_status_table(
    status_table(archetype_scores, "boundary_status", "refit_boundary_status"),
    "Archetype boundary status transitions",
)"""),
    code("""frozen_weight_columns = [
    column for column in archetype_scores
    if column.startswith("archetype_") and column.endswith("_weight")
]
refit_weight_columns = [
    column for column in archetype_scores
    if column.startswith("refit_archetype_") and column.endswith("_weight")
]

fig, axes = plt.subplots(2, 1, figsize=(13, 6.5), sharex=True)
for ax, columns, title in (
    (axes[0], frozen_weight_columns, "Frozen archetype mixture weights"),
    (axes[1], refit_weight_columns, "Refit archetype mixture weights"),
):
    ax.stackplot(
        archetype_scores.index,
        *[archetype_scores[column].to_numpy() for column in columns],
        labels=columns,
        alpha=0.82,
    )
    ax.set_ylim(0, 1)
    ax.set_ylabel("mixture weight")
    ax.set_title(title)
    ax.legend(loc="upper right", ncol=3)
axes[-1].set_xlabel("UTC time")
plt.xticks(rotation=20)
plt.tight_layout()
plt.show()"""),
    md("""### Two-dimensional polytope projection

The boundary decision uses the full feature space. This plot projects observations and archetype
vertices onto the first two frozen PCA axes only, to help a learner inspect the geometry. A point can
look inside the projected polygon while remaining outside in the full space."""),
    code("""if pca_frozen["columns"] != archetype_frozen["columns"]:
    raise ValueError("PCA and archetype reports use different feature columns; rerun them on one feature set")

columns = archetype_frozen["columns"]
mu = pd.Series(archetype_frozen["mu"]).reindex(columns)
sigma = pd.Series(archetype_frozen["sigma"]).reindex(columns)
standardized_rows = (raw_metrics[columns] - mu) / sigma
projection = np.asarray(pca_frozen["components"][:2], dtype=float).T
row_2d = pd.DataFrame(
    standardized_rows.to_numpy() @ projection,
    index=raw_metrics.index,
    columns=["axis 1", "axis 2"],
).reindex(archetype_scores.index)


def archetypes_in_frozen_space(model: dict) -> np.ndarray:
    model_mu = pd.Series(model["mu"]).reindex(columns)
    model_sigma = pd.Series(model["sigma"]).reindex(columns)
    standardized_vertices = np.asarray(model["archetypes"], dtype=float)
    raw_vertices = model_mu.to_numpy() + standardized_vertices * model_sigma.to_numpy()
    return ((raw_vertices - mu.to_numpy()) / sigma.to_numpy()) @ projection


frozen_vertices = archetypes_in_frozen_space(archetype_frozen)
refit_vertices = archetypes_in_frozen_space(archetype_refit)


def closed_polygon(vertices: np.ndarray) -> np.ndarray:
    center = vertices.mean(axis=0)
    angles = np.arctan2(vertices[:, 1] - center[1], vertices[:, 0] - center[0])
    ordered = vertices[np.argsort(angles)]
    return np.vstack([ordered, ordered[0]])


fig, ax = plt.subplots(figsize=(8.5, 7))
labels = archetype_scores["boundary_status"].reindex(row_2d.index)
ax.scatter(
    row_2d.iloc[:, 0],
    row_2d.iloc[:, 1],
    c=labels.map(STATUS_COLORS).fillna("0.6"),
    s=18,
    alpha=0.65,
)
frozen_polygon = closed_polygon(frozen_vertices)
refit_polygon = closed_polygon(refit_vertices)
ax.plot(frozen_polygon[:, 0], frozen_polygon[:, 1], color="tab:blue", lw=2, label="frozen polytope")
ax.plot(refit_polygon[:, 0], refit_polygon[:, 1], color="tab:orange", lw=2, label="refit polytope")
ax.scatter(frozen_vertices[:, 0], frozen_vertices[:, 1], color="tab:blue", marker="X", s=80)
ax.scatter(refit_vertices[:, 0], refit_vertices[:, 1], color="tab:orange", marker="D", s=70)
ax.set(
    title="Archetypes projected onto frozen PCA axes",
    xlabel="frozen PC1",
    ylabel="frozen PC2",
)
ax.legend()
ax.grid(alpha=0.2)
plt.tight_layout()
plt.show()"""),
    md("""## 5. Mechanism diversity

The sidecar report is independent of PCA and archetype scores. A mechanism count is evidence about
the tested draw profile, not about a detector's explanation or a causal incident determination."""),
    code("""summary_rows = pd.DataFrame.from_dict({
    "run": [diversity["run_id"]],
    "seed": [diversity["seed"]],
    "bins": [diversity["bins"]],
    "valid bins": [diversity["valid_bins"]],
    "gap bins": [diversity["gap_bins"]],
    "caller-impact bins": [diversity["caller_impact_bins"]],
    "active mechanisms": [", ".join(diversity["active_mechanisms"])],
    "dominant mechanism": [diversity["dominant_mechanism"]],
    "Simpson diversity": [diversity["simpson_diversity"]],
    "status": [diversity["diversity_status"]],
})
summary_rows"""),
    code("""counts = pd.Series(diversity["mechanism_counts"]).sort_values()
fractions = pd.Series(diversity["mechanism_fractions"]).reindex(counts.index)

fig, axes = plt.subplots(1, 2, figsize=(13, 4.6))
counts.plot.barh(ax=axes[0], color="tab:blue")
axes[0].set_title("Mechanism count by valid bin")
axes[0].set_xlabel("bins")
fractions.plot.barh(ax=axes[1], color="tab:orange")
axes[1].set_xlim(0, 1)
axes[1].set_title("Fraction of valid bins")
axes[1].set_xlabel("fraction")
plt.tight_layout()
plt.show()"""),
    code("""mechanisms = list(diversity["mechanism_counts"])
cooccurrence = pd.DataFrame(0, index=mechanisms, columns=mechanisms, dtype=int)
for name, count in diversity["cooccurrence"].items():
    left, right = name.split("+", 1)
    cooccurrence.loc[left, right] = int(count)
    cooccurrence.loc[right, left] = int(count)
for mechanism, count in diversity["mechanism_counts"].items():
    cooccurrence.loc[mechanism, mechanism] = int(count)

fig, ax = plt.subplots(figsize=(7.5, 6))
image = ax.imshow(cooccurrence.to_numpy(), cmap="Purples")
ax.set_xticks(range(len(mechanisms)), mechanisms, rotation=35)
ax.set_yticks(range(len(mechanisms)), mechanisms)
ax.set_title("Mechanism co-occurrence by valid bin")
for row in range(cooccurrence.shape[0]):
    for column in range(cooccurrence.shape[1]):
        ax.text(column, row, int(cooccurrence.iat[row, column]), ha="center", va="center")
fig.colorbar(image, ax=ax, label="bins")
fig.tight_layout()
plt.show()

cooccurrence"""),
    md("""## 6. Second pass: revisit and explain

Return to the same timestamp and raw measurement you chose at the start.

1. What did the frozen PCA status say?
2. What changed after the bulk refit? Cite `k`, threshold, or a coefficient/scale result.
3. What did the archetype mixture residual and weights add?
4. What did the sidecar diversity report add, and which claim belongs only to the sidecar?
5. What remains uncertain, and what would you check next?

You are complete when the explanation includes a local timestamp, a raw measurement with units,
and one fact about how a score or mixture was calculated. An outside result is geometric evidence;
it does not prove a named mechanism or root cause."""),
]

notebook = nbf.v4.new_notebook(
    cells=cells,
    metadata={
        "kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
        "language_info": {"name": "python"},
    },
)
output = Path(__file__).with_name("module5_explorer.ipynb")
nbf.write(notebook, output)
print(f"wrote {output}")
