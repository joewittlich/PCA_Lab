# Development plan: Module 2

Spec: `jWitt_scribbles/plan_for_module2.md`. This file is the build order. Chapter clocks, contributor rules, and the done-when stay in the spec.

Build lesson 1 through a live run before writing the wave or the breaker. Module 1's default scenario, `--profile long`, the 11 descriptors, the notebook, the synthetic fixture, the exporter, and `config/grafana/dashboards/sre-pca-lab.json` stay as they are. Do not commit unless asked.

## Phase 1. Topology that module 1 does not start

Add two small services and a Compose override. `docker-compose.yml` does not gain the new services.

| Piece | Where |
|---|---|
| Database mock | `services/db/` with its own Dockerfile. Healthy mode is a short query. `scan` sleeps in proportion to a table-size parameter. `lock` holds callers and fills a fixed pool. Metrics: query-duration histogram, lock-wait gauge, pool-in-use gauge. |
| Black box | `services/external/` with its own Dockerfile. It can add latency and return errors. It does not publish the series the lesson scores. |
| Override | `docker-compose.dependencies.yml`, used only with `-f docker-compose.yml -f docker-compose.dependencies.yml`. It adds `db` and `external`, and sets `DB_URL` and `EXTERNAL_URL` on `demo-app`. |
| Scrape file | `config/prometheus/prometheus.dependencies.yml`, a copy of the current jobs plus `db`. The override replaces the Prometheus `command` so `--config.file` points at that file. `prometheus.yml` stays the module 1 file. |

`/api/items` keeps today's in-process pause when `DB_URL` is unset, and calls `db` when it is set. `/api/work` keeps today's CPU loop when `EXTERNAL_URL` is unset, and calls `external` when it is set. Client-side latency and error counters for that call live on `demo-app`, because the box itself is not the source of `external_lat_p95` or `external_error_ratio`.

`up-dependencies` and `down-dependencies` in `scripts/lab.ps1` and `scripts/lab.sh` pass both Compose files. A plain `down` does not know about containers that exist only in the override, so the new command is the one that removes `db` and `external`.

Check: `docker compose config` without the override has no `db` or `external` service. With `DB_URL` and `EXTERNAL_URL` empty, the item and work paths are the current functions.

## Phase 2. One control plane

`sre-fault` remains the only client of the fault API. New kinds:

- `db_scan` and `db_lock`, forwarded by `demo-app` to the database
- `external_latency` and `external_errors`, forwarded by `demo-app` to the black box
- `breaker`, stored on `demo-app`

The app publishes `demo_fault_active` and `demo_fault_value` for these kinds only when a dependency URL is set, so a module 1 process does not add rows to the existing state timeline. `fault.py` gains the kinds. `reset` clears them and still does not free a held leak.

Check: an offline test of `set_fault` maps each new kind to the expected path and query. Unknown kinds still fail. The default and long profiles never call the new kinds.

## Phase 3. The second feature set

`prom.DEFAULT_QUERIES` stays the 11. Add `DEPENDENCY_QUERIES` with:

- `db_query_p95`
- `db_lock_wait`
- `db_pool_used_frac`
- `external_lat_p95`
- `external_error_ratio`

`FEATURE_SETS["app"]` is the 11. `FEATURE_SETS["dependencies"]` is those 11 plus the five. `fetch_metrics` already accepts a query dict. Thread it through `core.load_metrics` and add `sre-pca --features` with default `app`. `lab.sh analyze` and `lab.ps1 analyze` already forward extra arguments.

The exporter keeps calling `fetch_metrics` with the default queries. `synthetic.make_synthetic` keeps the 11 columns. A missing dependency series during a module 1 analysis is not possible on `--features app`. On `--features dependencies` with the module 1 stack, the new columns are empty and `preprocess` already drops all-empty columns. Document that the dependency fit is for the dependency stack.

