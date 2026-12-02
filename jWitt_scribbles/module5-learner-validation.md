# Module 5 learner and live validation

Validated 2026-12-02 on Windows against the running morning-stack containers.

## Offline learner pass

Commands completed:

```text
uv run sre-pca --source synthetic --compare-refit --reports-dir reports/module5-learner-pca
uv run sre-archetypes --source synthetic --compare-refit --n-archetypes 3 --reports-dir reports/module5-learner-archetypes
```

Result:

- The learner could find frozen and refit fingerprints, thresholds, `k`, and status changes in `summary.json`.
- `scores.csv` and the new `raw_metrics.csv` joined by UTC timestamp.
- One synthetic PCA row at local `12:49:23-06:00` had `node_load1=1.04137`, frozen `outside` at residual `1.25037 > 1.22981`, and refit `inside` at residual `0.95420 < 7.68131`.
- The revised explanation was that the all-row refit changed `k` from 2 to 3 and raised the threshold; this did not identify a service cause.
- The synthetic archetype pass produced a frozen and refit fingerprint, mixture weights, mixture residual, and a status-changing row.
- The HTML module index, lesson navigation, text areas, optional help, and note download workflow were exercised in a browser.
- The downloaded learner artifact is [module5-archetypes-diversity-notes.txt](module5-archetypes-diversity-notes.txt).

## Live PCA pass

The repository's five-minute live test passed:

```text
.\scripts\lab.ps1 test-short
```

It produced run `20261202T205521Z`, all Prometheus targets healthy, three observed fault types, and a completed manifest.

The Module 5 replay used an explicit baseline chapter:

```text
sre-pca --source prometheus --run 20261202T205521Z --step 5s --features app --train-chapters baseline --compare-refit --reports-dir reports/module5-live-pca-baseline
```

Result:

- `baseline_rule=chapters`
- Training chapter: `baseline`
- Baseline rows: 36
- Frozen: `k=4`, threshold `2.12243`
- Refit: `k=5`, threshold `5.22005`
- Status changes: 72
- In the latency chapter at local `14:58:31-06:00`, `lat_mean=0.0206809 s` was frozen `outside` (`116.283 > 2.122`) and refit `inside` (`2.0206 < 5.220`).

## Live archetype pass

Command:

```text
sre-archetypes --source prometheus --run 20261202T205521Z --step 5s --features app --train-chapters baseline --compare-refit --n-archetypes 3 --reports-dir reports/module5-live-archetypes-baseline
```

Result:

- Baseline rule: `chapters`
- Baseline rows: 36
- Frozen threshold: `2.96500`
- Refit threshold: `3.46237`
- Status changes: 71
- At local `14:58:46-06:00` in the latency chapter, mixture residual `76.34470` was frozen `outside`, while refit residual `1.43716` was `inside`.
- The report supported a boundary/refit explanation, not a mechanism or root-cause claim.

## Recorded diversity pass

Command:

```text
sre-chaos-diversity --run 20261201T162023Z --reports-dir reports/module5-recorded-diversity
```

Result:

- 241 bins, 240 valid, 1 gap
- 4 active mechanisms: auth, deadlock, files, cursor ahead
- Deadlock in 237 valid bins
- Cursor ahead in 229 valid bins
- Pool and disk absent
- 240 caller-impact bins
- Simpson diversity `0.62174`
- Status: `mostly-specialized`

## Learner validation findings and fixes

- Added `raw_metrics.csv`; the plot alone was insufficient for an exact offline raw measurement.
- Added `--step` to `sre-archetypes`; short live runs otherwise retained too few samples for a baseline chapter.
- Changed diversity concentration to the top-two occurrence share; the validated seed occupied two dominant mechanisms and is correctly described as mostly specialized, not broadly diverse.
- Added report-schema and test coverage for those fields and behaviors.

## Completion

The learner could complete both passes, cite a timestamp and raw measurement, cite a fit fact, compare frozen and refit behavior, state uncertainty, and save the notes.

Remaining user-side validation:

1. Repeat the live commands on your preferred stack or saved run.
2. Judge whether the "mostly-specialized" wording is the right learner interpretation for seed `4cc03a9e4fbedd4b`.
3. Confirm the Module 5 HTML pacing and optional-help placement.
