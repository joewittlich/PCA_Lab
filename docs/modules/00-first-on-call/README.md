# Module 0: recorded first on-call exercise

**Type:** Module overview
**Live prerequisite:** None
**Next module:** [Module 1: one service](../01-one-service/README.md)

## The learner question

How can a responder explain a slowed service using recorded evidence, uncertainty, and a named next check?

This module is a browser-only exercise. It uses saved measurements, an evidence report, and prediction cases. It requires no Docker stack or Python environment.

## Lessons

| Lesson | Type | What the learner practices |
|---|---|---|
| [First on-call handoff](en-US/index.html) | Recorded learner exercise | Observe a request-time change, read selected PCA scores, and make a handoff |
| [Same size change, different direction](en-US/direction.html) | Prediction exercise | Connect traffic and CPU direction to reconstruction error |
| [A fault enters the training data](en-US/training.html) | Prediction exercise | Judge the effect of contaminated training |
| [New timestamps, repeated readings](en-US/readings.html) | Prediction exercise | Distinguish repeated sensor values from changing traffic |

## Run card

| Setting | Module 0 value |
|---|---|
| Environment | Browser only |
| Evidence | `evidence/scores.csv`, `evidence/summary.json` |
| Learner page | `en-US/index.html` |
| Facilitator page | `en-US/README.md` |
| Translation source | `en-US/strings.json`, `en-US/terminology.json` |
| Localization tool | `localize.py` |
| Stop or cleanup | Close the browser; no Docker stack is running |

## Documents for this module

| Document | Role | When to use it |
|---|---|---|
| [First on-call handoff](en-US/index.html) | Recorded learner exercise | Start a five- or fifteen-minute evidence review |
| [Facilitator and review notes](en-US/README.md) | Facilitator guide | Lead or review the main exercise |
| [Prediction exercises](en-US/prediction-exercises.md) | Facilitator and reproduction guide | Reproduce the standalone prediction cases |
| [Translation guide](en-US/translation-guide.html) | Maintainer guide | Create and review another language |
| [PCA for a new SRE](../01-one-service/en-US/pca-method.md) | Learner method guide | Explain PCA and reconstruction error after the recorded first pass |

## What you need

- A browser
- The `evidence/` CSV and JSON files
- Optional: a partner or facilitator

No Docker, Prometheus, or Python environment is required for the learner exercise.

## What you will observe

- Request-time estimates with units
- Selected UTC score rows
- The score's biggest contributor
- Evidence that is available, missing, or uncertain

## Where help is

- [Facilitator and review notes](en-US/README.md)
- [PCA method guide](../01-one-service/en-US/pca-method.md)
- [Math practice](../01-one-service/en-US/pca-math.md)

## When you are done

You are complete when you can:

- State a UTC timestamp or sample window.
- Support an explanation with a raw measurement and unit.
- Say what the score adds.
- Name one uncertainty.
- Name one next check.

**Next:** [Module 1: one service](../01-one-service/README.md)
