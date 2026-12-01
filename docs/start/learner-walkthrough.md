# Module 1 learner walkthrough

Use this page as a learner or facilitator checklist for the first live Module 1 lesson.

The goal is not to predict a PCA answer. The goal is to make an observation, choose help only when needed, and return to the same evidence with a revised explanation.

## Before the learner starts

Confirm:

- [ ] [Live prerequisites](live-prerequisites.md) are complete.
- [ ] Docker is running.
- [ ] Grafana and Prometheus are reachable.
- [ ] The learner has two terminals.
- [ ] The learner knows the [run card](../modules/01-one-service/README.md#run-card).
- [ ] The learner has [the report-anatomy guide](../reports/report-anatomy.md) available but has not started by reading every explanation.

Facilitator guidance:

- Start with the [Module 1 single-fault lesson](../modules/01-one-service/lesson-1-single-faults.md).
- Give the learner time to make an observation before offering the method guide.
- Let the learner say “I don't know yet.” It is a valid first-pass result.

## 1. First pass: observe

While load and the scenario run, ask the learner to record:

| Evidence field | Learner value |
|---|---|
| UTC run ID | |
| Local timestamp | |
| Chapter or phase | |
| Raw measurement | |
| Unit | |
| Initial explanation or question | |
| Grafana panel or report view | |

Keep this separate from the PCA result. A useful first pass may record:

- Request rate in requests per second
- Latency in seconds or milliseconds
- Error ratio as a fraction
- CPU in cores
- In-flight requests

Do not require the learner to name reconstruction error in the first pass.

## 2. Run the analysis

When the scenario finishes:

```bash
./scripts/lab.sh analyze --source prometheus --run latest
```

```powershell
.\scripts\lab.ps1 analyze --source prometheus --run latest
```

Ask the learner to open one result only: `reports/recon_error.png` or `summary.json`.

Record:

- The threshold
- Whether the chosen sample crossed the threshold
- One chapter or time window
- The `top_contributor`, if the result has one

Use [Report anatomy](../reports/report-anatomy.md) to identify the artifact instead of guessing from a filename.

## 3. Choose help only for the question

Offer help according to the learner's question:

| Question | Help |
|---|---|
| “What is PCA doing?” | [PCA for a new SRE](../modules/01-one-service/en-US/pca-method.md) |
| “How is the score calculated?” | [Math practice for PCA](../modules/01-one-service/en-US/pca-math.md) |
| “Which file answers this?” | [Report anatomy](../reports/report-anatomy.md) |
| “What does this term mean?” | [Glossary](../concepts/glossary.md) |
| “How does this connect to an on-call decision?” | [PCA experiment to an on-call tool](../modules/01-one-service/en-US/pca-mlops.md) |
| “The stack or report is missing.” | [Troubleshooting](../reference/troubleshooting.md) |

Do not reveal the recorded example before the learner has made an independent first observation.

## 4. Second pass: revisit

Return to the same run ID, local timestamp, chapter, and raw measurement.

Ask the learner to revise the first sentence:

```text
At <local timestamp>, <raw measurement> was <value and unit>.
The score <crossed/did not cross> <threshold>.
The largest residual for this result was <contributor>.
This supports <revised explanation>, with <uncertainty>.
My next check is <named check>.
```

Useful revisions include:

- The raw metric changed, but the score stayed low.
- The score changed, but the raw metric was already ordinary.
- The score rose after the fault label cleared.
- The contributor was a host signal rather than a demo-app request signal.
- The result is unclear because the baseline, lookback, or source is uncertain.

Missed flags and surprising scores can support a good explanation.

## 5. Verify the explanation

The learner is complete when they can show:

- [ ] The UTC run ID
- [ ] One local timestamp
- [ ] One raw measurement and unit
- [ ] Whether the sample was flagged
- [ ] One fact about baseline, component count, reconstruction error, or threshold
- [ ] One uncertainty
- [ ] One next check

A complete response does not need to identify the fault with certainty.

## 6. Handoff card

Use this card in a pair exercise or facilitator review:

```text
Observation:
Evidence:
PCA result:
What the score adds:
What remains uncertain:
Next check:
User impact check:
```

The user-impact check should name request success, latency, capacity, or another service outcome where available.

## 7. Stop and preserve

Stop load:

```bash
./scripts/lab.sh load-stop
```

```powershell
.\scripts\lab.ps1 load-stop
```

Stop the stack while keeping Prometheus and Grafana history:

```bash
./scripts/lab.sh down
```

```powershell
.\scripts\lab.ps1 down
```

Preserve the run manifest and report directory before `nuke`. `nuke` deletes Prometheus and Grafana volumes.
