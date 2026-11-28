# Module 1: one service

Both lessons run on the same demo service, the same 11 descriptors, the same Grafana dashboard, and `analyze --run latest`. Lesson 1 uses the default scenario. Lesson 2 uses `--profile long`. Later modules add a new profile and leave these two alone.

Machine setup, ports, and how a manifest selects the analysis window stay in the repository README.

| Lesson | Time | Command | What you practice |
|---|---|---|---|
| [1. Single faults](lesson-1-single-faults.md) | about 40 minutes | `scenario` | One labeled fault at a time, then a report on that recorded window |
| [2. Combined faults](lesson-2-combined.md) | 3 hours of scenario, 3.5 hours of load | `scenario --profile long` | The same three faults, then retries, a downstream timeout, and a leak that stays |

## Follow one result from Grafana to the report and back

1. **Run the single faults lab.** Watch a healthy stretch and one change in Grafana. Record a time and what changed.
2. **Read the report.** Find the same time on the reconstruction error plot and in the raw measurements. Write a first explanation and a question. For example, why did the score stay high after the fault label cleared?
3. **Read for your question.** Use [PCA for a new SRE](en-US/pca-method.md#find-the-explanation-you-need). Use [Math practice for PCA](en-US/pca-math.md) if you want to calculate the score with two measurements first.
4. **Return to the same result.** Revise your explanation. Use a timestamp, a measurement, and one fact about how the score was calculated. Say what you would still check.

Use the combined faults lab to repeat this with a quiet gap and a fault chapter. Check the baseline rule and the chapter times. Explain why a change in the flag count might change your view of the detector or the service.

If you are working without Docker, follow the same steps with the [recorded on-call exercise](../../first-on-call/en-US/index.html). After you can explain a result, use [From a PCA experiment to an on-call tool](en-US/pca-mlops.md) to decide which checks a team could automate.
