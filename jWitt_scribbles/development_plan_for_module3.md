# Development plan: Module 3

Seed: `jWitt_scribbles/evaluation_of_potential_module3_map.md`. The map `jWitt_scribbles/potential_module3_map.md` stays a note. This file is the build order. Chapter clocks and the done-when live here.

Module 3 is regimes. Module 1 and module 2 each fit one healthy baseline. A busier healthy stretch, and a job that repeats, break that assumption on purpose.

Two lessons, on the module 1 stack (`up`, not `up-dependencies`). One service, the original 11 descriptors, the existing Demo App dashboard. Build lesson 1 through a live run before writing the batch. Do not commit unless asked. Implement on a branch of its own, and leave the module 2 wrap-up as its own change.

Learner-facing clocks are local time. Run ids and saved JSON stay UTC.

## What each lesson asks

Lesson 1 asks when a busier healthy stretch looks like an incident. The 5-minute k6 sine stays. Under it, a square envelope: quiet, then four times the arrivals, then quiet again. No injected errors. One sitting. Two fits of that run: the manifest baseline, which ends at the first busy chapter, and the same fit after STL removes that envelope.

Lesson 2 asks when a repeated burst is the job, and when that job is ill. The same envelope runs once. Two healthy batches sit on the quiet level. One later batch is the same job plus HTTP 500s. A second model trains on the two healthy batches. The opening quiet is the manifest baseline.

A pure scale-up can sit on the component the sine already taught. Reconstruction error flags a direction the baseline did not keep, so the quiet-only model may leave the busy chapter under the threshold. Record the flagged fraction either way. If busy stays quiet, the page says the score did not call the level change an incident, and the raw request rate still changed. That is a finished lesson. Do not add a descriptor, a nonlinear feature, or another detector to force a flag.

The batch is the case aimed at a new direction: CPU up while request rate stays on the quiet envelope and the error ratio stays low. The live run still decides whether that chapter flags. The lesson text must not promise a flagged fraction, a contributor name, or a threshold.

## Regime marker

`choose_baseline` drops every row where `demo_fault_active` is on. `record_event` sets `baseline_end` on the first event that starts with `fault ` and ends with ` ON`. A healthy regime cannot use that gauge and cannot use that event string.

- Quiet is the unset default. The opening chapter applies nothing, so the manifest baseline stays open.
- The first busy chapter is the first event `regime arrival=4 ON`. Extend `record_event` so the first `regime ` event that ends with ` ON` sets `baseline_end` when no fault has set it yet. Later regime events leave it. A `fault ` ON still wins if it comes first. Existing profiles emit neither form of regime event, so their baselines stay on the first fault.
- Arrival and batch are fields on `GET /fault` and routes under `/fault`, so the k6 poll stays out of the RED metrics the way `/fault` already does. They publish `demo_regime_value{type="arrival"|"batch"}` only. They do not publish `demo_fault_active` or `demo_fault_value`. `FAULT_QUERY` stays the fault gauge. `DEFAULT_QUERIES` stays the 11.
- `POST /fault/reset` returns arrival to scale 1 and turns the batch off, and still does not free a held leak.
- Healthy batch chapters are regimes. The ill batch is a regime plus the existing `errors` fault. Only that chapter is a labeled fault, so only that chapter is dropped from training and reported as a fault window.

`load/load.js` fixes its rate at process start and thins with the sine. It does not read a scale. Leave that file as it is. Add `load/load-day.js`, same poll and the same 70/30 item/work split, reading `arrival_scale` (missing or unset means 1). The executor rate has to be high enough for scale 4 or the sine clips:

- `SCALE_MAX` is 4. Clamp the polled scale to `[1, 4]`.
- Executor rate is `RPS * 2 * SCALE_MAX`.
- Keep probability is `(0.5 + 0.25 * sin) * (scale / SCALE_MAX)`.

Effective rate is then `scale` times the usual 0.5x–1.5x band. At base 20 rps, quiet is about 10–30 req/s and busy is about 40–120 req/s. Those bands do not meet. Scale 3 would meet at 30 req/s; do not use it. The poll cache stays 5 seconds. Chapters are many minutes long, so do not add a barrier.

Compose keeps `command: ["run", "${LOAD_SCRIPT:-/scripts/load.js}"]`. Unset, the command is still `/scripts/load.js`. The lesson sets `LOAD_SCRIPT=/scripts/load-day.js` for that load only.

```
LOAD_SCRIPT=/scripts/load-day.js ./scripts/lab.sh load-bg 1h40m 20
```

```
$env:LOAD_SCRIPT = "/scripts/load-day.js"
.\scripts\lab.ps1 load-bg 1h40m 20
Remove-Item Env:LOAD_SCRIPT
```

Clear the variable after `load-bg` returns. Compose has already read it. A later plain `load` then uses `load.js`.

## Clocks

Step is 15 seconds. A manifest baseline drops the last 2 minutes and needs at least 20 training rows, so every opening quiet is 15 minutes (about 13 minutes and about 52 rows after the margin). Shorter than that and `baseline_rule` falls through to `first_fraction`.

