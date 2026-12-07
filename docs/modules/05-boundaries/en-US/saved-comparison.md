# Teaching and translating the saved comparison

Open [One reading, two models](saved-comparison.html) in a browser. The activity works as a single file. Use **Save notes as text** to keep both answers. With JavaScript off, copy the notes to a text file. Allow about five minutes. Keep this guide for the debrief.

## Facilitate the handoff

Ask the learner to read the second timestamp aloud or write it down. Give them time to describe what a caller might have experienced. In a pair, the listener can ask, “Which reading led you there?” On the second pass, switch roles and open the model results. A solo learner can read the first note again and mark one claim they would keep or change.

Accept a handoff that identifies a time, a raw value with its unit, one checkable fact about a score, an uncertainty, and a next check. For example, the saved p95 was about 436 ms at 10:41:35 local time. The refit error was below its own threshold, although callers in the simulation still had the same request times. Two samples leave the duration unknown. Check adjacent latency samples and the request success rate for that interval. Other explanations can fit the evidence.

For an on-call model review, record the training window and each model fingerprint. Run the comparison on a later window excluded from both fits. Ask a person to check the service measurements before changing an alert. The [MLOps guide](../../01-one-service/en-US/pca-mlops.md) connects that review to a repeatable workflow.

## Trace the source and try your own report

The [saved CSV excerpt](../evidence/saved-comparison.csv) contains two consecutive samples from the default synthetic comparison at upstream revision `66d8f10`. The excerpt uses UTC for the join. The learner page shows the original local offset of UTC−06:00. Synthetic runs have no live run ID.

Use the [Lesson 1 command](../lesson-1-frozen-boundary.md#1-run-the-synthetic-comparison) to generate a separate report. With the same defaults the generator uses seed 7 and a 15-second step. Its clock moves with each run. To find the two samples in a new synthetic report, count 59 minutes 45 seconds and 60 minutes from the first row of `raw_metrics.csv`.

1. Match the UTC index in `raw_metrics.csv` to the same index in `scores.csv`. Multiply `lat_p95` in seconds by 1000 to get milliseconds.
2. Copy each model's reconstruction error and status from the score row. Get its threshold from `boundary_comparison` in `summary.json`. The same report records the model fingerprints. The CSV excerpt keeps the original precision. The page rounds request times to one decimal place and scores and thresholds to three.
3. For a live run or a dataset from the [dataset builder](../../../start/quickstart.md#build-a-saved-dataset-batch), choose one completed run and one report directory. Use its printed UTC run ID, feature set, local clock, and time offset. Keep both passes in that run. If you have a batch of reports, match by run ID **and** timestamp before comparing values.

## Translation keys and terms

The US English source is in `en-US`. The [string catalog](saved-comparison.strings.json) uses the `boundary.` prefix and maps each learner-facing `data-key` to its text. Copy the page and catalog into a sibling language folder (for example, `es` or `ar`). Update the catalog locale, the HTML language, and the text for each matching key. Set `dir="rtl"` for a right-to-left language. Translate the guide and update its local links. Keep evidence shared across languages. Use the [first on-call translation guide](../../00-first-on-call/en-US/translation-guide.html) for the lab’s conventions.

| Term | Meaning in this exercise | Keep when reading a report |
|---|---|---|
| Frozen model | A model that keeps the settings it learned from earlier samples. | `frozen_status` |
| Refit model | A second model that learns its own settings from a selected set of samples. | `refit_status` |
| Reconstruction error | The sum of squared differences between scaled measurements and their reconstruction. | `frozen_recon_error`, `refit_recon_error` |
| Threshold | The score used to mark the model boundary. | `frozen_threshold`, `refit_threshold` |
| Request time at p95 | About 95 percent of requests finish in this time or less. | `lat_p95` (seconds in the CSV) |

Keep `inside` and `outside` as printed report values. Translate their meanings in the surrounding text. Preserve the UTC instants, numeric values, units, and field names. Learners can use a local decimal separator in their notes.
