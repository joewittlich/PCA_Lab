# Bug sweep fix plan

1. **Module 5 faults:** Make explicit faults and entropy operate together, with defined precedence and reproducible draws. Preserve entropy-only behavior and ensure recorded outcomes match actual responses. Test each affected service with entropy on and off.
2. **Traffic timing:** Give the scenario and k6 a shared start time and duration scale, including warmup. Test chapter transitions against traffic transitions for each Module 5 profile at normal and compressed scales.
3. **Short baseline:** Use a suitable sampling step for compressed Module 5 jobs—5 seconds is a candidate with the existing 5-second scrape interval. Validate that at least 20 usable baseline rows remain before starting a long run; fail clearly for incompatible explicit settings. Test the default preset end to end with generated data.
4. **Bash load arguments:** Export duration and RPS to Compose for both foreground and background commands. Test that Compose receives the supplied values and that the manifest agrees.
5. **Cleanup failures:** Record cleanup errors, mark the job and batch unsuccessful, and return a nonzero exit code while still attempting remaining cleanup. Test failures at each cleanup step, including `--stop-on-error`.
6. **Sequential load metadata:** Start and end a load manifest for each sequential job, as isolated jobs do. Test the run ID, load times, and resulting query window, including failure cleanup.
7. **Federation labels:** Enable `honor_labels` for federation scrapes. Test the generated configuration and, in a live integration check, query central Prometheus using the existing source-job selectors.
8. **Single-feature PCA:** Reject training with fewer than two usable features with an actionable error rather than emitting a misleading zero score. Test one-feature input and normal multi-feature behavior.
9. **Stopped-stack preflight:** Check Docker and dependencies before startup, then check Prometheus readiness after the builder starts the stack. Test both a stopped stack and a readiness failure.
10. **Resume:** Store and restore isolation mode; handle older ledgers without silently changing topology. Keep batch-level errors out of the job list and accept existing ledgers containing `__batch__`. Test both resume failure modes and backward compatibility.
11. **Duplicate jobs:** Reject repeated job names with a clear message before starting anything. Test duplicate and distinct selections.
12. **Builder options:** Honor `--runs-dir` and sequential `--prom-url` throughout execution; document isolated-mode behavior. Make `--step` an explicit override so each job's default is preserved. Test defaults and overrides in both execution modes.

## Order and verification

First fix builder configuration, manifests, cleanup, and resume; then timing, faults, sampling, PCA, and federation. Add focused regression tests alongside each change, then run the full suite and Ruff. Finally, run a small live check for timing, fault behavior, and federation, and review the affected learner instructions against the same recorded run.
