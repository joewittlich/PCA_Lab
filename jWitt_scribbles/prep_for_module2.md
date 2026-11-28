The dashboard matches the docs/long-run.md timeline closely. Baseline is clean, early single-fault chapters (latency, CPU, errors) produce modest, recoverable effects, and the later chapters (retry-ramp + downstream-timeout) drive the large signature: 100 % 5xx, p99 climbing to ~1.5 s, and in-flight requests spiking above 30 while app CPU stays low. That is the classic “requests are blocking or retrying rather than failing fast” pattern. The sine-wave load thinning (5 min period in load/load.js) is visible throughout. Scrape targets stayed healthy. The PCA anomaly score panel is empty because the optional exporter is not running.
Priority improvements

Resilience in the demo-app (highest impact on the 100 % error windows)

Add circuit breakers (or at least a consecutive-failure / failure-rate breaker) around downstream and DB calls, plus concurrency limits / bulkheads so one endpoint cannot exhaust the process. Tune the existing retry path so it uses jittered backoff and a low max-attempts; the current retry-ramp turns partial failures into a sustained outage. This should truncate the long red error periods and keep in-flight from climbing so high.
Enable the PCA exporter

Run uv run sre-pca-exporter (or package it as a Compose service) so the reconstruction-error series appears. The panel is already present; it just needs data.
Observability completeness

Add memory/RSS and (if you add a DB) query-latency / lock-wait / connection-pool panels. The leak chapter is currently only visible indirectly.
Load and failure realism

The pure sine wave is useful for deseasoning demos but feels synthetic. Move toward burstier, wave-like failure + partial-recovery patterns (see below).


Making the metrics feel less synthetic
Your production experience (failure waves followed by retries, some of which eventually succeed) is the right target. Concrete changes that produce that shape:

Replace or supplement the constant sine thinning with a mixture of: a slow diurnal-ish envelope + occasional Poisson-like bursts + short correlated failure waves that then partially recover.
Model retries as probabilistic and finite: early retries succeed more often, later ones fail more, and success probability can recover over a few minutes after the underlying fault eases. This creates the classic “error rate rises, latency rises, then both slowly fall as retries start succeeding” pattern instead of a hard 100 % plateau.
Add modest jitter, background flake, and occasional cascading (one service slows → callers retry → downstream sees a secondary spike).
Keep the existing 5-minute wave as an optional overlay so the deseasoning lesson still works, but make the default long-run profile more organic.

Database simulation + complex dependencies / black boxes
Add a small set of additional services so the dependency map is no longer “one FastAPI process”:

Simulated database (new container or in-process model with its own metrics).

Healthy mode: indexed, bounded queries, low lock waits.

Fault modes you can inject:
overly large result sets / full scans (latency + memory),
missing index (latency scales with “table size”),
locking / blocking (queueing, rising in-flight and lock-wait time),
connection-pool exhaustion.
Expose db_query_duration, db_lock_wait, db_connections_in_use, db_slow_queries, etc.

Additional components
An instrumented cache service.
One or two “black-box” external systems (another small service or a simple mock that only exposes client-side latency/error metrics; no internal traces).
Wire /api/items and /api/work to call a realistic graph (e.g. items → cache + DB; work → DB + black-box external).
This lets you inject faults at different layers and watch the blast radius on the dashboard and in PCA.


These additions turn the lab from a single-process fault injector into a small multi-service system that still runs comfortably in Docker Compose and still feeds the same 11+ PCA descriptors (just extend DEFAULT_QUERIES).

SUGGESTED PROMPT: 

You are working in the PCA_Lab repository (https://github.com/joewittlich/PCA_Lab). We have completed the short scenario and the existing long-run profile. I want a new third lesson that produces another ~3-hour run with more realistic metric behavior.

Goals for this iteration:
1. Make the load and failure patterns feel less synthetic. Failure waves should be followed by retries, some of which eventually succeed, producing partial recovery rather than hard 100% error plateaus. Keep the existing 5-minute sine wave available as an optional overlay for deseasoning lessons.
2. Add a database simulation that can demonstrate both healthy behavior and the effects of poor database/query design (overly large queries / full scans, locking/blocking, missing indexes). Expose clear metrics for query latency, lock waits, connection pool usage, and slow queries.
3. Add additional components to create a more complex dependency map, including at least one effectively black-box external system (client-side latency/error metrics only). Wire the existing /api/items and /api/work endpoints into this graph.
4. Improve resilience in the demo-app so that the long error/in-flight cascades seen in the previous 3 h run are shorter and more graceful (circuit breakers or equivalent, better bulkheads, jittered finite retries).
5. Enable and surface the PCA anomaly score (the optional exporter) so the existing Grafana panel has data.
6. Update the long-run scenario (or add a new profile, e.g. --profile realistic or --profile lesson3) with a clear timeline of chapters, update docs/long-run.md (or add docs/lesson3.md), extend Grafana dashboard panels as needed, and keep the existing analyze/PCA workflow working.

Constraints:
- Stay local and Docker-Compose based; do not require external cloud services.
- Preserve the ability to run the original short and long scenarios.
- Keep Prometheus scrape targets and the core PCA descriptor set working; extend DEFAULT_QUERIES where new useful series appear.
- Make fault injection still controllable via the existing CLI/HTTP endpoints plus new ones for the DB and black-box services.
- Prefer clear, readable code and good comments so the lab remains educational.

Please:
- Propose the concrete service topology and new metrics.
- Implement the changes (app code, new services if needed, load profile updates, scenario timeline, dashboard JSON, docs, and any Compose/Prometheus config).
- Provide the exact commands to run the new 3-hour lesson (load-bg + scenario) and the subsequent analyze steps.
- Note any new Grafana panels or PCA query extensions.

Start by outlining the plan, then implement.