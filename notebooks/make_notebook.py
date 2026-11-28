"""Regenerates notebooks/sre_pca_starter.ipynb (kept as code so diffs stay readable)."""

from pathlib import Path

import nbformat as nbf

md, code = nbf.v4.new_markdown_cell, nbf.v4.new_code_cell
cells = [
    md("""# SRE PCA starter notebook

Use PCA to ask whether related service measurements still move together as they did during training.
Use request success and request time to check what users experience.

The notebook aligns and cleans the measurements, optionally removes seasonality, then selects the
baseline and fits the feature scales and principal components on that baseline. Read
[PCA for a new SRE](../docs/modules/01-one-service/en-US/pca-method.md) for the history and a calculation you can do by hand.

If Prometheus isn't reachable (stack not running), it falls back to **synthetic data** so every cell still runs.
The reusable logic lives in `src/sre_pca/` - this notebook shows the math step by step."""),
    code("""import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

from sre_pca import core, plots, prom

pd.set_option("display.width", 140)
%matplotlib inline"""),
    md("""## 1. Settings
`SOURCE`: `"auto"` (Prometheus if reachable, else synthetic), `"prometheus"`, or `"synthetic"`.
`MINUTES` controls how far back the notebook queries from the moment this cell runs. Set it so
the query still covers the scenario. To use the recorded time window in `reports/runs/<id>.json`,
run `sre-pca --run <id>` from the terminal."""),
    code("""import os
SOURCE = os.getenv("SRE_PCA_SOURCE", "auto")
PROM_URL = prom.PROM_URL        # http://localhost:9090 unless $PROM_URL is set
MINUTES = 45
STEP = "15s"
BASELINE_MINUTES = None         # None = everything before the first injected fault
VAR_TARGET = 0.90               # keep PCs until 90% of baseline variance is explained
DESEASON = None                 # None | "stl" | "profile"
DROP = []                       # descriptors to leave out, e.g. ["app_rss_mb", "node_mem_used_frac"] (slow-drifting levels)
PERIOD = 20                     # samples per cycle (k6 wave 300 s / 15 s step = 20; a real day at 15 s = 5760)"""),
    md("""## 2. Pull metrics from Prometheus
Each descriptor is one PromQL expression (see `prom.DEFAULT_QUERIES`) evaluated with `query_range`,
so all series come back on the **same timestamps** - that's the alignment step.
Fault flags come from the demo app's `demo_fault_active{type=...}` gauge, so we know when faults were injected."""),
    code("""for name, q in prom.DEFAULT_QUERIES.items():
    print(f"{name:20s} {q}")

raw, faults, used = core.load_metrics(SOURCE, MINUTES, STEP, PROM_URL)
print(f"\\nsource used: {used}; raw shape {raw.shape}")
raw.tail()"""),
    md("""## 3. Align and clean the measurements

If you enable seasonality removal here, the estimate uses the full window. Use it to explore a completed
run. To evaluate an online detector, use preprocessing that only depends on observations available at the time.

**First pass.** After drawing the plot below, write down the printed source and one UTC time window.
Record one reading with its units and describe what changed. If you removed seasonality, the plot shows
adjusted values. Look up the original reading in `raw` at the same time. Write an initial explanation
or a question. You can start with “I don’t know yet.” Keep this data in the notebook while you score it."""),
    code("""df = core.preprocess(raw.drop(columns=DROP, errors="ignore"))  # drop sparse cols, fill short gaps, drop NaN rows
faults = faults.reindex(df.index).fillna(0).astype(int)
if DESEASON:
    df = core.remove_seasonality(df, PERIOD, DESEASON)
print(df.shape)
plots.raw_metrics(df, faults);"""),
    md("""## 4. Pick the baseline ("known normal") window and standardize
z = (x - mu) / sigma, using **baseline** mean/std only. sigma is floored so near-constant metrics
(error ratio ~ 0) don't turn tiny noise into huge z-scores."""),
    code("""base = core.choose_baseline(df, faults, BASELINE_MINUTES)
print(f"baseline rows: {base.sum()} of {len(df)}  ({df.index[base][0]} -> {df.index[base][-1]} UTC)")

model = core.fit_pca(df[base], var_target=VAR_TARGET)
pd.DataFrame({"mu": model.mu, "sigma": model.sigma}).round(4)"""),
    md("""## 5. Read the scree plot and loadings

Each bar shows the share of standardized baseline variance along one component. The loadings are
the weights on the standardized features. Compare the weights for request rate and CPU on PC1.
If both point in the same direction, the component can describe how the two rise and fall together."""),
    code("""plots.scree(model)
plt.show()
print(f"kept k={model.k} PCs, cumulative explained = {model.explained[:model.k].sum():.1%}")
model.loadings().round(2)"""),
    md("## 6. PC1 vs PC2 scatter (baseline vs other normal vs injected faults)"),
    code("""plots.pc_scatter(model, df, base, faults)
plt.show()"""),
    md("""## 7. Reconstruction error over time

For a standardized row `z`, compute its component scores `t = z W`. Reconstruct the standardized row
as `z_hat = t W^T`. Square the differences between `z` and `z_hat` and add them. This is squared prediction
error (SPE). It measures distance from the kept space.

The threshold is the 99th percentile of baseline error. Shading shows the injected faults.
Read the score plot before opening help. What did the score do in the window you recorded?
Use the [method guide](../docs/modules/01-one-service/en-US/pca-method.md#find-the-explanation-you-need)
if you want help with the score or the raw measurements."""),
    code("""scores = core.score(model, df)
plots.recon_timeline(scores, model.threshold, faults)
plt.show()
core.evaluate(scores, faults, base)"""),
    code("""# Which descriptor drove each flagged sample?
scores.loc[scores.anomaly, "top_contributor"].value_counts()"""),
    md("""## 8. Return to your observation and try the inverse transform

**Second pass.** Use the same source, UTC window, and metric you noted in step 3. Compare the scored
rows in that window with the earlier plot and your original reading. Revise your explanation. Name the raw reading that supports
it, what the score adds, and what you still need to check about users.

Pick component coordinates `t` and reconstruct the measurements in their original units.
The cell below stores these coordinates in `z_point`.

$$\\hat{x} = \\mu + \\sigma \\odot (t\\,W^\\top)$$

The lab sets coordinates you leave out to zero. This returns a point in the kept space. Far from
training data, the linear model can give impossible values, such as negative request time."""),
    code("""z_point = np.array([3.0, -2.0])[: model.k]     # change me

W = model.W                                     # (n_descriptors, k)
x_manual = model.mu.to_numpy() + model.sigma.to_numpy() * (np.pad(z_point, (0, model.k - len(z_point))) @ W.T)
x_lib = core.inverse_from_pcs(model, z_point)
assert np.allclose(x_manual, x_lib)

pd.DataFrame({"baseline_mean": model.mu, "back_calculated": x_lib,
              "change_in_sigmas": (x_lib - model.mu) / model.sigma}).round(4)"""),
    code("""# Sanity check: project the back-calculated row forward again -> should land on z_point
model.transform(x_lib.to_frame().T).round(6)"""),
    md("""## 9. Next steps
- Use [Math practice for PCA](../docs/modules/01-one-service/en-US/pca-math.md) to check a two-feature score by hand.
- See [From a PCA experiment to an on-call tool](../docs/modules/01-one-service/en-US/pca-mlops.md) to plan repeatable checks.
- Run the scripted scenario longer, or change fault sizes (`uv run sre-fault latency 120`) to see detection limits.
- Try `DESEASON = "stl"` with a longer run.
- Compare with `sklearn.ensemble.IsolationForest` on the same standardized matrix.
- Export the live score to Prometheus: `uv run sre-pca-exporter` (see README *Next steps*)."""),
]
nb = nbf.v4.new_notebook(cells=cells, metadata={
    "kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
    "language_info": {"name": "python"},
})
out = Path(__file__).with_name("sre_pca_starter.ipynb")
nbf.write(nb, out)
print(f"wrote {out}")
