# Module 1: one service

Both lessons run on the same demo service, the same 11 descriptors, the same Grafana dashboard, and `analyze --run latest`. Lesson 1 uses the default scenario. Lesson 2 uses `--profile long`. Later modules add a new profile and leave these two alone.

Machine setup, ports, and how a manifest selects the analysis window stay in the repository README.

| Lesson | Time | Command | What you practice |
|---|---|---|---|
| [1. Single faults](lesson-1-single-faults.md) | about 40 minutes | `scenario` | One labeled fault at a time, then a report on that recorded window |
| [2. Combined faults](lesson-2-combined.md) | 3 hours of scenario, 3.5 hours of load | `scenario --profile long` | The same three faults, then retries, a downstream timeout, and a leak that stays |

## Follow one result from Grafana to the report and back

1. **First pass: observe and ask.** Run the single faults lab. Record the run ID, local time window, and a raw measurement with units. Find the same window in the score plot and write an initial explanation or question. You can start with “I don’t know yet.”
2. **Choose help when you need it.** Follow your question into [PCA for a new SRE](en-US/pca-method.md#find-the-explanation-you-need). Use [Math practice for PCA](en-US/pca-math.md) if you want to calculate a two-measurement score.
3. **Second pass: revisit and explain.** Return to the original run, time window, and measurement. Revise your explanation. Say which evidence supports it, what the score adds, and what you would still check.

Use the combined faults lab to repeat this with a quiet gap and a fault chapter. Check the baseline rule and the chapter times. Explain why a change in the flag count might change your view of the detector or the service.

If you are working without Docker, follow the same steps with the [recorded on-call exercise](../../first-on-call/en-US/index.html). After you can explain a result, use [From a PCA experiment to an on-call tool](en-US/pca-mlops.md) to decide which checks a team could automate.
