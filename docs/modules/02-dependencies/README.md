# Module 2: dependencies

Lesson 1 runs on the demo service plus a database mock and a black-box external service. The analyzer, the run manifests, and the original 11 descriptors are the same ones module 1 uses. `--features dependencies` adds five series. The dashboard for this module is **SRE PCA Lab - Dependencies**.

Bring the module 1 stack down before `up-dependencies`. Leave this stack up if you run the lesson again. Machine setup and the manifest window stay in the repository README.

| Lesson | Time | Command | What you practice |
|---|---|---|---|
| [1. Where it sits](lesson-1-where-it-sits.md) | 36 minutes of scenario, 50 minutes of load | `scenario --profile dependencies` | Whether the cause is in the app series, a database series, or only the client view of a black box |

Lesson 2 is the retry wave and the breaker, on this same stack. It is the next session, after lesson 1 has been run once.

You are done with lesson 1 when:

- `baseline_rule` is `manifest`.
- The app fit flags `db-scan`, `db-lock`, and `external`, and its contributors stay inside the original 11.
- The dependency fit leads with a `db_*` series on the database chapters and an `external_*` series on the black-box chapter.
- You can say when the named contributor is the dependency series, and when it is the leftover of a pair the baseline learned.

On run `20261128T210537Z`, the wider fit named `db_query_p95` on 19 `db-scan` samples and `external_lat_p95` on 19 `external` samples. `db-lock` named `inflight` on 18 samples in both fits, because lock wait and pool use moved with in-flight. Open that run in the starter notebook with `RUN_ID` set and `FEATURES = "both"`.
