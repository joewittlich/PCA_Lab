# Module 2: dependencies

Both lessons run on the demo service plus a database mock and a black-box external service. The analyzer, the run manifests, and the original 11 descriptors are the same ones module 1 uses. `--features dependencies` adds five series. The dashboard for this module is **SRE PCA Lab - Dependencies**.

Bring the module 1 stack down before the first `up-dependencies`. Leave this stack up between the lessons. Run `up-dependencies` again before lesson 2 so the app and the database mock pick up the wave and the breaker. Machine setup and the manifest window stay in the repository README.

| Lesson | Time | Command | What you practice |
|---|---|---|---|
| [1. Where it sits](lesson-1-where-it-sits.md) | 36 minutes of scenario, 50 minutes of load | `scenario --profile dependencies` | Whether the cause is in the app series, a database series, or only the client view of a black box |
| [2. The wave and the breaker](lesson-2-wave-and-breaker.md) | 95 minutes of scenario, 2.5 hours of load | `scenario --profile dependencies-long` | What failing fast changes about a database fault that rises and then eases |

You are done with lesson 1 when:

- `baseline_rule` is `manifest`.
- The app fit flags `db-scan`, `db-lock`, and `external`, and its contributors stay inside the original 11.
- The dependency fit leads with a `db_*` series on the database chapters and an `external_*` series on the black-box chapter.
- You can say when the named contributor is the dependency series, and when it is the leftover of a pair the baseline learned.

On run `20261128T210537Z`, the wider fit named `db_query_p95` on 19 `db-scan` samples and `external_lat_p95` on 19 `external` samples. `db-lock` named `inflight` on 18 samples in both fits, because lock wait and pool use moved with in-flight. Open that run in the starter notebook with `RUN_ID` set and `FEATURES = "both"`.

You are done with lesson 2 when:

- `baseline_rule` is `manifest`.
- On `retry-wave`, error ratio and latency rise and then fall, and a `db_*` series moves with them.
- On `breaker`, you have compared in-flight, latency, and the error ratio with the module 1 long-run plateau. Record those numbers from the live run.