The lesson 1 envelope is 30 minutes, quiet plus busy. STL period is `30 * 60 / 15 = 120` samples. A production day at this step is still `--period 5760`. This run is not that day. Period 20 removes the k6 sine and leaves the envelope, which is the wrong cycle for lesson 1. STL uses the whole recording, including later samples. The lesson says so next to the second command, the way the notebook already warns.

### Lesson 1: `--profile day` (70 min)

Load `load-bg 1h40m 20` with `load-day.js`. Pair with `scenario --profile day`.

| Offset (min) | Chapter | Minutes | Role | Regime |
|---|---|---|---|---|
| 0 | quiet | 15 | baseline | none |
| 15 | busy | 15 | regime | arrival=4 |
| 30 | quiet-2 | 15 | recovery | none |
| 45 | busy-2 | 15 | regime | arrival=4 |
| 60 | close | 10 | unlabeled | none |

`none` means reset has restored scale 1 and the chapter logs no `regime ` ON. The first such ON is `regime arrival=4 ON` at `busy`.

Two analyzes, `--features` left at `app`:

- `reports/module3-day` — manifest baseline
- `reports/module3-day-deseason` — `--deseason stl --period 120`

70 minutes is 280 samples. Two periods are 240. `close` is the slack. If the live window is still shorter than two periods, lengthen `close`. Do not shrink the period below 120.

### Lesson 2: `--profile day-batch` (100 min)

Same load script. Load `load-bg 2h30m 20`. Pair with `scenario --profile day-batch`.

| Offset (min) | Chapter | Minutes | Role | Regime | Fault |
|---|---|---|---|---|---|
| 0 | quiet | 15 | baseline | none | |
| 15 | busy | 15 | regime | arrival=4 | |
| 30 | after-busy | 10 | recovery | none | |
| 40 | batch-1 | 10 | regime | batch=on | |
| 50 | between-1 | 10 | recovery | none | |
| 60 | batch-2 | 10 | regime | batch=on | |
| 70 | between-2 | 10 | recovery | none | |
| 80 | batch-bad | 10 | fault | batch=on | errors=0.2 |
| 90 | tail | 10 | unlabeled | none | |

The job runs at scale 1, on the quiet envelope. `batch-bad` is the only labeled fault. `errors=0.2` is the module 1 single-fault rate.

Two analyzes, again the 11 descriptors:

- `reports/module3-batch` — manifest baseline
- `reports/module3-batch-model` — `--train-chapters batch-1,batch-2`

`--train-chapters` requires `--run`. Names must match the manifest. The mask is the union of those chapters, and fault rows inside it are still dropped. Fewer than 20 rows left is an error, with the manifest's chapter names in the message. It does not fall back to the first 40%. When the flag is set it wins over `--baseline-minutes` and over the manifest window. `baseline_rule` is `chapters`. Lesson 2 does not pass `--deseason`.

## Phase 1. Day load, default still quiet

Add `load/load-day.js` and the arrival field.

| Piece | Where |
|---|---|
| Scale on the snapshot | `app/main.py`. `GET /fault` gains `arrival_scale`, default 1. `POST /fault/arrival?scale=` sets it. Reset sets it back to 1. |
| Gauge | `demo_regime_value{type="arrival"}` is the scale. No `demo_fault_active` row. |
| Client | `fault.py` kind `arrival`. `sre-fault arrival 4`. |
| Script | `load/load-day.js` as above. `load/load.js` unchanged. |
| Compose | `docker-compose.yml` k6 command uses `${LOAD_SCRIPT:-/scripts/load.js}`. |

`up` already rebuilds the app image. The lesson runs `up` before the scenario so the snapshot has the new field. An old image is safe for `load.js`: the day script treats a missing scale as 1.

Check: `docker compose config` with `LOAD_SCRIPT` unset runs `/scripts/load.js`. An offline test maps `arrival` to `POST /fault/arrival` and shows reset clears it. Unknown fault kinds still fail. `default`, `long`, `dependencies`, and `dependencies-long` never call `arrival` or `batch`.

## Phase 2. Baseline ends on the first regime

`runs.record_event` learns `regime … ON` as in the marker section. Chapter gains an optional `regimes` tuple, played by `_play_chapter` after reset and logged as `regime {kind}={value} ON` / `regime {kind} OFF`, separate from the fault list. A chapter can carry both. `batch-bad` does.

The batch itself lands in phase 4. This phase only makes the event and the chapter field real, with `arrival` as the first regime kind.

Check: a unit test that the first `regime arrival=4 ON` sets `baseline_end`, a later one does not move it, a `regime … OFF` does not set it, and a `fault … ON` still sets it when no regime has. Existing baseline timestamps in `tests/test_runs.py`, `tests/test_long_run.py`, and `tests/test_dependencies.py` stay on their fault events.

## Phase 3. Lesson 1 profile, then stop

Dispatch `--profile day` to a new function. Leave `_run_default` and `_run_long` in place. Event strings for the default profile stay exact. Reuse `Chapter`, `_play_chapter`, and `_remember_plan`. Minute flags still apply only to `default`, with the same warning the other profiles print.

