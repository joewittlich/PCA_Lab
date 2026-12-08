# PCA for a new SRE

**Type:** Learner method guide
**Where it helps:** Live report, recorded report, or notebook
**Related lesson:** [Module 1](../README.md)

## What is PCA?

**Principal component analysis (PCA)** finds new axes for a set of measurements. Picture a scatterplot of CPU use and request rate. If the points form a long band, the first new axis points along that band. It points in the direction in which the readings spread out the most. That axis is the **first principal component**. Each next component points at a right angle to the earlier ones and captures as much of the remaining spread as it can.

Each reading gets a coordinate along each new axis. If a few axes capture most of the spread, their coordinates can summarize many measurements. In this lab, we use the kept axes to reconstruct each reading. The squared distance between the reading and its reconstruction is the lab's anomaly score. A large error means the reading fits the learned pattern poorly. Check request success and latency to find out how users were affected.

## How to use this guide

Start with a question from your own run or from the recorded exercise. Keep the report open. Allow about 15 minutes for the worked example and discussion. You can work alone or with a partner.

### Find the explanation you need

| What you see | Read next | Check when you return to the same time |
|---|---|---|
| Traffic is high and the score is low. | [Projection by hand](pca-math.md#4-find-the-closest-point-and-calculate-the-error) | Check whether related measurements still move together. Check request success, latency, and capacity. |
| A score crosses the threshold or one metric appears as the top contributor. | [How the lab gets a score](#how-the-lab-gets-a-score) | Compare the contributing feature with the raw readings and the training window. |
| The fault label clears while the score stays high. | [Use the artifacts from this lab](#use-the-artifacts-from-this-lab) | Check the metric lookback and look for a later return to the earlier levels. |

When you return to the report, explain what changed in your first interpretation and why. Use one raw measurement as evidence. For more practice, work through [Math practice for PCA](pca-math.md). To plan checks you can repeat, use [From a PCA experiment to an on-call tool](pca-mlops.md).

## Start with a service question

Traffic rises. CPU use rises with it. Should the person on call investigate? First check whether requests succeed and finish within the service's objective. Then ask whether CPU is unusually high **for this amount of traffic**. The first question is about user impact. The second is about how two measurements move together.

| Question | Tool to start with |
|---|---|
| Can people complete the task on time? | A service level indicator (SLI), such as the fraction of requests that succeed within the time limit. A service level objective (SLO) sets the target for that indicator. |
| Is one resource close to a known limit? | A limit or a simple metric rule. For example, look at remaining capacity during high traffic. |
| Have several measurements stopped moving together as they usually do? | PCA reconstruction error can give you a signal to investigate. Start with a healthy baseline and related measurements. |
| What caused the change? | Compare raw metrics, logs, traces, recent changes, and the dependency state. Use the model to choose where to look. |

Try a simple rule first when it answers the question. Add PCA when a measurement is ordinary by itself but unusual in combination with others. Compare both approaches on the same healthy and incident periods. Track missed incidents, false alerts, and time to detection. For service symptoms and alert design, see [Monitoring Distributed Systems in the Google SRE book](https://sre.google/sre-book/monitoring-distributed-systems/).

## Where PCA came from

In 1901, Karl Pearson described how to fit a line or plane to a set of points by minimizing their squared perpendicular distances. In 1933, Harold Hotelling developed the principal components formulation for several statistical variables. The two views meet in a practical idea. A few directions can preserve much of the variation in a set of measurements. The distance left over tells you how well those directions describe a point. [Pearson's paper](https://zenodo.org/records/1430636) · [Hotelling's paper](https://doi.org/10.1037/h0071325)

Module 1 applies this idea to a service. Each row is one time sample. Each column is a measurement, also called a feature or a descriptor in the lab. A row can contain request rate, CPU use, and several measures of request time. The lab fits the directions on a baseline period and uses the remaining distance as an anomaly score. [scikit-learn PCA reference](https://scikit-learn.org/stable/modules/generated/sklearn.decomposition.PCA.html)

## How the lab gets a score

1. **Align and clean the measurements.** The Prometheus queries use one time grid. The lab drops features with low data coverage, fills short gaps, and removes rows with values still missing. Inspect the raw measurements and check which columns survived. A filled gap can hide a collection problem.
2. **Choose and scale the baseline.** Check the period in which the service was healthy and receiving traffic typical of the experiment. For each feature, subtract its training mean and divide by its training scale. The lab uses the training standard deviation with a lower limit. This puts metrics with different units on a common scale and limits the effect of tiny changes in an almost constant feature.
3. **Learn directions and keep some of them.** The first principal component is the direction with the most baseline variation. The next is at a right angle to the first and captures the most remaining variation. The weights on the measurements are called loadings. The coordinates of a row along the directions are its component scores. By default the lab aims to keep enough components to explain 90% of the baseline variance, subject to the number of available directions. With two or more usable features it leaves at least one direction for reconstruction error. More components can absorb changes you might want to detect. Fewer can flag patterns that occur during healthy operation.
4. **Project and reconstruct.** Project each row onto the kept directions to get its component scores. Combine those directions with the scores to obtain a reconstructed row. Subtract the reconstruction from the standardized row. The differences are its residuals. Square and add them to get reconstruction error, also called squared prediction error (SPE).
5. **Compare with a training threshold.** The default threshold is the 99th percentile of training reconstruction errors. A row is flagged when its error is greater than the threshold. This percentile describes the training data. Measure the flag rate on separate healthy data before deciding how to use the score. The top contributor is the feature with the largest squared residual. Verify its raw measurement and ask what else could explain it.

The reconstruction score needs at least two usable features. If cleaning leaves only one, the lab
stops instead of reporting a zero error for every row. Check the missing measurements or choose a
feature set with enough data, then revisit the same run.

### Read the formulas

Use row vectors. The training mean is `mu` and the training scale is `sigma`. The columns of `W` are the kept directions, each of length one and at right angles to one another. The superscript T means transpose.

| Expression | Meaning |
|---|---|
| `z = (x - mu) / sigma` | Convert the original measurement row `x` to standardized coordinates. Apply this to each feature. |
| `t = z W` | Compute the component scores. Each coordinate is the dot product of the standardized row with a kept direction. |
| `z_hat = t W^T` | Reconstruct the row in standardized coordinates. |
| `SPE = sum((z - z_hat)^2)` | Add the squared residuals over all features. This is the squared distance to the kept space. It has no latency or CPU units. |
| `x_hat = mu + sigma * z_hat` | Convert the reconstruction back to the original units. Multiplication by `sigma` is per feature. |

For a mathematical connection, the columns of `W` are directions of the baseline covariance matrix after scaling. The variance along each direction is its eigenvalue. The scree plot shows each component's eigenvalue as a fraction of total variance. This fraction describes training variation. A direction with a small variance can still capture a sign of a fault.

### Work through two measurements

Suppose the baseline shows standardized request rate and CPU usually moving together. Keep the direction `(1, 1) / sqrt(2)`. This is a small example in standardized units.

| Sample | Standardized row | Component score | Reconstructed row | Residual | SPE |
|---|---|---:|---|---|---:|
| A | `(2, 2)` | `2 sqrt(2)` | `(2, 2)` | `(0, 0)` | 0 |
| B | `(2, 0)` | `sqrt(2)` | `(1, 1)` | `(1, -1)` | 2 |

**Try it.** Calculate the SPE for `(0, 2)`. Then imagine `(6, 6)`, above all training measurements. Which row could have a large component score and a small reconstruction error? Name one user-facing check you would make in either case.

<details>
<summary>Check your reasoning</summary>

`(0, 2)` projects to `(1, 1)`. Its squared residuals are one and one, so SPE is 2. The row `(6, 6)` lies on the learned line. Its component score is `6 sqrt(2)` and its SPE is zero. Check successful task completions or request time under the new traffic. Check remaining capacity if high demand continues. In this symmetric example both features contribute equally to the error for `(0, 2)`. The largest contribution can be a tie.

</details>

## Use the artifacts from this lab

| Artifact | What to read | Question to ask |
|---|---|---|
| `reports/runs/<run_id>.json` and `summary.json` | Load and scenario times, query bounds, actual training bounds and `baseline_rule`. Confirm `source` is `prometheus` for a live run. | Did the model train on loaded, healthy traffic? Did the baseline selection fall back? |
| `pca_scree_scatter.png` and terminal loadings | How much variation each component keeps, and how measurements contribute to the plotted axes. The scatter shows the first two kept directions when both exist. | Does a direction reflect rising load, or another pattern? Is the scatter hiding a change in an unplotted direction? |
| `recon_error.png` and `scores.csv` | The first crossing, its time, and `top_contributor`. | Did the score rise before, during, or after the labeled fault? |
| `raw_metrics.png` and Grafana | The underlying measurements near that time. Review the Prometheus query and its units when needed. | Did request failures or delay affect users? What other evidence would explain the residual? |
| `summary.json` detection and chapter tables | Sample counts, flagged fractions, chapter times, and the first flag when available. | How many distinct incidents did this represent? Is a quiet gap different from an unlabeled period of lingering impact? |

Prometheus rate expressions in the lab use a one-minute window. A point after a fault label clears can still include requests from the fault. The current evaluator excludes the next four samples from the held-out normal count. At the default 15-second query step this covers about one minute. Inspect both the raw metrics and the time since the label cleared before calling recovery. [Prometheus rate documentation](https://prometheus.io/docs/prometheus/latest/querying/functions/#rate)

Compare candidates on the same chronological training, healthy evaluation, and incident windows. The lab's optional seasonality methods use the full analysis window, and cleanup can fill a gap from a later value. Treat those runs as retrospective. For a test of what an online detector could have seen, fit any learned preprocessing on training data and use only data available at each scoring time. Recheck performance after changes in traffic, instrumentation, or deployment. [scikit-learn guidance on data leakage](https://scikit-learn.org/stable/common_pitfalls.html#data-leakage)

## Practice an on-call decision

Work with a partner or answer both roles by yourself. The first responder reads one plot and one raw metric. The other person asks what changed for users and what evidence is missing. Give a three-sentence handoff with an observation, an uncertainty, and a named next check. Then say what finding would make you call for help.

1. Run the [single faults lesson](../lesson-1-single-faults.md) to connect the model to a known change in the service.
2. Run the [combined faults lesson](../lesson-2-combined.md) to compare delay, retries, and memory use across chapters.
3. Work through the [starter notebook](../../../../notebooks/sre_pca_starter.ipynb) to inspect the scaling, loadings, projection, and inverse transform.
4. Open the [offline Module 0 lesson](../../00-first-on-call/en-US/index.html) for a recorded handoff and three short prediction cases. For the fixed-input comparison between PCA and simple bounds, run `uv run python -m sre_pca.benchmark` from the repository root.
