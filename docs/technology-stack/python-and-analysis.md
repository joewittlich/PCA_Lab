# Python and analysis

Python retrieves data, preprocesses it, fits PCA, creates plots, writes reports, and runs the interactive notebook.

## Python environment

The project requires Python 3.10–3.13 in [pyproject.toml](../../pyproject.toml). The bootstrap scripts install Python 3.12.

### uv

uv downloads or selects a Python runtime, creates or updates `.venv`, installs dependencies, and runs project commands.

Bootstrap runs `uv python install 3.12` and `uv sync`.

### `.venv` fallback

[requirements.txt](../../requirements.txt) provides a pip-based path.

It creates a virtual environment and installs this repository in editable mode:

```text
-e .
```

Editable installation makes commands such as `sre-pca` and `sre-fault` available while reading source from `src/`.

## Main dependencies

| Package | Role |
|---|---|
| NumPy | Arrays and PCA matrix operations |
| pandas | Time-indexed tables and alignment |
| scikit-learn | PCA implementation |
| statsmodels | Optional STL seasonality removal |
| matplotlib | Plot generation |
| requests | Prometheus HTTP queries |
| prometheus-client | Demo-app metrics |
| JupyterLab | Interactive notebook |
| pytest | Offline and live tests |

## Package layout

The source package is [src/sre_pca](../../src/sre_pca).

| Module | Role |
|---|---|
| `core.py` | Baseline, preprocessing, PCA, reconstruction, and evaluation |
| `prom.py` | PromQL feature sets |
| `cli.py` | End-to-end analysis command |
| `runs.py` | Run IDs and replay windows |
| `scenario.py` | Timed fault and regime profiles |
| `synthetic.py` | Offline generated data |
| `plots.py` | Matplotlib views |
| `exporter.py` | Optional live score exporter |
| `benchmark.py` | PCA versus per-metric bounds |
| `chaos_judge.py` | Morning chaos result comparison |

## Pulling Prometheus data

[prom.py](../../src/sre_pca/prom.py) sends a range query for each descriptor.

The response becomes a pandas Series. Pandas aligns the series on one UTC DatetimeIndex.

Fault gauges are fetched separately and become 0/1 fault columns.

## Cleaning and alignment

[core.py](../../src/sre_pca/core.py):

- Sorts rows by timestamp.
- Replaces infinities with missing values.
- Drops descriptors below 80% coverage.
- Forward-fills short gaps.
- Back-fills short gaps.
- Removes leading and trailing missing rows.

This protects the fit from small collection gaps. It does not prove missing telemetry is healthy or that the latest reading is new.

## Baseline selection

The baseline can come from:

- A manifest's load and first-fault time
- Named run chapters
- A fixed first-N-minutes setting
- The period before the first injected fault
- The first fraction of a synthetic or fallback window

The selected baseline is used to calculate means and scales. Fault rows are not used for a normal PCA fit.

## Standardization

For each feature:

```text
z = (x - mean) / standard deviation
```

This puts seconds, fractions, cores, and bytes on comparable standardized scales.

A standard-deviation floor prevents an almost constant metric from becoming extremely sensitive to small changes.

## PCA

scikit-learn PCA finds orthogonal directions of maximum remaining baseline variance.

The lab:

- Keeps enough components to explain 90% of baseline variance by default.
- Allows `--k` to select a component count.
- Projects each row into that kept space.
- Reconstructs the row.
- Adds squared standardized residuals.

## Reconstruction error

The score is:

```text
reconstruction error = sum((original standardized row - reconstructed standardized row)^2)
```

The default threshold is the 99th percentile of baseline reconstruction error.

The value has no request, CPU, or memory unit. It represents standardized squared distance.

Use [PCA for a new SRE](../modules/01-one-service/en-US/pca-method.md) for a more visual explanation.

## Seasonality

statsmodels STL can remove a repeating component.

Profile subtraction is a simpler mean-by-cycle-position method.

The period is measured in samples:

- 300-second k6 wave at 15-second steps: 20
- 1-day period at 15-second steps: 5760

Seasonality removal uses the complete analysis window. It is useful for a finished-run comparison, but it can use observations later than the time being scored.

## CLI reports

[cli.py](../../src/sre_pca/cli.py) creates:

- `pca_scree_scatter.png`
- `recon_error.png`
- `raw_metrics.png`
- `scores.csv`
- `summary.json`

The summary records source, run ID, query bounds, baseline rule, component count, threshold, fault intervals, features, and chapters.

Use [Report anatomy](../reports/report-anatomy.md) for interpretation.

## Notebook

[notebooks/sre_pca_starter.ipynb](../../notebooks/sre_pca_starter.ipynb) is generated from [make_notebook.py](../../notebooks/make_notebook.py).

The notebook makes the calculation steps visible:

- Pull
- Align
- Clean
- Baseline
- Standardize
- Fit
- Transform
- Reconstruct
- Inverse-transform
