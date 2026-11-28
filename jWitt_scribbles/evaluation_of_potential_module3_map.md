# Evaluation: potential module 3 map

Read of `jWitt_scribbles/potential_module3_map.md`, against the lab as it stands and against `jWitt_scribbles/plan_for_module2.md`.

The map is a sound account of how this method moves to real services. It should stay a note. Module 2 stays the dependency lesson, and the diurnal and batch ideas are the right seed for a later module.

## What holds up

The core workflow matches the lab. Choose a small set of related series, standardize them, fit PCA on a stretch you believe is healthy, and score new rows by reconstruction error. The manifest baseline is the lab form of "keep deploys, load tests, and known incidents out of training." The prediction exercises already show the failure mode that matters most in production: a contaminated baseline raises the threshold and hides the next fault.

The leak reading is right. After the gauge turns off, resident memory stays high, and the unlabeled tail can still flag. That is a level shift, and the same reading applies to a batch job that exits and leaves connections or memory behind.

The arithmetic for a daily cycle is right. At a 15-second step, one day is `--deseason stl --period 5760`. The lab's working example of that flag is the 5-minute k6 wave, period 20. The exporter section matches the code: host process, port 9105, a 30-minute training window, fault-labeled rows left out, and the alert expression `sre_pca_reconstruction_error > sre_pca_threshold`. High cardinality, a linear model, and "start small, then expand" are the right production limits.

The dependency paragraph points at the same place as the module 2 plan: a database fault and a black box, then a fit on the app's series and a fit on a wider set.

## Where it runs ahead of the lab

A few sentences describe work the repository lists as next steps, or describe the lab as more decisive than the last run was.

The benchmark compares PCA with per-metric min/max bounds on two series, request rate and CPU, for one constructed relationship fault. It does not compare z-scores, and Isolation Forest and Hotelling's T² are still README next steps. The note is careful about that in the detector paragraph, and too strong where it says the benchmark already shows the gap.

The exporter is not a time-of-day model. It fits the most recent 30 minutes once, unless `--refit-every` is set. A 7–14 day, same-hour baseline is a different design. On a run that is mostly faults, that short window can learn the incident.

Lesson 2 tells you to run a raw pass and a deseasoned pass. The deseasoned pass was not produced for the completed three-hour run, so there is no recorded comparison to cite yet. A 5-minute sine also does not carry weekends, deploys, or a real daily shape. The flag transfers. The confidence from one sine wave does not.

"You can see exactly which descriptor drives the error" is the claim module 1 already had to qualify. On the long run, the plain error chapter named node memory, and the CPU chapter named request rate. The largest residual is what is left over, which is often the other half of a pair the baseline learned. That caveat belongs beside any production use of `top_contributor`.

GC, retry rate, and queue depth are named as if they were part of the current descriptor set. Retry behavior shows up in latency, error ratio, and in-flight. Queue depth exists on the app and is not one of the 11. "Extend `DEFAULT_QUERIES`" is reasonable production advice and a poor lab change: the notebook, synthetic data, tests, and module 1 reports assume those 11 columns. Module 2 already handles this with a second feature set.

The closing line says the repo already gives practice at seasonality handling and regime-aware scoring. What exists today is one optional deseason flag and one model scored on named chapters. Separate models for busy hours and for a batch window are not in the tree.

## What stays out of module 2

Nothing in the note should expand the module 2 timeline. The plan already covers the parts that belong to that lesson:

- Database latency, lock wait, and pool use are the production list, cut down to three series plus two client-side external series.
- Two fits of the same window, `--features app` and `--features dependencies`, are the lab form of "wider set versus the service you page."
- The unlabeled tail is the level-shift check. A batch job is not required to teach it again.
- The 30-minute healthy opening is the clean training window.

Diurnal load, a second baseline, a batch regime, another detector, and the exporter-as-a-service would turn module 2 back into the "do everything" prompt. Per-service models and a graph-wide aggregate also wait. Module 2's question is where the cause sits: in the app's series, in a database series, or only on the client side of a black box.

One correction is worth remembering while building module 2, and it is already the done-when. `db-scan` should name a database descriptor only in the wider fit. `external` should stop at the client symptom in both fits. The map's "exactly which descriptor" sentence does not override that.

## What is module 3

The note's real next teaching gap is regimes. Module 1 and module 2 both use one healthy baseline. A busy-day service and a nightly batch break that assumption on purpose.

Module 3 would be one new profile, leaving `default`, `long`, and `dependencies` alone. A compressed day inside a few hours is enough. Production stays `--period 5760` once the scrape interval is 15 seconds and the data actually covers a day. The lab lesson can use a shorter cycle so the same flag is visible in one sitting.

The useful chapters are:

- Quiet and busy stretches of the same service, with no fault. One global model flags the busier regime. A deseasoned fit, or a baseline that was allowed to include both regimes, stays quiet.
- A scheduled batch: CPU and queue depth up, error ratio low, same shape every cycle. The global model treats it as an incident. Masking that window, or fitting a second model on it, treats a healthy run as normal.
- One unhealthy batch inside that pattern: hotter, or more errors, than the healthy runs. The regime-aware score should flag that run and leave the healthy runs alone.
- A short tail after the batch where something it opened is still held. That reuses the leak lesson as a leftover level shift.

Detector shopping does not need that module. Isolation Forest, a per-metric z-score, and Hotelling's T² can be an offline comparison on scores the lab has already saved. The exporter, remote Prometheus, and multi-day same-hour models belong on the production path in this note, not in the next lab scenario. The exporter becomes interesting again in module 3, because a 30-minute window will adopt whichever regime it woke up in.