Check: a unit test that `--features` defaults to the 11 names, and that `dependencies` is those names plus the five, in a stable order.

## Phase 4. Lesson 1 profile

Dispatch `--profile dependencies` from `run_scenario` to a new function. Leave `_run_default` and `_run_long` in place until `tests/test_long_run.py` and `tests/test_runs.py` pass, then move each profile into its own module if `scenario.py` is hard to follow. Event strings for the default profile stay exact.

The 36-minute plan and the chapter names are the table in the spec, including `recovery-scan`, `recovery-lock`, and `recovery-external`. The breaker is never set. Reuse `Chapter`, `_play_chapter`, and `_remember_plan`.

`tests/test_dependencies.py` follows `tests/test_long_run.py`: duration, order, fault calls, unique recovery names, and the breaker remaining off. No assertion on `top_contributor`.

`sre-scenario --profile` choices become `default`, `long`, and `dependencies`. Help text in both lab scripts names the module page. Minute flags apply to `default` only, with the same warning the long profile already prints.

Check: `uv run pytest -q` stays offline and green, with the existing short-run test still deselected. `uv run ruff check` on the touched files.

## Phase 5. Lesson 1 dashboard, docs, and commands

Add `config/grafana/dashboards/sre-pca-lab-dependencies.json`. The provisioner already loads every JSON file in that directory, so the new dashboard appears beside the current one. Give it a new `uid`. Panels: the request split, errors, latency, app CPU and in-flight, the three database series, the two client-side external series, and a fault state timeline. Do not edit `sre-pca-lab.json`.

Docs:

- `docs/modules/02-dependencies/README.md`
- `docs/modules/02-dependencies/lesson-1-where-it-sits.md`
- a module 2 command table in `README.md`

Commands match the spec: `up-dependencies`, `load 50m 20`, `scenario --profile dependencies`, then the two analyze commands into `reports/module2-short-app` and `reports/module2-short`.

Stop here. Rebuild with `up-dependencies` so the app image picks up the call path. Run lesson 1 once. Record which series actually lead the dependency fit. Do not change the offline tests to require those names. If a database chapter leads with an app series, write that down in the lesson as the collinear case. Do not add descriptors to force the name.

## Phase 6. Lesson 2, after that live run

Add the mechanisms the short profile does not call:

- A database error probability that the scenario ramps up and back down across `retry-wave`, with jittered retries and a low attempt cap on that path only. The module 1 retry path stays a fixed 0.25 second backoff.
- Breaker and bulkhead on `demo-app`. The `breaker` chapter turns them on before the first request of the chapter and leaves them on until the chapter ends.
- `--profile dependencies-long`, the 95-minute plan in the spec. It does not replay `db-scan`, `db-lock`, or `external`.

Extend `tests/test_dependencies.py` with the long plan, unique `recovery-wave`, breaker off through `retry-wave`, and breaker on from the start of `breaker`. Still no contributor-name assertion.

Add `docs/modules/02-dependencies/lesson-2-wave-and-breaker.md` and the lesson 2 rows in the README table. Commands: `load-bg 2h30m 20`, `scenario --profile dependencies-long`, reports in `reports/module2-long-app` and `reports/module2-long`. The same `up-dependencies` stack is already the right one.

Stop here for the live lesson 2 run. Compare in-flight and the error stretch on `breaker` with the module 1 long-run plateau. The lesson text can quote that run. It should not promise the plateau gap before the run exists.

## Left alone

- `load/load.js` and the k6 service command.
- `src/sre_pca/exporter.py`, `synthetic.py`, `benchmark.py`, and the notebook.
- `docs/first-on-call/` and `docs/modules/01-one-service/`.
- The commented `sre-pca-anomaly` scrape job.
- `jWitt_scribbles/potential_module3_map.md`.

## Done

Lesson 1 and lesson 2 match the done-when in the spec. `uv run pytest -q` is green without Docker. Module 1 `up` still scrapes only the current targets.
