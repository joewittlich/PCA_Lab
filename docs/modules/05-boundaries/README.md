# Module 5: frozen boundaries and new data

**Type:** Module overview
**Live prerequisite:** [Live prerequisites](../../start/live-prerequisites.md)
**Previous module:** [Module 4: the morning](../04-morning/README.md)
**Next:** Choose a lesson below
**Browser lesson site:** [Module 5 HTML index](index.html)

## The learner question

What changes when an old convention stays frozen while later observations are projected through it, and what changes when the data is allowed to refit the entire space?

Module 5 separates these operations. It does not replace PCA or the chaos lesson. It first makes the existing PCA coefficients and threshold reproducible, then compares them with a separate bulk refit.

An archetype boundary answers a different geometry question. It asks whether a row can be described as a mixture of historical extremes. Crossing that boundary does not prove a mechanism or root cause.

## Run card

| Setting | Module 5 value |
|---|---|
| Stack | One existing PCA Lab stack or the synthetic source |
| Offline command | `uv run sre-pca --source synthetic --compare-refit` |
| Live command | `uv run sre-pca --source prometheus --run latest --compare-refit` |
| Archetype extra | `uv pip install -e ".[archetypes]"` |
| Archetype command | `uv run sre-archetypes --source synthetic --compare-refit --n-archetypes 3` |
| Diversity command | `uv run sre-chaos-diversity --run latest --reports-dir reports/module5-diversity` |
| Report directories | `reports/module5-*` |

## Documents for this module

| Document | Role | When to use it |
|---|---|---|
| [Lesson 1: frozen versus refit](lesson-1-frozen-boundary.md) | Live or offline lesson | Compare a frozen PCA boundary with a bulk refit |
| [One reading, two models](en-US/saved-comparison.html) | Saved Lesson 1 exercise | Practice a handoff in a browser with two samples from a synthetic report |
| [When the model learns the incident](en-US/incident.html) | Saved Saturation exercise | Decide whether to close an incident using request times, server errors and two PCA results |
| [Lesson 2: archetypes and diversity](lesson-2-archetypes-diversity.md) | Optional experimental lesson | Compare PartTI/archetype geometry and sidecar diversity |
| [Lesson 3: traffic profiles](lesson-3-traffic-profiles.md) | Live module 5 lesson | Compare tide, spike, routing mix, saturation, and error-storm envelopes |
| [Module 5 explorer notebook](../../../notebooks/module5_explorer.ipynb) | Saved-report notebook | Visualize PCA, archetypes, raw evidence, status changes, and mechanism diversity together |
| [PCA method guide](../01-one-service/en-US/pca-method.md) | Learner method guide | Revisit standardization and reconstruction error |
| [Report anatomy](../../reports/report-anatomy.md) | Report guide | Locate model, score, and summary evidence |

## Lessons

| Lesson | Time | Command | What you practice |
|---|---|---|---|
| [1. Frozen versus refit](lesson-1-frozen-boundary.md) | 10 minutes offline or one replayable run | `sre-pca --compare-refit` | Keep a fit fixed, refit a bulk window, and compare both answers |
| [2. Archetypes and diversity](lesson-2-archetypes-diversity.md) | Optional experimental pass | `sre-archetypes` and `sre-chaos-diversity` | Read mixture weights, boundary residual, and mechanism coverage |
| [3. Five traffic profiles](lesson-3-traffic-profiles.md) | 60-minute live pass | `sre-scenario --profile morning-*` | Compare volume, seasonality, routing mix, saturation, and clustered errors |

## When you are done

You are complete with this module when you can:

- Explain which model stayed fixed and which model was rebuilt.
- Point to one row whose boundary status changed or stayed the same.
- Distinguish coefficient changes from caller-impact evidence.
- Say what an archetype breach proves and what it does not prove.
- Separate sidecar mechanism diversity from PCA or archetype fit diversity.
