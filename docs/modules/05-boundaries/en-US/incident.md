# Teaching and translating When the model learns the incident

Open [When the model learns the incident](incident.html) in a browser. Allow five minutes. The exercise works offline. Use **Save notes as text** or copy both answers if JavaScript is off.

## First pass

Ask the learner to read one row aloud. Give them time to decide whether they have enough evidence to close the incident. If they get stuck, offer the hint under the first note. Keep the model results closed until they have made an initial decision.

## Second pass

Ask which model has already seen this minute. Have the learner return to their first note and give a handoff using the same timestamp. Accept different wording if the handoff connects a service measurement, a score calculation, an uncertainty and a next check.

### Example handoff

> I would keep the incident open at 17:49:31. The p95 request time was about 1.96 seconds and 23.6% of requests returned server errors. The refit error was 0.509, below its threshold of 5.947. That model learned from the slow period too. I still need to see whether callers recovered. I would compare later request times and error rates with our service objectives over the required recovery window.

The two readings are six minutes apart. They do not establish how long the problem lasted or which requests failed. No service objective is specified. Ask the learner what evidence would change their decision. For a model review, keep both models fixed and score a later run excluded from both training sets.

## Check the evidence

The [two recorded rows](../evidence/incident.csv) come from revision 2925518, batch 20261215T232730Z, report module5-saturation/morning-user-1. This was a controlled Docker lab run at 0.2 duration scale with a five-second step. The selected rows show a baseline minute and the highest recorded user p95. The peak was selected after the run.

1. Match the run ID in summary.json. Join raw_metrics.csv and scores.csv by UTC timestamp within that report. Subtract six hours for the local clock on December 15, 2026.
2. Multiply user_lat_p95 by 1,000 for milliseconds and user_5xx_ratio by 100 for percent. Both queries use a one-minute window. Round to one decimal place.
3. Read each reconstruction error and status from scores.csv. Use the corresponding threshold in boundary_comparison in summary.json. Compare at full precision before rounding to three decimals.
4. Check the baseline chapter and the all_rows refit rule. The frozen fit used 24 rows. The refit used 167. Keep the nine input measurements together when interpreting either score.

## Translation

Use [the US English catalog](incident.strings.json). Match each incident key to its data-key in the page. Keep the evidence file, run ID, UTC instants and report field names unchanged. Follow the [translation guide](../../00-first-on-call/en-US/translation-guide.html) for direction, controls and note export.
