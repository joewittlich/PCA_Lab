"""Regenerates notebooks/sre_pca_starter.ipynb (kept as code so diffs stay readable)."""

from pathlib import Path

import nbformat as nbf

md, code = nbf.v4.new_markdown_cell, nbf.v4.new_code_cell
cells = [
    md("""# SRE PCA starter notebook

Use PCA to ask whether related service measurements still move together as they did during training.
Use request success and request time to check what users experience.

**Lesson link:** [Module 1 HTML lesson 1](../docs/modules/01-one-service/lesson-1-single-faults.html)
and [Module 1 Markdown lesson 1](../docs/modules/01-one-service/lesson-1-single-faults.md).

**Learner question:** What changed in the service readings, and what evidence supports an explanation?
Keep a UTC run ID, a local timestamp, one raw measurement, and its units while you score the run.

The notebook aligns and cleans the measurements, optionally removes seasonality, then selects the
baseline and fits the feature scales and principal components on that baseline. Read
[PCA for a new SRE](../docs/modules/01-one-service/en-US/pca-method.md) for the history and a calculation you can do by hand.
Use [Report anatomy](../docs/reports/report-anatomy.md) to map each plot and data file.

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
`MINUTES` is the lookback from the moment this cell runs when `RUN_ID` is empty.
Set `RUN_ID` to `"latest"` or a manifest id to recompute that recorded window, with the same
two-minute pad `sre-pca --run` uses. `FEATURES` is `"app"`, `"dependencies"`, or `"both"`.
It applies only when `RUN_ID` is set. An empty `RUN_ID` stays on the original 11 descriptors."""),
    code("""import os
SOURCE = os.getenv("SRE_PCA_SOURCE", "auto")
PROM_URL = prom.PROM_URL        # http://localhost:9090 unless $PROM_URL is set
MINUTES = 45
RUN_ID = ""                     # "" = last MINUTES. "latest" or a run id reopens reports/runs/<id>.json
FEATURES = "app"                # "app", "dependencies", or "both". Used only when RUN_ID is set
RUNS_DIR = "reports/runs"
PAD_MINUTES = 2.0               # same pad as sre-pca --run
STEP = "15s"
BASELINE_MINUTES = None         # None = manifest baseline, else the first fault, else the first fraction
VAR_TARGET = 0.90               # keep PCs until 90% of baseline variance is explained
DESEASON = None                 # None | "stl" | "profile"
DROP = []                       # descriptors to leave out, e.g. ["app_rss_mb", "node_mem_used_frac"] (slow-drifting levels)
PERIOD = 20                     # samples per cycle (k6 wave 300 s / 15 s step = 20; a real day at 15 s = 5760)"""),
    md("""## 2. Pull metrics from Prometheus
Each descriptor is one PromQL expression (see `prom.DEFAULT_QUERIES`) evaluated with `query_range`,
so all series come back on the **same timestamps** - that's the alignment step.
Fault flags come from the demo app's `demo_fault_active{type=...}` gauge, so we know when faults were injected."""),
    code("""plans = core.notebook_query_plan(
    RUN_ID, FEATURES, minutes=MINUTES, runs_dir=RUNS_DIR, pad_minutes=PAD_MINUTES,
)
loaded = {}
for plan in plans:
    raw_i, faults_i, used_i = core.load_metrics(
        SOURCE, plan["minutes"], STEP, PROM_URL,
        start=plan["start"], end=plan["end"], queries=plan["queries"],
    )
    loaded[plan["features"]] = {"plan": plan, "raw": raw_i, "faults": faults_i, "used": used_i}
    run_id = (plan["manifest"] or {}).get("run_id")
    print(f"{plan['features']:14} source={used_i} shape={tuple(raw_i.shape)} run_id={run_id}")

primary = "app" if "app" in loaded else next(iter(loaded))
raw, faults, used = loaded[primary]["raw"], loaded[primary]["faults"], loaded[primary]["used"]
print(f"\\nprimary fit: {primary}; source used: {used}; raw shape {raw.shape}")
raw.tail()"""),
    md("""## 3. Align and clean the measurements

If you enable seasonality removal here, the estimate uses the full window. Use it to explore a completed
run. To evaluate an online detector, use preprocessing that only depends on observations available at the time.

**First pass.** After drawing the plot below, write down the printed source and one local time window.
Record one reading with its units and describe what changed. If you removed seasonality, the plot shows
adjusted values. Look up the original reading in `raw` at the same time. Write an initial explanation
or a question. You can start with “I don’t know yet.” Keep this data in the notebook while you score it.
Use [the report anatomy](../docs/reports/report-anatomy.md) if you need help choosing the artifact for
the observation."""),
    code("""frames = {}
for name, item in loaded.items():
    frame = core.preprocess(item["raw"].drop(columns=DROP, errors="ignore"))
    flags = item["faults"].reindex(frame.index).fillna(0).astype(int)
    if DESEASON:
        frame = core.remove_seasonality(frame, PERIOD, DESEASON)
    frames[name] = {"df": frame, "faults": flags, "plan": item["plan"]}
df = frames[primary]["df"]
faults = frames[primary]["faults"]
print(primary, df.shape)
plots.raw_metrics(df, faults);"""),
    md("""## 4. Pick the baseline ("known normal") window and standardize
z = (x - mu) / sigma, using **baseline** mean/std only. sigma is floored so near-constant metrics
(error ratio ~ 0) don't turn tiny noise into huge z-scores."""),
    code("""fits = {}
for name, item in frames.items():
    plan = item["plan"]
    base_i = core.choose_baseline(
        item["df"], item["faults"], BASELINE_MINUTES,
        baseline_start=plan["baseline_start"], baseline_end=plan["baseline_end"],
    )
    model_i = core.fit_pca(item["df"][base_i], var_target=VAR_TARGET)
    fits[name] = {
        "df": item["df"], "faults": item["faults"], "base": base_i, "model": model_i,
        "chapters": plan["chapters"], "run_end": plan["run_end"], "run_id": (plan["manifest"] or {}).get("run_id"),
    }
    print(
        f"{name}: baseline_rule={base_i.attrs['baseline_rule']} "
        f"rows={int(base_i.sum())} of {len(item['df'])} k={model_i.k}"
    )
base = fits[primary]["base"]
model = fits[primary]["model"]
start = df.index[base][0].to_pydatetime().astimezone()
end = df.index[base][-1].to_pydatetime().astimezone()
print(f"primary {primary}: {start:%Y-%m-%d %H:%M:%S} -> {end:%Y-%m-%d %H:%M:%S}")
pd.DataFrame({"mu": model.mu, "sigma": model.sigma}).round(4)"""),
    md("""## 5. Read the scree plot and loadings

Each bar shows the share of standardized baseline variance along one component. The loadings are
the weights on the standardized features. Compare the weights for request rate and CPU on PC1.
If both point in the same direction, the component can describe how the two rise and fall together."""),
    code("""plots.scree(model)
plt.show()
print(f"kept k={model.k} PCs, cumulative explained = {model.explained[:model.k].sum():.1%}")
model.loadings().round(2)"""),
    md("""### Dependency loadings on a recorded run

Set `RUN_ID` to the scenario's run id and `FEATURES` to `"both"`, then run the cells again.
This prints each chapter's flagged-sample counts and the loadings of the dependency series next to
`inflight`. Sections 6 to 8 stay on the app fit when both fits were run. An empty `RUN_ID` skips it."""),
    code("""COMPARE = [
    "inflight", "db_query_p95", "db_lock_wait", "db_pool_used_frac", "external_lat_p95", "external_error_ratio",
]
if "dependencies" not in fits:
    print("Set RUN_ID and FEATURES = 'both' to compare the dependency series on one manifest window.")
else:
    tables = []
    for name, fit in fits.items():
        print(
            f"\\n{name} run_id={fit['run_id']} baseline_rule={fit['base'].attrs['baseline_rule']} k={fit['model'].k}"
        )
        scored = core.score(fit["model"], fit["df"])
        fit["scores"] = scored
        for chapter in core.chapter_report(scored, fit["chapters"]):
            counts = ", ".join(
                f"{item['name']} {item['flagged_samples']}" for item in chapter["contributors"]
            ) or "-"
            flagged = chapter["flagged_frac"]
            flagged_text = "n/a" if flagged is None else f"{flagged:.0%}"
            print(f"  {chapter['name']}: samples={chapter['samples']} flagged={flagged_text} {counts}")
        loadings = fit["model"].loadings()
        keep = [column for column in COMPARE if column in loadings.index]
        part = loadings.loc[keep].copy()
        part.columns = [f"{name} {column}" for column in part.columns]
        tables.append(part)
    pd.concat(tables, axis=1).round(2)"""),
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
fits[primary]["scores"] = scores
plots.recon_timeline(scores, model.threshold, faults)
plt.show()
core.evaluate(scores, faults, base, run_end=fits[primary]["run_end"])"""),
    code("""# Which descriptor drove each flagged sample?
scores.loc[scores.anomaly, "top_contributor"].value_counts()"""),
    md("""## 8. Return to your observation and try the inverse transform

**Second pass.** Use the same source, local time window, and metric you noted in step 3. Compare the scored
rows in that window with the earlier plot and your original reading. Revise your explanation. Name the raw reading that supports
    it, what the score adds, and what you still need to check about users.

    Use [the Module 1 HTML lesson](../docs/modules/01-one-service/lesson-1-single-faults.html) and
    [Report anatomy](../docs/reports/report-anatomy.md) to return to the run and explain what remains uncertain.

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
