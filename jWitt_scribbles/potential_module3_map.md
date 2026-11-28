PCA_Lab is a sandbox for learning how to turn ordinary Prometheus metrics into a multivariate anomaly detector. The core technique (fit PCA on a healthy baseline, then score new observations by reconstruction error / SPE) is directly transferable to production SRE analysis. The lab’s value is that it lets you see why the method works or fails on controlled faults before you apply it to noisy real services.
Core idea for production use
You select a set of related descriptors (the lab’s 11, or a larger set of golden signals + saturation metrics for a service or dependency graph):

Request rate, error ratio, latency quantiles
In-flight / queue depth, retry rate
CPU, memory, GC, connection-pool usage, DB query latency, lock waits, etc.

Standardize them, fit PCA on a period you believe is “normal,” then watch the reconstruction error. When the joint behavior of the metrics leaves the subspace that explained most of the variance in the baseline, the error rises. This catches correlated anomalies that single-metric thresholds or simple z-scores miss (the lab’s benchmark shows this clearly).
The same workflow scales to complex end-to-end services: scrape or remote-write the relevant metrics, define PromQL descriptors (extend DEFAULT_QUERIES), and run the analysis offline or via the live exporter pattern.
Busy-day / quiet-night services (strong diurnal seasonality)
These are the classic case the lab already anticipates. A single global baseline fails because “normal” at 3 a.m. is different from “normal” at 3 p.m. The lab’s built-in solutions transfer directly:

Deseasoning before PCA — The analysis CLI supports STL deseasoning (--deseason stl --period 5760 for a day at 15 s steps, or whatever matches your scrape interval). You remove the daily wave, then fit PCA on the residual. The 5-minute k6 wave in the lab is a miniature version of the same problem; the long-run docs explicitly compare raw vs deseasoned scores.
Time-of-day or rolling baselines — Fit separate models for “business hours” vs “off-hours,” or retrain a rolling window (e.g., last 7–14 days of the same hour). The live exporter’s default recent-window training is a simple version of this; in production you would make the window longer and possibly stratified by hour or day-of-week.
Hybrid approach — Deseason the obvious daily cycle, then let PCA catch residual multivariate deviations (a latency spike that coincides with rising error ratio and in-flight even after the traffic wave is removed).

In practice you also want to exclude known maintenance windows, deploys, and load-test periods from the training set—the same way the lab excludes the fault chapters when defining the baseline.
Daily batch jobs
Batch workloads are a special case of seasonality plus expected level shifts. Pure continuous-service models treat the job as an anomaly every night. Useful patterns that build on the lab’s ideas:

Treat the batch window as its own regime. Fit one PCA model on daytime interactive traffic and another on the batch window (or on the residual after you have modeled the expected job signature). Score each period with its own model. The lab’s chapter-based analysis and “healthy-after-leak” unlabeled tail already exercise the idea of different operating regimes.
Explicit expected-event handling. If the job has a predictable start time and duration, either mask that interval from anomaly scoring or include a binary “batch active” feature so the model learns the expected multivariate signature of a healthy run (CPU up, specific queues draining, latency of the batch path elevated but error ratio low).
Change-point or regime detection first. Detect the start/end of the batch (or of a deploy), then apply the appropriate baseline. Reconstruction error is still useful inside the batch window to catch “this nightly job is running hotter / locking more / producing more errors than usual.”
Level-shift awareness. The leak chapter in the long-run profile is exactly this: after the fault gauge turns off, memory stays high and the unlabeled tail can still be flagged as a level shift. The same logic flags a batch job that finishes but leaves elevated memory, open connections, or a degraded cache.

How the repository specifically helps you build the tools

Controlled intuition — You can inject latency, retries, timeouts, leaks, CPU, and (with the extensions we discussed) DB locking or black-box dependency failures, then see exactly which descriptors drive the reconstruction error and how quickly the score rises. That maps directly to “what should I expect when a real downstream starts locking?”
Seasonality experiments — The sine-wave load + STL deseasoning path lets you practice the exact preprocessing you will need for diurnal services before you touch production data.
Detector comparison — The next-steps section already points at adding Isolation Forest, per-metric z-scores, or Hotelling’s T². You can quantify false-positive rates on the lab’s long runs, then carry the better-performing approach forward.
Operationalization path — The live exporter + Grafana panel + optional alert rule (sre_pca_reconstruction_error > sre_pca_threshold) is a template for a production scoring service. You can swap the local Prometheus for a remote one, expand the descriptor set, and keep the same scoring code.
Multi-service extension — Once you add the dependency graph and black-box services discussed earlier, the same PCA can be run per service, on the graph’s aggregate metrics, or on a wider feature set that includes cross-service correlations. The lab stays small enough to iterate quickly.

Practical production caveats

Training data quality dominates. Contaminated baselines (including undetected incidents) raise the threshold and hide later problems—the prediction exercises in the lab illustrate this.
High-cardinality or rapidly changing topologies need careful feature selection or per-service / per-shard models.
PCA is linear and unsupervised; it complements rather than replaces forecasting methods, change-point detection, or supervised models trained on labeled incidents.
Start with a small, high-signal descriptor set (the lab’s style), validate against known incidents, then expand.

In short, the repository gives you a reproducible way to practice multivariate reconstruction-error detection, seasonality handling, and regime-aware scoring on realistic metric shapes. Those are exactly the techniques you need when moving from single-threshold alerts to more useful ML-based analysis on diurnal services and batch workloads. The controlled faults and analysis pipeline make the failure modes visible before you deploy the same ideas against production Prometheus data.