`tests/test_regimes.py` follows `tests/test_long_run.py`: duration 70, chapter order, first regime ON at `busy`, no `fault ` ON anywhere in this profile, quiet chapters logging no regime ON. No assertion on `top_contributor`.

`sre-scenario --profile` choices gain `day`. Help text in `scenario.py`, `lab.ps1`, and `lab.sh` names the module page.

Docs, in the two-pass shape. The first pass asks for a local timestamp and a raw measurement with units, and allows "I don't know yet." Regime mechanics sit in a help block. The two fits are two fits of one run. The second pass returns to the same timestamps and asks what the score adds. Commands go in `docs/modules/03-regimes/lesson-1-busy-day.md`, the module README, and a module 3 table in the root `README.md`.

Dashboard: the existing **SRE PCA Lab** board. Do not edit `sre-pca-lab.json`. Request rate is the envelope. The fault timeline stays on fault types, so arrival does not appear there. The board's in-flight series is the raw gauge. The report column `inflight` is the one-minute average. The clock is the browser.

Lesson 1 is done. Run `20261130T025102Z` is written up behind the second pass in `docs/modules/03-regimes/lesson-1-busy-day.md`. The period stayed 120. The module page keeps one measured fact. The comparison stays in the lesson.

## Phase 4. The job, after that live run

Add the batch the day profile does not call.

- `POST /fault/batch?on=` starts one background burn and does not set `cpu_on`. One thread, with more sleep than the two-thread CPU fault, so a healthy batch keeps the error ratio near the quiet chapter. Reset stops the burn.
- `demo_regime_value{type="batch"}` is 1 or 0. No fault gauge.
- `fault.py` kind `batch`. `sre-fault batch on`.
- If the first live lesson 1 showed the API falling over at scale 4, fix that in `load-day.js` (VU cap) or the app before spending the 100 minutes. Do not edit `load.js`.

`--profile day-batch` is the 100-minute table. Extend `tests/test_regimes.py`: duration, order, `batch-1` and `batch-2` have a regime and no fault, `batch-bad` has `batch=on` and `errors=0.2` from the start, breaker and dependency kinds stay unused.

`--train-chapters` on `sre-pca`, wired through `lab.ps1` and `lab.sh` `analyze` the way extra arguments already forward. Offline test: the mask matches the named chapters, a fault row inside one is excluded, an unknown name exits, fewer than 20 rows exits, and omitting the flag leaves `choose_baseline` as it is.

Docs: `docs/modules/03-regimes/lesson-2-the-job.md` and the lesson 2 rows in both READMEs. Same two-pass split. The page says a healthy batch is not a fault row and `batch-bad` is.

The exporter is a paragraph, not a code change. It fits the most recent `--train-minutes` (default 30) once, unless `--refit-every` is set, and it drops fault rows. A window that sits inside a healthy batch adopts the job. A window that sits inside `quiet` adopts the quiet day. Either one then scores the other regime as new. Running `sre-pca-exporter` is optional and is not part of being done. Leave the process, the port, and the commented scrape job as they are.

Lesson 2 is done. Run `20261130T040329Z` is written up behind the second pass in `docs/modules/03-regimes/lesson-2-the-job.md`. The healthy jobs did not raise the error ratio, so the burn was not retuned. No leak was added. The recorded run points at the module 1 leak as the leftover that stays, and says this tail's request rate, app CPU, and error ratio returned to the quiet readings.

## Done when

Lesson 1:

- A local timestamp in `quiet` and one in `busy`, each with request rate in requests per second.
- `baseline_rule` is `manifest`, and the training window ends before `busy`.
- The second fit used `--period 120`, and the learner compared the flagged fraction of `busy` on the two fits.
- The learner can say period 20 would remove the sine, and that 5760 is a real day at a 15-second step.

Lesson 2:

- A local timestamp in `batch-1` and one in `batch-bad`, each with a raw measurement and units.
- The learner can say `batch-1` is not a fault row and `batch-bad` is.
- The quiet-only fit has `baseline_rule` `manifest`. The fit on `batch-1,batch-2` has `baseline_rule` `chapters`.
- The learner compared those two chapter tables on the healthy job and the ill job.

A learner is done with a timestamp, a raw measurement with units, and one fact about the score. A missed flag is still a finished explanation. One finished run is written up behind the second pass. Open it after your own first note.

## Left alone

- `load/load.js` and the k6 image tag.
- `default`, `long`, `dependencies`, `dependencies-long`, and their chapter clocks.
- `DEFAULT_QUERIES`, `--features`, `synthetic.py`, `benchmark.py`, the notebook's empty-`RUN_ID` path, and `exporter.py`.
- `config/grafana/dashboards/sre-pca-lab.json` and the dependencies dashboard.
- `docs/first-on-call/` and `docs/modules/01-one-service/`.
- The commented `sre-pca-anomaly` scrape job.
- `jWitt_scribbles/potential_module3_map.md` and the PartTI note. Detector shopping, remote Prometheus, and per-pod layout stay out of this module.

## Done

Lesson 1 and lesson 2 match the done-when above. `uv run pytest -q` is green without Docker. With `LOAD_SCRIPT` unset, module 1 `up` and `load` still run `load.js`.
