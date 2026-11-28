# Module 1: one service

Both lessons run on the same demo service, the same 11 descriptors, the same Grafana dashboard, and `analyze --run latest`. Lesson 1 uses the default scenario. Lesson 2 uses `--profile long`. Later modules add a new profile and leave these two alone.

Machine setup, ports, and how a manifest selects the analysis window stay in the repository README.

Read [PCA for a new SRE](en-US/pca-method.md) before the live run or alongside its reports. Use its worked example to explain what the model measures and its report guide to choose a follow-up check.

- [Math practice for PCA](en-US/pca-math.md) starts with averages and a graph and walks through a score with a calculator.
- [From a PCA experiment to an on-call tool](en-US/pca-mlops.md) connects the lessons to model testing, release, and monitoring.

| Lesson | Time | Command | What you practice |
|---|---|---|---|
| [1. Single faults](lesson-1-single-faults.md) | about 40 minutes | `scenario` | One labeled fault at a time, then a report on that recorded window |
| [2. Combined faults](lesson-2-combined.md) | 3 hours of scenario, 3.5 hours of load | `scenario --profile long` | The same three faults, then retries, a downstream timeout, and a leak that stays |

The browser pages in `docs/first-on-call/` are the no-Docker reading of this same method. They are not a third lesson in this module.

You are done with the module when:

- Lesson 1's report uses the manifest window, and each of latency, CPU, and errors is flagged for most of its samples. The training row is the loaded stretch before the first fault.
- Lesson 2's `baseline_rule` is `manifest`, and every fault chapter is flagged. You can say when `top_contributor` is the metric you injected, and when it is the other half of a pair the baseline learned. The chapter table separates the quiet gaps from the unlabeled leak tail. The single held-out number mixes those stretches.
